# RevoSDK 快速开始指南

5分钟快速上手RevoSDK！

## 📋 前置要求

### C++ 版本
- ✅ C++11编译器（GCC 4.8+, Clang 3.4+, MSVC 2015+）
- ✅ CMake 3.10+

### Python 版本
- ✅ Python 3.7+

## 🚀 快速安装

### C++ 快速构建

**Windows:**
```cmd
build_cpp.bat
```

**Linux/Mac:**
```bash
chmod +x build_cpp.sh
./build_cpp.sh
```

### Python 快速安装

```bash
cd python
pip install -e .
```

## 🎮 运行示例程序

### 1️⃣ 启动键盘控制（C++）

```bash
# Windows
cpp\build\Release\keyboard_control.exe

# Linux/Mac
./cpp/build/keyboard_control
```

### 2️⃣ 启动键盘控制（Python）

```bash
python python/examples/keyboard_control.py
```

### 3️⃣ 控制说明

- **W** - 前进 ⬆️
- **S** - 后退 ⬇️
- **A** - 左转 ⬅️
- **D** - 右转 ➡️
- **空格** - 停止 ⏹️
- **Q** - 退出 ❌

## 📝 5分钟教程

### C++ 最小示例

```cpp
#include "xa_revosdk_ugv/sdk.h"

int main() {
    xa_revosdk_ugv::RevoSDK sdk;
    
    // 1. 连接（使用默认参数）
    sdk.connect();
    
    // 2. 注册
    sdk.registerClient("QuickStart");
    
    // 3. 获取控制权
    sdk.acquireControl();
    
    // 4. 控制（前进1秒）
    for (int i = 0; i < 20; i++) {
        sdk.sendControlCommand(100, 0);  // 1m/s前进
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
    }
    
    // 5. 停止并清理
    sdk.sendControlCommand(0, 0);
    sdk.releaseControl();
    sdk.unregisterClient();
    sdk.disconnect();
    
    return 0;
}
```

### Python 最小示例

```python
from xa_revosdk_ugv import RevoSDK
import time

# 1. 连接（使用默认参数）
sdk = RevoSDK()
sdk.connect()

# 2. 注册
sdk.register("QuickStart")

# 3. 获取控制权
sdk.acquire_control()

# 4. 控制（前进1秒）
for _ in range(20):
    sdk.send_control_command(100, 0)  # 1m/s前进
    time.sleep(0.05)

# 5. 停止并清理
sdk.send_control_command(0, 0)
sdk.release_control()
sdk.unregister()
sdk.disconnect()
```

## 💡 常用代码片段

### 订阅电池数据

```python
def on_battery(data):
    print(f"电池: {data.remaining_capacity}%, 功率: {data.power}W")

sdk.subscribe_battery(True, on_battery)
```

### 订阅位姿数据

```python
def on_pose(data):
    lon = data.get_longitude_degrees()
    lat = data.get_latitude_degrees()
    speed = data.get_fused_linear_velocity_ms()
    print(f"位置: ({lon}, {lat}), 速度: {speed} m/s")

sdk.subscribe_pose(True, on_pose)
```

### 获取设备信息

```python
info = sdk.get_device_info()
print(f"型号: {info['model']}")
print(f"序列号: {info['sn']}")
print(f"SDK版本: {info['sdk_version']}")
```

### 检查连接状态

```python
if sdk.is_connected:
    print("已连接")
else:
    print("未连接")
```

## ⚠️ 重要提示

1. **必须按顺序执行：** 连接 → 注册 → 获取控制权 → 控制
2. **使用后清理：** 停止 → 返还控制权 → 注销 → 断开
3. **控制频率：** 建议20Hz（每50ms发送一次命令）
4. **IP地址：** 默认使用`192.168.234.1`，可自定义

## 📚 下一步

- 📖 阅读 [README.md](README.md) - 完整文档
- 🔧 查看 [docs/USAGE.md](docs/USAGE.md) - 详细使用指南
- 🤝 参与 [CONTRIBUTING.md](CONTRIBUTING.md) - 贡献指南

## ❓ 遇到问题？

1. 检查底盘IP地址是否正确
2. 确认网络连接正常
3. 查看错误返回值和错误码
4. 参考 [常见问题](docs/USAGE.md#常见问题)
5. 提交 [Issue](https://e.gitee.com/xag-official/repos/xag-official/revosdk/issues)

## 🎉 开始使用吧！

现在你已经掌握了基础知识，可以开始使用RevoSDK控制无人车了！