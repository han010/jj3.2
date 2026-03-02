#include "../../include/xa_revosdk_ugv/sdk.h"
#include <cstring>
#include <iostream>
#include <chrono>
#include <algorithm>

namespace xa_revosdk_ugv {

RevoSDK::RevoSDK() 
    : socket_(INVALID_SOCKET)
    , connected_(false)
    , running_(false)
    , messageIdCounter_(1)
    , lastError_(ErrorCode::SUCCESS)
    , hasControl_(false)
    , heartbeatFailCount_(0) {
#ifdef _WIN32
    WSADATA wsaData;
    WSAStartup(MAKEWORD(2, 2), &wsaData);
#endif
}

RevoSDK::~RevoSDK() {
    disconnect();
#ifdef _WIN32
    WSACleanup();
#endif
}

bool RevoSDK::connect(const std::string& host, uint16_t port) {
    if (connected_) {
        return true;
    }
    
    if (!initSocket()) {
        return false;
    }
    
    serverAddr_.sin_family = AF_INET;
    serverAddr_.sin_port = htons(port);
    
#ifdef _WIN32
    serverAddr_.sin_addr.s_addr = inet_addr(host.c_str());
#else
    inet_pton(AF_INET, host.c_str(), &serverAddr_.sin_addr);
#endif
    
    connected_ = true;
    running_ = true;
    
    // 启动接收线程
    receiveThread_ = std::thread(&RevoSDK::receiveThread, this);
    
    return true;
}

void RevoSDK::disconnect() {
    if (!connected_) {
        return;
    }
    
    running_ = false;
    connected_ = false;
    hasControl_ = false;
    heartbeatFailCount_ = 0;
    
    if (receiveThread_.joinable()) {
        receiveThread_.join();
    }
    
    // 心跳线程应该已经在unregisterClient中停止
    // 这里再检查一次以防万一
    if (heartbeatThread_.joinable()) {
        heartbeatThread_.join();
    }
    
    closeSocket();
    sessionId_.clear();
}

bool RevoSDK::registerClient(const std::string& clientName) {
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, clientName);
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::REGISTER, payload, response)) {
        return false;
    }
    
    // 解析响应
    size_t offset = 0;
    uint32_t result;
    std::memcpy(&result, response.data() + offset, sizeof(uint32_t));
    offset += sizeof(uint32_t);
    
    lastError_ = static_cast<ErrorCode>(result);
    if (result != 0) {
        return false;
    }
    
    // 解析session_id
    std::string tempSessionId;
    if (!Protocol::decodeString(response.data(), offset, response.size(), tempSessionId)) {
        return false;
    }
    
    // 线程安全地设置sessionId_
    {
        std::lock_guard<std::mutex> lock(sessionIdMutex_);
        sessionId_ = tempSessionId;
    }
    
    // 启动心跳线程
    heartbeatThread_ = std::thread(&RevoSDK::heartbeatThread, this);
    
    return true;
}

bool RevoSDK::unregisterClient() {
    running_ = false;
    std::string currentSessionId;
    {
        std::lock_guard<std::mutex> lock(sessionIdMutex_);
        currentSessionId = sessionId_;
    }
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::UNREGISTER, payload, response)) {
        return false;
    }
    
    uint32_t result;
    std::memcpy(&result, response.data(), sizeof(uint32_t));
    lastError_ = static_cast<ErrorCode>(result);
    // 清空sessionId，让心跳线程自动退出
    {
        std::lock_guard<std::mutex> lock(sessionIdMutex_);
        sessionId_.clear();
    }
    
    // 等待心跳线程结束
    if (heartbeatThread_.joinable()) {
        heartbeatThread_.join();
    }
    
    return result == 0;
}

bool RevoSDK::getDeviceInfo(std::string& model, std::string& sn, std::string& sdkVersion) {
    std::string currentSessionId = getSessionIdSafe();
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::GET_SYSTEM_INFO, payload, response)) {
        return false;
    }
    
    size_t offset = 0;
    uint32_t result;
    std::memcpy(&result, response.data() + offset, sizeof(uint32_t));
    offset += sizeof(uint32_t);
    
    lastError_ = static_cast<ErrorCode>(result);
    if (result != 0) {
        return false;
    }
    
    // 跳过activation_time
    offset += sizeof(uint32_t);
    
    // 解析model (uint32)
    uint32_t modelCode;
    std::memcpy(&modelCode, response.data() + offset, sizeof(uint32_t));
    offset += sizeof(uint32_t);
    
    // 根据车型代码获取车型名称
    switch (modelCode) {
        case 0x50020:
            model = "R100";
            break;
        case 0x50022:
            model = "R200";
            break;
        case 0x50028:
            model = "R100H";
            break;
        case 0x5002a:
            model = "R200H";
            break;
        default:
            model = "Unknown";
            break;
    }
    
    // 解析sdk_version (uint32)
    uint32_t sdkVersionCode;
    std::memcpy(&sdkVersionCode, response.data() + offset, sizeof(uint32_t));
    offset += sizeof(uint32_t);
    
    // 格式化SDK版本号
    char versionStr[32];
    snprintf(versionStr, sizeof(versionStr), "v%d.%d.%d",
             (sdkVersionCode >> 16) & 0xFF,
             (sdkVersionCode >> 8) & 0xFF,
             sdkVersionCode & 0xFF);
    sdkVersion = std::string(versionStr);
    
    // 解析序列号
    if (!Protocol::decodeString(response.data(), offset, response.size(), sn)) {
        return false;
    }
    
    return true;
}

