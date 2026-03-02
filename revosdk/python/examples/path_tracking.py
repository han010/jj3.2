#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Revo SDK 路径跟踪示例 - 基于纯跟踪算法 (Pure Pursuit)

功能：
- 直线行走
- 曲线行走
- 不同曲率半径的圆形轨迹

使用说明：
- 1: 5米直线
- 2: 10米直线
- 3: S形曲线
- 4: 正弦曲线
- 5: 小圆 (半径1米)
- 6: 中圆 (半径2米)
- 7: 大圆 (半径3米)
- Q: 退出
- Ctrl+C: 中断退出
"""

import sys
import os
import time
import math
import threading
import signal
from typing import List, Tuple, Optional

# 添加父目录到路径以导入SDK
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from xa_revosdk_ugv import RevoSDK


class Waypoint:
    """路径点"""
    def __init__(self, x: float = 0.0, y: float = 0.0):
        self.x = x
        self.y = y


class PathGenerator:
    """路径生成器"""
    
    @staticmethod
    def generate_straight_line(length: float, step: float = 0.1) -> List[Waypoint]:
        """生成直线路径"""
        path = []
        x = 0.0
        while x <= length:
            path.append(Waypoint(x, 0.0))
            x += step
        return path
    
    @staticmethod
    def generate_circle(radius: float, step: float = 0.1) -> List[Waypoint]:
        """生成圆形路径"""
        path = []
        circumference = 2.0 * math.pi * radius
        num_points = int(circumference / step)
        
        for i in range(num_points + 1):
            angle = 2.0 * math.pi * i / num_points
            x = radius * (1.0 - math.cos(angle))
            y = radius * math.sin(angle)
            path.append(Waypoint(x, y))
        # print([(k.x, k.y) for k in path])
        return path
    
    @staticmethod
    def generate_s_curve(length: float = 6.0, amplitude: float = 1.5, 
                        step: float = 0.1) -> List[Waypoint]:
        """生成S形曲线"""
        path = []
        x = 0.0
        while x <= length:
            y = amplitude * math.sin(math.pi * x / length)
            path.append(Waypoint(x, y))
            x += step
        return path
    
    @staticmethod
    def generate_sine_curve(length: float = 8.0, amplitude: float = 1.0,
                           frequency: float = 2.0, step: float = 0.1) -> List[Waypoint]:
        """生成正弦曲线"""
        path = []
        x = 0.0
        while x <= length:
            y = amplitude * math.sin(2.0 * math.pi * frequency * x / length)
            path.append(Waypoint(x, y))
            x += step
        return path


class PurePursuitController:
    """纯跟踪控制器"""
    
    def __init__(self, lookahead_distance: float = 0.8, max_linear_vel: float = 0.5,
                 max_angular_vel: float = 0.5, wheelbase: float = 0.4):
        self.lookahead_distance = lookahead_distance
        self.max_linear_vel = max_linear_vel
        self.max_angular_vel = max_angular_vel
        self.wheelbase = wheelbase
        self.path: List[Waypoint] = []
        self.current_index = 0
    
    def set_path(self, path: List[Waypoint]):
        """设置路径"""
        self.path = path
        self.current_index = 0
    
    def compute_velocity_commands(self, x: float, y: float, yaw: float) -> Tuple[float, float, bool]:
        """
        计算速度命令
        返回: (linear_vel, angular_vel, success)
        """
        if not self.path:
            return 0.0, 0.0, False
        
        # 找到前视点
        lookahead_idx = self._find_lookahead_point(x, y)
        
        if lookahead_idx < 0:
            return 0.0, 0.0, False
        
        # 计算到前视点的向量
        dx = self.path[lookahead_idx].x - x
        dy = self.path[lookahead_idx].y - y
        
        # 转换到车体坐标系
        cos_yaw = math.cos(yaw)
        sin_yaw = math.sin(yaw)
        local_x = cos_yaw * dx + sin_yaw * dy
        local_y = -sin_yaw * dx + cos_yaw * dy
        
        # 计算曲率（纯跟踪算法）
        ld_squared = local_x * local_x + local_y * local_y
        ld = math.sqrt(ld_squared)
        
        if ld < 0.01:
            return 0.0, 0.0, True
        
        # 曲率 k = 2 * y / ld^2
        curvature = 2.0 * local_y / ld_squared
        
        # 计算线速度和角速度
        linear_vel = self.max_linear_vel
        angular_vel = linear_vel * curvature
        
        # 限制角速度
        if abs(angular_vel) > self.max_angular_vel:
            angular_vel = self.max_angular_vel if angular_vel > 0 else -self.max_angular_vel
            # 根据最大角速度调整线速度
            if abs(curvature) > 0.001:
                linear_vel = abs(angular_vel / curvature)
        
        return linear_vel, angular_vel, True
    
    def is_path_complete(self, x: float, y: float) -> bool:
        """检查路径是否完成"""
        if not self.path:
            return True

        # 对于圆形路径，需要特殊处理
        start = self.path[0]
        goal = self.path[-1]
        dist_start_to_goal = math.sqrt((start.x - goal.x) ** 2 + (start.y - goal.y) ** 2)
        if dist_start_to_goal < 0.1:  # 起点和终点重叠的情况
            # 检查是否完成了一整圈
            # 简单判断：如果已经走过足够多的路径点，且当前位置接近起点
            if self.current_index > len(self.path) * 0.9:  # 已走过90%的路径点
                dist_to_start = math.sqrt((start.x - x) ** 2 + (start.y - y) ** 2)
                return dist_to_start < 0.1  # 更严格的接近起点判断
            return False
        
        # 对于非圆形路径，使用原来的判断
        dist = math.sqrt((goal.x - x) ** 2 + (goal.y - y) ** 2)
        return dist < 0.1  # 10cm容差
    
    def get_progress(self, x: float, y: float) -> float:
        """获取路径完成进度（百分比）"""
        if not self.path:
            return 100.0
        
        self._find_closest_point(x, y)
        return 100.0 * self.current_index / len(self.path)
    
    def _find_closest_point(self, x: float, y: float) -> int:
        """找到最近的路径点"""
        # min_dist = float('inf')
        min_dist = 0.1
        closest_idx = self.current_index
        
        # 从当前索引开始搜索，避免回退
        for i in range(self.current_index, len(self.path)):
            dist = math.sqrt((self.path[i].x - x) ** 2 + (self.path[i].y - y) ** 2)
            if dist < min_dist:
                min_dist = dist
                closest_idx = i
                break  # 找到一个就行，避免找到后面更近的
        
        self.current_index = closest_idx
        return closest_idx
    
    def _find_lookahead_point(self, x: float, y: float) -> int:
        """找到前视点"""
        # 首先找到最近点
        closest_idx = self._find_closest_point(x, y)
        
        # 从最近点向前搜索前视点
        for i in range(closest_idx, len(self.path)):
            dist = math.sqrt((self.path[i].x - x) ** 2 + (self.path[i].y - y) ** 2)
            if dist >= self.lookahead_distance:
                return i
        
        # 如果没找到，返回路径末端
        if self.path:
            return len(self.path) - 1
        
        return -1


class PathTrackingController:
    """路径跟踪控制器"""
    
    def __init__(self):
        self.sdk = RevoSDK()
        self.controller = PurePursuitController()
        
        self.running = True
        self.tracking = False
        self.network_disconnected = False
        
        self.pose_lock = threading.Lock()
        self.x = 0.0
        self.y = 0.0
        self.yaw = 0.0
        self.last_time = 0.0
        
        # 注册Ctrl+C信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
    
    def initialize(self, host: str = "192.168.234.1", client_name: str = "PathTrackingController") -> bool:
        """初始化"""
        print(f"正在连接到无人车底盘: {host}:10151")
        
        # 设置断开连接回调
        self.sdk.set_disconnect_callback(self._on_disconnected)
        
        if not self.sdk.connect(host):
            print("连接失败!")
            return False
        print("连接成功!")
        
        print(f"正在注册客户端: {client_name}")
        if not self.sdk.register(client_name):
            print("注册失败!")
            return False
        print(f"注册成功! Session ID: {self.sdk.session_id}")
        
        # 订阅位姿数据
        self.sdk.subscribe_pose(True, self._on_pose_update)
        
        print("正在获取控制权...")
        if not self.sdk.acquire_control():
            print("获取控制权失败!")
            return False
        print("控制权获取成功!")
        
        return True
    
    def run(self):
        """运行主循环"""
        self._print_menu()
        
        # Windows系统的键盘输入处理
        import platform
        is_windows = platform.system() == 'Windows'
        
        if is_windows:
            import msvcrt
            
            while self.running and not self.network_disconnected:
                if msvcrt.kbhit():
                    key = msvcrt.getch().decode('utf-8', errors='ignore').lower()
                    self._handle_key(key)
                
                if self.tracking:
                    self._update_control()
                
                time.sleep(0.05)  # 20Hz控制频率
        else:
            # Linux/Mac使用非阻塞输入
            import select
            import tty
            import termios
            
            old_settings = termios.tcgetattr(sys.stdin)
            try:
                tty.setcbreak(sys.stdin.fileno())
                
                while self.running and not self.network_disconnected:
                    # 检查是否有键盘输入
                    if select.select([sys.stdin], [], [], 0)[0]:
                        key = sys.stdin.read(1).lower()
                        self._handle_key(key)
                    
                    if self.tracking:
                        self._update_control()
                    
                    time.sleep(0.05)  # 20Hz控制频率
            finally:
                termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        
        if self.network_disconnected:
            print("\n\n程序已因网络断开而退出")
    
    def shutdown(self):
        """关闭并清理"""
        print("\n正在停止...")
        self.running = False
        self.tracking = False
        
        if self.network_disconnected:
            print("网络已断开，跳过清理操作")
            return
        
        self.sdk.send_control_command(0, 0)
        time.sleep(0.5)

        self.sdk.unlock(False)
        print("正在返还控制权...")
        self.sdk.release_control()
        
        self.sdk.subscribe_pose(False)
        
        print("正在注销...")
        self.sdk.unregister()
        
        self.sdk.disconnect()
        
        print("已安全退出")
    
    def _print_menu(self):
        """打印菜单"""
        print("\n========== 路径跟踪菜单 ==========")
        print("  直线路径:")
        print("    1 - 5米直线")
        print("    2 - 10米直线")
        print("  曲线路径:")
        print("    3 - S形曲线 (6米)")
        print("    4 - 正弦曲线 (8米)")
        print("  圆形路径:")
        print("    5 - 小圆 (半径1米)")
        print("    6 - 中圆 (半径2米)")
        print("    7 - 大圆 (半径3米)")
        print("  Q - 退出")
        print("  Ctrl+C - 中断退出")
        print("===================================\n")
    
    def _signal_handler(self, sig, frame):
        """处理Ctrl+C信号"""
        print("\n检测到中断信号")
        self.running = False
        self.tracking = False
    
    def _on_disconnected(self, reason: str):
        """网络断开回调"""
        print(f"\n\n⚠️  网络连接断开: {reason}")
        print("正在安全退出程序...")
        self.network_disconnected = True
        self.running = False
        self.tracking = False
    
    def _on_pose_update(self, pose_data):
        """位姿更新回调"""
        with self.pose_lock:
            # 更新航向角
            self.yaw = pose_data.yaw / 1000.0  # 1/1000 rad -> rad
            
            # 使用轮速计算位置（简单的里程计）
            current_time = time.time()
            
            if self.last_time > 0.0:
                dt = current_time - self.last_time
                if 0.0 < dt < 0.5:  # 限制dt防止异常值
                    v = pose_data.wheel_linear_velocity / 100.0  # 1/100 m/s -> m/s
                    w = pose_data.wheel_angular_velocity / 1000.0  # 1/1000 rad/s -> rad/s
                    
                    # 使用里程计模型更新位置
                    if abs(w) < 0.001:
                        # 直线运动
                        self.x += v * math.cos(self.yaw) * dt
                        self.y += v * math.sin(self.yaw) * dt
                    else:
                        # 圆弧运动
                        R = v / w
                        dtheta = w * dt
                        self.x += R * (math.sin(self.yaw + dtheta) - math.sin(self.yaw))
                        self.y += R * (-math.cos(self.yaw + dtheta) + math.cos(self.yaw))
            
            self.last_time = current_time
    
    def _handle_key(self, key: str):
        """处理键盘输入"""
        if key == '1':
            self._start_path(PathGenerator.generate_straight_line(5.0), "5米直线")
        elif key == '2':
            self._start_path(PathGenerator.generate_straight_line(10.0), "10米直线")
        elif key == '3':
            self._start_path(PathGenerator.generate_s_curve(), "S形曲线")
        elif key == '4':
            self._start_path(PathGenerator.generate_sine_curve(), "正弦曲线")
        elif key == '5':
            self._start_path(PathGenerator.generate_circle(1.0), "小圆(r=1m)")
        elif key == '6':
            self._start_path(PathGenerator.generate_circle(2.0), "中圆(r=2m)")
        elif key == '7':
            self._start_path(PathGenerator.generate_circle(3.0), "大圆(r=3m)")
        elif key == 'q':
            self.running = False
            self.tracking = False
    
    def _start_path(self, path: List[Waypoint], name: str):
        """开始跟踪路径"""
        self.tracking = False
        time.sleep(0.1)
        
        # 重置位置
        with self.pose_lock:
            self.x = 0.0
            self.y = 0.0
            self.yaw = 0.0
            self.last_time = 0.0
        
        self.controller.set_path(path)
        print(f"\n开始跟踪路径: {name} (路径点数: {len(path)})")
        self.tracking = True
    
    def _update_control(self):
        """更新控制命令"""
        if not self.tracking:
            return
        
        # 获取当前位姿
        with self.pose_lock:
            x = self.x
            y = self.y
            yaw = self.yaw
        
        # 检查路径是否完成
        if self.controller.is_path_complete(x, y):
            self.sdk.send_control_command(0, 0)
            self.tracking = False
            print("\n路径跟踪完成! 按数字键选择新路径或Q退出。")
            self._print_menu()
            return
        
        # 计算控制命令
        linear_vel, angular_vel, success = self.controller.compute_velocity_commands(x, y, yaw)
        
        if success:
            # 转换为SDK需要的单位
            linear_cmd = int(linear_vel * 100.0)  # m/s -> 1/100 m/s
            angular_cmd = int(angular_vel * 1000.0)  # rad/s -> 1/1000 rad/s
            
            self.sdk.send_control_command(linear_cmd, angular_cmd)
            
            # 显示状态
            progress = self.controller.get_progress(x, y)
            print(f"\r进度: {int(progress)}% | "
                  f"位置: ({x:.2f}, {y:.2f}) | "
                  f"航向: {yaw * 180.0 / math.pi:.1f}° | "
                  f"速度: {linear_vel:.2f}m/s, {angular_vel:.2f}rad/s    ", 
                  end='', flush=True)


def main():
    """主函数"""
    host = "192.168.234.1"
    client_name = "PathTrackingController"
    
    if len(sys.argv) > 1:
        host = sys.argv[1]
    
    if len(sys.argv) > 2:
        client_name = sys.argv[2]
    
    controller = PathTrackingController()
    
    if not controller.initialize(host, client_name):
        print("初始化失败!")
        return 1
    
    try:
        controller.run()
    finally:
        controller.shutdown()
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
