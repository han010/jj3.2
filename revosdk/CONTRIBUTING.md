# 贡献指南

感谢您对 Revo SDK 的关注！我们欢迎任何形式的贡献。

## 如何贡献

### 报告问题

如果您发现了bug或有功能建议，请：

1. 检查是否已有相关的Issue
2. 如果没有，创建一个新的Issue
3. 提供详细的描述和重现步骤

### 提交代码

1. Fork本仓库
2. 创建您的特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交您的更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建Pull Request

### 代码规范

#### C++

- 遵循C++11标准
- 使用4个空格缩进
- 命名规范：
  - 类名：PascalCase
  - 函数名：camelCase
  - 变量名：camelCase（私有成员变量以下划线结尾）
  - 常量：UPPER_CASE

#### Python

- 遵循PEP 8规范
- 使用4个空格缩进
- 使用类型注解
- 编写docstring

### 提交信息

- 使用清晰的提交信息
- 第一行简要描述改动（不超过50字符）
- 如有需要，添加详细描述

例如：
```
添加电池温度监控功能

- 在BatteryData中添加temperature字段
- 更新协议解析逻辑
- 添加相应的测试用例
```

## 开发环境设置

### C++

```bash
cd cpp
mkdir build
cd build
cmake ..
make
```

### Python

```bash
cd python
pip install -e ".[dev]"
```

## 测试

在提交PR之前，请确保：

- 代码能够成功编译/运行
- 现有功能未受影响
- 添加了必要的测试
- 更新了相关文档

## 许可证

提交代码即表示您同意以MIT许可证授权您的贡献。

## 问题？

如有任何问题，欢迎通过Issue或邮件联系我们。
