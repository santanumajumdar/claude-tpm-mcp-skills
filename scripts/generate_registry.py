"""Generates Tier 2 skills_registry.json and syncs it to docs/."""

from __future__ import annotations

import json
import os
import re
import shutil
from typing import Dict, List


def get_skill_metadata(skill_path: str) -> Dict[str, str]:
    """Extract skill name and first descriptive paragraph from README.md."""
    readme_path = os.path.join(skill_path, "README.md")
    metadata: Dict[str, str] = {
        "name": os.path.basename(skill_path),
        "description": "",
    }

    if os.path.exists(readme_path):
        with open(readme_path, "r", encoding="utf-8") as f:
            content = f.read()
            lines = [
                line.strip()
                for line in content.splitlines()
                if line.strip() and not line.strip().startswith("#") and not line.strip().startswith("---")
            ]
            if lines:
                metadata["description"] = re.sub(r"\s+", " ", lines[0]).strip()

    return metadata


def main() -> None:
    """Scan skills/ directory and write skills_registry.json and docs/skills_registry.json."""
    skills_dir = "skills"
    if not os.path.exists(skills_dir):
        print(f"Directory {skills_dir} not found.")
        return

    skills: List[Dict[str, str]] = []
    for item in os.listdir(skills_dir):
        if item.startswith("_"):
            continue
        item_path = os.path.join(skills_dir, item)
        if os.path.isdir(item_path) and os.path.exists(os.path.join(item_path, "server.py")):
            skills.append(get_skill_metadata(item_path))

    skills.sort(key=lambda x: x["name"])
    registry = {"total_skills": len(skills), "skills": skills}

    out_path = "skills_registry.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)

    os.makedirs("docs", exist_ok=True)
    shutil.copy(out_path, "docs/skills_registry.json")
    print(f"Generated registry with {len(skills)} skills at {out_path}")


if __name__ == "__main__":
    main()
