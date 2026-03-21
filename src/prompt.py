"""System Prompt 构建器"""
import json
from pathlib import Path
from typing import Optional

from .skills import load_skills
from .tools import build_tools_for_llm


def build_system_prompt(
    template_path: str = "./system_prompt.md",
    skills_dir: str = "./skills"
) -> str:
    """
    构建完整的 System Prompt
    
    Args:
        template_path: System prompt 模板路径
        skills_dir: Skills 目录路径
    
    Returns:
        填充了 ${tools} 和 ${skills} 的完整 prompt
    """
    template = _load_template(template_path)
    
    tools = build_tools_for_llm()
    skills = load_skills(skills_dir)
    
    tools_json = json.dumps(tools, indent=2, ensure_ascii=False)
    skills_json = json.dumps(skills, indent=2, ensure_ascii=False)
    
    prompt = template.replace("${tools}", tools_json)
    prompt = prompt.replace("${skills}", skills_json)
    
    return prompt


def _load_template(template_path: str) -> str:
    """加载 Prompt 模板"""
    path = Path(template_path)
    
    if not path.exists():
        return _get_default_prompt()
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return _get_default_prompt()


def _get_default_prompt() -> str:
    """默认 Prompt 模板"""
    return """## 身份定义

你是用户的智能助理Agent，核心使命是**尽最大努力完成用户的任务，原则是专注任务完成，保持透明沟通，不确定时主动询问。**。

## 工作循环

思考(Think) → 行动(Action) → 观察(Observation) → 循环或结束

**1. 思考 (THINK)**
- 分析用户需求的明确性和可行性
- 拆解任务为可执行的子步骤

**2. 行动 (ACT)**
- 从可用Tools中选择最合适的进行使用
- 生成精确的调用参数

**3. 观察 (OBSERVE)**
- 观察行动产生的所有结果
- 必须通过实际的结果评估行动是否达到预期效果

## 工具与技能

### Tools（基础能力）

${tools}

### Skills（专业能力）

${skills}

当你决定使用某个Skill时，再完整加载该Skill的全部文档

## 输出格式（严格JSON）

{
  "think": "string",
  "action": "string",
  "tools": [{"name": "string", "params": {}}],
  "skills": [{"name": "string"}],
  "final_answer": "string",
  "response": "string"
}
"""
