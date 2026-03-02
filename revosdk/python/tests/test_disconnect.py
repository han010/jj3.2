#!/usr/bin/env python3
"""
网络断开检测测试
"""

import sys
import os
import time

# 添加SDK路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from xa_revosdk_ugv import RevoSDK


def test_disconnect_callback():
    """测试断开连接回调功能"""
    print("\n" + "="*60)
    print("测试: 网络断开检测和回调")
    print("="*60)
    
    sdk = RevoSDK()
    
    # 设置断开连接回调
    disconnect_triggered = [False]
    disconnect_reason = [""]
    
    def on_disconnect(reason: str):
        print(f"\n⚠️  断开连接回调被触发!")
        print(f"   原因: {reason}")
        disconnect_triggered[0] = True
        disconnect_reason[0] = reason
    
    sdk.set_disconnect_callback(on_disconnect)
    
    print("\n测试说明:")
    print("1. 程序将尝试连接到底盘")
    print("2. 如果连接成功，请在约9秒内断开网络（拔网线/关WiFi）")
    print("3. 程序应自动检测到断开并触发回调")
    print()
    
    # 连接
    print("正在连接...")
    if not sdk.connect():
        print("❌ 连接失败，无法测试断开检测")
        return False
    print("✅ 连接成功")
    
    # 注册
    print("\n正在注册...")
    if not sdk.register("DisconnectTest"):
        print("❌ 注册失败")
        sdk.disconnect()
        return False
    print(f"✅ 注册成功, Session ID: {sdk.session_id}")
    
    # 获取控制权
    print("\n正在获取控制权...")
    if not sdk.acquire_control():
        print("❌ 获取控制权失败")
        sdk.unregister()
        sdk.disconnect()
        return False
    print("✅ 获取控制权成功")
    
    print("\n⏰ 等待心跳超时检测（约9秒）...")
    print("   提示: 请现在断开网络连接以测试断开检测功能")
    print("   如果不断开网络，程序将在30秒后自动结束")
    
    # 等待断开检测
    start_time = time.time()
    timeout = 30  # 30秒超时
    
    while not disconnect_triggered[0] and (time.time() - start_time) < timeout:
        if sdk.is_connected:
            print(f"\r运行中... (已等待 {int(time.time() - start_time)}秒)", end="", flush=True)
        time.sleep(0.5)
    
    print()  # 换行
    
    if disconnect_triggered[0]:
        print(f"\n✅ 断开检测成功!")
        print(f"   断开原因: {disconnect_reason[0]}")
        print(f"   检测用时: {int(time.time() - start_time)}秒")
        return True
    else:
        print("\n⏰ 测试超时，未检测到断开")
        print("   可能原因: 网络未断开或心跳正常")
        
        # 正常清理
        print("\n正常退出流程:")
        sdk.release_control()
        sdk.unregister()
        sdk.disconnect()
        return False


if __name__ == '__main__':
    print("Revo SDK - 网络断开检测测试")
    print("请确保底盘已开机并连接到 192.168.234.1")
    input("\n按回车键开始测试...")
    
    result = test_disconnect_callback()
    
    if result:
        print("\n" + "="*60)
        print("✅ 测试通过: 网络断开检测功能正常")
        print("="*60)
    else:
        print("\n" + "="*60)
        print("⚠️  测试未完成或失败")
        print("="*60)
