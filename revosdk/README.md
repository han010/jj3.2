# RevoSDK - 无人车底盘控制SDK

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![C++](https://img.shields.io/badge/C++-11-blue.svg)](https://en.cppreference.com/w/cpp/11)
[![Python](https://img.shields.io/badge/Python-3.7+-blue.svg)](https://www.python.org/)
[![XAG](https://img.shields.io/badge/XAG-red.svg)](https://www.xa.com/)


RevoSDK是一个开源的无人车底盘控制SDK，提供C++、Python两种平台实现，允许开发者通过简单的API控制无人车底盘(专指极飞科技的R100和R200无人车)。

## 特性

- ✅ **多平台支持**：提供C++、Python两种平台实现
- ✅ **完整功能**：支持注册、控制、订阅等所有协议功能
- ✅ **简单易用**：清晰的API设计，易于集成
- ✅ **实时控制**：支持高频率控制命令发送
- ✅ **数据订阅**：支持位姿、系统状态、电池数据订阅
- ✅ **开源协议**：MIT许可证，可自由使用和修改

## 功能列表

- [x] 客户端注册/注销
- [x] 设备信息查询
- [x] 心跳保活
- [x] 位姿数据订阅（50ms推送）
- [x] 系统状态订阅（200ms推送）
- [x] 电池数据订阅
- [x] 获取/返还控制权
- [x] 底盘解锁/上锁
- [x] 控制命令发送
- [x] 连接状态检查

## 目录结构

```
revo_sdk/
├── cpp/                          # C++版本SDK
│   ├── include/                  # 头文件
│   │   └── xa_revosdk_ugv/       # 新命名空间头文件
│   │       ├── protocol.h       # 协议编解码
│   │       └── sdk.h            # SDK主类
│   ├── src/                      # 源文件
│   │   └── xa_revosdk_ugv/       # 新命名空间源文件
│   │       ├── protocol.cpp
│   │       └── sdk.cpp
│   ├── examples/                 # 示例程序
│   │   └── keyboard_control.cpp # 键盘控制示例
│   │   └── path-tracking.cpp # 简单路径跟踪示例
│   └── CMakeLists.txt           # CMake配置
│   └── toolchain-arm.cmake      # 交叉编译配置
│
├── python/                       # Python版本SDK
│   ├── xa_revosdk_ugv/          # SDK包
│   │   ├── __init__.py
│   │   ├── protocol.py          # 协议编解码
│   │   └── sdk.py               # SDK主类
│   ├── examples/                 # 示例程序
│   │   └── keyboard_control.py  # 键盘控制示例
│   │   └── path-tracking.py # 简单路径跟踪示例
│   └── setup.py                 # 安装配置
├── docs/                        # 详细文档
│   ├── PROTOCOL.md              # 协议文档
│   └── USAGE.md                 # 使用文档
│
└── README.md                     # 本文件
```

## 快速开始

### C++ 版本

#### 编译

```bash
cd cpp
mkdir build
cd build
cmake ..
cmake --build .
```

#### 运行示例

```bash
# Windows
keyboard_control.exe

# Linux/Mac
./keyboard_control
```

#### 集成到项目

```cmake
# CMakeLists.txt
include_directories(path/to/revo_sdk/cpp/include)
add_library(revo_sdk STATIC 
    path/to/revo_sdk/cpp/src/xa_revosdk_ugv/protocol.cpp
    path/to/revo_sdk/cpp/src/xa_revosdk_ugv/sdk.cpp
)
target_link_libraries(your_project revo_sdk)
```

#### C++ 使用示例

```cpp
#include "xa_revosdk_ugv/sdk.h"

int main() {
    xa_revosdk_ugv::RevoSDK sdk;
    
    // 连接到底盘（默认参数）
    sdk.connect();
    
    // 注册客户端
    sdk.registerClient("MyClient");
    
    // 获取控制权
    sdk.acquireControl();
    
    // 发送控制命令（线速度：1m/s，角速度：0rad/s）
    sdk.sendControlCommand(100, 0);
    
    // 订阅位姿数据
    sdk.subscribePose(true, [](const xa_revosdk_ugv::PoseData& data) {
        std::cout << "Position: " << data.longitude << ", " 
                  << data.latitude << std::endl;
    });
    
    // 检查连接状态
    if (sdk.isConnected()) {
        std::cout << "已连接" << std::endl;
    }
    
    // 获取设备信息
    std::string model, sn, sdkVersion;
    if (sdk.getDeviceInfo(model, sn, sdkVersion)) {
        std::cout << "Model: " << model << std::endl;
    }
    
    // 清理
    sdk.releaseControl();
    sdk.unregisterClient();
    sdk.disconnect();
    
    return 0;
}
```

### Python 版本

#### 安装

```bash
cd python
pip install -e .
```

或者直接使用（无需安装）：

```bash
# 将xa_revosdk_ugv目录添加到PYTHONPATH
export PYTHONPATH=$PYTHONPATH:/path/to/revo_sdk/python
```

#### 运行示例

```bash
cd python/examples
python keyboard_control.py
```

#### Python 使用示例

```python
from xa_revosdk_ugv import RevoSDK

# 创建SDK实例
sdk = RevoSDK()

# 连接到底盘（默认参数）
sdk.connect()

# 注册客户端
sdk.register("MyClient")

# 获取控制权
sdk.acquire_control()

# 发送控制命令（线速度：1m/s，角速度：0rad/s）
sdk.send_control_command(100, 0)

# 订阅位姿数据
def on_pose(data):
    print(f"Position: {data.longitude}, {data.latitude}")

sdk.subscribe_pose(True, on_pose)

# 检查连接状态
if sdk.is_connected:
    print("已连接")

# 获取设备信息
device_info = sdk.get_device_info()
if device_info:
    print(f"Model: {device_info['model']}")

# 清理
sdk.release_control()
sdk.unregister()
sdk.disconnect()
```

## 示例程序

### 1. 键盘控制示例

C++和Python版本都提供了键盘控制示例，支持通过键盘控制无人车的前进、后退、左转、右转。

#### 控制说明

- **W** - 前进
- **S** - 后退
- **A** - 左转
- **D** - 右转
- **空格** - 停止
- **Q** - 退出

#### 使用方法

```bash
# C++ 版本
keyboard_control

# Python 版本
python keyboard_control.py
```

## API 文档

### 连接管理

- `connect(host="192.168.234.1", port=10151)` - 连接到底盘（使用默认参数）
- `disconnect()` - 断开连接
- `registerClient(name)` / `register(name)` - 注册客户端
- `unregisterClient()` / `unregister()` - 注销客户端
- `isConnected()` / `is_connected` - 检查连接状态

### 系统信息

- `getDeviceInfo()` / `get_device_info()` - 获取设备信息（型号、序列号、SDK版本）

### 控制相关

- `acquireControl()` / `acquire_control()` - 获取控制权
- `releaseControl()` / `release_control()` - 释放控制权
- `canControl()` / `can_control()` - 判断是否有控制权
- `unlock(unlock)` - 解锁/上锁
- `sendControlCommand(linear, angular)` / `send_control_command(linear, angular)` - 发送控制命令

### 数据订阅

- `subscribePose(enable, callback)` / `subscribe_pose(enable, callback)` - 订阅位姿数据
- `subscribeSystemStatus(enable, callback)` / `subscribe_system_status(enable, callback)` - 订阅系统状态
- `subscribeBattery(enable, callback)` / `subscribe_battery(enable, callback)` - 订阅电池数据

### 数据类型

#### PoseData (位姿数据)

- `longitude` - 经度（1/10000000度）
- `latitude` - 纬度（1/10000000度）
- `altitude` - 海拔（1/10米）
- `roll` - 横滚角（1/1000弧度）
- `pitch` - 俯仰角（1/1000弧度）
- `yaw` - 航向角（1/1000弧度）
- `fused_linear_velocity` - 融合线速度（1/100 m/s）
- `fused_angular_velocity` - 融合角速度（1/1000 rad/s）
- `wheel_linear_velocity` - 轮速线速度（1/100 m/s）
- `wheel_angular_velocity` - 轮速角速度（1/1000 rad/s）

#### SystemStatus (系统状态)

- `control_mode` - 控制模式（1-上锁, 2-遥控, 3-定速, 4-航线, 5-跟行, 6-SDK）
- `positioning_status` - 定位系统状态
- `battery_status` - 电池系统状态
- `chassis_status` - 底盘状态
- `motor_status` - 电机状态数组

#### BatteryData (电池数据)

- `battery_count` - 电池数量
- `remaining_capacity` - 剩余电量（%）
- `power` - 系统功率（W）

## 协议说明

本SDK基于UDP协议，使用二进制格式进行数据交换。详细的协议定义请参考 [PROTOCOL.md](docs/PROTOCOL.md)。

### 主要特点

- 传输协议：UDP
- 数据格式：二进制（小端序）
- 默认端口：10151
- 字符编码：UTF-8
- 控制频率：建议不超过50Hz

## 错误处理

SDK提供错误码定义，可通过 `getLastError()` / `last_error` 获取最后的错误信息：

- `0x0000` - 成功
- `0x1001` - 无效的会话ID
- `0x1002` - 无控制权限
- `0x1003` - 底盘未解锁
- `0x1004` - 参数错误
- `0x1005` - 系统忙
- `0x1006` - 系统异常
- `0x1007` - 通信超时
- `0xFFFF` - 未知错误

## 注意事项

1. 使用前必须先连接、注册、获取控制权
2. 控制命令发送频率建议不超过50Hz
3. 需要定期发送心跳以维持连接（SDK自动处理）
4. 使用完毕后应返还控制权
5. UDP协议不可靠，重要操作需要检查返回值

## 系统要求

### C++ 版本

- C++11或更高版本编译器
- CMake 3.10+
- Windows: Visual Studio 2015+或MinGW
- Linux: GCC 4.8+或Clang 3.4+
- macOS: Xcode 7.0+

### Python 版本

- Python 3.7+
- 无需额外依赖

## 许可证

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE) 文件。

## 贡献

欢迎提交Issue和Pull Request！

## 联系方式

- 项目主页：https://e.gitee.com/xag-official/repos/xag-official/revosdk
- 问题反馈：https://e.gitee.com/xag-official/repos/xag-official/revosdk/issues
- 邮箱：caijinzhi@xa.com

## 致谢

感谢所有为本项目做出贡献的开发者！