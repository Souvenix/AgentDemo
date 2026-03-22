"""Tools 装饰器实现 - 通过装饰器方式注册工具"""
import fnmatch
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Callable, get_type_hints, Optional


TOOL_METADATA = {
    "read": {
        "description": "读取文件内容。用于查看文件内容。",
        "parameters": {
            "filePath": {"type": "string", "description": "文件路径，必须是有效的文件路径"},
            "limit": {"type": "integer", "description": "最多读取的行数（可选）"},
            "offset": {"type": "integer", "description": "从第几行开始读取，从0计数（可选）"}
        },
        "required": ["filePath"]
    },
    "write": {
        "description": "写入文件或创建新文件。如果文件存在则覆盖。",
        "parameters": {
            "filePath": {"type": "string", "description": "目标文件路径"},
            "content": {"type": "string", "description": "要写入的文本内容"}
        },
        "required": ["filePath", "content"]
    },
    "glob": {
        "description": "按模式搜索文件。返回匹配的文件路径列表。",
        "parameters": {
            "pattern": {"type": "string", "description": "文件匹配模式，如 *.py, *.md, **/*.txt"},
            "path": {"type": "string", "description": "搜索的起始目录（可选，默认为当前目录）"}
        },
        "required": ["pattern"]
    },
    "grep": {
        "description": "在文件中搜索匹配的内容。返回文件名、行号和匹配行。",
        "parameters": {
            "pattern": {"type": "string", "description": "正则表达式搜索模式"},
            "path": {"type": "string", "description": "搜索的起始目录（可选，默认为当前目录）"},
            "include": {"type": "string", "description": "文件过滤模式，如 *.py, *.md（可选）"}
        },
        "required": ["pattern"]
    },
    "bash": {
        "description": "执行终端命令。返回命令的输出。",
        "parameters": {
            "command": {"type": "string", "description": "要执行的命令"},
            "workdir": {"type": "string", "description": "命令执行的工作目录（可选）"},
            "timeout": {"type": "integer", "description": "超时时间（毫秒），默认120000（可选）"}
        },
        "required": ["command"]
    }
}


class Tool:
    """工具定义"""
    def __init__(self, name: str, description: str, func: Callable):
        self.name = name
        self.description = description
        self.func = func

    def execute(self, **params) -> str:
        """执行工具"""
        return self.func(**params)


_TOOLS_REGISTRY: dict[str, Tool] = {}


def tool(name: str, description: str) -> Callable:
    """工具装饰器"""
    def decorator(func: Callable) -> Callable:
        _TOOLS_REGISTRY[name] = Tool(name, description, func)
        return func
    return decorator


def get_tool(name: str) -> Optional[Tool]:
    """根据名称获取工具"""
    return _TOOLS_REGISTRY.get(name)


def get_all_tools_metadata() -> dict[str, dict]:
    """获取所有工具的元数据"""
    return TOOL_METADATA.copy()


def build_tools_for_llm() -> list[dict]:
    """构建符合 OpenAI Function Calling 格式的工具列表"""
    """从 TOOL_METADATA 自动组装"""
    result = []
    for name, metadata in TOOL_METADATA.items():
        tool_def = {
            "type": "function",
            "function": {
                "name": name,
                "description": metadata["description"],
                "parameters": {
                    "type": "object",
                    "properties": metadata["parameters"],
                    "required": metadata.get("required", [])
                }
            }
        }
        result.append(tool_def)
    return result


# ==================== 基础工具实现 ====================

@tool(name="read", description="读取文件内容")
def read(filePath: str, limit: Optional[int] = None, offset: Optional[int] = None) -> str:
    """读取文件"""
    try:
        path = Path(filePath)
        if not path.exists():
            return f"Error: 文件不存在: {filePath}"
        
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        
        total_lines = len(lines)
        
        if offset is not None:
            lines = lines[offset:]
        
        if limit is not None:
            lines = lines[:limit]
        
        content = "".join(lines)
        
        if offset is not None or limit is not None:
            return f"(共 {total_lines} 行，显示第 {offset or 1} - {min((offset or 0) + limit or total_lines, total_lines)} 行)\n{content}"
        
        return content
    except Exception as e:
        return f"Error: {str(e)}"


@tool(name="write", description="写入文件")
def write(filePath: str, content: str) -> str:
    """写入文件"""
    try:
        path = Path(filePath)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        
        return f"Success: wrote to file: {filePath}"
    except Exception as e:
        return f"Error: {str(e)}"


@tool(name="glob", description="文件搜索")
def glob(pattern: str, path: str = ".") -> str:
    """文件搜索"""
    try:
        matches = []
        search_path = Path(path).resolve()
        
        for root, dirs, files in os.walk(search_path):
            for filename in files:
                if fnmatch.fnmatch(filename, pattern):
                    rel_path = os.path.relpath(os.path.join(root, filename), search_path)
                    matches.append(rel_path)
        
        if not matches:
            return f"No files found matching: {pattern}"
        
        return json.dumps(matches, indent=2, ensure_ascii=False)
    except Exception as e:
        return f"Error: {str(e)}"


@tool(name="grep", description="内容搜索")
def grep(pattern: str, path: str = ".", include: Optional[str] = None) -> str:
    """内容搜索"""
    try:
        matches = []
        search_path = Path(path).resolve()
        
        import re
        regex = re.compile(pattern)
        
        for root, dirs, files in os.walk(search_path):
            for filename in files:
                if include and not fnmatch.fnmatch(filename, include):
                    continue
                
                filepath = os.path.join(root, filename)
                try:
                    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                        for lineno, line in enumerate(f, 1):
                            if regex.search(line):
                                rel_path = os.path.relpath(filepath, search_path)
                                matches.append({
                                    "file": rel_path,
                                    "line": lineno,
                                    "content": line.rstrip()
                                })
                except Exception:
                    continue
        
        if not matches:
            return f"No matches found for: {pattern}"
        
        return json.dumps(matches, indent=2, ensure_ascii=False)
    except Exception as e:
        return f"Error: {str(e)}"


