"""Example: Working with skills."""

import asyncio
import tempfile
from pathlib import Path

from bash_tool import create_bash_toolkit
from bash_tool.skills import discover_skills, parse_skill
from bash_tool.types import CreateBashToolkitOptions


def create_example_skill(skills_dir: Path) -> None:
    """Create an example skill for demonstration."""
    csv_skill_dir = skills_dir / "csv-analyzer"
    csv_skill_dir.mkdir(parents=True)

    # Create SKILL.md with frontmatter
    skill_md = csv_skill_dir / "SKILL.md"
    skill_md.write_text("""---
name: csv-analyzer
description: Analyze CSV files with statistics and visualizations
version: 1.0.0
tags:
- csv
- data-analysis
- python
---
# CSV Analyzer

This skill provides tools for analyzing CSV files:

## Available Scripts

- `analyze.py`: Generate statistics (mean, median, mode) for numeric columns
- `visualize.py`: Create simple ASCII histograms

## Usage

1. Load a CSV file into the workspace
2. Run: `python scripts/analyze.py data.csv`
3. For visualization: `python scripts/visualize.py data.csv column_name`
""")

    # Create scripts directory
    scripts_dir = csv_skill_dir / "scripts"
    scripts_dir.mkdir()

    # Create analyze.py script
    (scripts_dir / "analyze.py").write_text("""#!/usr/bin/env python3
import csv
import sys
from collections import Counter

def analyze_csv(filename):
    with open(filename, 'r') as f:
        reader = csv.DictReader(f)
        data = list(reader)
    
    print(f"Total rows: {len(data)}")
    print(f"Columns: {', '.join(data[0].keys())}")
    
    # Analyze numeric columns
    for col in data[0].keys():
        try:
            values = [float(row[col]) for row in data if row[col]]
            if values:
                mean = sum(values) / len(values)
                print(f"\\nColumn '{col}':")
                print(f"  Mean: {mean:.2f}")
                print(f"  Min: {min(values):.2f}")
                print(f"  Max: {max(values):.2f}")
        except (ValueError, TypeError):
            pass  # Non-numeric column

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: analyze.py <csv_file>")
        sys.exit(1)
    analyze_csv(sys.argv[1])
""")

    # Create visualize.py script
    (scripts_dir / "visualize.py").write_text("""#!/usr/bin/env python3
import csv
import sys

def visualize_column(filename, column):
    with open(filename, 'r') as f:
        reader = csv.DictReader(f)
        data = [row[column] for row in reader if row[column]]
    
    # Simple frequency count
    freq = {}
    for val in data:
        freq[val] = freq.get(val, 0) + 1
    
    print(f"Distribution for '{column}':")
    for val, count in sorted(freq.items(), key=lambda x: -x[1])[:10]:
        bar = "█" * count
        print(f"  {val:15} {bar} ({count})")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: visualize.py <csv_file> <column_name>")
        sys.exit(1)
    visualize_column(sys.argv[1], sys.argv[2])
""")


async def main():
    """Demonstrate skill loading and usage."""
    print("=== Skills Example ===\n")

    # Create temporary skills directory
    with tempfile.TemporaryDirectory() as tmpdir:
        skills_dir = Path(tmpdir)
        create_example_skill(skills_dir)

        # Discover skills
        print("1. Discovering skills...")
        skills = discover_skills(skills_dir)
        print(f"   Found {len(skills)} skill(s)")

        for name, skill in skills.items():
            print(f"\n   Skill: {name}")
            print(f"   Description: {skill.metadata.description}")
            print(f"   Version: {skill.metadata.version}")
            print(f"   Tags: {', '.join(skill.metadata.tags or [])}")
            print(f"   Files: {len(skill.files)}")

        # Load a skill into a toolkit
        print("\n2. Loading skill into toolkit...")
        csv_skill = skills.get("csv-analyzer")
        if csv_skill:
            # Create sample data
            sample_csv = "name,age,salary\nAlice,30,50000\nBob,25,45000\nCharlie,35,60000\n"

            toolkit = await create_bash_toolkit(
                CreateBashToolkitOptions(
                    files={
                        "data.csv": sample_csv,
                        **csv_skill.files,  # Add skill files
                    },
                    extra_instructions=f"\n## Skill: {csv_skill.metadata.name}\n\n{csv_skill.instructions}",
                )
            )

            print("   Skill files loaded:")
            for filename in csv_skill.files.keys():
                print(f"     - {filename}")
            bash = toolkit.tools["bash"]

            # Run analysis
            print("\n3. Running CSV analysis...")
            result = await bash.execute(
                {"action": "run", "command": "python3 scripts/analyze.py data.csv"}
            )
            print(result["stdout"])

            # Run visualization
            print("4. Visualizing salary distribution...")
            result = await bash.execute(
                {"action": "run", "command": "python3 scripts/visualize.py data.csv salary"}
            )
            print(result["stdout"])

            # Cleanup
            if hasattr(toolkit.sandbox, "cleanup"):
                await toolkit.sandbox.cleanup()

    print("\nDone!")


if __name__ == "__main__":
    asyncio.run(main())
