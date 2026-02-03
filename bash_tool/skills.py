"""Skill parser for loading skill packages."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class SkillMetadata:
    """Metadata parsed from SKILL.md frontmatter."""

    name: str
    description: str
    version: str | None = None
    author: str | None = None
    tags: list[str] | None = None


@dataclass
class SkillPackage:
    """A loaded skill package."""

    metadata: SkillMetadata
    instructions: str
    scripts_dir: Path | None
    files: dict[str, str]


def parse_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter from markdown content.

    Args:
        content: The markdown content with optional frontmatter.

    Returns:
        Tuple of (frontmatter dict, body content).
    """
    # Check for YAML frontmatter (--- at start)
    pattern = r"^---\s*\n(.*?)\n---\s*\n(.*)$"
    match = re.match(pattern, content, re.DOTALL)

    if not match:
        return {}, content

    frontmatter_text = match.group(1)
    body = match.group(2)

    # Simple YAML-like parsing (key: value)
    frontmatter: dict[str, Any] = {}
    current_key: str | None = None
    current_list: list[str] = []

    for line in frontmatter_text.split("\n"):
        line = line.rstrip()
        if not line:
            continue

        # Check for list item
        if line.startswith("- "):
            if current_key:
                current_list.append(line[2:].strip())
            continue
        elif current_key and current_list:
            frontmatter[current_key] = current_list
            current_list = []
            current_key = None

        # Check for key: value
        if ":" in line:
            key, value = line.split(":", 1)
            key = key.strip()
            value = value.strip()

            # Remove quotes if present
            if value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            elif value.startswith("'") and value.endswith("'"):
                value = value[1:-1]

            frontmatter[key] = value
            current_key = key

    # Handle trailing list
    if current_key and current_list:
        frontmatter[current_key] = current_list

    return frontmatter, body


def parse_skill(skill_dir: Path) -> SkillPackage:
    """Parse a skill directory into a SkillPackage.

    Args:
        skill_dir: Path to the skill directory.

    Returns:
        SkillPackage with metadata and files.

    Raises:
        FileNotFoundError: If SKILL.md is missing.
        ValueError: If required metadata is missing.
    """
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        raise FileNotFoundError(f"SKILL.md not found in {skill_dir}")

    content = skill_md.read_text(encoding="utf-8")
    frontmatter, body = parse_frontmatter(content)

    # Extract metadata
    name = frontmatter.get("name", skill_dir.name)
    description = frontmatter.get("description", "")
    version = frontmatter.get("version")
    author = frontmatter.get("author")
    tags = frontmatter.get("tags")
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",")]

    if not description:
        raise ValueError(f"Skill {name} missing required 'description' in frontmatter")

    metadata = SkillMetadata(
        name=name,
        description=description,
        version=version,
        author=author,
        tags=tags,
    )

    # Find scripts directory
    scripts_dir = skill_dir / "scripts"
    if not scripts_dir.exists():
        scripts_dir = None

    # Load all text files
    files: dict[str, str] = {}
    for file_path in skill_dir.rglob("*"):
        if file_path.is_file() and file_path.name != "SKILL.md":
            # Skip binary files (simple check)
            try:
                text = file_path.read_text(encoding="utf-8")
                rel_path = file_path.relative_to(skill_dir).as_posix()
                files[rel_path] = text
            except UnicodeDecodeError:
                pass  # Skip binary files

    return SkillPackage(
        metadata=metadata,
        instructions=body.strip(),
        scripts_dir=scripts_dir,
        files=files,
    )


def discover_skills(skills_directory: Path) -> dict[str, SkillPackage]:
    """Discover all skills in a directory.

    Args:
        skills_directory: Path to the skills root directory.

    Returns:
        Dictionary of skill name -> SkillPackage.
    """
    skills: dict[str, SkillPackage] = {}

    if not skills_directory.exists():
        return skills

    for item in skills_directory.iterdir():
        if item.is_dir():
            try:
                skill = parse_skill(item)
                skills[skill.metadata.name] = skill
            except (FileNotFoundError, ValueError):
                # Skip invalid skill directories
                continue

    return skills
