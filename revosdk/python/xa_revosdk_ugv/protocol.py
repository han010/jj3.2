"""
Revo SDK 协议编解码模块
"""

import struct
from enum import IntEnum
from dataclasses import dataclass
from typing import Optional, Tuple


# 魔数常量
MAGIC = 0x5841  # "XA"


class MessageType(IntEnum):
    """消息类型"""
    REQUEST = 0x10
    RESPONSE = 0x11
    SUBSCRIBE = 0x12
    MESSAGE = 0x13


class Command(IntEnum):
    """命令定义"""
    # 系统API
    REGISTER = 0x0001
    UNREGISTER = 0x0002
    GET_SYSTEM_INFO = 0x0003
    HEARTBEAT = 0x0004
    
    # 状态数据API
    SUBSCRIBE_POSE = 0x0101
    POSE_DATA = 0x0102
    SUBSCRIBE_SYSTEM_STATUS = 0x0103
    SYSTEM_STATUS_DATA = 0x0104
    SUBSCRIBE_BATTERY = 0x0105
    BATTERY_DATA = 0x0106
    
    # 底盘控制API
    CONTROL_AUTHORITY = 0x0201
    LOCK_UNLOCK = 0x0202
    CONTROL_COMMAND = 0x0203


class ErrorCode(IntEnum):
    """错误码"""
    SUCCESS = 0x0000
    INVALID_SESSION = 0x1001
    NO_AUTHORITY = 0x1002
    CHASSIS_LOCKED = 0x1003
    INVALID_PARAM = 0x1004
    SYSTEM_BUSY = 0x1005
    SYSTEM_ERROR = 0x1006
    TIMEOUT = 0x1007
    UNKNOWN_ERROR = 0xFFFF

    @classmethod
    def _missing_(cls, value):
        """当枚举值不存在时调用"""
        # 记录未知错误码
        print(f"Warning: Unknown error code encountered: 0x{value:02X}")
        # 返回特定的未知枚举成员
        return cls.UNKNOWN_ERROR


@dataclass
class MessageHeader:
    """消息头（16字节）"""
    magic: int          # uint16
    crc16: int          # uint16
    length: int         # uint32
    id: int             # uint32
    version: int        # uint8
    type: int           # uint8
    cmd: int            # uint16


@dataclass
class PoseData:
    """位姿数据"""
    longitude: int              # 经度，单位: 1/10000000度
    latitude: int               # 纬度，单位: 1/10000000度
    altitude: int               # 海拔，单位: 1/10米
    roll: int                   # 横滚角，单位: 1/1000弧度
    pitch: int                  # 俯仰角，单位: 1/1000弧度
    yaw: int                    # 航向角，单位: 1/1000弧度
    fused_linear_velocity: int  # 融合线速度，单位: 1/100 m/s
    fused_angular_velocity: int # 融合角速度，单位: 1/1000 rad/s
    wheel_linear_velocity: int  # 轮速线速度，单位: 1/100 m/s
    wheel_angular_velocity: int # 轮速角速度，单位: 1/1000 rad/s
    
    def get_longitude_degrees(self) -> float:
        """获取经度（度）"""
        return self.longitude / 10000000.0
    
    def get_latitude_degrees(self) -> float:
        """获取纬度（度）"""
        return self.latitude / 10000000.0
    
    def get_altitude_meters(self) -> float:
        """获取海拔（米）"""
        return self.altitude / 10.0
    
    def get_roll_rad(self) -> float:
        """获取横滚角（弧度）"""
        return self.roll / 1000.0
    
    def get_pitch_rad(self) -> float:
        """获取俯仰角（弧度）"""
        return self.pitch / 1000.0
    
    def get_yaw_rad(self) -> float:
        """获取航向角（弧度）"""
        return self.yaw / 1000.0
    
    def get_fused_linear_velocity_ms(self) -> float:
        """获取融合线速度（m/s）"""
        return self.fused_linear_velocity / 100.0
    
    def get_fused_angular_velocity_rads(self) -> float:
        """获取融合角速度（rad/s）"""
        return self.fused_angular_velocity / 1000.0
    
    def get_wheel_linear_velocity_ms(self) -> float:
        """获取轮速线速度（m/s）"""
        return self.wheel_linear_velocity / 100.0
    
    def get_wheel_angular_velocity_rads(self) -> float:
        """获取轮速角速度（rad/s）"""
        return self.wheel_angular_velocity / 1000.0


@dataclass
class SystemStatus:
    """系统状态"""
    control_mode: int           # 控制模式
    reserved: bytes             # 保留位（3字节）
    positioning_status: int     # 定位系统状态
    battery_status: int         # 电池系统状态
    chassis_status: int         # 底盘状态
    motor_status: list          # 电机状态数组（8个uint32）


