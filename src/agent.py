"""Agent 主循环 - Think → Action → Observe"""
import json
from typing import Any, Optional
import re
from .client import create_client, build_messages
from .logger import SessionLogger
from .prompt import build_system_prompt
from .skills import load_skill_content
from .tools import get_tool


class Agent:
    """Agent 主类"""
    
    def __init__(
        self,
        provider: str = "glm",
        api_key: str = None,
        model: str = None,
        base_url: str = None,
        skills_dir: str = "./skills",
        logs_dir: str = "./logs"
    ):
        self.client = create_client(provider, api_key, model, base_url)
        self.model = model or "default"
        self.system_prompt = build_system_prompt(skills_dir=skills_dir)
        self.skills_dir = skills_dir
        
        from .tools import build_tools_for_llm
        from .skills import load_skills
        
        tools = build_tools_for_llm()
        skills = load_skills(skills_dir)
        
        self.logger = SessionLogger(logs_dir)
        self.logger.start(f"{provider}/{self.model}", [t["function"]["name"] for t in tools], [s["name"] for s in skills])
        self.history: list[tuple[str, str]] = []
    
    def run(self, user_input: str, cli=None) -> str:
        """运行 Agent 处理用户输入"""
        self.logger.log_user(user_input)
        
        if cli:
            cli.print_user_input(user_input)
        
        messages = build_messages(self.system_prompt, self.history, user_input)
        
        content, raw_response = self.client.chat(messages, stream=True)
        
        self.logger.log_llm_response(content)
        
        if not content:
            self.logger.log_debug("self.client.chat, " + raw_response)
            return "抱歉，我无法生成有效响应。"
        
        parsed = self._parse_response(content)
        
        if cli:
            if parsed.get("think"):
                cli.print_think(parsed["think"])
            if parsed.get("action"):
                cli.print_action(parsed["action"], {}, None)
            if parsed.get("response"):
                cli.print_response(parsed["response"])
        
        while True:
            tools = parsed.get("tools", [])
            skills = parsed.get("skills", [])
            if tools == [] and skills == []:
                break

            tool_result = ""
            for tool in tools:
                tool_name = tool.get("name")
                tool_params = tool.get("params", {})
                
                tool_instance = get_tool(tool_name)
                if not tool_instance:
                    result = f"Error: 工具不存在: {tool_name}"
                else:
                    try:
                        result = tool_instance.execute(**tool_params)
                        tool_result += f"工具 {tool_name} 执行结果: {result}\n"
                        
                        if cli:
                            cli.print_action(tool_name, tool_params, result)
                    except Exception as e:
                        result = f"Error: {str(e)}"
            self.logger.log_agent_result(tool_result)

            skill_result = ""
            for skill in skills:
                skill_name = skill.get("name")
                if skill_name:
                    skill_content = load_skill_content(self.skills_dir, skill_name)
                    if skill_content:
                        skill_result += f"\n\n<!-- Skill: {skill_name} -->\n{skill_content}"
                        self.logger.log_skill(f"{skill_name} : {skill_result[:50]}...")

            tool_skill = ""
            if tool_result != "":
                tool_skill += f"工具执行结果:\n{tool_result}\n\n"
            if skill_result != "":
                tool_skill += f"Skill内容:\n{skill_result}\n\n"

            messages.append({"role": "assistant", "content": content})
            messages.append({
                "role": "user",
                "content": f"{tool_skill} 请根据结果继续或完成你的任务。"
            })
            
            content, raw_response = self.client.chat(messages, stream=True)
            self.logger.log_llm_response(content)
            
            parsed = self._parse_response(content)
            
            if cli and parsed.get("think"):
                if parsed.get("think"):
                    cli.print_think(parsed["think"])
                if parsed.get("action"):
                    cli.print_action(parsed["action"], {}, None)
                if parsed.get("response"):
                    cli.print_response(parsed["response"])
        
        final_answer = parsed.get("response", "")
        
        if parsed.get("final_answer"):
            self.logger.log_final_answer(final_answer)
            if cli:
                cli.print_final(final_answer)
        
        self.history.append((user_input, final_answer))
        
        return final_answer
    
    def _extract_json(self, text: str) -> Optional[str]:
        """提取 JSON 字符串"""
        text = text.strip()
        
        if text.startswith('{') and text.endswith('}'):
            return text
        
        brace_count = 0
        start = -1
        for i, c in enumerate(text):
            if c == '{':
                if start == -1:
                    start = i
                brace_count += 1
            elif c == '}':
                brace_count -= 1
                if brace_count == 0 and start != -1:
                    return text[start:i+1]
        
        return None
    
    def _parse_skills_from_content(self, content: str) -> list[str]:
        """从内容中解析 Skills"""
        skills = []
        try:
            json_str = self._extract_json(content)
            if json_str:
                data = json.loads(json_str)
                for skill in data.get("skills", []):
                    name = skill.get("name")
                    if name:
                        skills.append(name)
        except json.JSONDecodeError:
            pass
        return skills
    
    def _parse_response(self, content: str) -> dict:
        """解析 LLM 响应"""
        parsed_json = self._try_parse_json_object(content)
        if isinstance(parsed_json, dict):
            return self._normalize_response(parsed_json, content)

        return self._normalize_response({}, content)

    def _try_parse_json_object(self, content: str) -> Optional[dict]:
        """尝试从任意文本中提取 JSON 对象"""
        text = content.strip()

        # 1) 优先解析 fenced code block 中的 JSON
        fenced_blocks = re.findall(r"```(?:json)?\s*([\s\S]*?)\s*```", text, flags=re.IGNORECASE)
        for block in fenced_blocks:
            obj = self._safe_json_loads(block.strip())
            if isinstance(obj, dict):
                return obj

        # 2) 解析首个平衡花括号片段
        extracted = self._extract_json(text)
        if extracted:
            obj = self._safe_json_loads(extracted)
            if isinstance(obj, dict):
                return obj

        # 3) 扫描任意位置，尝试 raw_decode
        decoder = json.JSONDecoder()
        for i, ch in enumerate(text):
            if ch != "{":
                continue
            try:
                obj, _ = decoder.raw_decode(text[i:])
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                return obj

        return None

    def _safe_json_loads(self, text: str) -> Optional[Any]:
        """安全解析 JSON，失败返回 None"""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None

    def _normalize_response(self, data: dict, raw_content: str) -> dict:
        """统一响应结构，兜底缺失字段"""
        think = str(data.get("think", "")).strip()
        action = str(data.get("action", "")).strip()
        response = str(data.get("response", "")).strip()
        tools = data.get("tools", [])
        skills = data.get("skills", [])
        final_answer = self._as_bool(data.get("final_answer", False))

        if not think:
            think = self._extract_tag(raw_content, "think") or raw_content[:200]
        if not action:
            action = "解析响应"
        if not response:
            response = raw_content
        if not isinstance(tools, list):
            tools = []
        if not isinstance(skills, list):
            skills = []

        return {
            "think": think,
            "action": action,
            "tools": tools,
            "skills": skills,
            "final_answer": final_answer,
            "response": response
        }

    def _as_bool(self, value: Any) -> bool:
        """将 LLM 的多种布尔表达归一化为 bool"""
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
    
    def _extract_tag(self, content: str, tag: str) -> Optional[str]:
        """提取 JSON 标签内容"""
        pattern = rf'"{tag}"\s*:\s*"([^"\\]*(?:\\.[^"\\]*)*)"'
        match = re.search(pattern, content)
        if match:
            return match.group(1).replace('\\"', '"').replace('\\n', '\n')
        return None
    
    def close(self):
        """关闭 Agent"""
        self.client.close()