@tool(name="bash", description="执行命令")
def bash(command: str, workdir: Optional[str] = None, timeout: int = 120000) -> str:
    """执行命令（Windows 系统自动转换 Linux 命令）"""
    import platform
    
    cmd = command.strip()
    
    # Windows 系统转换 Linux 命令
    if platform.system() == "Windows":
        # 简单命令转换
        conversions = {
            "ls": "dir",
            "pwd": "cd",
            "clear": "cls",
            "whoami": "whoami",
        }
        
        # 复杂命令转换
        if cmd.startswith("ls "):
            cmd = "dir " + cmd[3:]
        elif cmd.startswith("ls -la"):
            cmd = "dir /a"
        elif cmd.startswith("ls -l"):
            cmd = "dir"
        elif cmd == "ls":
            cmd = "dir"
        elif cmd.startswith("cat "):
            cmd = "type " + cmd[4:]
        elif cmd == "cat":
            cmd = "type"
        elif cmd.startswith("rm "):
            cmd = "del " + cmd[3:]
        elif cmd.startswith("rm -rf "):
            cmd = "rmdir /s /q " + cmd[7:]
        elif cmd == "rm -rf":
            cmd = "rmdir /s /q"
        elif cmd.startswith("mkdir "):
            cmd = "mkdir " + cmd[6:]
        elif cmd.startswith("touch "):
            cmd = 'echo. > ' + cmd[6:]
        elif cmd.startswith("cp "):
            parts = cmd[3:].split(" ", 1)
            if len(parts) == 2:
                cmd = f"copy {parts[0]} {parts[1]}"
        elif cmd.startswith("mv "):
            parts = cmd[3:].split(" ", 1)
            if len(parts) == 2:
                cmd = f"move {parts[0]} {parts[1]}"
        elif cmd.startswith("echo "):
            cmd = "echo " + cmd[5:]
        elif " | grep " in cmd:
            cmd = cmd.replace(" | grep ", " | findstr ")
        elif " | wc " in cmd:
            cmd = cmd.replace(" | wc", "")
        elif " > " in cmd:
            cmd = cmd.replace(" > ", " > ")
        elif " >> " in cmd:
            cmd = cmd.replace(" >> ", " >> ")
        elif cmd.startswith("which "):
            cmd = "where " + cmd[6:]
        elif cmd.startswith("find "):
            cmd = cmd.replace("find ", "dir /s /b ")
        elif cmd.startswith("head "):
            parts = cmd.split()
            if len(parts) == 2:
                cmd = f"more +0 {parts[1]} | more +0"
            elif len(parts) == 3:
                cmd = f"powershell Get-Content {parts[2]} | Select -First {parts[1]}"
        elif cmd.startswith("tail "):
            parts = cmd.split()
            if len(parts) == 2:
                cmd = f"powershell Get-Content {parts[1]} -Tail 10"
        elif cmd.startswith("wc -l"):
            cmd = cmd.replace("wc -l", "(Get-Content").replace("$", ")").strip()
        elif cmd.startswith("chmod "):
            cmd = "echo chmod not available on Windows"
        elif cmd.startswith("chown "):
            cmd = "echo chown not available on Windows"
        elif cmd.startswith("ln -s "):
            cmd = "echo Use mklink instead of ln -s on Windows"
        elif cmd.startswith("uname"):
            cmd = "ver"
        elif cmd.startswith("df -h"):
            cmd = "wmic logicaldisk get size,freespace,caption"
        elif cmd.startswith("free -m"):
            cmd = "systeminfo | findstr /B /C:\"Total Physical Memory\""
        elif cmd.startswith("ps aux"):
            cmd = "tasklist"
        elif cmd.startswith("kill "):
            parts = cmd.split()
            if len(parts) == 2:
                cmd = f"taskkill /PID {parts[1]}"
        elif cmd.startswith("zip "):
            cmd = cmd.replace("zip ", "powershell Compress-Archive ")
        elif cmd.startswith("unzip "):
            cmd = cmd.replace("unzip ", "powershell Expand-Archive ")
        elif cmd.startswith("curl "):
            cmd = cmd.replace("curl ", "curl.exe ")
        elif cmd.startswith("wget "):
            cmd = cmd.replace("wget ", "curl.exe -O ")
        elif cmd.startswith("sed "):
            cmd = cmd.replace("sed ", "powershell -Command ")
        elif cmd.startswith("awk "):
            cmd = cmd.replace("awk ", "powershell -Command ")
        elif cmd.startswith("sort "):
            cmd = cmd.replace("sort ", "sort ")
        elif cmd.startswith("uniq "):
            cmd = cmd.replace("uniq ", "")
        elif cmd.startswith("cut -d"):
            cmd = "for /f " + cmd.replace("cut -d", "")
    
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=workdir,
            capture_output=True,
            timeout=timeout,
            encoding='utf-8',
            errors='replace'
        )
        
        output = []
        if result.stdout:
            output.append(f"[STDOUT]\n{result.stdout}")
        if result.stderr:
            output.append(f"[STDERR]\n{result.stderr}")
        if result.returncode != 0:
            output.append(f"[EXIT CODE] {result.returncode}")
        
        return "\n".join(output) if output else "(no output)"
    except subprocess.TimeoutExpired:
        return f"Error: 命令执行超时 ({timeout}ms)"
    except Exception as e:
        return f"Error: {str(e)}"