// 私有辅助方法，用于实现获取和释放控制权的公共逻辑
bool RevoSDK::internalAcquireControl(bool acquire) {
    std::string currentSessionId = getSessionIdSafe();
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    uint32_t acquireFlag = acquire ? 1 : 0; // 1表示获取控制权，0表示释放控制权
    payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&acquireFlag),
                  reinterpret_cast<uint8_t*>(&acquireFlag) + sizeof(uint32_t));
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::CONTROL_AUTHORITY, payload, response)) {
        return false;
    }
    
    uint32_t result;
    std::memcpy(&result, response.data(), sizeof(uint32_t));
    lastError_ = static_cast<ErrorCode>(result);
    
    if (result == 0) {
        hasControl_ = acquire;
    }
    
    return result == 0;
}

bool RevoSDK::acquireControl() {
    return internalAcquireControl(true);
}

bool RevoSDK::releaseControl() {
    return internalAcquireControl(false);
}

bool RevoSDK::canControl() const {
    return hasControl_;
}

bool RevoSDK::unlock(bool unlock) {
    std::string currentSessionId = getSessionIdSafe();
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    uint32_t unlockFlag = unlock ? 1 : 0;
    payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&unlockFlag),
                  reinterpret_cast<uint8_t*>(&unlockFlag) + sizeof(uint32_t));
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::LOCK_UNLOCK, payload, response)) {
        return false;
    }
    
    uint32_t result;
    std::memcpy(&result, response.data(), sizeof(uint32_t));
    lastError_ = static_cast<ErrorCode>(result);
    
    return result == 0;
}

bool RevoSDK::sendControlCommand(int16_t linearVelocity, int16_t angularVelocity) {
    std::string currentSessionId = getSessionIdSafe();
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&linearVelocity),
                  reinterpret_cast<uint8_t*>(&linearVelocity) + sizeof(int16_t));
    payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&angularVelocity),
                  reinterpret_cast<uint8_t*>(&angularVelocity) + sizeof(int16_t));
    
    return sendMessage(Command::CONTROL_COMMAND, payload);
}

bool RevoSDK::subscribePose(bool enable, PoseCallback callback) {
    {
        std::lock_guard<std::mutex> lock(callbackMutex_);
        poseCallback_ = callback;
    }
    
    std::string currentSessionId = getSessionIdSafe();
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    uint32_t enableFlag = enable ? 1 : 0;
    payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&enableFlag),
                  reinterpret_cast<uint8_t*>(&enableFlag) + sizeof(uint32_t));
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::SUBSCRIBE_POSE, payload, response)) {
        return false;
    }
    
    uint32_t result;
    std::memcpy(&result, response.data(), sizeof(uint32_t));
    lastError_ = static_cast<ErrorCode>(result);
    
    return result == 0;
}

bool RevoSDK::subscribeSystemStatus(bool enable, SystemStatusCallback callback) {
    {
        std::lock_guard<std::mutex> lock(callbackMutex_);
        systemStatusCallback_ = callback;
    }
    
    std::string currentSessionId = getSessionIdSafe();
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    uint32_t enableFlag = enable ? 1 : 0;
    payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&enableFlag),
                  reinterpret_cast<uint8_t*>(&enableFlag) + sizeof(uint32_t));
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::SUBSCRIBE_SYSTEM_STATUS, payload, response)) {
        return false;
    }
    
    uint32_t result;
    std::memcpy(&result, response.data(), sizeof(uint32_t));
    lastError_ = static_cast<ErrorCode>(result);
    
    return result == 0;
}

