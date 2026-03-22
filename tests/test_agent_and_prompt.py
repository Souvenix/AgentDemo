import json
import tempfile
import unittest
from pathlib import Path

from src.agent import Agent
from src.prompt import build_system_prompt


class AgentParseResponseTests(unittest.TestCase):
    def setUp(self):
        self.agent = Agent.__new__(Agent)

    def test_parse_plain_json(self):
        content = json.dumps(
            {
                "think": "分析任务",
                "action": "执行工具",
                "tools": [{"name": "read", "params": {"filePath": "a.txt"}}],
                "skills": [{"name": "pdf"}],
                "final_answer": True,
                "response": "完成"
            },
            ensure_ascii=False
        )
        parsed = self.agent._parse_response(content)
        self.assertEqual(parsed["think"], "分析任务")
        self.assertEqual(parsed["action"], "执行工具")
        self.assertEqual(parsed["response"], "完成")
        self.assertTrue(parsed["final_answer"])
        self.assertEqual(len(parsed["tools"]), 1)
        self.assertEqual(len(parsed["skills"]), 1)

    def test_parse_json_fenced_block(self):
        content = """
模型输出如下：
```json
{
  "think": "先读取文件",
  "action": "调用read",
  "tools": [{"name": "read", "params": {"filePath": "README.md"}}],
  "response": "处理中"
}
```
"""
        parsed = self.agent._parse_response(content)
        self.assertEqual(parsed["think"], "先读取文件")
        self.assertEqual(parsed["action"], "调用read")
        self.assertEqual(parsed["response"], "处理中")
        self.assertEqual(parsed["tools"][0]["name"], "read")

    def test_final_answer_string_false_is_false(self):
        content = '{"response":"ok","final_answer":"False"}'
        parsed = self.agent._parse_response(content)
        self.assertFalse(parsed["final_answer"])

    def test_invalid_json_fallback(self):
        content = "这是普通文本，不是JSON。"
        parsed = self.agent._parse_response(content)
        self.assertEqual(parsed["response"], content)
        self.assertEqual(parsed["action"], "解析响应")
        self.assertIsInstance(parsed["tools"], list)
        self.assertIsInstance(parsed["skills"], list)
        self.assertFalse(parsed["final_answer"])


class BuildSystemPromptTests(unittest.TestCase):
    def test_build_system_prompt_replaces_tools_and_skills(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            template = root / "system_prompt.md"
            template.write_text("Tools:\n${tools}\nSkills:\n${skills}\n", encoding="utf-8")

            skills_dir = root / "skills"
            skill_dir = skills_dir / "demo"
            skill_dir.mkdir(parents=True)
            (skill_dir / "SKILL.md").write_text(
                "---\nname: demo\ndescription: demo skill\n---\n\ncontent",
                encoding="utf-8"
            )

            prompt = build_system_prompt(str(template), str(skills_dir))
            self.assertIn('"name": "read"', prompt)
            self.assertIn('"name": "demo"', prompt)
            self.assertNotIn("${tools}", prompt)
            self.assertNotIn("${skills}", prompt)


if __name__ == "__main__":
    unittest.main()
