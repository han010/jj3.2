# Revo SDK - Python版本

Python版本的Revo底盘控制SDK。

## 安装

```bash
pip install -e .
```

或者直接使用（无需安装）：

```bash
export PYTHONPATH=$PYTHONPATH:/path/to/revo_sdk/python
```

## 快速开始

```python
from xa_revosdk_ugv import RevoSDK

sdk = RevoSDK()
sdk.connect()
sdk.register("MyClient")
sdk.acquire_control()
# 解锁功能已移除

# 发送控制命令
sdk.send_control_command(100, 0)  # 前进

# 订阅数据
sdk.subscribe_battery(True, lambda data: print(f"电池: {data.remaining_capacity}%"))

# 清理
# 解锁功能已移除
sdk.release_control()
sdk.unregister()
sdk.disconnect()
```

## 示例程序

运行键盘控制示例：

```bash
python examples/keyboard_control.py
```

## 更多文档

详细文档请参考上级目录的 README.md 文件。
