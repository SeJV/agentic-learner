import json
from pathlib import Path

KNOWLEDGE_DIR = ".al/knowledge"


def ensure_dir(workdir: str) -> Path:
    path = Path(workdir) / KNOWLEDGE_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_page(workdir: str, topic: str, information: str,
               description: str = "", covers: list[str] | None = None) -> str:
    page_dir = ensure_dir(workdir) / topic
    page_dir.mkdir(parents=True, exist_ok=True)
    (page_dir / "content.md").write_text(f"# {topic}\n\n{information}\n")
    config_path = page_dir / "config.json"
    if description or covers is not None:
        existing = {}
        if config_path.exists():
            try:
                existing = json.loads(config_path.read_text())
            except Exception:
                pass
        config_path.write_text(json.dumps({
            "description": description or existing.get("description", ""),
            "covers": covers if covers is not None else existing.get("covers", []),
        }, indent=2))
    return str(page_dir / "content.md")


def _parse_chapters(content: str) -> list[tuple[str, str]]:
    chapters = []
    current_title = None
    current_lines: list[str] = []
    for line in content.splitlines(keepends=True):
        if line.startswith("## "):
            if current_title is not None:
                chapters.append((current_title, "".join(current_lines).strip()))
            current_title = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)
    if current_title is not None:
        chapters.append((current_title, "".join(current_lines).strip()))
    return chapters


def _get_preamble(content: str) -> str:
    lines = []
    for line in content.splitlines(keepends=True):
        if line.startswith("## "):
            break
        lines.append(line)
    return "".join(lines)


def _rebuild_page(preamble: str, chapters: list[tuple[str, str]]) -> str:
    parts = [preamble.rstrip("\n")]
    for title, body in chapters:
        parts.append(f"\n\n## {title}\n\n{body}")
    return "".join(parts) + "\n"


def get_chapter_titles(workdir: str, topic: str) -> list[str] | None:
    content = read_page(workdir, topic)
    if content is None:
        return None
    return [title for title, _ in _parse_chapters(content)]


def append_chapter(workdir: str, topic: str, chapter_title: str, chapter_content: str) -> str:
    path = Path(workdir) / KNOWLEDGE_DIR / topic / "content.md"
    content = path.read_text()
    content = content.rstrip("\n") + f"\n\n## {chapter_title}\n\n{chapter_content}\n"
    path.write_text(content)
    return str(path)


def update_chapter(workdir: str, topic: str, chapter_title: str, chapter_content: str) -> str | None:
    path = Path(workdir) / KNOWLEDGE_DIR / topic / "content.md"
    content = path.read_text()
    chapters = _parse_chapters(content)
    found = False
    for i, (title, _) in enumerate(chapters):
        if title == chapter_title:
            chapters[i] = (title, chapter_content)
            found = True
            break
    if not found:
        return None
    path.write_text(_rebuild_page(_get_preamble(content), chapters))
    return str(path)


def delete_chapter(workdir: str, topic: str, chapter_title: str) -> str | None:
    path = Path(workdir) / KNOWLEDGE_DIR / topic / "content.md"
    content = path.read_text()
    chapters = _parse_chapters(content)
    new_chapters = [(t, b) for t, b in chapters if t != chapter_title]
    if len(new_chapters) == len(chapters):
        return None
    path.write_text(_rebuild_page(_get_preamble(content), new_chapters))
    return str(path)


def read_page(workdir: str, topic: str) -> str | None:
    path = Path(workdir) / KNOWLEDGE_DIR / topic / "content.md"
    return path.read_text() if path.exists() else None


def list_pages(workdir: str) -> list[str]:
    path = Path(workdir) / KNOWLEDGE_DIR
    if not path.exists():
        return []
    return sorted(d.name for d in path.iterdir() if d.is_dir() and (d / "content.md").exists())


def search_pages(workdir: str, query: str) -> list[dict]:
    results = []
    path = Path(workdir) / KNOWLEDGE_DIR
    if not path.exists():
        return results
    query_lower = query.lower()
    for topic_dir in sorted(path.iterdir()):
        content_file = topic_dir / "content.md"
        if not (topic_dir.is_dir() and content_file.exists()):
            continue
        content = content_file.read_text()
        if query_lower in content.lower():
            lines = [l for l in content.splitlines() if query_lower in l.lower()]
            results.append({"topic": topic_dir.name, "matches": lines[:5]})
    return results
