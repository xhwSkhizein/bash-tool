"""Tests for skills module."""

import tempfile
from pathlib import Path

import pytest

from python_bash_tool.skills import (
    discover_skills,
    parse_frontmatter,
    parse_skill,
)


class TestParseFrontmatter:
    """Tests for parse_frontmatter."""

    def test_no_frontmatter(self) -> None:
        content = "Just some content"
        frontmatter, body = parse_frontmatter(content)
        assert frontmatter == {}
        assert body == content

    def test_basic_frontmatter(self) -> None:
        content = """---
name: test-skill
description: A test skill
version: 1.0.0
---
This is the body.
"""
        frontmatter, body = parse_frontmatter(content)
        assert frontmatter["name"] == "test-skill"
        assert frontmatter["description"] == "A test skill"
        assert frontmatter["version"] == "1.0.0"
        assert body.strip() == "This is the body."

    def test_frontmatter_with_list(self) -> None:
        content = """---
name: test
tags:
- python
- bash
---
Body here.
"""
        frontmatter, body = parse_frontmatter(content)
        assert frontmatter["name"] == "test"
        assert frontmatter["tags"] == ["python", "bash"]


class TestParseSkill:
    """Tests for parse_skill."""

    def test_valid_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            skill_dir = Path(tmpdir)
            skill_md = skill_dir / "SKILL.md"
            skill_md.write_text("""---
name: csv-processor
description: Process CSV files efficiently
version: 1.0.0
---
# CSV Processor

Use this skill to analyze CSV files.
""")
            # Add a script
            scripts_dir = skill_dir / "scripts"
            scripts_dir.mkdir()
            (scripts_dir / "analyze.py").write_text("print('analyze')")

            skill = parse_skill(skill_dir)

            assert skill.metadata.name == "csv-processor"
            assert skill.metadata.description == "Process CSV files efficiently"
            assert skill.metadata.version == "1.0.0"
            assert "analyze CSV files" in skill.instructions
            assert "scripts/analyze.py" in skill.files

    def test_missing_skill_md(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            with pytest.raises(FileNotFoundError):
                parse_skill(Path(tmpdir))

    def test_missing_description(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            skill_md = Path(tmpdir) / "SKILL.md"
            skill_md.write_text("""---
name: test
---
Body.
""")
            with pytest.raises(ValueError, match="missing required"):
                parse_skill(Path(tmpdir))


class TestDiscoverSkills:
    """Tests for discover_skills."""

    def test_discover_multiple_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            skills_dir = Path(tmpdir)

            # Create skill 1
            skill1_dir = skills_dir / "csv"
            skill1_dir.mkdir()
            (skill1_dir / "SKILL.md").write_text("""---
name: csv-skill
description: CSV processing
---
Body.
""")

            # Create skill 2
            skill2_dir = skills_dir / "json"
            skill2_dir.mkdir()
            (skill2_dir / "SKILL.md").write_text("""---
name: json-skill
description: JSON processing
---
Body.
""")

            skills = discover_skills(skills_dir)

            assert len(skills) == 2
            assert "csv-skill" in skills
            assert "json-skill" in skills

    def test_skip_invalid_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            skills_dir = Path(tmpdir)

            # Valid skill
            valid_dir = skills_dir / "valid"
            valid_dir.mkdir()
            (valid_dir / "SKILL.md").write_text("""---
name: valid
description: Valid skill
---
""")

            # Invalid skill (no SKILL.md)
            (skills_dir / "invalid").mkdir()

            skills = discover_skills(skills_dir)

            assert len(skills) == 1
            assert "valid" in skills

    def test_empty_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            skills = discover_skills(Path(tmpdir))
            assert skills == {}

    def test_nonexistent_directory(self) -> None:
        skills = discover_skills(Path("/nonexistent"))
        assert skills == {}
