"""Skills 加载器"""
import re
from pathlib import Path
from typing import Optional


def load_skills(skills_dir: str = "./skills") -> list[dict]:
    """
    加载所有 Skills 的元数据
    
    Args:
        skills_dir: Skills 目录路径
    
    Returns:
        [{"name": "xxx", "description": "xxx"}, ...]
    """
    skills = []
    skills_path = Path(skills_dir)
    
    if not skills_path.exists():
        return skills
    
    for skill_dir in skills_path.iterdir():
        if not skill_dir.is_dir():
            continue
        
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue
        
        metadata = _parse_skill_metadata(skill_md)
        if metadata:
            skills.append(metadata)
    
    return skills


def load_skill_content(skill_dir: str, skill_name: str) -> Optional[str]:
    """
    加载单个 Skill 的完整内容
    
    Args:
        skill_dir: Skills 目录路径
        skill_name: Skill 名称
    
    Returns:
        Skill 完整内容或 None
    """
    skill_path = Path(skill_dir) / skill_name / "SKILL.md"
    
    if not skill_path.exists():
        return None
    
    try:
        with open(skill_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        content = _remove_front_matter(content)
        return content.strip()
    except Exception:
        return None


def _parse_skill_metadata(skill_md: Path) -> Optional[dict]:
    """解析 Skill 的 YAML front matter"""
    try:
        with open(skill_md, "r", encoding="utf-8") as f:
            content = f.read()
        
        front_matter_pattern = r"^---\n(.*?)\n---"
        match = re.match(front_matter_pattern, content, re.DOTALL)
        
        if not match:
            return None
        
        front_matter = match.group(1)
        
        name = None
        description = None
        
        for line in front_matter.split("\n"):
            line = line.strip()
            if line.startswith("name:"):
                name = line[5:].strip().strip('"\'')
            elif line.startswith("description:"):
                description = line[12:].strip().strip('"\'')
        
        if name and description:
            return {"name": name, "description": description}
        
        return None
    except Exception:
        return None


def _remove_front_matter(content: str) -> str:
    """移除 YAML front matter"""
    pattern = r"^---\n.*?\n---\n"
    return re.sub(pattern, "", content, count=1, flags=re.DOTALL)
