from __future__ import annotations

import re


def catalog_to_plain_lines(lyrics: str) -> list[str]:
    lines: list[str] = []
    for block in re.split(r"\n\s*\n", (lyrics or "").strip()):
        for line in block.splitlines():
            line = re.sub(r"^\[[^\]]+\]\s*", "", line.strip())
            line = re.sub(r"^《[^》]+》\s*", "", line)
            if line:
                lines.append(line)
    return lines


def catalog_to_plain_text(lyrics: str) -> str:
    return "\n".join(catalog_to_plain_lines(lyrics))


def compact_zh(text: str) -> str:
    return re.sub(r"\s+", "", (text or "").strip())
