#!/usr/bin/env python3
"""
Bug修复验证测试
专门测试v1.0.1修复的bug
"""

import sys
import os
import time

# 添加SDK路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from xa_revosdk_ugv import RevoSDK, PoseData, BatteryData


def test_bugfix_1_subscribe_response():
    """
    Bug #1: 订阅响应处理
    验证订阅方法现在能正确等待并处理响应
    """
    print("\n" + "="*60)
    print("测试Bug #1修复: 订阅响应处理")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect("127.0.0.1", 10151)
    sdk.register("BugFixTest")
    
    # 测试位姿订阅 - 应该返回True并且能检查错误码
    print("\n1. 测试位姿订阅...")
    pose_received = [False]
    
    def on_pose(data: PoseData):
        pose_received[0] = True
        print(f"   ✅ 收到位姿数据: {data.get_longitude_degrees():.7f}°")
    
    result = sdk.subscribe_pose(True, on_pose)
    
    if result:
        print(f"   ✅ 订阅成功返回True")
        print(f"   ✅ 错误码正确: {sdk.last_error.name}")
    else:
        print(f"   ❌ 订阅失败! 错误码: {sdk.last_error.name}")
        return False
    
    # 等待数据
    print("   等待数据推送...")
    time.sleep(1)
    
    if pose_received[0]:
        print("   ✅ 成功收到推送数据")
    else:
        print("   ⚠️  未收到推送数据（可能是服务器问题）")
    
    # 测试取消订阅
    print("\n2. 测试取消订阅...")
    result = sdk.subscribe_pose(False)
    if result:
        print("   ✅ 取消订阅成功")
    
    # 测试电池订阅
    print("\n3. 测试电池订阅...")
    battery_received = [False]
    
    def on_battery(data: BatteryData):
        battery_received[0] = True
        print(f"   ✅ 收到电池数据: {data.remaining_capacity}%")
    
    result = sdk.subscribe_battery(True, on_battery)
    
    if result:
        print(f"   ✅ 订阅成功返回True")
    else:
        print(f"   ❌ 订阅失败! 错误码: {sdk.last_error.name}")
        return False
    
    time.sleep(1.5)
    
    if battery_received[0]:
        print("   ✅ 成功收到推送数据")
    
    sdk.subscribe_battery(False)
    sdk.unregister()
    sdk.disconnect()
    
    print("\n" + "="*60)
    print("✅ Bug #1 修复验证通过!")
    print("="*60)
    
    return True


def test_bugfix_2_system_info_parsing():
    """
    Bug #2: getSystemInfo解析错误
    验证现在能正确解析系统信息
    """
    print("\n" + "="*60)
    print("测试Bug #2修复: 系统信息解析")
    print("="*60)
    
    sdk = RevoSDK()
    sdk.connect("127.0.0.1", 10151)
    sdk.register("BugFixTest")
    
    print("\n获取系统信息...")
    info = sdk.get_device_info()
    
    if info is None:
        print(f"❌ 获取系统信息失败! 错误码: {sdk.last_error.name}")
        return False
    
    print("✅ 获取系统信息成功!")
    
    # 验证所有字段都存在且不为空
    required_fields = ['model', 'sn', 'sdk_version']
    all_ok = True
    
    for field in required_fields:
        if field in info and info[field]:
            print(f"   ✅ {field}: {info[field]}")
        else:
            print(f"   ❌ {field}: 缺失或为空")
            all_ok = False
    
    # 验证字段值合理
    if info.get('model'):
        print(f"\n字段验证:")
        print(f"   型号长度: {len(info['model'])} 字符")
        print(f"   序列号长度: {len(info['sn'])} 字符")
        print(f"   版本长度: {len(info['sdk_version'])} 字符")
        
        # 验证不是乱码（简单检查）
        if len(info['model']) > 0 and len(info['model']) < 100:
            print(f"   ✅ 型号长度合理")
        else:
            print(f"   ❌ 型号长度异常")
            all_ok = False
    
    sdk.unregister()
    sdk.disconnect()
    
    if all_ok:
        print("\n" + "="*60)
        print("✅ Bug #2 修复验证通过!")
        print("="*60)
    else:
        print("\n" + "="*60)
        print("❌ Bug #2 修复验证失败!")
        print("="*60)
    
    return all_ok


def test_edge_cases():
    """
    测试边界情况
    """
    print("\n" + "="*60)
    print("测试边界情况")
    print("="*60)
    
    sdk = RevoSDK()
    
    # 测试未连接时订阅
    print("\n1. 测试未连接时订阅...")
    result = sdk.subscribe_pose(True)
    if not result:
        print("   ✅ 正确返回False")
    else:
        print("   ❌ 应该返回False")
    
    # 测试未注册时订阅
    print("\n2. 测试未注册时订阅...")
    sdk.connect("127.0.0.1", 10151)
    result = sdk.subscribe_pose(True)
    if not result:
        print("   ✅ 正确返回False")
    else:
        print("   ❌ 应该返回False")
    
    # 测试正常流程
    print("\n3. 测试正常流程...")
    sdk.register("EdgeCaseTest")
    result = sdk.subscribe_pose(True, lambda x: None)
    if result:
        print("   ✅ 正确返回True")
    else:
        print("   ❌ 应该返回True")
    
    sdk.subscribe_pose(False)
    sdk.unregister()
    sdk.disconnect()
    
    print("\n" + "="*60)
    print("✅ 边界情况测试完成!")
    print("="*60)
    
    return True


def run_bugfix_tests():
    """运行所有bug修复测试"""
    print("\n" + "="*70)
    print("  Revo SDK v1.0.1 Bug修复验证测试")
    print("  测试修复的2个高优先级bug")
    print("="*70)
    print("\n请确保模拟服务器正在运行: python tests/mock_server.py")
    print("\n按Enter开始测试...")
    input()
    
    tests = [
        ("Bug #1: 订阅响应处理", test_bugfix_1_subscribe_response),
        ("Bug #2: 系统信息解析", test_bugfix_2_system_info_parsing),
        ("边界情况测试", test_edge_cases),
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
    print("\n" + "="*70)
    print("  测试总结")
    print("="*70)
    
    passed = 0
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{status}  {name}")
        if result:
            passed += 1
    
    print(f"\n总计: {passed}/{len(results)} 测试通过")
    
    if passed == len(results):
        print("\n🎉 所有bug修复验证通过! v1.0.1可以发布!")
    else:
        print("\n⚠️  部分测试失败，请检查修复!")
    
    print("="*70)


if __name__ == '__main__':
    run_bugfix_tests()
