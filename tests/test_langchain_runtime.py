import os
import sys
import types
import unittest
from unittest.mock import patch

from src.langchain_agent import LangChainAgent
from src.main import create_agent, get_runtime


class RuntimeSwitchTests(unittest.TestCase):
    def test_get_runtime_default_is_legacy(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_runtime(), "legacy")

    def test_get_runtime_invalid_fallback(self):
        with patch.dict(os.environ, {"AGENT_RUNTIME": "unknown"}, clear=True):
            self.assertEqual(get_runtime(), "legacy")

    def test_get_runtime_langchain(self):
        with patch.dict(os.environ, {"AGENT_RUNTIME": "langchain"}, clear=True):
            self.assertEqual(get_runtime(), "langchain")

    def test_create_agent_legacy_branch(self):
        fake_module = types.ModuleType("src.agent")

        class FakeAgent:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        fake_module.Agent = FakeAgent

        with patch.dict(sys.modules, {"src.agent": fake_module}):
            agent = create_agent(
                runtime="legacy",
                provider="openai",
                api_key="test-key",
                model="gpt-4",
                base_url="https://api.openai.com/v1",
            )
            self.assertIsInstance(agent, FakeAgent)
            self.assertEqual(agent.kwargs["provider"], "openai")

    def test_create_agent_langchain_branch(self):
        fake_module = types.ModuleType("src.langchain_agent")

        class FakeLangChainAgent:
            def __init__(self, **kwargs):
                self.kwargs = kwargs

        fake_module.LangChainAgent = FakeLangChainAgent

        with patch.dict(sys.modules, {"src.langchain_agent": fake_module}):
            agent = create_agent(
                runtime="langchain",
                provider="openrouter",
                api_key="test-key",
                model="demo-model",
                base_url="https://openrouter.ai/api/v1",
            )
            self.assertIsInstance(agent, FakeLangChainAgent)
            self.assertEqual(agent.kwargs["provider"], "openrouter")


class LangChainStructuredResponseTests(unittest.TestCase):
    def setUp(self):
        self.agent = LangChainAgent.__new__(LangChainAgent)

    def test_normalize_response_schema_boolean(self):
        payload = {"think": "t", "action": "a", "response": "r", "final_answer": "true"}
        parsed = self.agent._normalize_response(payload, raw_content="raw")
        self.assertEqual(parsed["think"], "t")
        self.assertEqual(parsed["action"], "a")
        self.assertEqual(parsed["response"], "r")
        self.assertTrue(parsed["final_answer"])

    def test_normalize_response_fallback_fields(self):
        payload = {"final_answer": "False"}
        parsed = self.agent._normalize_response(payload, raw_content="hello world")
        self.assertEqual(parsed["action"], "解析响应")
        self.assertEqual(parsed["response"], "hello world")
        self.assertFalse(parsed["final_answer"])
        self.assertTrue(parsed["think"].startswith("hello"))

    def test_escape_template_braces(self):
        raw = '{"type":"function","name":"read"}'
        escaped = self.agent._escape_template_braces(raw)
        self.assertEqual(escaped, '{{"type":"function","name":"read"}}')


if __name__ == "__main__":
    unittest.main()
