"""GLM API 客户端"""
import json
from typing import Any, AsyncIterator, Optional

import httpx


class GLMClient:
    """GLM API 客户端"""
    
    def __init__(
        self,
        api_key: str,
        model: str = "glm-4-flash",
        base_url: str = "https://open.bigmodel.cn/api/paas/v4"
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.client = httpx.Client(timeout=120.0)
    
    def chat(
        self,
        messages: list[dict[str, str]],
        stream: bool = True
    ) -> tuple[str, str]:
        """
        调用 GLM API
        
        Args:
            messages: 消息列表 [{"role": "user", "content": "..."}]
            stream: 是否使用流式输出
        
        Returns:
            (完整响应文本, 原始响应)
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream
        }
        
        url = f"{self.base_url}/chat/completions"
        
        try:
            if stream:
                return self._stream_request(url, headers, payload)
            else:
                return self._sync_request(url, headers, payload)
        except Exception as e:
            return "", f"Error: {str(e)}"
    
    def _stream_request(
        self,
        url: str,
        headers: dict,
        payload: dict
    ) -> tuple[str, str]:
        """流式请求"""
        full_content = []
        raw_lines = []
        
        response = self.client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        
        for line in response.iter_lines():
            if line:
                line_str = line.decode('utf-8') if isinstance(line, bytes) else line
                raw_lines.append(line_str)
                line_str = line_str.strip()
                

                if line_str.startswith("data: "):
                    line_str = line_str[6:]
                    
                    if line_str == "[DONE]":
                        break
                    
                    try:
                        data = json.loads(line_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            full_content.append(content)
                    except json.JSONDecodeError:
                        continue
        raw_response = "\n".join(raw_lines)
        return "".join(full_content), raw_response
    
    def _sync_request(
        self,
        url: str,
        headers: dict,
        payload: dict
    ) -> tuple[str, str]:
        """同步请求"""
        response = self.client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content, json.dumps(data, ensure_ascii=False)
    
    def close(self):
        """关闭客户端"""
        self.client.close()


def build_messages(
    system_prompt: str,
    history: list[tuple[str, str]],
    user_input: str
) -> list[dict[str, str]]:
    """构建消息列表"""
    messages = [{"role": "system", "content": system_prompt}]
    
    for user_msg, assistant_msg in history:
        messages.append({"role": "user", "content": user_msg})
        messages.append({"role": "assistant", "content": assistant_msg})
    
    messages.append({"role": "user", "content": user_input})
    
    return messages