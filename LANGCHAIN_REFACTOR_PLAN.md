# LangChain 重构草图（基于当前仓库）

## 1. 目标与边界

- 目标：在不破坏现有 CLI 交互体验的前提下，把手写 Agent 循环迁移到 LangChain 执行层。
- 边界：`src/cli.py`、`src/logger.py`、`skills/` 目录结构尽量不动。
- 原则：先“功能等价”，再“能力增强”。

---

## 2. 当前架构映射到 LangChain

- 当前 `src/tools.py` → LangChain `StructuredTool`（保留原函数实现）
- 当前 `src/client.py` → LangChain ChatModel 工厂（按 provider 返回模型实例）
- 当前 `src/agent.py` 的 while 循环 → `AgentExecutor`（工具调用循环由框架接管）
- 当前 `_parse_response` → 结构化输出解析器（Pydantic / LC structured output）
- 当前 `history` → `ConversationBufferMemory`（或 LangGraph state）

---

## 3. 文件级改造清单

## Phase 1（最小可跑）

1. 新增 `src/langchain_models.py`
- 提供 `create_chat_model(provider, api_key, model, base_url)`。
- 封装 GLM / OpenRouter / OpenAI 的 LangChain 模型初始化。

2. 新增 `src/langchain_tools.py`
- 把现有 `read/write/glob/grep/bash` 包装成 `StructuredTool` 列表。
- 原有 `tools.py` 仍作为底层实现，不改业务逻辑。

3. 新增 `src/langchain_agent.py`
- 提供 `LangChainAgent` 类，接口保持 `run(user_input, cli=None) -> str`。
- 内部用 `create_tool_calling_agent + AgentExecutor`。

4. 修改 `src/main.py`
- 增加运行时开关：`AGENT_RUNTIME=legacy|langchain`。
- 默认 `legacy`，以便灰度切换。

## Phase 2（稳定性增强）

5. 在 `src/langchain_agent.py` 引入结构化输出 schema
- 定义 `think/action/response/final_answer` 的 Pydantic 模型。
- 如果模型无法严格结构化，回退为自然语言 + 最小字段兜底。

6. 测试补充
- 新增 `tests/test_langchain_runtime.py`：
  - 工具注册测试
  - 运行时切换测试
  - 输出结构校验测试

## Phase 3（可观测性）

7. 回调与日志打通
- LangChain callback 里复用 `SessionLogger`，保持你现有日志格式可读。

---

## 4. 与当前代码对照的最小骨架

```python
# src/langchain_agent.py
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate
from .langchain_models import create_chat_model
from .langchain_tools import build_langchain_tools
from .prompt import build_system_prompt


class LangChainAgent:
    def __init__(self, provider, api_key, model, base_url=None, skills_dir="./skills"):
        self.llm = create_chat_model(provider, api_key, model, base_url)
        self.tools = build_langchain_tools()
        system_prompt = build_system_prompt(skills_dir=skills_dir)

        prompt = ChatPromptTemplate.from_messages(
            [("system", system_prompt), ("human", "{input}"), ("placeholder", "{agent_scratchpad}")]
        )
        agent = create_tool_calling_agent(self.llm, self.tools, prompt)
        self.executor = AgentExecutor(agent=agent, tools=self.tools, verbose=False)

    def run(self, user_input: str, cli=None) -> str:
        result = self.executor.invoke({"input": user_input})
        return result.get("output", "")
```

```python
# src/langchain_tools.py
from langchain_core.tools import StructuredTool
from . import tools as legacy_tools


def build_langchain_tools():
    return [
        StructuredTool.from_function(legacy_tools.read),
        StructuredTool.from_function(legacy_tools.write),
        StructuredTool.from_function(legacy_tools.glob),
        StructuredTool.from_function(legacy_tools.grep),
        StructuredTool.from_function(legacy_tools.bash),
    ]
```

```python
# src/main.py (示意)
runtime = os.getenv("AGENT_RUNTIME", "legacy").lower()
if runtime == "langchain":
    from .langchain_agent import LangChainAgent as AgentImpl
else:
    from .agent import Agent as AgentImpl
agent = AgentImpl(...)
```

---

## 5. 依赖建议（先最小）

- `langchain>=0.3`
- `langchain-core>=0.3`
- `langchain-openai>=0.2`

说明：
- OpenRouter 和多数 OpenAI-compatible 接口可先通过 `langchain-openai` 的 `base_url` 复用。
- GLM 如果走 OpenAI-compatible endpoint，也可同样处理；若不兼容，再单独写 adapter。

---

## 6. 风险与规避

- 风险：工具调用参数名与现有 prompt 示例不一致导致误调。
  - 规避：沿用当前函数签名，并在 prompt 中仅展示真实参数名。
- 风险：框架升级导致 API 变动。
  - 规避：锁定次版本，先小步迁移。
- 风险：`bash` 工具安全边界不清晰。
  - 规避：增加命令白名单或二次确认（高风险命令）。

---

## 7. 建议执行顺序（按天）

1. 第 1 天：Phase 1 + 双轨运行（`legacy/langchain` 开关）
2. 第 2 天：Phase 2 + 测试完善
3. 第 3 天：Phase 3 + 日志对齐 + 回归验证

完成标准：
- 同一批输入，`langchain` 结果不低于 `legacy`
- 测试通过
- 可随时切回 `legacy`
