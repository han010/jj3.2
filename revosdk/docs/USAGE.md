# RevoSDK 使用指南

本文档提供RevoSDK的详细使用说明和最佳实践。

## 目录

- [基本概念](#基本概念)
- [使用流程](#使用流程)
- [C++ 详细说明](#c-详细说明)
- [Python 详细说明](#python-详细说明)
- [常见问题](#常见问题)
- [最佳实践](#最佳实践)

## 基本概念

### 连接生命周期

```
连接 → 注册 → 获取控制权 → 控制 → 返还控制权 → 注销 → 断开
```

### 控制模式

底盘支持多种控制模式, 本SDK获取控制权后将进入SDK控制模式：
- 0: 上锁
- 1: 遥控控制
- 2: 航线控制
- 3: 跟行
- 4: 定速巡航
- 5: SDK控制

### 速度单位

- **线速度**: int16，单位 1/100 m/s
  - 示例：100 = 1.0 m/s
  - 范围：-32768 ~ 32767 (-327.68 ~ 327.67 m/s)

- **角速度**: int16，单位 1/1000 rad/s
  - 示例：500 = 0.5 rad/s
  - 范围：-32768 ~ 32767 (-32.768 ~ 32.767 rad/s)

## 使用流程

### 1. 建立连接

首先需要连接到底盘：

```cpp
// C++
RevoSDK sdk;
sdk.connect();  // 使用默认参数 192.168.234.1:10151
```

```python
# Python
sdk = RevoSDK()
sdk.connect()  # 使用默认参数 192.168.234.1:10151
```

### 2. 注册客户端

连接后需要注册客户端以获得会话ID：

```cpp
// C++
sdk.registerClient("MyController");
```

```python
# Python
sdk.register("MyController")
```

### 3. 获取控制权

在控制底盘前必须获取控制权：

```cpp
// C++
if (!sdk.acquireControl()) {
    std::cerr << "Failed to acquire control" << std::endl;
}
```

```python
# Python
if not sdk.acquire_control():
    print("Failed to acquire control")
```

### 3.1 判断是否有控制权

可以随时检查是否已获得控制权：

```cpp
// C++
if (sdk.canControl()) {
    std::cout << "Has control authority" << std::endl;
}
```

```python
# Python
if sdk.can_control():
    print("Has control authority")
```

### 4. 发送控制命令

现在可以发送控制命令了：

```cpp
// C++
// 前进 1 m/s
sdk.sendControlCommand(100, 0);

// 后退 0.5 m/s
sdk.sendControlCommand(-50, 0);

// 原地左转 0.5 rad/s
sdk.sendControlCommand(0, -500);

// 停止
sdk.sendControlCommand(0, 0);
```

```python
# Python
# 前进 1 m/s
sdk.send_control_command(100, 0)

# 后退 0.5 m/s
sdk.send_control_command(-50, 0)

# 原地左转 0.5 rad/s
sdk.send_control_command(0, -500)

# 停止
sdk.send_control_command(0, 0)
```

### 5. 订阅数据

可以订阅各种数据：

```cpp
// C++
// 订阅位姿数据
sdk.subscribePose(true, [](const PoseData& data) {
    std::cout << "Longitude: " << data.longitude / 10000000.0 
              << " Latitude: " << data.latitude / 10000000.0 
              << std::endl;
});

// 订阅电池数据
sdk.subscribeBattery(true, [](const BatteryData& data) {
    std::cout << "Battery: " << (int)data.remaining_capacity << "%" 
              << std::endl;
});
```

```python
# Python
# 订阅位姿数据
def on_pose(data):
    print(f"Longitude: {data.get_longitude_degrees()}, "
          f"Latitude: {data.get_latitude_degrees()}")

sdk.subscribe_pose(True, on_pose)

# 订阅电池数据
def on_battery(data):
    print(f"Battery: {data.remaining_capacity}%")

sdk.subscribe_battery(True, on_battery)
```

### 6. 检查连接状态

可以检查当前连接状态：

```cpp
// C++
if (sdk.isConnected()) {
    std::cout << "Connected" << std::endl;
}
```

```python
# Python
if sdk.is_connected:
    print("Connected")
```

### 7. 获取设备信息

可以获取设备信息：

```cpp
// C++
std::string model, sn, sdkVersion;
if (sdk.getDeviceInfo(model, sn, sdkVersion)) {
    std::cout << "Model: " << model << std::endl;
}
```

```python
# Python
info = sdk.get_device_info()
if info:
    print(f"Model: {info['model']}")
```

### 8. 清理资源

使用完毕后应该正确清理：

```cpp
// C++
sdk.sendControlCommand(0, 0);  // 停止
sdk.releaseControl();          // 释放控制权
sdk.unregisterClient();         // 注销
sdk.disconnect();               // 断开连接
```

```python
# Python
sdk.send_control_command(0, 0)  # 停止
sdk.release_control()           # 释放控制权
sdk.unregister()                # 注销
sdk.disconnect()                # 断开连接
```

## C++ 详细说明

### 线程安全

SDK内部使用互斥锁保护共享数据，可以在多线程环境中使用。但建议：
- 从单一线程发送控制命令
- 回调函数中避免耗时操作

### 错误处理

```cpp
if (!sdk.acquireControl()) {
    ErrorCode error = sdk.getLastError();
    switch (error) {
        case ErrorCode::INVALID_SESSION:
            std::cerr << "Invalid session ID" << std::endl;
            break;
        case ErrorCode::NO_AUTHORITY:
            std::cerr << "No authority" << std::endl;
            break;
        // ...
    }
}
```

### 编译选项

推荐的CMake配置：

```cmake
set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
```

## Python 详细说明

### 类型提示

SDK提供完整的类型提示：

```python
from xa_revosdk_ugv import RevoSDK, PoseData
from typing import Optional

def control_vehicle(sdk: RevoSDK) -> bool:
    return sdk.acquire_control()

def on_pose(data: PoseData) -> None:
    velocity: float = data.get_fused_linear_velocity_ms()
    print(f"Velocity: {velocity} m/s")
```

### 异步使用

SDK本身是同步的，但可以与asyncio结合使用：

```python
import asyncio
from xa_revosdk_ugv import RevoSDK

async def control_loop(sdk: RevoSDK):
    while True:
        sdk.send_control_command(100, 0)
        await asyncio.sleep(0.05)  # 20Hz

# 在事件循环中运行
asyncio.run(control_loop(sdk))
```

### 上下文管理器

可以创建上下文管理器简化资源管理：

```python
from contextlib import contextmanager

@contextmanager
def control_context(sdk, client_name):
    try:
        sdk.connect()
        sdk.register(client_name)
        sdk.acquire_control()
        yield sdk
    finally:
        sdk.send_control_command(0, 0)
        sdk.release_control()
        sdk.unregister()
        sdk.disconnect()

# 使用
with control_context(RevoSDK(), "MyController") as sdk:
    sdk.send_control_command(100, 0)
```

## 常见问题

### Q: 为什么控制命令不生效？

A: 请检查以下步骤：
1. 是否成功连接？
2. 是否成功注册？
3. 是否获得了控制权？
4. 系统状态中的control_mode是否为5（SDK控制）？

### Q: 如何提高控制频率？

A: 控制命令是推送类型，不等待响应。建议：
- 使用独立线程发送控制命令
- 频率不超过50Hz
- 避免在回调函数中发送控制命令

### Q: 订阅的数据没有收到？

A: 请检查：
1. 订阅是否成功（检查返回值）
2. 是否提供了回调函数
3. 网络连接是否正常
4. 是否正确处理了UDP数据包

### Q: 连接中断怎么办？

A: SDK提供心跳机制自动维持连接。如果连接中断：
1. 检查网络连接
2. 尝试重新连接
3. 重新注册客户端
4. 重新获取控制权

## 最佳实践

### 1. 始终检查返回值

```cpp
// C++
if (!sdk.acquireControl()) {
    // 处理错误
}
```

```python
# Python
if not sdk.acquire_control():
    # 处理错误
```

### 2. 正确清理资源

使用RAII（C++）或try-finally（Python）：

```cpp
// C++
{
    RevoSDK sdk;
    sdk.connect();
    // ... 使用SDK ...
}  // 析构函数自动清理
```

```python
# Python
try:
    sdk = RevoSDK()
    sdk.connect()
    # ... 使用SDK ...
finally:
    sdk.disconnect()
```

### 3. 合理设置控制频率

```python
import time

# 20Hz控制循环
while running:
    sdk.send_control_command(linear, angular)
    time.sleep(0.05)
```

### 4. 处理异常情况

```python
try:
    sdk.send_control_command(100, 0)
except Exception as e:
    print(f"Error: {e}")
    # 紧急停止
    sdk.send_control_command(0, 0)
```

### 5. 使用回调避免轮询

```cpp
// 推荐：使用回调
sdk.subscribeBattery(true, [](const BatteryData& data) {
    if (data.remaining_capacity < 20) {
        // 低电量警告
    }
});

// 不推荐：轮询
// while (true) {
//     // 轮询状态
// }
```

## 示例程序

查看 `examples/` 目录获取完整的示例程序：

- `keyboard_control.cpp` / `keyboard_control.py` - 键盘控制示例
- 演示了完整的使用流程
- 包含错误处理和资源清理

## 更多帮助

- 查看 [README.md](../README.md) 了解快速开始
- 查看 [PROTOCOL.md](PROTOCOL.md) 了解协议细节
- 提交Issue获取帮助：https://e.gitee.com/xag-official/repos/xag-official/revosdk/issues