@dataclass
class BatteryData:
    """电池数据"""
    battery_count: int          # 电池数量
    remaining_capacity: int     # 剩余电量 %
    power: int                  # 系统功率 W


class Protocol:
    """协议编解码工具类"""
    
    @staticmethod
    def calculate_crc16(data: bytes) -> int:
        """计算CRC16校验"""
        crc = 0xFFFF
        
        for byte in data:
            crc ^= byte << 8
            for _ in range(8):
                if crc & 0x8000:
                    crc = (crc << 1) ^ 0x1021
                else:
                    crc <<= 1
                crc &= 0xFFFF
        
        return crc
    
    @staticmethod
    def encode_string(s: str) -> bytes:
        """编码字符串（长度+内容）"""
        encoded = s.encode('utf-8')
        return struct.pack('<I', len(encoded)) + encoded
    
    @staticmethod
    def decode_string(data: bytes, offset: int) -> Tuple[Optional[str], int]:
        """解码字符串（长度+内容）"""
        if offset + 4 > len(data):
            return None, offset
        
        length = struct.unpack('<I', data[offset:offset+4])[0]
        offset += 4
        
        if offset + length > len(data):
            return None, offset
        
        s = data[offset:offset+length].decode('utf-8')
        offset += length
        
        return s, offset
    
    @staticmethod
    def build_message(msg_type: MessageType, cmd: Command, msg_id: int, 
                     payload: bytes) -> bytes:
        """构建消息"""
        # 构建消息头（除CRC外）
        length = 16 + len(payload)
        header = struct.pack('<HHIIBBH',
                           MAGIC,
                           0,  # CRC占位
                           length,
                           msg_id,
                           1,  # version
                           msg_type,
                           cmd)
        
        # 组合消息
        message = header + payload
        
        # 计算CRC（从length到data结束）
        crc = Protocol.calculate_crc16(message[4:])
        
        # 更新CRC
        message = struct.pack('<HH', MAGIC, crc) + message[4:]
        
        return message
    
    @staticmethod
    def encode_request(cmd: Command, msg_id: int, payload: bytes) -> bytes:
        """编码请求消息"""
        return Protocol.build_message(MessageType.REQUEST, cmd, msg_id, payload)
    
    @staticmethod
    def encode_subscribe(cmd: Command, msg_id: int, payload: bytes) -> bytes:
        """编码订阅消息"""
        return Protocol.build_message(MessageType.SUBSCRIBE, cmd, msg_id, payload)
    
    @staticmethod
    def encode_message(cmd: Command, msg_id: int, payload: bytes) -> bytes:
        """编码推送消息"""
        return Protocol.build_message(MessageType.MESSAGE, cmd, msg_id, payload)
    
    @staticmethod
    def parse_header(data: bytes) -> Optional[MessageHeader]:
        """解析消息头"""
        if len(data) < 16:
            return None
        
        header = MessageHeader(*struct.unpack('<HHIIBBH', data[:16]))
        
        if header.magic != MAGIC:
            return None
        
        return header
    
    @staticmethod
    def verify_message(data: bytes) -> bool:
        """验证消息"""
        if len(data) < 16:
            return False
        
        header = Protocol.parse_header(data)
        if not header:
            return False
        
        if header.length != len(data):
            return False
        
        # 验证CRC
        calculated_crc = Protocol.calculate_crc16(data[4:])
        # print(f"data: {data[2:4]}, calculated_crc: {calculated_crc}")
        if calculated_crc != header.crc16:
            return False
        
        return True
    
    @staticmethod
    def get_payload(data: bytes) -> bytes:
        """获取消息体"""
        return data[16:]
    
    @staticmethod
    def parse_pose_data(data: bytes) -> Optional[PoseData]:
        """解析位姿数据"""
        if len(data) < 24:
            return None
        
        values = struct.unpack('<iihhhhhhhh', data[:24])
        return PoseData(*values)
    
    @staticmethod
    def parse_system_status(data: bytes) -> Optional[SystemStatus]:
        """解析系统状态"""
        if len(data) < 48:
            return None
        
        control_mode = struct.unpack('<B', data[0:1])[0]
        reserved = data[1:4]
        positioning_status = struct.unpack('<I', data[4:8])[0]
        battery_status = struct.unpack('<I', data[8:12])[0]
        chassis_status = struct.unpack('<I', data[12:16])[0]
        motor_status = list(struct.unpack('<8I', data[16:48]))
        
        return SystemStatus(control_mode, reserved, positioning_status,
                          battery_status, chassis_status, motor_status)
    
    @staticmethod
    def parse_battery_data(data: bytes) -> Optional[BatteryData]:
        """解析电池数据"""
        if len(data) < 4:
            return None
        
        values = struct.unpack('<BBH', data[:4])
        return BatteryData(*values)