bool RevoSDK::subscribeBattery(bool enable, BatteryCallback callback) {
    {
        std::lock_guard<std::mutex> lock(callbackMutex_);
        batteryCallback_ = callback;
    }
    
    std::string currentSessionId = getSessionIdSafe();
    
    std::vector<uint8_t> payload;
    Protocol::encodeString(payload, currentSessionId);
    
    uint32_t enableFlag = enable ? 1 : 0;
    payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&enableFlag),
                  reinterpret_cast<uint8_t*>(&enableFlag) + sizeof(uint32_t));
    
    std::vector<uint8_t> response;
    if (!sendRequest(Command::SUBSCRIBE_BATTERY, payload, response)) {
        return false;
    }
    
    uint32_t result;
    std::memcpy(&result, response.data(), sizeof(uint32_t));
    lastError_ = static_cast<ErrorCode>(result);
    
    return result == 0;
}

bool RevoSDK::sendRequest(Command cmd, const std::vector<uint8_t>& payload,
                         std::vector<uint8_t>& response, uint32_t timeout_ms) {
    if (!connected_) {
        return false;
    }
    
    uint32_t msgId = generateMessageId();
    auto message = Protocol::encodeRequest(cmd, msgId, payload);
    
    // 创建响应等待对象
    auto responseData = std::make_shared<ResponseData>();
    responseData->id = msgId;
    responseData->received = false;
    
    {
        std::lock_guard<std::mutex> lock(responseMutex_);
        pendingResponses_.push_back(responseData);
    }
    
    // 发送消息
    {
        std::lock_guard<std::mutex> lock(sendMutex_);
        int sent = sendto(socket_, reinterpret_cast<const char*>(message.data()), 
                         message.size(), 0,
                         reinterpret_cast<sockaddr*>(&serverAddr_), 
                         sizeof(serverAddr_));
        if (sent == SOCKET_ERROR) {
            return false;
        }
    }
    
    // 等待响应
    auto start = std::chrono::steady_clock::now();
    while (!responseData->received) {
        auto now = std::chrono::steady_clock::now();
        auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(now - start);
        if (elapsed.count() > timeout_ms) {
            // 超时
            std::lock_guard<std::mutex> lock(responseMutex_);
            pendingResponses_.erase(
                std::remove(pendingResponses_.begin(), pendingResponses_.end(), responseData),
                pendingResponses_.end());
            return false;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(10));
    }
    
    response = responseData->data;
    
    // 清理
    {
        std::lock_guard<std::mutex> lock(responseMutex_);
        auto it = std::find(pendingResponses_.begin(), pendingResponses_.end(), responseData);
        if (it != pendingResponses_.end()) {
            pendingResponses_.erase(it);
        }
    }
    
    return true;
}

bool RevoSDK::sendSubscribe(Command cmd, const std::vector<uint8_t>& payload) {
    if (!connected_) {
        return false;
    }
    
    uint32_t msgId = generateMessageId();
    auto message = Protocol::encodeSubscribe(cmd, msgId, payload);
    
    std::lock_guard<std::mutex> lock(sendMutex_);
    int sent = sendto(socket_, reinterpret_cast<const char*>(message.data()), 
                     message.size(), 0,
                     reinterpret_cast<sockaddr*>(&serverAddr_), 
                     sizeof(serverAddr_));
    
    return sent != SOCKET_ERROR;
}

bool RevoSDK::sendMessage(Command cmd, const std::vector<uint8_t>& payload) {
    if (!connected_) {
        return false;
    }
    
    uint32_t msgId = generateMessageId();
    auto message = Protocol::encodeMessage(cmd, msgId, payload);
    
    std::lock_guard<std::mutex> lock(sendMutex_);
    int sent = sendto(socket_, reinterpret_cast<const char*>(message.data()), 
                     message.size(), 0,
                     reinterpret_cast<sockaddr*>(&serverAddr_), 
                     sizeof(serverAddr_));
    
    return sent != SOCKET_ERROR;
}

