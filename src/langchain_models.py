"""LangChain 模型工厂"""
from __future__ import annotations

from typing import Optional


def create_chat_model(
    provider: str,
    api_key: str,
    model: str,
    base_url: Optional[str] = None
):
    """
    创建 LangChain ChatModel。

    说明：
    - 统一使用 OpenAI-compatible 接口，减少多 provider 适配复杂度。
    - 仅在运行时为 langchain 模式时导入 langchain_openai。
    """
    try:
        from langchain_openai import ChatOpenAI
    except ImportError as exc:
        raise RuntimeError(
            "LangChain 运行时需要安装依赖: langchain, langchain-core, langchain-openai"
        ) from exc

    normalized = (provider or "").lower()

    default_base_urls = {
        "glm": "https://open.bigmodel.cn/api/paas/v4",
        "openrouter": "https://openrouter.ai/api/v1",
        "openai": "https://api.openai.com/v1",
    }
    resolved_base_url = base_url or default_base_urls.get(normalized, default_base_urls["openai"])

    kwargs = {
        "model": model,
        "api_key": api_key,
        "base_url": resolved_base_url,
        "temperature": 0,
    }

    # OpenRouter 推荐携带来源标识，便于平台侧追踪。
    if normalized == "openrouter":
        kwargs["default_headers"] = {
            "HTTP-Referer": "https://github.com/opencode-agent",
            "X-Title": "OpenCode Agent",
        }

    return ChatOpenAI(**kwargs)
