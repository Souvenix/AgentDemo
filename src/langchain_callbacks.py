"""LangChain 回调：将执行过程对齐到现有日志体系"""
from __future__ import annotations

from typing import Any

try:
    from langchain_core.callbacks import BaseCallbackHandler
except ImportError:
    class BaseCallbackHandler:  # type: ignore[override]
        """在未安装 langchain_core 时的占位基类"""
        pass


class OpenCodeCallbackHandler(BaseCallbackHandler):
    """将 LangChain 事件写入 SessionLogger，并复用现有 CLI 输出风格"""

    def __init__(self, logger, cli=None):
        self.logger = logger
        self.cli = cli
        self._tool_stack: list[str] = []
        self._last_error_message: str = ""

    def on_tool_start(self, serialized: dict[str, Any], input_str: str, **kwargs):
        tool_name = str(serialized.get("name", "unknown"))
        self._tool_stack.append(tool_name)
        if self.cli:
            self.cli.print_action(tool_name, {"input": input_str}, None)

    def on_tool_end(self, output: str, **kwargs):
        tool_name = self._tool_stack.pop() if self._tool_stack else "unknown"
        self.logger.log_agent_result(f"工具 {tool_name} 执行结果: {output}")
        if self.cli:
            self.cli.print_action(tool_name, {"input": "(from callback)"}, str(output))

    def on_llm_end(self, response, **kwargs):
        texts = []
        for generation_group in getattr(response, "generations", []):
            for generation in generation_group:
                text = getattr(generation, "text", "")
                if text:
                    texts.append(text)
        if texts:
            self.logger.log_llm_response("\n".join(texts))

    def on_chain_error(self, error: BaseException, **kwargs):
        message = f"LangChain chain error ({error.__class__.__name__}): {error}"
        if message == self._last_error_message:
            return
        self._last_error_message = message
        self.logger.log_debug(message)
