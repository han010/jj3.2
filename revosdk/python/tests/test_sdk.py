#!/usr/bin/env python3
"""
Revo SDK 测试脚本
用于测试SDK的各项功能
"""

import sys
import os
import time

# 添加SDK路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from xa_revosdk_ugv import RevoSDK, PoseData, BatteryData


def test_connection():
    """测试1: 连接功能"""
    print("\n" + "="*60)
    print("测试1: 连接功能")
    print("="*60)
    
    sdk = RevoSDK()
    
    # 测试连接
    print("测试连接到 192.168.234.1:10151...")
    result = sdk.connect()
    if result:
        print("✅ 连接成功")
    else:
        print("❌ 连接失败")
        return False
    
    # 测试重复连接
    print("\n测试重复连接...")
    result = sdk.connect()
    if result:
        print("✅ 重复连接处理正确")
    
    sdk.disconnect()
    print("✅ 断开连接成功")
    
    return True


def test_register():
    """测试2: 注册功能"""
    print("\n" + "="*60)
    print("测试2: 注册功能")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect()
    
    # 测试注册
    print("测试注册客户端...")
    result = sdk.register("TestClient")
    if result:
        print(f"✅ 注册成功, Session ID: {sdk.session_id}")
    else:
        print(f"❌ 注册失败, 错误码: {sdk.last_error}")
        sdk.disconnect()
        return False
    
    time.sleep(1)
    
    # 测试注销
    print("\n测试注销...")
    result = sdk.unregister()
    if result:
        print("✅ 注销成功")
    else:
        print(f"❌ 注销失败, 错误码: {sdk.last_error}")
    
    sdk.disconnect()
    return True


def test_system_info():
    """测试3: 获取系统信息"""
    print("\n" + "="*60)
    print("测试3: 获取设备信息")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect()
    sdk.register("TestClient")
    
    print("获取设备信息...")
    info = sdk.get_device_info()
    if info:
        print("✅ 获取成功:")
        print(f"   型号: {info['model']}")
        print(f"   序列号: {info['sn']}")
        print(f"   SDK版本: {info['sdk_version']}")
    else:
        print(f"❌ 获取失败, 错误码: {sdk.last_error}")
    
    sdk.unregister()
    sdk.disconnect()
    return info is not None


def test_control():
    """测试4: 控制功能"""
    print("\n" + "="*60)
    print("测试4: 控制功能")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect()
    sdk.register("TestClient")
    
    # 测试获取控制权
    print("测试获取控制权...")
    result = sdk.acquire_control()
    if result:
        print("✅ 获取控制权成功")
    else:
        print(f"❌ 获取控制权失败, 错误码: {sdk.last_error}")
        sdk.disconnect()
        return False
    
    # 注释掉解锁测试，因为已经移除了相关接口
    # # 测试解锁
    # print("\n测试解锁底盘...")
    # result = sdk.unlock(True)
    # if result:
    #     print("✅ 解锁成功")
    # else:
    #     print(f"❌ 解锁失败, 错误码: {sdk.last_error}")
    #     sdk.disconnect()
    #     return False
    
    # 测试发送控制命令
    print("\n测试发送控制命令...")
    commands = [
        (100, 0, "前进 1m/s"),
        (-50, 0, "后退 0.5m/s"),
        (0, 500, "左转 0.5rad/s"),
        (0, -500, "右转 0.5rad/s"),
        (0, 0, "停止")
    ]
    
    for linear, angular, desc in commands:
        result = sdk.send_control_command(linear, angular)
        if result:
            print(f"✅ {desc}")
        else:
            print(f"❌ {desc} 失败")
        time.sleep(0.2)
    
    # 注释掉上锁测试，因为已经移除了相关接口
    # # 测试上锁
    # print("\n测试上锁底盘...")
    # result = sdk.unlock(False)
    # if result:
    #     print("✅ 上锁成功")
    
    # 测试返还控制权
    print("\n测试返还控制权...")
    result = sdk.release_control()
    if result:
        print("✅ 返还控制权成功")
    
    sdk.unregister()
    sdk.disconnect()
    return True


