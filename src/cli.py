"""CLI 交互界面"""
import sys
from typing import Optional

from rich.console import Console
from rich.panel import Panel


class CLI:
    """CLI 交互界面"""
    
    def __init__(self):
        self.console = Console(stderr=sys.stdout)

    def print_user_input(self, text: str):
        """打印用户输入"""
        self.console.print(f"\n[bold cyan]你:[/bold cyan] {text}")

    def print_think(self, text: str):
        """打印思考过程"""
        self.console.print(f"\n[bold yellow]思考:[/bold yellow] {text}")

    def print_action(self, tool_name: str, params: dict, result: Optional[str] = None):
        """打印行动信息"""
        self.console.print(f"\n[bold blue]行动:[/bold blue] 执行 [green]{tool_name}[/green]")
        for key, value in params.items():
            self.console.print(f"    {key}: {value[:50]}")
        if result:
            self.console.print(f"  执行结果→ {result[:50]}...")
    def print_response(self, text: str):
        """打印模型回复"""
        self.console.print(f"\n[bold green]回复:[/bold green] {text}")

    def print_final(self, text: str):
        """打印最终回复"""
        self.console.print(f"\n[bold green]最终回复:[/bold green] {text}")

    def print_error(self, text: str):
        """打印错误信息"""
        self.console.print(f"[bold red]错误:[/bold red] {text}")

    def print_welcome(self):
        """打印欢迎信息"""
        self.console.print(Panel(
            "[bold]OpenCode Agent[/bold]\n\n"
            "输入你的问题，开始对话。\n输入 [bold]exit[/bold] 或 [bold]quit[/bold] 退出。",
            title="Welcome",
            border_style="blue"
        ))


class StreamingPanel:
    """流式面板（保留备用）"""
    
    def __init__(self, console: Console, initial_text: str, color: str):
        self.console = console
        self.text = initial_text
        self.color = color
        self._live: Optional[object] = None
    
    def update(self, new_text: str):
        self.text = new_text
    
    def start(self):
        pass
    
    def stop(self):
        if self._live:
            self._live = None
