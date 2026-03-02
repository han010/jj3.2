#ifndef XA_REVOSDK_UGV_SDK_H
#define XA_REVOSDK_UGV_SDK_H

#include "protocol.h"
#include <functional>
#include <memory>
#include <atomic>
#include <thread>
#include <mutex>
#include <string>
#include <vector>

#ifdef _WIN32
    #include <winsock2.h>
    #include <ws2tcpip.h>
    #pragma comment(lib, "ws2_32.lib")
    typedef SOCKET socket_t;
#else
    #include <sys/socket.h>
    #include <netinet/in.h>
    #include <arpa/inet.h>
    #include <unistd.h>
    typedef int socket_t;
    #define INVALID_SOCKET -1
    #define SOCKET_ERROR -1
#endif

namespace xa_revosdk_ugv {

// 回调函数类型定义
using PoseCallback = std::function<void(const PoseData&)>;
using SystemStatusCallback = std::function<void(const SystemStatus&)>;
using BatteryCallback = std::function<void(const BatteryData&)>;
using DisconnectCallback = std::function<void(const std::string&)>;

class RevoSDK {
public:
    RevoSDK();
    ~RevoSDK();
    
    // 连接到底盘
    bool connect(const std::string& host = "192.168.234.1", uint16_t port = 10151);
    
    // 断开连接
    void disconnect();
    
    // 注册客户端
    bool registerClient(const std::string& clientName);
    
    // 注销客户端
    bool unregisterClient();
    
    // 获取设备信息
    bool getDeviceInfo(std::string& model, std::string& sn, std::string& sdkVersion);
    
private:
    /**
     * @brief 内部辅助方法，用于实现获取和释放控制权的公共逻辑
     * @param acquire true表示获取控制权，false表示释放控制权
     * @return 成功返回true，失败返回false
     */
    bool internalAcquireControl(bool acquire);

public:
    /**
     * @brief 获取控制权
     * @return 成功返回true，失败返回false
     */
    bool acquireControl();

    /**
     * @brief 释放控制权
     * @return 成功返回true，失败返回false
     */
    bool releaseControl();
    
    /**
     * @brief 判断是否有控制权
     * @return 有控制权返回true，否则返回false
     */
    bool canControl() const;
    
    /**
     * @brief 解锁/上锁
     * @param unlock true表示解锁，false表示上锁
     * @return 成功返回true，失败返回false
     */
    bool unlock(bool unlock);
    
    // 发送控制命令
    bool sendControlCommand(int16_t linearVelocity, int16_t angularVelocity);
    
    // 订阅位姿数据
    bool subscribePose(bool enable, PoseCallback callback = nullptr);
    
    // 订阅系统状态
    bool subscribeSystemStatus(bool enable, SystemStatusCallback callback = nullptr);
    
    // 订阅电池数据
    bool subscribeBattery(bool enable, BatteryCallback callback = nullptr);
    
    // 获取会话ID
    const std::string& getSessionId() const { return sessionId_; }
    
    // 检查是否已连接
    bool isConnected() const { return connected_; }
    
    // 设置断开连接回调
    void setDisconnectCallback(DisconnectCallback callback) { disconnectCallback_ = callback; }
    
    // 获取最后的错误码
    ErrorCode getLastError() const { return lastError_; }
    
private:
    // 发送请求并等待响应
    bool sendRequest(Command cmd, const std::vector<uint8_t>& payload, 
                    std::vector<uint8_t>& response, uint32_t timeout_ms = 5000);
    
    // 发送订阅消息
    bool sendSubscribe(Command cmd, const std::vector<uint8_t>& payload);
    
    // 发送消息（不等待响应）
    bool sendMessage(Command cmd, const std::vector<uint8_t>& payload);
    
    // 接收线程
    void receiveThread();
    
    // 心跳线程
    void heartbeatThread();
    
    // 生成消息ID
    uint32_t generateMessageId();
    
    // 初始化socket
    bool initSocket();
    
    // 关闭socket
    void closeSocket();
    
    // 线程安全地获取sessionId
    std::string getSessionIdSafe() const;
    
private:
    socket_t socket_;
    sockaddr_in serverAddr_;
    
    std::string sessionId_;
    mutable std::mutex sessionIdMutex_;  // 保护sessionId_的访问 (标记为mutable以便const函数可以使用)
    std::atomic<bool> connected_;
    std::atomic<bool> running_;
    std::atomic<uint32_t> messageIdCounter_;
    
    ErrorCode lastError_;
    std::atomic<bool> hasControl_;
    
    // 心跳监控
    std::atomic<int> heartbeatFailCount_;
    static const int MAX_HEARTBEAT_FAILS = 3;  // 最大心跳失败次数
    
    std::thread receiveThread_;
    std::thread heartbeatThread_;
    
    std::mutex sendMutex_;
    std::mutex responseMutex_;
    
    // 响应缓存
    struct ResponseData {
        uint32_t id;
        std::vector<uint8_t> data;
        std::atomic<bool> received;  // 使用原子类型保证线程安全
        std::mutex mutex;
    };
    std::vector<std::shared_ptr<ResponseData>> pendingResponses_;
    
    // 回调函数
    PoseCallback poseCallback_;
    SystemStatusCallback systemStatusCallback_;
    BatteryCallback batteryCallback_;
    DisconnectCallback disconnectCallback_;
    std::mutex callbackMutex_;  // 保护回调函数的设置和调用
    
    // 触发断开连接回调
    void triggerDisconnect(const std::string& reason);
};

} // namespace xa_revosdk_ugv

#endif // XA_REVOSDK_UGV_SDK_H