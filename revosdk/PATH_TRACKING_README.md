# 路径跟踪示例说明

本示例实现了基于**纯跟踪算法 (Pure Pursuit)** 的路径规划和轨迹跟踪功能，适用于极飞R100/R200差速驱动无人车。

## 功能特性

### 支持的路径类型

1. **直线路径**
   - 5米直线
   - 10米直线

2. **曲线路径**
   - S形曲线（6米长，幅度1.5米）
   - 正弦曲线（8米长，2个周期）

3. **圆形路径**
   - 小圆：半径1米
   - 中圆：半径2米
   - 大圆：半径3米

### 算法说明

**纯跟踪算法 (Pure Pursuit)** 是一种经典的路径跟踪算法，特别适合差速驱动的移动机器人：

- **前视距离 (Lookahead Distance)**: 0.5米
- **最大线速度**: 0.5 m/s
- **最大角速度**: 0.5 rad/s
- **控制频率**: 20Hz

算法核心思想：
1. 在路径上找到距离当前位置前视距离处的目标点
2. 计算从当前位置到目标点的曲率
3. 根据曲率计算所需的线速度和角速度
4. 发送控制命令给底盘

### 路径完成判断

针对圆形路径起点和终点重合的问题，采用了特殊判断逻辑：

1. 对于圆形路径（路径点数>100），只有在走过90%以上路径点且当前位置接近起点时才认为完成
2. 对于其他路径，使用标准的距离判断

这样可以确保圆形路径能够正常开始跟踪并完成整圈运动。

## 编译

### C++版本

Windows:
```bash
cd cpp
mkdir build
cd build
cmake ..
cmake --build . --config Release
```

Linux:
```bash
cd cpp
mkdir build
cd build
cmake ..
cmake --build .
```

编译成功后会生成 `path_tracking` 可执行文件。

### Python版本

Python版本无需编译，直接运行即可：

```bash
cd python/examples
python path_tracking.py [IP地址] [客户端名称]
```

## 使用方法

### C++版本

```bash
# 使用默认IP (192.168.234.1)
./path_tracking

# 指定IP地址
./path_tracking 192.168.234.1

# 指定IP和客户端名称
./path_tracking 192.168.234.1 MyController
```

### Python版本

```bash
# 使用默认IP (192.168.234.1)
python path_tracking.py

# 指定IP地址
python path_tracking.py 192.168.234.1

# 指定IP和客户端名称
python path_tracking.py 192.168.234.1 MyController
```

### 操作说明

启动程序后，会显示菜单：

```
========== 路径跟踪菜单 ==========
  直线路径:
    1 - 5米直线
    2 - 10米直线
  曲线路径:
    3 - S形曲线 (6米)
    4 - 正弦曲线 (8米)
  圆形路径:
    5 - 小圆 (半径1米)
    6 - 中圆 (半径2米)
    7 - 大圆 (半径3米)
  Q - 退出
  Ctrl+C - 中断退出
===================================
```

**按键操作**:
- 数字键 `1-7`: 选择并开始跟踪对应的路径
- `Q`: 退出程序
- `Ctrl+C`: 紧急中断退出

**运行状态显示**:
```
进度: 45% | 位置: (2.31, 0.45) | 航向: 12.5° | 速度: 0.30m/s, 0.15rad/s
```

- **进度**: 当前路径完成百分比
- **位置**: 当前估计位置 (x, y) 单位米
- **航向**: 当前航向角，单位度
- **速度**: 线速度(m/s)和角速度(rad/s)

## 安全注意事项

1. **确保场地安全**
   - 在开阔、平坦的场地进行测试
   - 周围无障碍物和人员
   - 圆形路径需要足够的转弯空间

2. **逐步测试**
   - 建议先测试短直线（5米）
   - 确认车辆响应正常后再测试曲线和圆形路径
   - 圆形路径按从小到大的顺序测试

3. **紧急停止**
   - 随时准备按 `Ctrl+C` 中断程序
   - 程序退出会自动停止车辆并释放控制权

4. **网络连接**
   - 确保与底盘的网络连接稳定
   - 连接中断会自动停止车辆

## 参数调整

如需调整算法参数，可修改源码中的以下常量：

**C++版本** (`path_tracking.cpp`):
```cpp
PurePursuitController(
    double lookahead_distance = 0.5,   // 前视距离
    double max_linear_vel = 0.3,       // 最大线速度
    double max_angular_vel = 0.5,      // 最大角速度
    double wheelbase = 0.4             // 轮距
)
```

**Python版本** (`path_tracking.py`):
```python
PurePursuitController(
    lookahead_distance=0.5,   # 前视距离
    max_linear_vel=0.3,       # 最大线速度
    max_angular_vel=0.5,      # 最大角速度
    wheelbase=0.4             # 轮距
)
```

## 自定义路径

可以通过修改路径生成器来创建自定义路径：

**C++示例**:
```cpp
std::vector<Waypoint> custom_path;
custom_path.push_back(Waypoint(0.0, 0.0));
custom_path.push_back(Waypoint(1.0, 1.0));
custom_path.push_back(Waypoint(2.0, 1.5));
// ... 添加更多路径点
```

**Python示例**:
```python
custom_path = [
    Waypoint(0.0, 0.0),
    Waypoint(1.0, 1.0),
    Waypoint(2.0, 1.5),
    # ... 添加更多路径点
]
```

## 故障排除

### 车辆不按路径行走

1. 检查初始位置是否在路径起点附近
2. 调整前视距离参数
3. 降低最大速度，提高控制精度

### 车辆抖动或不稳定

1. 降低最大角速度
2. 增加前视距离
3. 检查底盘机械状况

### 路径跟踪偏差大

1. 里程计存在累积误差，建议测试较短路径
2. 考虑使用GPS或其他绝对定位方案
3. 调整控制参数

## 技术支持

如有问题，请参考项目主README或提交Issue。
