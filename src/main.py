"""Agent 入口"""
import os
import sys
from pathlib import Path

import dotenv

from .agent import Agent
from .cli import CLI


def load_env():
    """加载环境变量"""
    dotenv.load_dotenv()


def get_api_key() -> str:
    """获取 API Key"""
    api_key = os.getenv("GLM_API_KEY")
    if not api_key:
        print("错误: 未设置 GLM_API_KEY 环境变量")
        print("请在 .env 文件中设置或导出环境变量:")
        print("  GLM_API_KEY=your_api_key_here")
        sys.exit(1)
    return api_key


def get_model() -> str:
    """获取模型名称"""
    return os.getenv("GLM_MODEL", "glm-4-flash")


def main():
    """主函数"""
    load_env()
    
    api_key = get_api_key()
    model = get_model()
    
    cli = CLI()
    cli.print_welcome()
    
    agent = Agent(api_key=api_key, model=model)
    
    try:
        while True:
            try:
                user_input = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            
            if not user_input:
                continue
            
            if user_input.lower() in ("exit", "quit", "q"):
                print("再见!")
                break
            
            try:
                agent.run(user_input, cli=cli)
            except Exception as e:
                cli.print_error(f"处理出错: {str(e)}")
    finally:
        agent.close()


if __name__ == "__main__":
    main()
