#!/usr/bin/env python3
"""
Revo SDK 键盘控制示例

使用说明：
- W: 前进
- S: 后退
- A: 左转
- D: 右转
- 空格: 停止
- Q: 退出
- Ctrl+C: 中断退出
"""

import sys
import time
import threading
from xa_revosdk_ugv import RevoSDK, PoseData, BatteryData, SystemStatus

# Windows系统使用msvcrt，Linux/Mac使用termios
try:
    import msvcrt
    IS_WINDOWS = True
except ImportError:
    import termios
    import tty
    IS_WINDOWS = False


# 控制参数
MAX_LINEAR_VELOCITY = 50   # 最大线速度: 0.5 m/s
MAX_ANGULAR_VELOCITY = 300  # 最大角速度: 0.3 rad/s


class KeyboardController:
    """键盘控制器"""
    
    def __init__(self):
        self.sdk = RevoSDK()
        self.linear_velocity = 0
        self.angular_velocity = 0
        self.running = True
        self.battery_info = ""
        self.network_disconnected = False
        
        # 线程安全保护
        self._velocity_lock = threading.Lock()  # 保护速度变量
        self._state_lock = threading.Lock()      # 保护状态变量
        self._battery_lock = threading.Lock()    # 保护电池信息
    
    def get_key(self):
        """获取键盘输入"""
        if IS_WINDOWS:
            if msvcrt.kbhit():
                return msvcrt.getch().decode('utf-8').lower()
        else:
            # Linux/Mac版本
            fd = sys.stdin.fileno()
            old_settings = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                ch = sys.stdin.read(1)
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
            return ch.lower()
        return None
    
    def initialize(self, host: str, client_name: str) -> bool:
        """初始化连接"""
        print(f"{client_name}正在连接到无人车底盘: {host}:10151")
        
        # 设置断开连接回调
        self.sdk.set_disconnect_callback(self.on_disconnected)
        
        if not self.sdk.connect(host):
            print("连接失败!")
            return False
        print("连接成功!")
        
        print(f"正在注册客户端: {client_name}")
        if not self.sdk.register(client_name):
            print("注册失败!")
            return False
        print(f"注册成功! Session ID: {self.sdk.session_id}")
        print(f"设备信息: {self.sdk.get_device_info()}")
        
        # 订阅位姿数据（可选）
        self.sdk.subscribe_pose(True, self.on_pose_data)
        
        # 订阅电池数据
        self.sdk.subscribe_battery(True, self.on_battery_data)

        # 订阅系统状态
        self.sdk.subscribe_system_status(True, self.on_system_status_data)
        
        print("正在获取控制权...")
        if not self.sdk.acquire_control():
            print("获取控制权失败!")
            return False
        print("控制权获取成功!")

        time.sleep(0.5)
        
        # 注释掉解锁操作，因为已经移除了相关接口
        # print("正在解锁底盘...")
        # if not self.sdk.unlock(True):
        #     print("解锁失败!")
        #     return False
        # print("底盘解锁成功!")
        
        return True
    
    def on_pose_data(self, data: PoseData):
        """位姿数据回调"""
        # 可以在这里处理位姿数据
        # print(f"""longitude: {data.get_longitude_degrees()}\n
        #           latitude:  {data.get_latitude_degrees()}\n
        #           altitude:  {data.get_altitude_meters()}\n
        #           roll:  {data.get_roll_rad()}\n
        #           pitch:  {data.get_pitch_rad()}\n
        #           yaw:  {data.get_yaw_rad()}\n
        #           fused_linear_velocity: {data.get_fused_linear_velocity_ms()}\n
        #           fused_angular_velocity: {data.get_fused_angular_velocity_rads() * 180.0 / 3.14}°\n
        #           wheel_linear_velocity: {data.get_wheel_linear_velocity_ms()}\n
        #           wheel_angular_velocity: {data.get_wheel_angular_velocity_rads() * 180.0 / 3.14}°""")
        pass
    
    def on_battery_data(self, data: BatteryData):
        """电池数据回调"""
        with self._battery_lock:
            self.battery_info = f"电池: {data.remaining_capacity}%, 功率: {data.power}W"
    
    def on_system_status_data(self, data: SystemStatus):
        """系统状态数据回调"""
        # print(f"control_mode: {data.control_mode}\npositioning_status: {data.positioning_status}")
        # print(f"battery_status: {data.battery_status}chassis_status: {data.chassis_status}\nmotor_status: {data.motor_status}")
        pass
    
    def on_disconnected(self, reason: str):
        """网络断开回调"""
        print(f"\n\n⚠️  网络连接断开: {reason}")
        print("正在安全退出程序...")
        with self._state_lock:
            self.network_disconnected = True
            self.running = False

    def print_instructions(self):
        """打印控制说明"""
        print("\n========== 键盘控制说明 ===========")
        print("  W - 前进")
        print("  S - 后退")
        print("  A - 左转")
        print("  D - 右转")
        print("  空格 - 停止")
        print("  Q - 退出")
        print("  Ctrl+C - 中断退出")
        print("==================================\n")
    
    def handle_key(self, key: str):
        """处理键盘输入"""
        if key == 'w':
            with self._velocity_lock:
                self.linear_velocity = MAX_LINEAR_VELOCITY
                self.angular_velocity = 0
            with self._battery_lock:
                battery_info = self.battery_info
            print(f"\r前进    {battery_info}    ", end='', flush=True)
        
        elif key == 's':
            with self._velocity_lock:
                self.linear_velocity = -MAX_LINEAR_VELOCITY
                self.angular_velocity = 0
            with self._battery_lock:
                battery_info = self.battery_info
            print(f"\r后退    {battery_info}    ", end='', flush=True)
        
        elif key == 'a':
            with self._velocity_lock:
                self.linear_velocity = 0
                self.angular_velocity = -MAX_ANGULAR_VELOCITY
            with self._battery_lock:
                battery_info = self.battery_info
            print(f"\r左转    {battery_info}    ", end='', flush=True)
        
        elif key == 'd':
            with self._velocity_lock:
                self.linear_velocity = 0
                self.angular_velocity = MAX_ANGULAR_VELOCITY
            with self._battery_lock:
                battery_info = self.battery_info
            print(f"\r右转    {battery_info}    ", end='', flush=True)
        
        elif key == ' ':
            with self._velocity_lock:
                self.linear_velocity = 0
                self.angular_velocity = 0
            with self._battery_lock:
                battery_info = self.battery_info
            print(f"\r停止    {battery_info}    ", end='', flush=True)
        
        elif key == 'q':
            with self._state_lock:
                self.running = False
    
    def control_loop(self):
        """控制循环"""
        while True:
            # 线程安全地检查状态
            with self._state_lock:
                if not self.running or self.network_disconnected:
                    break
                network_disconnected = self.network_disconnected
            
            # 发送控制命令
            if not network_disconnected:
                with self._velocity_lock:
                    linear = self.linear_velocity
                    angular = self.angular_velocity
                self.sdk.send_control_command(linear, angular)
            
            # 20Hz控制频率
            time.sleep(0.05)
    
    def run(self):
        """运行控制器"""
        self.print_instructions()
        
        # 启动控制循环线程
        control_thread = threading.Thread(target=self.control_loop)
        control_thread.daemon = True
        control_thread.start()
        
        # 键盘输入循环
        while True:
            with self._state_lock:
                if not self.running or self.network_disconnected:
                    break
            
            key = self.get_key()
            if key:
                self.handle_key(key)
            time.sleep(0.01)
        
        # 如果是网络断开导致退出，提示用户
        with self._state_lock:
            network_disconnected = self.network_disconnected
        if network_disconnected:
            print("\n\n程序已因网络断开而退出")
    
    def shutdown(self):
        """关闭"""
        print("\n正在停止...")
        
        # 如果网络已断开，不需要进行清理操作
        with self._state_lock:
            network_disconnected = self.network_disconnected
            self.running = False
        if network_disconnected:
            print("网络已断开，跳过清理操作")
            return
        
        # 停止车辆
        self.sdk.send_control_command(0, 0)
        time.sleep(0.5)

        print("正在上锁底盘...")
        self.sdk.unlock(False)
        
        # 返还控制权
        print("正在返还控制权...")
        self.sdk.release_control()
        
        # 取消订阅
        self.sdk.subscribe_pose(False)
        self.sdk.subscribe_battery(False)
        self.sdk.subscribe_system_status(False)
        
        # 注销
        print("正在注销...")
        self.sdk.unregister()
        
        # 断开连接
        self.sdk.disconnect()
        
        print("已安全退出")


def main():
    """主函数"""
    host = "192.168.234.1"  # 默认IP
    client_name = "KeyboardController"
    
    if len(sys.argv) > 1:
        host = sys.argv[1]
    
    if len(sys.argv) > 2:
        client_name = sys.argv[2]
    
    controller = KeyboardController()
    
    if not controller.initialize(host, client_name):
        print("初始化失败!")
        return 1
    
    try:
        controller.run()
    except KeyboardInterrupt:
        print("\n检测到中断信号")
    finally:
        controller.shutdown()
    
    return 0


if __name__ == '__main__':
    sys.exit(main())