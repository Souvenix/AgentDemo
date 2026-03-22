"""LangChain Tools 适配层"""
from __future__ import annotations


def build_langchain_tools():
    """将现有工具函数包装为 LangChain StructuredTool 列表"""
    try:
        from langchain_core.tools import StructuredTool
    except ImportError as exc:
        raise RuntimeError(
            "LangChain 运行时需要安装依赖: langchain, langchain-core, langchain-openai"
        ) from exc

    from . import tools as legacy_tools

    return [
        StructuredTool.from_function(
            func=legacy_tools.read,
            name="read",
            description=legacy_tools.TOOL_METADATA["read"]["description"],
        ),
        StructuredTool.from_function(
            func=legacy_tools.write,
            name="write",
            description=legacy_tools.TOOL_METADATA["write"]["description"],
        ),
        StructuredTool.from_function(
            func=legacy_tools.glob,
            name="glob",
            description=legacy_tools.TOOL_METADATA["glob"]["description"],
        ),
        StructuredTool.from_function(
            func=legacy_tools.grep,
            name="grep",
            description=legacy_tools.TOOL_METADATA["grep"]["description"],
        ),
        StructuredTool.from_function(
            func=legacy_tools.bash,
            name="bash",
            description=legacy_tools.TOOL_METADATA["bash"]["description"],
        ),
    ]
