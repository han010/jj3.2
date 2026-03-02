#ifndef XA_REVOSDK_UGV_PROTOCOL_H
#define XA_REVOSDK_UGV_PROTOCOL_H

#include <cstdint>
#include <string>
#include <vector>

namespace xa_revosdk_ugv {

// 魔数常量
const uint16_t MAGIC = 0x5841;  // "XA"

// 消息类型
enum class MessageType : uint8_t {
    REQUEST = 0x10,
    RESPONSE = 0x11,
    SUBSCRIBE = 0x12,
    MESSAGE = 0x13
};

// 命令定义
enum class Command : uint16_t {
    // 系统API
    REGISTER = 0x0001,
    UNREGISTER = 0x0002,
    GET_SYSTEM_INFO = 0x0003,
    HEARTBEAT = 0x0004,
    
    // 状态数据API
    SUBSCRIBE_POSE = 0x0101,
    POSE_DATA = 0x0102,
    SUBSCRIBE_SYSTEM_STATUS = 0x0103,
    SYSTEM_STATUS_DATA = 0x0104,
    SUBSCRIBE_BATTERY = 0x0105,
    BATTERY_DATA = 0x0106,
    
    // 底盘控制API
    CONTROL_AUTHORITY = 0x0201,
    LOCK_UNLOCK = 0x0202,
    CONTROL_COMMAND = 0x0203
};

// 错误码
enum class ErrorCode : uint32_t {
    SUCCESS = 0x0000,
    INVALID_SESSION = 0x1001,
    NO_AUTHORITY = 0x1002,
    CHASSIS_LOCKED = 0x1003,
    INVALID_PARAM = 0x1004,
    SYSTEM_BUSY = 0x1005,
    SYSTEM_ERROR = 0x1006,
    TIMEOUT = 0x1007,
    UNKNOWN_ERROR = 0xFFFF
};

// 消息头结构（16字节）
#pragma pack(push, 1)
struct MessageHeader {
    uint16_t magic;      // 魔数 0x5841
    uint16_t crc16;      // CRC16校验
    uint32_t length;     // 总长度
    uint32_t id;         // 唯一ID
    uint8_t version;     // 协议版本
    uint8_t type;        // 消息类型
    uint16_t cmd;        // 命令
};

// 位姿数据结构
struct PoseData {
    int32_t longitude;               // 经度，单位: 1/10000000度
    int32_t latitude;                // 纬度，单位: 1/10000000度
    int16_t altitude;                // 海拔，单位: 1/10米
    int16_t roll;                    // 横滚角，单位: 1/1000弧度
    int16_t pitch;                   // 俯仰角，单位: 1/1000弧度
    int16_t yaw;                     // 航向角，单位: 1/1000弧度
    int16_t fused_linear_velocity;   // 融合线速度，单位: 1/100 m/s
    int16_t fused_angular_velocity;  // 融合角速度，单位: 1/1000 rad/s
    int16_t wheel_linear_velocity;   // 轮速线速度，单位: 1/100 m/s
    int16_t wheel_angular_velocity;  // 轮速角速度，单位: 1/1000 rad/s
    
    // 获取融合线速度（m/s）
    double getFusedLinearVelocityMs() const {
        return static_cast<double>(fused_linear_velocity) / 100.0;
    }
    
    // 获取融合角速度（rad/s）
    double getFusedAngularVelocityRads() const {
        return static_cast<double>(fused_angular_velocity) / 1000.0;
    }
    
    // 获取轮速线速度（m/s）
    double getWheelLinearVelocityMs() const {
        return static_cast<double>(wheel_linear_velocity) / 100.0;
    }
    
    // 获取轮速角速度（rad/s）
    double getWheelAngularVelocityRads() const {
        return static_cast<double>(wheel_angular_velocity) / 1000.0;
    }
    
    // 获取经度（度）
    double getLongitudeDegrees() const {
        return static_cast<double>(longitude) / 10000000.0;
    }
    
    // 获取纬度（度）
    double getLatitudeDegrees() const {
        return static_cast<double>(latitude) / 10000000.0;
    }
    
    // 获取海拔（米）
    double getAltitudeMeters() const {
        return static_cast<double>(altitude) / 10.0;
    }
    
    // 获取横滚角（弧度）
    double getRollRad() const {
        return static_cast<double>(roll) / 1000.0;
    }
    
    // 获取俯仰角（弧度）
    double getPitchRad() const {
        return static_cast<double>(pitch) / 1000.0;
    }
    
    // 获取航向角（弧度）
    double getYawRad() const {
        return static_cast<double>(yaw) / 1000.0;
    }
};

// 系统状态数据结构
struct SystemStatus {
    uint8_t control_mode;         // 控制模式
    uint8_t reserved[3];          // 保留位
    uint32_t positioning_status;  // 定位系统状态
    uint32_t battery_status;      // 电池系统状态
    uint32_t chassis_status;      // 底盘状态
    uint32_t motor_status[8];     // 电机状态数组
};

// 电池数据结构
struct BatteryData {
    uint8_t battery_count;        // 电池数量
    uint8_t remaining_capacity;   // 剩余电量 %
    uint16_t power;               // 系统功率 W
};
#pragma pack(pop)

// 协议工具类
class Protocol {
public:
    // CRC16计算
    static uint16_t calculateCRC16(const uint8_t* data, size_t length);
    
    // 构建消息头
    static void buildHeader(MessageHeader& header, MessageType type, Command cmd, 
                           uint32_t id, uint32_t dataLength);
    
    // 编码字符串（长度+内容）
    static void encodeString(std::vector<uint8_t>& buffer, const std::string& str);
    
    // 解码字符串（长度+内容）
    static bool decodeString(const uint8_t* data, size_t& offset, size_t totalSize, 
                            std::string& str);
    
    // 编码请求消息
    static std::vector<uint8_t> encodeRequest(Command cmd, uint32_t id, 
                                              const std::vector<uint8_t>& payload);
    
    // 编码订阅消息
    static std::vector<uint8_t> encodeSubscribe(Command cmd, uint32_t id, 
                                                const std::vector<uint8_t>& payload);
    
    // 编码推送消息
    static std::vector<uint8_t> encodeMessage(Command cmd, uint32_t id, 
                                             const std::vector<uint8_t>& payload);
    
    // 解析消息头
    static bool parseHeader(const uint8_t* data, size_t length, MessageHeader& header);
    
    // 验证消息
    static bool verifyMessage(const uint8_t* data, size_t length);
    
    // 获取消息体数据
    static const uint8_t* getPayload(const uint8_t* data);
    
    // 获取消息体长度
    static size_t getPayloadLength(const MessageHeader& header);
};

} // namespace xa_revosdk_ugv

#endif // XA_REVOSDK_UGV_PROTOCOL_H