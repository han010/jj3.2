#!/usr/bin/env python3
"""
Revo SDK 模拟服务器
用于测试SDK功能，模拟无人车底盘的响应
"""

import socket
import struct
import threading
import time
import sys
import os
from typing import Optional

# 添加SDK路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from xa_revosdk_ugv.protocol import Protocol, Command, MessageType, MessageHeader


class MockVehicleServer:
    """模拟无人车服务器"""
    
    def __init__(self, port=10151):
        self.port = port
        self.socket: Optional[socket.socket] = None
        self.running = False
        self.clients = {}  # {address: session_id}
        self.session_counter = 1
        
        # 模拟数据
        self.pose_subscribers = set()
        self.system_status_subscribers = set()
        self.battery_subscribers = set()
        
        # 推送线程
        self.push_threads = []
        
    def start(self):
        """启动服务器"""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(('0.0.0.0', self.port))
        self.socket.settimeout(0.1)
        
        self.running = True
        
        print(f"🚗 模拟服务器启动在端口 {self.port}")
        print("=" * 60)
        
        # 启动推送线程
        pose_thread = threading.Thread(target=self._push_pose_data)
        pose_thread.daemon = True
        pose_thread.start()
        self.push_threads.append(pose_thread)
        
        battery_thread = threading.Thread(target=self._push_battery_data)
        battery_thread.daemon = True
        battery_thread.start()
        self.push_threads.append(battery_thread)
        
        # 主循环
        try:
            while self.running:
                try:
                    data, addr = self.socket.recvfrom(2048)
                    self._handle_message(data, addr)
                except socket.timeout:
                    continue
                except Exception as e:
                    print(f"❌ 处理消息错误: {e}")
        except KeyboardInterrupt:
            print("\n⏹️  服务器停止")
        finally:
            self.stop()
    
    def stop(self):
        """停止服务器"""
        self.running = False
        if self.socket:
            self.socket.close()
    
    def _handle_message(self, data: bytes, addr: tuple):
        """处理收到的消息"""
        # 验证消息
        if not Protocol.verify_message(data):
            print(f"⚠️  收到无效消息从 {addr}")
            return
        
        # 解析消息头
        header = Protocol.parse_header(data)
        if not header:
            return
        
        payload = Protocol.get_payload(data)
        cmd = Command(header.cmd)
        
        print(f"📨 收到消息: {cmd.name} 从 {addr[0]}:{addr[1]}")
        
        # 根据命令类型处理
        if cmd == Command.REGISTER:
            self._handle_register(header, payload, addr)
        elif cmd == Command.UNREGISTER:
            self._handle_unregister(header, payload, addr)
        elif cmd == Command.GET_SYSTEM_INFO:
            self._handle_get_system_info(header, payload, addr)
        elif cmd == Command.HEARTBEAT:
            self._handle_heartbeat(header, payload, addr)
        elif cmd == Command.CONTROL_AUTHORITY:
            self._handle_control_authority(header, payload, addr)
        elif cmd == Command.LOCK_UNLOCK:
            self._handle_lock_unlock(header, payload, addr)
        elif cmd == Command.CONTROL_COMMAND:
            self._handle_control_command(header, payload, addr)
        elif cmd == Command.SUBSCRIBE_POSE:
            self._handle_subscribe_pose(header, payload, addr)
        elif cmd == Command.SUBSCRIBE_SYSTEM_STATUS:
            self._handle_subscribe_system_status(header, payload, addr)
        elif cmd == Command.SUBSCRIBE_BATTERY:
            self._handle_subscribe_battery(header, payload, addr)
        else:
            print(f"⚠️  未知命令: {header.cmd}")
    
    def _send_response(self, cmd: Command, msg_id: int, payload: bytes, addr: tuple):
        """发送响应"""
        if self.socket is None:
            return
        message = Protocol.build_message(MessageType.RESPONSE, cmd, msg_id, payload)
        self.socket.sendto(message, addr)
        print(f"📤 发送响应: {cmd.name} 到 {addr[0]}:{addr[1]}")
    
    def _send_message(self, cmd: Command, payload: bytes, addr: tuple):
        """发送推送消息"""
        if self.socket is None:
            return
        message = Protocol.build_message(MessageType.MESSAGE, cmd, 0, payload)
        self.socket.sendto(message, addr)
    
    def _handle_register(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理注册请求"""
        offset = 0
        client_name, offset = Protocol.decode_string(payload, offset)
        
        if client_name:
            session_id = f"SESSION_{self.session_counter:04d}"
            self.session_counter += 1
            self.clients[addr] = session_id
            
            print(f"✅ 注册客户端: {client_name} -> {session_id}")
            
            # 构建响应
            response = struct.pack('<I', 0)  # result = 0 (成功)
            response += Protocol.encode_string(session_id)
            
            self._send_response(Command.REGISTER, header.id, response, addr)
        else:
            # 注册失败
            response = struct.pack('<I', 0x1004)  # INVALID_PARAM
            self._send_response(Command.REGISTER, header.id, response, addr)
    
    def _handle_unregister(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理注销请求"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        
        if addr in self.clients and self.clients[addr] == session_id:
            del self.clients[addr]
            print(f"✅ 注销客户端: {session_id}")
            response = struct.pack('<I', 0)  # SUCCESS
        else:
            print(f"⚠️  无效的会话ID")
            response = struct.pack('<I', 0x1001)  # INVALID_SESSION
        
        self._send_response(Command.UNREGISTER, header.id, response, addr)
    
    def _handle_get_system_info(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理获取系统信息请求"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        
        if addr in self.clients and self.clients[addr] == session_id:
            # 构建响应
            response = struct.pack('<I', 0)  # result = 0
            response += struct.pack('<I', int(time.time()))  # activation_time
            response += struct.pack('<I', 0x50022000)  # model (R200)
            response += struct.pack('<I', 0x00010300)  # sdk_version (v1.3.0)
            response += Protocol.encode_string("SN123456789")  # sn
            
            self._send_response(Command.GET_SYSTEM_INFO, header.id, response, addr)
            print(f"ℹ️  返回系统信息: R200, SN123456789, v1.3.0")
        else:
            response = struct.pack('<I', 0x1001)  # INVALID_SESSION
            self._send_response(Command.GET_SYSTEM_INFO, header.id, response, addr)
    
    def _handle_heartbeat(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理心跳请求"""
        response = struct.pack('<IH', 0, 0)  # result + reserved
        self._send_response(Command.HEARTBEAT, header.id, response, addr)
        print(f"💓 心跳")
    
    def _handle_control_authority(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理控制权请求"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        acquire = struct.unpack('<I', payload[offset:offset+4])[0]
        
        if addr in self.clients and self.clients[addr] == session_id:
            if acquire:
                print(f"🎮 客户端获取控制权")
            else:
                print(f"🎮 客户端返还控制权")
            response = struct.pack('<I', 0)  # SUCCESS
        else:
            response = struct.pack('<I', 0x1001)  # INVALID_SESSION
        
        self._send_response(Command.CONTROL_AUTHORITY, header.id, response, addr)
    
    def _handle_lock_unlock(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理解锁/上锁请求"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        unlock = struct.unpack('<I', payload[offset:offset+4])[0]
        
        if addr in self.clients and self.clients[addr] == session_id:
            if unlock:
                print(f"🔓 底盘解锁")
            else:
                print(f"🔒 底盘上锁")
            response = struct.pack('<I', 0)  # SUCCESS
        else:
            response = struct.pack('<I', 0x1001)  # INVALID_SESSION
        
        self._send_response(Command.LOCK_UNLOCK, header.id, response, addr)
    
    def _handle_control_command(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理控制命令"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        linear, angular = struct.unpack('<hh', payload[offset:offset+4])
        
        linear_ms = linear / 100.0
        angular_rads = angular / 1000.0
        
        print(f"🎯 控制命令: 线速度={linear_ms:.2f}m/s, 角速度={angular_rads:.3f}rad/s")
    
    def _handle_subscribe_pose(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理位姿订阅"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        enable = struct.unpack('<I', payload[offset:offset+4])[0]
        
        if addr in self.clients and self.clients[addr] == session_id:
            if enable:
                self.pose_subscribers.add(addr)
                print(f"📍 开始位姿数据订阅")
            else:
                self.pose_subscribers.discard(addr)
                print(f"📍 停止位姿数据订阅")
            response = struct.pack('<I', 0)  # SUCCESS
        else:
            response = struct.pack('<I', 0x1001)  # INVALID_SESSION
        
        self._send_response(Command.SUBSCRIBE_POSE, header.id, response, addr)
    
    def _handle_subscribe_system_status(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理系统状态订阅"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        enable = struct.unpack('<I', payload[offset:offset+4])[0]
        
        if addr in self.clients and self.clients[addr] == session_id:
            if enable:
                self.system_status_subscribers.add(addr)
                print(f"📊 开始系统状态订阅")
            else:
                self.system_status_subscribers.discard(addr)
                print(f"📊 停止系统状态订阅")
            response = struct.pack('<I', 0)  # SUCCESS
        else:
            response = struct.pack('<I', 0x1001)  # INVALID_SESSION
        
        self._send_response(Command.SUBSCRIBE_SYSTEM_STATUS, header.id, response, addr)
    
    def _handle_subscribe_battery(self, header: MessageHeader, payload: bytes, addr: tuple):
        """处理电池订阅"""
        offset = 0
        session_id, offset = Protocol.decode_string(payload, offset)
        enable = struct.unpack('<I', payload[offset:offset+4])[0]
        
        if addr in self.clients and self.clients[addr] == session_id:
            if enable:
                self.battery_subscribers.add(addr)
                print(f"🔋 开始电池数据订阅")
            else:
                self.battery_subscribers.discard(addr)
                print(f"🔋 停止电池数据订阅")
            response = struct.pack('<I', 0)  # SUCCESS
        else:
            response = struct.pack('<I', 0x1001)  # INVALID_SESSION
        
        self._send_response(Command.SUBSCRIBE_BATTERY, header.id, response, addr)
    
    def _push_pose_data(self):
        """推送位姿数据（50ms间隔）"""
        counter = 0
        while self.running:
            time.sleep(0.05)  # 50ms
            
            if not self.pose_subscribers:
                continue
            
            # 模拟位姿数据（逐渐变化）
            counter += 1
            payload = struct.pack('<iihhhhhhhh',
                                 1139123456 + counter,  # longitude
                                 220987654 + counter,   # latitude
                                 100,                   # altitude
                                 10,                    # roll
                                 20,                    # pitch
                                 (counter * 10) % 6283, # yaw (0-2π)
                                 50 + (counter % 20),   # fused_linear_velocity
                                 100,                   # fused_angular_velocity
                                 50,                    # wheel_linear_velocity
                                 100)                   # wheel_angular_velocity
            
            for addr in list(self.pose_subscribers):
                try:
                    self._send_message(Command.POSE_DATA, payload, addr)
                except:
                    pass
    
    def _push_battery_data(self):
        """推送电池数据（1秒间隔）"""
        battery_level = 100
        while self.running:
            time.sleep(1.0)
            
            if not self.battery_subscribers:
                continue
            
            # 模拟电池逐渐消耗
            battery_level = max(20, battery_level - 1)
            if battery_level == 20:
                battery_level = 100  # 重置
            
            payload = struct.pack('<BBH',
                                 2,              # battery_count
                                 battery_level,  # remaining_capacity
                                 1500)           # power
            
            for addr in list(self.battery_subscribers):
                try:
                    self._send_message(Command.BATTERY_DATA, payload, addr)
                except:
                    pass


def main():
    """主函数"""
    print("=" * 60)
    print("  Revo SDK 模拟服务器")
    print("  用于测试SDK功能")
    print("=" * 60)
    print()
    
    server = MockVehicleServer(port=10151)
    server.start()


if __name__ == '__main__':
    main()