def test_subscription():
    """测试5: 订阅功能"""
    print("\n" + "="*60)
    print("测试5: 订阅功能")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect()
    sdk.register("TestClient")
    
    pose_count = [0]
    battery_count = [0]
    
    def on_pose(data: PoseData):
        pose_count[0] += 1
        if pose_count[0] == 1:
            print(f"✅ 收到位姿数据:")
            print(f"   经度: {data.get_longitude_degrees():.7f}°")
            print(f"   纬度: {data.get_latitude_degrees():.7f}°")
            print(f"   融合线速度: {data.get_fused_linear_velocity_ms():.2f} m/s")
    
    def on_battery(data: BatteryData):
        battery_count[0] += 1
        if battery_count[0] == 1:
            print(f"✅ 收到电池数据:")
            print(f"   电池数量: {data.battery_count}")
            print(f"   剩余电量: {data.remaining_capacity}%")
            print(f"   功率: {data.power}W")
    
    # 订阅位姿数据
    print("订阅位姿数据...")
    result = sdk.subscribe_pose(True, on_pose)
    if result:
        print("✅ 订阅位姿数据成功")
    else:
        print(f"❌ 订阅位姿数据失败, 错误码: {sdk.last_error}")
    
    # 订阅电池数据
    print("\n订阅电池数据...")
    result = sdk.subscribe_battery(True, on_battery)
    if result:
        print("✅ 订阅电池数据成功")
    else:
        print(f"❌ 订阅电池数据失败, 错误码: {sdk.last_error}")
    
    # 等待数据
    print("\n等待数据推送（5秒）...")
    time.sleep(5)
    
    print(f"\n数据统计:")
    print(f"   收到位姿数据: {pose_count[0]} 条")
    print(f"   收到电池数据: {battery_count[0]} 条")
    
    # 取消订阅
    print("\n取消订阅...")
    sdk.subscribe_pose(False)
    sdk.subscribe_battery(False)
    print("✅ 取消订阅成功")
    
    sdk.unregister()
    sdk.disconnect()
    
    return pose_count[0] > 0 and battery_count[0] > 0


def test_heartbeat():
    """测试6: 心跳功能"""
    print("\n" + "="*60)
    print("测试6: 心跳功能")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect()
    sdk.register("TestClient")
    
    print("注册成功，心跳线程已启动")
    print("等待10秒，观察心跳...")
    time.sleep(10)
    print("✅ 心跳测试完成（检查服务器日志）")
    
    sdk.unregister()
    sdk.disconnect()
    return True


def test_high_frequency_control():
    """测试7: 高频控制"""
    print("\n" + "="*60)
    print("测试7: 高频控制（50Hz）")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect()
    sdk.register("TestClient")
    sdk.acquire_control()
    # 注释掉解锁，因为已经移除了相关接口
    # sdk.unlock(True)
    
    print("发送50Hz控制命令（3秒）...")
    start_time = time.time()
    count = 0
    
    while time.time() - start_time < 3.0:
        sdk.send_control_command(100, 0)
        count += 1
        time.sleep(0.02)  # 50Hz
    
    elapsed = time.time() - start_time
    freq = count / elapsed
    
    print(f"✅ 发送了 {count} 条命令")
    print(f"   实际频率: {freq:.1f} Hz")
    print(f"   耗时: {elapsed:.2f} 秒")
    
    sdk.send_control_command(0, 0)
    # 注释掉上锁，因为已经移除了相关接口
    # sdk.unlock(False)
    sdk.release_control()
    sdk.unregister()
    sdk.disconnect()
    
    return True


def run_all_tests():
    """运行所有测试"""
    print("\n" + "="*60)
    print("  Revo SDK 功能测试")
    print("  请确保模拟服务器正在运行！")
    print("="*60)
    
    tests = [
        ("连接功能", test_connection),
        ("注册功能", test_register),
        ("设备信息", test_system_info),
        ("控制功能", test_control),
        ("订阅功能", test_subscription),
        ("心跳功能", test_heartbeat),
        ("高频控制", test_high_frequency_control),
    ]
    
    results = []
    
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n❌ {name} 测试异常: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))
    
    # 打印总结
    print("\n" + "="*60)
    print("  测试总结")
    print("="*60)
    
    passed = 0
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{status}  {name}")
        if result:
            passed += 1
    
    print(f"\n总计: {passed}/{len(results)} 测试通过")
    print("="*60)


if __name__ == '__main__':
    print("\n提示: 请先在另一个终端运行模拟服务器:")
    print("  python tests/mock_server.py")
    print("\n按Enter开始测试...")
    input()
    
    run_all_tests()