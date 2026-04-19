# OpenCode Agent

通用 AI Agent，能够操作用户本地设备来完成各种任务。

## 图示
交互过程：![交互示例.png](./asserts/agent.png)

日志记录：![日志示例.png](./asserts/log.png)


## 功能特性

- **多模型支持**: 支持 GLM、OpenRouter、OpenAI
- **本地操作**: 文件管理、代码执行、Web 搜索等
- **CLI 交互**: 友好的命令行界面
- **技能系统**: 可扩展的专业能力

## 快速开始

1. 安装依赖:
```bash
pip install -e .
```

2. 配置环境变量，创建 `.env` 文件:
```env
MODEL_PROVIDER=glm
GLM_API_KEY=your_api_key_here
```

3. 运行:
```bash
agent
或
python -m src.main
```

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `MODEL_PROVIDER` | 模型提供者 | `glm` |
| `GLM_API_KEY` | GLM API Key | - |
| `OPENROUTER_API_KEY` | OpenRouter API Key | - |
| `OPENAI_API_KEY` | OpenAI API Key | - |
| `OPENROUTER_MODEL` | OpenRouter 模型 | `anthropic/claude-3-haiku` |
| `OPENAI_MODEL` | OpenAI 模型 | `gpt-4` |

## 使用

启动后直接输入问题或任务，支持 exit/quit/q 退出。

## 项目结构

```
src/
├── agent.py      # Agent 核心逻辑
├── client.py     # API 客户端
├── cli.py        # 命令行界面
├── tools.py      # 工具定义
├── skills.py     # 技能系统
└── main.py       # 入口
```