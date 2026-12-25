"""Read-only consistency checks for the teaching materials."""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_configs import LABS  # noqa: E402


def main():
    errors = []
    lessons = sorted((ROOT / "lessons").glob("*.md"))
    if len(lessons) != 16:
        errors.append("Expected 16 lessons")
    for lesson in lessons:
        text = lesson.read_text()
        for section in ("## 学习", "## 练习", "## 测试"):
            if section not in text:
                errors.append(f"{lesson.name}: missing {section}")
    for number, name in LABS.items():
        if not (ROOT / "labs" / (number + "-" + name) / "envoy.yaml").is_file():
            errors.append("Missing fixture " + number)
    for path in ROOT.rglob("*.md"):
        for target in re.findall(r"\[[^\]]*\]\(([^)]+)\)", path.read_text()):
            if target.startswith(("http://", "https://", "#")):
                continue
            destination = target.split("#", 1)[0]
            if destination and not (path.parent / destination).exists():
                errors.append(f"{path.relative_to(ROOT)}: broken link {target}")
    for path in ROOT.rglob("*.py"):
        if "__pycache__" not in path.parts:
            ast.parse(path.read_text(), filename=str(path))
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"PASS: {len(lessons)} lessons, 12 lab fixtures, local Markdown links, Python syntax.")


if __name__ == "__main__":
    main()
