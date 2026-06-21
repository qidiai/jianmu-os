# 建木OS — 嵌入式 Agent 操作系统

面向资源受限设备的自主智能系统。

## 核心组件

### worm_knowledge_engine（蠕虫知识引擎）

仿生分布式认知系统，用生物隐喻构建自主学习、决策、进化的 AI 框架。

```
生物体 (organism.py)
├── 大脑 (worm_brain.py + worm_swarm.py)    — 概念激活扩散引擎
├── 记忆数据库 (knowledge_tree.py)            — 多级记忆 + 树形检索
├── 蚁群爬虫 (ant_crawler.py)                — 信息素驱动采集
├── 菌丝网络 (mycelial_network.py)           — 分布式通信
├── V9v3 嵌入引擎 (v9v3_embed.py)            — 语义向量接口
├── 老师 (teacher.py)                        — 外部 AI 指导
└── 自进化 (self_evolve.py)                  — 自我改进
```

## 快速开始

```bash
pip install ctypes  # 内置于 Python 标准库
git clone https://gitee.com/xuchangming/jianmu-os.git
cd jianmu-os/worm_knowledge_engine
python -m worm_knowledge_engine          # 交互模式
python -m worm_knowledge_engine live     # 自主循环
```

## V9v3 嵌入引擎

V9v3 是自研的轻量语义嵌入模型，通过编译的 C 库提供推理能力。

**已发布**：
- 加密模型权重（`.baize` 格式，CC-BY-4.0）
- 编译后的推理库（`.so` / `.dll`）
- API 头文件和接口文档

**保护**：
- 核心实现为二进制分发，不公开源码
- 极简 API：仅 `init()` / `encode()` / `free()`
- 权重文件运行时解密

## 许可

- 代码（worm_knowledge_engine）：**MIT**
- 模型权重：CC-BY-4.0
- 推理引擎核心：附许可证（禁止逆向）
