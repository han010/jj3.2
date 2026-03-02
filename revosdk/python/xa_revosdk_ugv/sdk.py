"""
Revo SDK 主类
"""

import socket
import struct
import threading
import time
from typing import Optional, Callable
from .protocol import (
    Protocol, Command, MessageType, ErrorCode,
    PoseData, SystemStatus, BatteryData
)


class RevoSDK:
    """Revo底盘控制SDK"""
    
    # 类常量
    MAX_HEARTBEAT_FAILS = 3  # 最大心跳失败次数
    
    def __init__(self):
        self._socket: Optional[socket.socket] = None
        self._server_addr: Optional[tuple] = None
        self._session_id: str = ""
        self._session_id_lock = threading.Lock()  # 保护session_id
        
        self._connected: bool = False
        self._connected_lock = threading.Lock()  # 保护connected状态
        
        self._running: bool = False
        self._running_lock = threading.Lock()  # 保护running状态
        
        self._msg_id_counter: int = 1
        self._msg_id_lock = threading.Lock()
        
        self._receive_thread: Optional[threading.Thread] = None
        self._heartbeat_thread: Optional[threading.Thread] = None
        
        self._pending_responses: dict = {}
        self._response_lock = threading.Lock()
        
        self._pose_callback: Optional[Callable[[PoseData], None]] = None
        self._system_status_callback: Optional[Callable[[SystemStatus], None]] = None
        self._battery_callback: Optional[Callable[[BatteryData], None]] = None
        self._disconnect_callback: Optional[Callable[[str], None]] = None
        self._callback_lock = threading.Lock()  # 保护回调函数
        
        self._last_error: ErrorCode = ErrorCode.SUCCESS
        
        self._has_control: bool = False
        self._has_control_lock = threading.Lock()  # 保护has_control状态
        
        # 心跳监控
        self._heartbeat_fail_count: int = 0
        self._heartbeat_fail_lock = threading.Lock()  # 保护心跳计数
    
    def connect(self, host: str = "192.168.234.1", port: int = 10151) -> bool:
        """连接到底盘"""
        with self._connected_lock:
            if self._connected:
                return True
        
        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._socket.settimeout(0.1)
            self._server_addr = (host, port)
            
            with self._connected_lock:
                self._connected = True
            with self._running_lock:
                self._running = True
            
            # 启动接收线程
            self._receive_thread = threading.Thread(target=self._receive_loop)
            self._receive_thread.daemon = True
            self._receive_thread.start()
            
            return True
        except Exception as e:
            print(f"连接失败: {e}")
            return False
    
    def disconnect(self):
        """断开连接"""
        with self._connected_lock:
            if not self._connected:
                return
        
        with self._running_lock:
            self._running = False
        with self._connected_lock:
            self._connected = False
        with self._has_control_lock:
            self._has_control = False
        with self._heartbeat_fail_lock:
            self._heartbeat_fail_count = 0
        
        if self._receive_thread:
            self._receive_thread.join(timeout=1)
        
        # 心跳线程应该已经在unregister中停止
        # 这里再检查一次以防万一
        if self._heartbeat_thread:
            self._heartbeat_thread.join(timeout=1)
        
        if self._socket:
            self._socket.close()
            self._socket = None
        
        with self._session_id_lock:
            self._session_id = ""
    
    def register(self, client_name: str) -> bool:
        """注册客户端"""
        payload = Protocol.encode_string(client_name)
        
        response = self._send_request(Command.REGISTER, payload)
        if not response:
            return False
        
        # 解析响应
        result = struct.unpack('<I', response[:4])[0]
        self._last_error = ErrorCode(result)
        
        if result != 0:
            return False
        
        # 解析session_id
        session_id, _ = Protocol.decode_string(response, 4)
        if not session_id:
            return False
        
        # 线程安全地设置session_id
        with self._session_id_lock:
            self._session_id = session_id
        
        # 启动心跳线程
        self._heartbeat_thread = threading.Thread(target=self._heartbeat_loop)
        self._heartbeat_thread.daemon = True
        self._heartbeat_thread.start()
        
        return True
    
    def unregister(self) -> bool:
        """注销客户端"""
        with self._running_lock:
            self._running = False
        # 线程安全地获取session_id
        with self._session_id_lock:
            current_session_id = self._session_id
        
        payload = Protocol.encode_string(current_session_id)
        
        response = self._send_request(Command.UNREGISTER, payload)
        if not response:
            return False
        
        result = struct.unpack('<I', response[:4])[0]
        self._last_error = ErrorCode(result)
        
        # 清空sessionId，让心跳线程自动退出
        with self._session_id_lock:
            self._session_id = ""
        
        # 等待心跳线程结束
        if self._heartbeat_thread:
            self._heartbeat_thread.join(timeout=1)
        
        return result == 0
    
    def get_device_info(self) -> Optional[dict]:
        """获取设备信息"""
        current_session_id = self._get_session_id_safe()
        payload = Protocol.encode_string(current_session_id)
        
        response = self._send_request(Command.GET_SYSTEM_INFO, payload)
        if not response:
            return None
        
        offset = 0
        result = struct.unpack('<I', response[offset:offset+4])[0]
        offset += 4
        
        self._last_error = ErrorCode(result)
        if result != 0:
            return None
        
        # 跳过activation_time
        activate_time = struct.unpack('<I', response[offset:offset+4])[0]
        offset += 4
        
        # 解析model (uint32)
        model_code = struct.unpack('<I', response[offset:offset+4])[0]
        offset += 4
        
        # 根据车型代码获取车型名称
        model_names = {
            0x50020: "R100",
            0x50022: "R200",
            0x50028: "R100H",
            0x5002a: "R200H"
        }
        model = model_names.get(model_code, "Unknown")
        
        # 解析sdk_version (uint32)
        sdk_version_code = struct.unpack('<I', response[offset:offset+4])[0]
        offset += 4
        
        # 格式化SDK版本号
        major = (sdk_version_code >> 16) & 0xFF
        minor = (sdk_version_code >> 8) & 0xFF
        patch = sdk_version_code & 0xFF
        sdk_version = f"v{major}.{minor}.{patch}"
        
        # 解析序列号
        sn, offset = Protocol.decode_string(response, offset)
        
        return {
            'model': model,
            'sn': sn,
            'sdk_version': sdk_version
        }
    
    def _internal_acquire_control(self, acquire: bool) -> bool:
        """内部辅助方法，用于实现获取和释放控制权的公共逻辑
        
        Args:
            acquire: True表示获取控制权，False表示释放控制权
            
        Returns:
            bool: 成功返回True，失败返回False
        """
        current_session_id = self._get_session_id_safe()
        payload = Protocol.encode_string(current_session_id)
        payload += struct.pack('<I', 1 if acquire else 0)
        
        response = self._send_request(Command.CONTROL_AUTHORITY, payload)
        if not response:
            return False
        
        result = struct.unpack('<I', response[:4])[0]
        self._last_error = ErrorCode(result)
        
        if result == 0:
            with self._has_control_lock:
                self._has_control = acquire
        
        return result == 0
        
    def acquire_control(self) -> bool:
        """获取控制权"""
        return self._internal_acquire_control(True)
        
    def release_control(self) -> bool:
        """释放控制权"""
        return self._internal_acquire_control(False)
        
    def can_control(self) -> bool:
        """判断是否有控制权"""
        with self._has_control_lock:
            return self._has_control
    
    def unlock(self, unlock: bool = True) -> bool:
        """解锁/上锁底盘"""
        current_session_id = self._get_session_id_safe()
        payload = Protocol.encode_string(current_session_id)
        payload += struct.pack('<I', 1 if unlock else 0)
        
        response = self._send_request(Command.LOCK_UNLOCK, payload)
        if not response:
            return False
        
        result = struct.unpack('<I', response[:4])[0]
        self._last_error = ErrorCode(result)
        
        return result == 0
    
    def send_control_command(self, linear_velocity: int, angular_velocity: int) -> bool:
        """发送控制命令"""
        current_session_id = self._get_session_id_safe()
        payload = Protocol.encode_string(current_session_id)
        payload += struct.pack('<hh', linear_velocity, angular_velocity)
        
        return self._send_message(Command.CONTROL_COMMAND, payload)
    
    def subscribe_pose(self, enable: bool, callback: Optional[Callable[[PoseData], None]] = None) -> bool:
        """订阅位姿数据"""
        with self._callback_lock:
            self._pose_callback = callback
        
        current_session_id = self._get_session_id_safe()
        payload = Protocol.encode_string(current_session_id)
        payload += struct.pack('<I', 1 if enable else 0)
        
        response = self._send_request(Command.SUBSCRIBE_POSE, payload)
        if not response:
            return False
        
        result = struct.unpack('<I', response[:4])[0]
        self._last_error = ErrorCode(result)
        
        return result == 0
    
    def subscribe_system_status(self, enable: bool, 
                               callback: Optional[Callable[[SystemStatus], None]] = None) -> bool:
        """订阅系统状态"""
        with self._callback_lock:
            self._system_status_callback = callback
        
        current_session_id = self._get_session_id_safe()
        payload = Protocol.encode_string(current_session_id)
        payload += struct.pack('<I', 1 if enable else 0)
        
        response = self._send_request(Command.SUBSCRIBE_SYSTEM_STATUS, payload)
        if not response:
            return False
        
        result = struct.unpack('<I', response[:4])[0]
        self._last_error = ErrorCode(result)
        
        return result == 0
    
    def subscribe_battery(self, enable: bool,
                         callback: Optional[Callable[[BatteryData], None]] = None) -> bool:
        """订阅电池数据"""
        with self._callback_lock:
            self._battery_callback = callback
        
        current_session_id = self._get_session_id_safe()
        payload = Protocol.encode_string(current_session_id)
        payload += struct.pack('<I', 1 if enable else 0)
        
        response = self._send_request(Command.SUBSCRIBE_BATTERY, payload)
        if not response:
            return False
        
        result = struct.unpack('<I', response[:4])[0]
        self._last_error = ErrorCode(result)
        
        return result == 0
    
    @property
    def session_id(self) -> str:
        """获取会话ID"""
        return self._get_session_id_safe()
    
    @property
    def is_connected(self) -> bool:
        """检查是否已连接"""
        with self._connected_lock:
            return self._connected
    
    @property
    def last_error(self) -> ErrorCode:
        """获取最后的错误码"""
        return self._last_error
    
    def set_disconnect_callback(self, callback: Optional[Callable[[str], None]]) -> None:
        """设置断开连接回调
        
        Args:
            callback: 断开连接时的回调函数，接收一个字符串参数表示断开原因
        """
        with self._callback_lock:
            self._disconnect_callback = callback
    
    def _generate_msg_id(self) -> int:
        """生成消息ID"""
        with self._msg_id_lock:
            msg_id = self._msg_id_counter
            self._msg_id_counter += 1
            return msg_id
    
    def _get_session_id_safe(self) -> str:
        """线程安全地获取session_id"""
        with self._session_id_lock:
            return self._session_id

    # def _send_request(self, cmd: Command, payload: bytes, timeout: float = 5.0) -> Optional[bytes]:
    #     """发送请求并等待响应（改进版）"""
    #     if not self._connected or not self._socket or not self._server_addr:
    #         print("Not connected, cannot send request")
    #         return None
        
    #     msg_id = self._generate_msg_id()
    #     print(f"Sending request - msg_id: {msg_id}, cmd: {cmd}, payload_size: {len(payload)}")
        
    #     message = Protocol.encode_request(cmd, msg_id, payload)
        
    #     # 创建响应等待对象
    #     response_event = threading.Event()
    #     response_data = {'data': None, 'error': None}
        
    #     # 原子性地注册等待对象
    #     with self._response_lock:
    #         # 检查是否已存在相同msg_id（理论上不应该发生）
    #         if msg_id in self._pending_responses:
    #             print(f"Duplicate msg_id detected: {msg_id}")
    #             return None
    #         self._pending_responses[msg_id] = (response_event, response_data)
        
    #     try:
    #         # 发送消息
    #         try:
    #             bytes_sent = self._socket.sendto(message, self._server_addr)
    #             if bytes_sent != len(message):
    #                 print(f"Partial message sent: {bytes_sent}/{len(message)} bytes")
    #                 response_data['error'] = 'PARTIAL_SEND'
    #                 return None
    #         except socket.error as e:
    #             print(f"Send failed: {e}")
    #             response_data['error'] = 'SEND_ERROR'
    #             return None
            
    #         # 等待响应
    #         if response_event.wait(timeout):
    #             if response_data['error']:
    #                 print(f"Response error: {response_data['error']}")
    #                 return None
    #             print(f"Received response for msg_id: {msg_id}")
    #             return response_data['data']
    #         else:
    #             print(f"Timeout waiting for response, msg_id: {msg_id}")
    #             response_data['error'] = 'TIMEOUT'
    #             return None
                
    #     except Exception as e:
    #         print(f"Unexpected error during request: {e}")
    #         response_data['error'] = 'UNEXPECTED_ERROR'
    #         return None
    #     finally:
    #         # 延迟移除等待对象，避免竞态条件
    #         def cleanup():
    #             with self._response_lock:
    #                 # 只移除我们自己的等待对象
    #                 if msg_id in self._pending_responses:
    #                     existing_event, existing_data = self._pending_responses[msg_id]
    #                     if existing_event is response_event:  # 确保是同一个对象
    #                         self._pending_responses.pop(msg_id, None)
            
    #         # 使用定时器延迟清理，避免立即移除导致响应丢失
    #         timer = threading.Timer(1.0, cleanup)  # 延迟1秒清理
    #         timer.start()

    def _send_request(self, cmd: Command, payload: bytes, timeout: float = 5.0) -> Optional[bytes]:
        """发送请求并等待响应"""
        if not self._connected or not self._socket or not self._server_addr:
            return None
        
        msg_id = self._generate_msg_id()
        message = Protocol.encode_request(cmd, msg_id, payload)
        
        # 创建响应等待对象
        response_event = threading.Event()
        response_data = {'data': None}
        
        with self._response_lock:
            self._pending_responses[msg_id] = (response_event, response_data)
        
        try:
            # 发送消息
            self._socket.sendto(message, self._server_addr)
            
            # 等待响应
            if response_event.wait(timeout):
                return response_data['data']
            else:
                return None
        finally:
            with self._response_lock:
                self._pending_responses.pop(msg_id, None)
    
    def _send_subscribe(self, cmd: Command, payload: bytes) -> bool:
        """发送订阅消息"""
        if not self._connected or not self._socket or not self._server_addr:
            return False
        
        msg_id = self._generate_msg_id()
        message = Protocol.encode_subscribe(cmd, msg_id, payload)
        
        try:
            self._socket.sendto(message, self._server_addr)
            return True
        except Exception:
            return False
    
    def _send_message(self, cmd: Command, payload: bytes) -> bool:
        """发送消息（不等待响应）"""
        if not self._connected or not self._socket or not self._server_addr:
            return False
        
        msg_id = self._generate_msg_id()
        message = Protocol.encode_message(cmd, msg_id, payload)
        
        try:
            self._socket.sendto(message, self._server_addr)
            return True
        except Exception:
            return False
    
    def _receive_loop(self):
        """接收循环"""
        while self._running and self._socket:
            try:
                data, addr = self._socket.recvfrom(2048)
                # print(f"data: {data}")
                
                # 验证消息
                if not Protocol.verify_message(data):
                    continue
                
                # 解析消息头
                header = Protocol.parse_header(data)
                if not header:
                    continue
                
                payload = Protocol.get_payload(data)
                
                # 处理响应
                if header.type == MessageType.RESPONSE:
                    with self._response_lock:
                        if header.id in self._pending_responses:
                            event, response_data = self._pending_responses[header.id]
                            response_data['data'] = payload
                            event.set()
                
                # 处理推送消息
                elif header.type == MessageType.MESSAGE:
                    cmd = Command(header.cmd)
                    
                    # 线程安全地读取和调用回调函数
                    if cmd == Command.POSE_DATA:
                        with self._callback_lock:
                            callback = self._pose_callback
                        if callback:
                            pose_data = Protocol.parse_pose_data(payload)
                            if pose_data:
                                callback(pose_data)
                    
                    elif cmd == Command.SYSTEM_STATUS_DATA:
                        with self._callback_lock:
                            callback = self._system_status_callback
                        if callback:
                            status = Protocol.parse_system_status(payload)
                            if status:
                                callback(status)
                    
                    elif cmd == Command.BATTERY_DATA:
                        with self._callback_lock:
                            callback = self._battery_callback
                        if callback:
                            battery_data = Protocol.parse_battery_data(payload)
                            if battery_data:
                                callback(battery_data)
            
            except socket.timeout:
                continue
            except Exception as e:
                with self._running_lock:
                    running = self._running
                if running:
                    print(f"接收错误: {e}")
    
    def _heartbeat_loop(self):
        """心跳循环"""
        while True:
            # 线程安全地检查running和session_id
            with self._running_lock:
                running = self._running
            if not running:
                break
            
            current_session_id = self._get_session_id_safe()
            if not current_session_id:
                break
            
            payload = Protocol.encode_string(current_session_id)
            payload += struct.pack('<H', 0)  # reserved
            
            response = self._send_request(Command.HEARTBEAT, payload, timeout=3.0)
            
            # 如果程序正在关闭,不报告心跳失败
            with self._running_lock:
                running = self._running
            if not running:
                break
            
            if response is None:
                with self._heartbeat_fail_lock:
                    self._heartbeat_fail_count += 1
                    fail_count = self._heartbeat_fail_count
                
                print(f"心跳失败 ({fail_count}/{self.MAX_HEARTBEAT_FAILS})")
                
                if fail_count >= self.MAX_HEARTBEAT_FAILS:
                    print("心跳超时，网络可能已断开")
                    self._trigger_disconnect("心跳超时，网络连接已断开")
                    break
            else:
                with self._heartbeat_fail_lock:
                    self._heartbeat_fail_count = 0  # 重置失败计数
            
            time.sleep(3.0)
    
    def _trigger_disconnect(self, reason: str):
        """触发断开连接回调
        
        Args:
            reason: 断开原因
        """
        with self._connected_lock:
            if not self._connected:
                return
        
        # 标记为未连接
        with self._running_lock:
            self._running = False
        with self._connected_lock:
            self._connected = False
        with self._has_control_lock:
            self._has_control = False
        
        # 线程安全地调用断开连接回调
        with self._callback_lock:
            callback = self._disconnect_callback
        if callback:
            callback(reason)
