"""会话日志系统"""
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional


class SessionLogger:
    """会话日志记录器"""
    
    def __init__(self, logs_dir: str = "./logs"):
        self.session_id = str(uuid.uuid4())[:8]
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.log_file = self.logs_dir / f"{self.session_id}.txt"
        self._started = False
    
    def start(self, model: str, tools: list, skills: list):
        """开始会话日志"""
        self._started = True
        header = f"""============================================================
Session: {self.session_id}
Started: {datetime.now().isoformat()}
Model: {model}
Tools: {json.dumps(tools)}
Skills: {json.dumps(skills)}
============================================================
"""
        self._write(header)
    
    def log_system_prompt(self, content: str):
        """记录用户输入"""
        self._write(f"\n[SystemPrompt]\n{content}")

    def log_user(self, content: str):
        """记录用户输入"""
        self._write(f"\n[USER]\n{content}")
    def log_skill(self, content: str):
        """记录skill"""
        self._write(f"\n[SKILL] {content}\n")
    
    def log_llm_response(self, response: str):
        """记录 LLM 原始响应"""
        self._write(f"\n[LLM原始响应]\n{response}")
    
    def log_agent_result(self, result: str):
        """记录 Agent 执行结果"""
        self._write(f"\n[Agent]\n{result}")
    
    def log_final_answer(self, response: str):
        """记录最终回复"""
        self._write(f"\n[FINAL]\n{response}")
    def log_debug(self, content: str):
        """记录skill"""
        self._write(f"\n[DEBUG] {content}\n")
    
    def _write(self, content: str):
        """写入日志文件"""
        if not self._started:
            return
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(content)
    
    @property
    def session_id_str(self) -> str:
        return self.session_id
