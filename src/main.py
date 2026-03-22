"""Agent 入口"""
import os
import sys

import dotenv

from .cli import CLI


def load_env():
    """加载环境变量"""
    dotenv.load_dotenv()


def get_provider() -> str:
    """获取模型提供者"""
    return os.getenv("MODEL_PROVIDER", "glm").lower()


def get_api_key(provider: str) -> str:
    """获取 API Key"""
    env_vars = {
        "glm": "GLM_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
        "openai": "OPENAI_API_KEY"
    }
    
    env_var = env_vars.get(provider, "GLM_API_KEY")
    api_key = os.getenv(env_var)
    
    if not api_key:
        print(f"错误: 未设置 {env_var} 环境变量")
        print(f"请在 .env 文件中设置:")
        print(f"  {env_var}=your_api_key_here")
        sys.exit(1)
    
    return api_key


def get_model_config(provider: str) -> tuple[str, str]:
    """获取模型配置 (model, base_url)"""
    configs = {
        "glm": ("glm-4-flash", None),
        "openrouter": (os.getenv("OPENROUTER_MODEL", "anthropic/claude-3-haiku"), None),
        "openai": (os.getenv("OPENAI_MODEL", "gpt-4"), None)
    }
    
    return configs.get(provider, ("glm-4-flash", None))


def get_runtime() -> str:
    """获取运行时实现：legacy 或 langchain"""
    runtime = os.getenv("AGENT_RUNTIME", "legacy").lower().strip()
    if runtime not in ("legacy", "langchain"):
        return "legacy"
    return runtime


def create_agent(runtime: str, provider: str, api_key: str, model: str, base_url: str):
    """根据 runtime 创建 Agent 实例"""
    if runtime == "langchain":
        from .langchain_agent import LangChainAgent
        return LangChainAgent(
            provider=provider,
            api_key=api_key,
            model=model,
            base_url=base_url
        )

    from .agent import Agent
    return Agent(
        provider=provider,
        api_key=api_key,
        model=model,
        base_url=base_url
    )


def main():
    """主函数"""
    load_env()
    
    provider = get_provider()
    api_key = get_api_key(provider)
    model, base_url = get_model_config(provider)
    runtime = get_runtime()
    
    cli = CLI()
    cli.print_welcome()
    print(f"[Runtime: {runtime}, Provider: {provider}, Model: {model}]\n")
    
    try:
        agent = create_agent(
            runtime=runtime,
            provider=provider,
            api_key=api_key,
            model=model,
            base_url=base_url
        )
    except Exception as e:
        cli.print_error(f"初始化 Agent 失败: {str(e)}")
        sys.exit(1)
    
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
