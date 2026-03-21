"""Agent 主循环 - Think → Action → Observe"""
import json
from typing import Any, Optional
import re
from .client import GLMClient, build_messages
from .logger import SessionLogger
from .prompt import build_system_prompt
from .skills import load_skill_content
from .tools import get_tool


class Agent:
    """Agent 主类"""
    
    def __init__(
        self,
        api_key: str,
        model: str = "glm-4-flash",
        skills_dir: str = "./skills",
        logs_dir: str = "./logs"
    ):
        self.client = GLMClient(api_key, model)
        self.system_prompt = build_system_prompt(skills_dir=skills_dir)
        self.skills_dir = skills_dir
        
        from .tools import build_tools_for_llm
        from .skills import load_skills
        
        tools = build_tools_for_llm()
        skills = load_skills(skills_dir)
        
        self.logger = SessionLogger(logs_dir)
        self.logger.start(model, [t["function"]["name"] for t in tools], [s["name"] for s in skills])
        if True:
            self.logger.log_system_prompt(self.system_prompt)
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
            
            for skill in skills:
                skill_name = skill.get("name")
                if skill_name:
                    content = load_skill_content(self.skills_dir, skill_name)
                    if content:
                        self.system_prompt += f"\n\n<!-- Skill: {skill_name} -->\n{content}"
            
            if not tools:
                break
            
            tool = tools[0]
            tool_name = tool.get("name")
            tool_params = tool.get("params", {})
            
            tool_instance = get_tool(tool_name)
            if not tool_instance:
                result = f"Error: 工具不存在: {tool_name}"
            else:
                try:
                    result = tool_instance.execute(**tool_params)
                except Exception as e:
                    result = f"Error: {str(e)}"
            
            self.logger.log_agent_result(f"工具 {tool_name} 执行结果: {result}")
            
            if cli:
                cli.print_action(tool_name, tool_params, result)
            
            messages.append({"role": "assistant", "content": content})
            messages.append({
                "role": "user",
                "content": f"工具执行结果:\n{result}\n\n请根据结果继续或完成你的任务。"
            })
            
            content, raw_response = self.client.chat(messages, stream=True)
            self.logger.log_llm_response(content)
            
            parsed = self._parse_response(content)
            
            if cli and parsed.get("think"):
                cli.print_think(parsed["think"])
        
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
        try:
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                return json.loads(json_match.group())
        except json.JSONDecodeError:
            pass
        
        return {
            "think": self._extract_tag(content, "think") or content[:200],
            "action": "解析响应",
            "response": content
        }
    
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
