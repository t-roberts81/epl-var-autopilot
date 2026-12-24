from __future__ import annotations

from .config import RULES_DIR


def load_rules_bundle() -> str:
    """Load IFAB 2026/27, EPL vs UEFA matrix, and 2019-2027 law timeline reference text."""
    files = [
        "ifab-laws-and-var-protocol.md",
        "epl-vs-uefa-matrix.md",
        "law-change-timeline.md",
    ]
    chunks: list[str] = []
    for name in files:
        path = RULES_DIR / name
        if path.exists():
            chunks.append(f"## {name}\n\n{path.read_text(encoding='utf-8')}")
    return "\n\n---\n\n".join(chunks)


def load_commentator_guide() -> str:
    path = RULES_DIR / "voice-and-style-guide.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""
