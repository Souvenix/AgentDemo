"""LangChain 运行时 Agent"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

from pydantic import BaseModel, ValidationError

from .logger import SessionLogger
from .prompt import build_system_prompt
from .skills import load_skills
from .langchain_models import create_chat_model
from .langchain_tools import build_langchain_tools
from .langchain_callbacks import OpenCodeCallbackHandler


class AgentResponseSchema(BaseModel):
    """标准化的 Agent 输出结构"""

    think: str = ""
    action: str = ""
    response: str = ""
    final_answer: bool = False


class LangChainAgent:
    """基于 LangChain 的 Agent 实现，接口对齐 legacy Agent"""

    def __init__(
        self,
        provider: str = "glm",
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        skills_dir: str = "./skills",
        logs_dir: str = "./logs"
    ):
        self.provider = provider
        self.model = model or "default"
        self.system_prompt = build_system_prompt(skills_dir=skills_dir)
        self.tools = build_langchain_tools()
        self.llm = create_chat_model(provider, api_key or "", self.model, base_url)

        try:
            from langchain.agents import AgentExecutor, create_tool_calling_agent
            from langchain_core.messages import AIMessage, HumanMessage
            from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
        except ImportError as exc:
            raise RuntimeError(
                "LangChain 运行时需要安装依赖: langchain, langchain-core, langchain-openai"
            ) from exc

        self._AIMessage = AIMessage
        self._HumanMessage = HumanMessage
        self.chat_history: list[Any] = []

        safe_system_prompt = self._escape_template_braces(self.system_prompt)
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", safe_system_prompt),
                MessagesPlaceholder("chat_history"),
                ("human", "{input}"),
                MessagesPlaceholder("agent_scratchpad"),
            ]
        )

        agent = create_tool_calling_agent(self.llm, self.tools, prompt)
        self.executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=False,
            return_intermediate_steps=True,
            handle_parsing_errors=True,
        )

        skills = load_skills(skills_dir)
        self.logger = SessionLogger(logs_dir)
        self.logger.start(
            f"{provider}/{self.model} (langchain)",
            [tool.name for tool in self.tools],
            [s["name"] for s in skills],
        )

    def run(self, user_input: str, cli=None) -> str:
        """运行 Agent 处理用户输入"""
        self.logger.log_user(user_input)
        if cli:
            cli.print_user_input(user_input)

        result = self.executor.invoke(
            {
                "input": user_input,
                "chat_history": self.chat_history,
            },
            config={"callbacks": [OpenCodeCallbackHandler(self.logger, cli)]},
        )

        output = str(result.get("output", ""))
        # 兼容兜底：若回调链未产生日志，至少写入最终输出。
        if output:
            self.logger.log_llm_response(output)

        parsed = self._parse_response(output)
        final_answer = parsed.get("response", output)

        if cli:
            if parsed.get("think"):
                cli.print_think(parsed["think"])
            if parsed.get("action"):
                cli.print_action(parsed["action"], {}, None)
            if parsed.get("response"):
                cli.print_response(parsed["response"])
            if parsed.get("final_answer"):
                cli.print_final(final_answer)

        self.chat_history.append(self._HumanMessage(content=user_input))
        self.chat_history.append(self._AIMessage(content=final_answer))

        if parsed.get("final_answer"):
            self.logger.log_final_answer(final_answer)
        return final_answer

    def _parse_response(self, content: str) -> dict:
        """尽量从模型输出中提取 JSON 响应，失败则回退自然文本"""
        parsed_json = self._try_parse_json_object(content)
        if isinstance(parsed_json, dict):
            return self._normalize_response(parsed_json, content)
        return self._normalize_response({}, content)

    def _try_parse_json_object(self, content: str) -> Optional[dict]:
        text = content.strip()
        fenced_blocks = re.findall(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
        for block in fenced_blocks:
            obj = self._safe_json_loads(block.strip())
            if isinstance(obj, dict):
                return obj

        extracted = self._extract_json(text)
        if extracted:
            obj = self._safe_json_loads(extracted)
            if isinstance(obj, dict):
                return obj
        return None

    def _safe_json_loads(self, text: str) -> Optional[Any]:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None

    def _extract_json(self, text: str) -> Optional[str]:
        text = text.strip()
        if text.startswith("{") and text.endswith("}"):
            return text

        brace_count = 0
        start = -1
        for i, c in enumerate(text):
            if c == "{":
                if start == -1:
                    start = i
                brace_count += 1
            elif c == "}":
                brace_count -= 1
                if brace_count == 0 and start != -1:
                    return text[start : i + 1]
        return None

    def _normalize_response(self, data: dict, raw_content: str) -> dict:
        normalized_input = {
            "think": str(data.get("think", "")).strip(),
            "action": str(data.get("action", "")).strip(),
            "response": str(data.get("response", "")).strip(),
            "final_answer": self._as_bool(data.get("final_answer", False)),
        }

        try:
            structured = AgentResponseSchema.model_validate(normalized_input)
        except ValidationError:
            structured = AgentResponseSchema()

        if not structured.think:
            structured.think = raw_content[:200]
        if not structured.action:
            structured.action = "解析响应"
        if not structured.response:
            structured.response = raw_content

        return {
            "think": structured.think,
            "action": structured.action,
            "final_answer": structured.final_answer,
            "response": structured.response,
        }

    def _as_bool(self, value: Any) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value != 0
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "y"}:
                return True
            if normalized in {"false", "0", "no", "n", ""}:
                return False
        return bool(value)

    def close(self):
        """关闭资源（与 legacy 版本接口对齐）"""
        pass

    @staticmethod
    def _escape_template_braces(text: str) -> str:
        """转义模板花括号，避免被 ChatPromptTemplate 识别为变量。"""
        return text.replace("{", "{{").replace("}", "}}")
