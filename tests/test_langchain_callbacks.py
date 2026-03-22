import unittest

from src.langchain_callbacks import OpenCodeCallbackHandler


class _FakeLogger:
    def __init__(self):
        self.agent_results = []
        self.llm_responses = []
        self.debug_messages = []

    def log_agent_result(self, content: str):
        self.agent_results.append(content)

    def log_llm_response(self, content: str):
        self.llm_responses.append(content)

    def log_debug(self, content: str):
        self.debug_messages.append(content)


class _FakeCLI:
    def __init__(self):
        self.actions = []

    def print_action(self, tool_name, params, result=None):
        self.actions.append((tool_name, params, result))


class _FakeGeneration:
    def __init__(self, text):
        self.text = text


class _FakeLLMResult:
    def __init__(self, generations):
        self.generations = generations


class LangChainCallbackTests(unittest.TestCase):
    def test_tool_events_and_cli(self):
        logger = _FakeLogger()
        cli = _FakeCLI()
        callback = OpenCodeCallbackHandler(logger=logger, cli=cli)

        callback.on_tool_start({"name": "read"}, '{"filePath":"a.txt"}')
        callback.on_tool_end("file content")

        self.assertEqual(len(logger.agent_results), 1)
        self.assertIn("工具 read 执行结果", logger.agent_results[0])
        self.assertEqual(len(cli.actions), 2)

    def test_llm_end_logs_response(self):
        logger = _FakeLogger()
        callback = OpenCodeCallbackHandler(logger=logger, cli=None)
        result = _FakeLLMResult(generations=[[_FakeGeneration("hello")], [_FakeGeneration("world")]])

        callback.on_llm_end(result)
        self.assertEqual(len(logger.llm_responses), 1)
        self.assertIn("hello", logger.llm_responses[0])
        self.assertIn("world", logger.llm_responses[0])

    def test_chain_error_logs_debug(self):
        logger = _FakeLogger()
        callback = OpenCodeCallbackHandler(logger=logger, cli=None)

        callback.on_chain_error(RuntimeError("boom"))
        self.assertEqual(len(logger.debug_messages), 1)
        self.assertIn("boom", logger.debug_messages[0])

    def test_chain_error_deduplicate(self):
        logger = _FakeLogger()
        callback = OpenCodeCallbackHandler(logger=logger, cli=None)

        callback.on_chain_error(RuntimeError("boom"))
        callback.on_chain_error(RuntimeError("boom"))
        self.assertEqual(len(logger.debug_messages), 1)


if __name__ == "__main__":
    unittest.main()