void RevoSDK::receiveThread() {
    uint8_t buffer[2048];
    
    while (running_) {
        sockaddr_in fromAddr;
        socklen_t fromLen = sizeof(fromAddr);
        
        int received = recvfrom(socket_, reinterpret_cast<char*>(buffer), 
                               sizeof(buffer), 0,
                               reinterpret_cast<sockaddr*>(&fromAddr), &fromLen);
        
        if (received <= 0) {
            continue;
        }
        
        // 验证消息
        if (!Protocol::verifyMessage(buffer, received)) {
            continue;
        }
        
        MessageHeader header;
        Protocol::parseHeader(buffer, received, header);
        
        const uint8_t* payload = Protocol::getPayload(buffer);
        size_t payloadLen = Protocol::getPayloadLength(header);
        
        // 处理响应
        if (header.type == static_cast<uint8_t>(MessageType::RESPONSE)) {
            std::lock_guard<std::mutex> lock(responseMutex_);
            for (auto& resp : pendingResponses_) {
                if (resp->id == header.id) {
                    resp->data.assign(payload, payload + payloadLen);
                    resp->received = true;
                    break;
                }
            }
        }
        // 处理推送消息
        else if (header.type == static_cast<uint8_t>(MessageType::MESSAGE)) {
            Command cmd = static_cast<Command>(header.cmd);
            
            // 线程安全地读取和调用回调函数
            if (cmd == Command::POSE_DATA) {
                PoseCallback callback;
                {
                    std::lock_guard<std::mutex> lock(callbackMutex_);
                    callback = poseCallback_;
                }
                if (callback) {
                    PoseData poseData;
                    std::memcpy(&poseData, payload, sizeof(PoseData));
                    callback(poseData);
                }
            }
            else if (cmd == Command::SYSTEM_STATUS_DATA) {
                SystemStatusCallback callback;
                {
                    std::lock_guard<std::mutex> lock(callbackMutex_);
                    callback = systemStatusCallback_;
                }
                if (callback) {
                    SystemStatus status;
                    std::memcpy(&status, payload, sizeof(SystemStatus));
                    callback(status);
                }
            }
            else if (cmd == Command::BATTERY_DATA) {
                BatteryCallback callback;
                {
                    std::lock_guard<std::mutex> lock(callbackMutex_);
                    callback = batteryCallback_;
                }
                if (callback) {
                    BatteryData batteryData;
                    std::memcpy(&batteryData, payload, sizeof(BatteryData));
                    callback(batteryData);
                }
            }
        }
    }
}

void RevoSDK::heartbeatThread() {
    while (running_) {
        // 线程安全地检查sessionId是否为空
        std::string currentSessionId = getSessionIdSafe();
        if (currentSessionId.empty()) {
            break;
        }
        
        std::vector<uint8_t> payload;
        Protocol::encodeString(payload, currentSessionId);
        
        uint16_t reserved = 0;
        payload.insert(payload.end(), reinterpret_cast<uint8_t*>(&reserved),
                      reinterpret_cast<uint8_t*>(&reserved) + sizeof(uint16_t));
        
        std::vector<uint8_t> response;
        bool success = sendRequest(Command::HEARTBEAT, payload, response, 3000);
        
        // 如果程序正在关闭,不报告心跳失败
        if (!running_) {
            break;
        }
        
        if (!success) {
            heartbeatFailCount_++;
            std::cerr << "心跳失败 (" << heartbeatFailCount_ << "/" << MAX_HEARTBEAT_FAILS << ")" << std::endl;
            
            if (heartbeatFailCount_ >= MAX_HEARTBEAT_FAILS) {
                std::cerr << "心跳超时,网络可能已断开" << std::endl;
                triggerDisconnect("心跳超时,网络连接已断开");
                break;
            }
        } else {
            heartbeatFailCount_ = 0;  // 重置失败计数
        }
        
        // 每3秒发送一次心跳
        std::this_thread::sleep_for(std::chrono::seconds(3));
    }
}

void RevoSDK::triggerDisconnect(const std::string& reason) {
    if (!connected_) {
        return;
    }
    
    // 标记为未连接
    running_ = false;
    connected_ = false;
    hasControl_ = false;
    
    // 线程安全地调用断开连接回调
    DisconnectCallback callback;
    {
        std::lock_guard<std::mutex> lock(callbackMutex_);
        callback = disconnectCallback_;
    }
    if (callback) {
        callback(reason);
    }
}

uint32_t RevoSDK::generateMessageId() {
    return messageIdCounter_++;
}

bool RevoSDK::initSocket() {
    socket_ = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (socket_ == INVALID_SOCKET) {
        return false;
    }
    
    // 设置接收超时
#ifdef _WIN32
    DWORD timeout = 100;
    setsockopt(socket_, SOL_SOCKET, SO_RCVTIMEO, 
              reinterpret_cast<const char*>(&timeout), sizeof(timeout));
#else
    struct timeval tv;
    tv.tv_sec = 0;
    tv.tv_usec = 100000;
    setsockopt(socket_, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
#endif
    
    return true;
}

void RevoSDK::closeSocket() {
    if (socket_ != INVALID_SOCKET) {
#ifdef _WIN32
        closesocket(socket_);
#else
        close(socket_);
#endif
        socket_ = INVALID_SOCKET;
    }
}

std::string RevoSDK::getSessionIdSafe() const {
    std::lock_guard<std::mutex> lock(sessionIdMutex_);
    return sessionId_;
}

} // namespace xa_revosdk_ugv