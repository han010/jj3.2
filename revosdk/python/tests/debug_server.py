#!/usr/bin/env python3
"""
Revo SDK 调试服务器 - 用于诊断协议问题
"""

import socket
import struct
import sys
import os

# 添加SDK路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from xa_revosdk_ugv.protocol import Protocol, Command


def hex_dump(data: bytes, prefix: str = ""):
    """以十六进制格式打印数据"""
    print(f"{prefix}数据长度: {len(data)} 字节")
    
    # 按16字节一行打印
    for i in range(0, len(data), 16):
        hex_str = ' '.join(f'{b:02X}' for b in data[i:i+16])
        ascii_str = ''.join(chr(b) if 32 <= b < 127 else '.' for b in data[i:i+16])
        print(f"{prefix}{i:04X}: {hex_str:<48} | {ascii_str}")


def analyze_message(data: bytes):
    """分析消息内容"""
    print("\n" + "="*60)
    print("📨 收到消息分析")
    print("="*60)
    
    hex_dump(data, "  ")
    
    if len(data) < 16:
        print(f"\n❌ 错误: 消息太短 (需要至少16字节，实际{len(data)}字节)")
        return
    
    # 解析消息头
    print("\n📋 消息头解析:")
    
    # Magic
    magic = struct.unpack('<H', data[0:2])[0]
    print(f"  Magic:    0x{magic:04X} {'✅' if magic == 0x5841 else '❌ 应为0x5841'}")
    
    # CRC
    crc = struct.unpack('<H', data[2:4])[0]
    print(f"  CRC16:    0x{crc:04X}")
    
    # 计算实际CRC
    crc_data = data[4:]
    calculated_crc = Protocol.calculate_crc16(crc_data)
    print(f"  计算CRC:  0x{calculated_crc:04X} {'✅' if crc == calculated_crc else '❌ 不匹配!'}")
    
    # Length
    length = struct.unpack('<I', data[4:8])[0]
    print(f"  Length:   {length} 字节 {'✅' if length == len(data) else f'❌ 应为{len(data)}'}")
    
    # ID
    msg_id = struct.unpack('<I', data[8:12])[0]
    print(f"  ID:       {msg_id}")
    
    # Version
    version = data[12]
    print(f"  Version:  {version}")
    
    # Type
    msg_type = data[13]
    type_names = {0x10: 'REQUEST', 0x11: 'RESPONSE', 0x12: 'SUBSCRIBE', 0x13: 'MESSAGE'}
    type_name = type_names.get(msg_type, f'UNKNOWN(0x{msg_type:02X})')
    print(f"  Type:     0x{msg_type:02X} ({type_name})")
    
    # Command
    command = struct.unpack('<H', data[14:16])[0]
    try:
        cmd_enum = Command(command)
        cmd_name = cmd_enum.name
    except ValueError:
        cmd_name = f'UNKNOWN'
    print(f"  Command:  0x{command:04X} ({cmd_name})")
    
    # Payload
    if len(data) > 16:
        payload = data[16:]
        print(f"\n📦 消息体 ({len(payload)} 字节):")
        hex_dump(payload, "  ")
        
        # 尝试解析字符串
        if len(payload) >= 4:
            str_len = struct.unpack('<I', payload[0:4])[0]
            if str_len > 0 and str_len < 256 and len(payload) >= 4 + str_len:
                try:
                    text = payload[4:4+str_len].decode('utf-8')
                    print(f"\n  可能的字符串: \"{text}\"")
                except:
                    pass
    
    # 验证结果
    print("\n🔍 验证结果:")
    is_valid = Protocol.verify_message(data)
    if is_valid:
        print("  ✅ 消息格式正确")
    else:
        print("  ❌ 消息验证失败")
        
        # 详细检查
        if magic != 0x5841:
            print(f"     - Magic错误: 0x{magic:04X}")
        if crc != calculated_crc:
            print(f"     - CRC错误: 期望0x{calculated_crc:04X}, 实际0x{crc:04X}")
        if length != len(data):
            print(f"     - Length错误: 期望{len(data)}, 实际{length}")


def main():
    """主函数"""
    port = 10151
    
    print("="*60)
    print("  🔧 Revo SDK 调试服务器")
    print("  用于诊断SDK协议问题")
    print("="*60)
    print()
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(('0.0.0.0', port))
    
    print(f"🚗 服务器启动在端口 {port}")
    print(f"📡 等待SDK连接...\n")
    
    message_count = 0
    
    try:
        while True:
            data, addr = sock.recvfrom(2048)
            message_count += 1
            
            print(f"\n\n{'#'*60}")
            print(f"消息 #{message_count} - 来自 {addr[0]}:{addr[1]}")
            print(f"{'#'*60}")
            
            analyze_message(data)
            
            print("\n" + "="*60)
            print("等待下一条消息...")
            print("="*60)
            
    except KeyboardInterrupt:
        print("\n\n⏹️  服务器停止")
    finally:
        sock.close()


if __name__ == '__main__':
    main()