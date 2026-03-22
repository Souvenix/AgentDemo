"""模型客户端 - 支持多种 API 提供者"""
import json
from abc import ABC, abstractmethod
from typing import Optional

import httpx


class BaseModelClient(ABC):
    """模型客户端基类"""
    
    @abstractmethod
    def chat(self, messages: list[dict], stream: bool = True) -> tuple[str, str]:
        """调用模型 API"""
        pass
    
    def stream_request(self, url: str, headers: dict, payload: dict) -> tuple[str, str]:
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

    def close(self):
        """关闭客户端"""
        pass


class GLMClient(BaseModelClient):
    """智谱 GLM API 客户端"""
    
    DEFAULT_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
    DEFAULT_MODEL = "glm-4-flash"
    
    def __init__(
        self,
        api_key: str,
        model: str = None,
        base_url: str = None
    ):
        self.api_key = api_key
        self.model = model or self.DEFAULT_MODEL
        self.base_url = base_url or self.DEFAULT_BASE_URL
        self.client = httpx.Client(timeout=120.0)
    
    def chat(self, messages: list[dict], stream: bool = True) -> tuple[str, str]:
        """调用 GLM API"""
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
                return self.stream_request(url, headers, payload)
            else:
                return self._sync_request(url, headers, payload)
        except Exception as e:
            return "", f"Error: {str(e)}"
    
    # def _stream_request(self, url: str, headers: dict, payload: dict) -> tuple[str, str]:
    #     """流式请求"""
    #     full_content = []
    #     raw_lines = []
        
    #     response = self.client.post(url, json=payload, headers=headers)
    #     response.raise_for_status()
        
    #     for line in response.iter_lines():
    #         if line:
    #             line_str = line.decode('utf-8') if isinstance(line, bytes) else line
    #             raw_lines.append(line_str)
    #             line_str = line_str.strip()
                
    #             if line_str.startswith("data: "):
    #                 line_str = line_str[6:]
                    
    #                 if line_str == "[DONE]":
    #                     break
                    
    #                 try:
    #                     data = json.loads(line_str)
    #                     delta = data.get("choices", [{}])[0].get("delta", {})
    #                     content = delta.get("content", "")
    #                     if content:
    #                         full_content.append(content)
    #                 except json.JSONDecodeError:
    #                     continue
        
    #     raw_response = "\n".join(raw_lines)
    #     return "".join(full_content), raw_response
    
    def _sync_request(self, url: str, headers: dict, payload: dict) -> tuple[str, str]:
        """同步请求"""
        response = self.client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content, json.dumps(data, ensure_ascii=False)
    
    def close(self):
        """关闭客户端"""
        self.client.close()


class OpenRouterClient(BaseModelClient):
    """OpenRouter API 客户端"""
    
    DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
    DEFAULT_MODEL = "anthropic/claude-3-haiku"
    
    def __init__(
        self,
        api_key: str,
        model: str = None,
        base_url: str = None
    ):
        self.api_key = api_key
        self.model = model or self.DEFAULT_MODEL
        self.base_url = base_url or self.DEFAULT_BASE_URL
        self.client = httpx.Client(timeout=120.0)
    
    def chat(self, messages: list[dict], stream: bool = True) -> tuple[str, str]:
        """调用 OpenRouter API"""
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/opencode-agent",
            "X-Title": "OpenCode Agent"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream
        }
        
        url = f"{self.base_url}/chat/completions"
        
        try:
            if stream:
                return self.stream_request(url, headers, payload)
            else:
                return self._sync_request(url, headers, payload)
        except Exception as e:
            return "", f"Error: {str(e)}"
    
    # def _stream_request(self, url: str, headers: dict, payload: dict) -> tuple[str, str]:
    #     """流式请求"""
    #     full_content = []
    #     raw_lines = []
        
    #     response = self.client.post(url, json=payload, headers=headers)
    #     response.raise_for_status()
        
    #     for line in response.iter_lines():
    #         if line:
    #             line_str = line.decode('utf-8') if isinstance(line, bytes) else line
    #             raw_lines.append(line_str)
    #             line_str = line_str.strip()
                
    #             if line_str.startswith("data: "):
    #                 line_str = line_str[6:]
                    
    #                 if line_str == "[DONE]":
    #                     break
                    
    #                 try:
    #                     data = json.loads(line_str)
    #                     delta = data.get("choices", [{}])[0].get("delta", {})
    #                     content = delta.get("content", "")
    #                     if content:
    #                         full_content.append(content)
    #                 except json.JSONDecodeError:
    #                     continue
        
    #     raw_response = "\n".join(raw_lines)
    #     return "".join(full_content), raw_response
    
    def _sync_request(self, url: str, headers: dict, payload: dict) -> tuple[str, str]:
        """同步请求"""
        response = self.client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content, json.dumps(data, ensure_ascii=False)
    
    def close(self):
        """关闭客户端"""
        self.client.close()


class OpenAICompatibleClient(BaseModelClient):
    """OpenAI 兼容接口客户端"""
    
    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4",
        base_url: str = "https://api.openai.com/v1"
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.client = httpx.Client(timeout=120.0)
    
    def chat(self, messages: list[dict], stream: bool = True) -> tuple[str, str]:
        """调用 OpenAI 兼容 API"""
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
    
    def _stream_request(self, url: str, headers: dict, payload: dict) -> tuple[str, str]:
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
    
    def _sync_request(self, url: str, headers: dict, payload: dict) -> tuple[str, str]:
        """同步请求"""
        response = self.client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        
        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return content, json.dumps(data, ensure_ascii=False)
    
    def close(self):
        """关闭客户端"""
        self.client.close()


def create_client(provider: str, api_key: str, model: str = None, base_url: str = None) -> BaseModelClient:
    """
    创建模型客户端
    
    Args:
        provider: 提供者名称 ("glm", "openrouter", "openai")
        api_key: API 密钥
        model: 模型名称（可选）
        base_url: API 端点（可选）
    
    Returns:
        模型客户端实例
    """
    providers = {
        "glm": GLMClient,
        "openrouter": OpenRouterClient,
        "openai": OpenAICompatibleClient
    }
    
    client_class = providers.get(provider.lower())
    if not client_class:
        raise ValueError(f"Unknown provider: {provider}. Available: {list(providers.keys())}")
    
    return client_class(api_key=api_key, model=model, base_url=base_url)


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
