from pathlib import Path
from core.knowledge import read_page, list_pages

GUIDANCE_PATH = Path(__file__).parent.parent / "guidance.md"


def build_system_prompt(workdir: str) -> str:
    """Assemble system prompt from guidance + knowledge pages."""
    guidance = GUIDANCE_PATH.read_text().strip() if GUIDANCE_PATH.exists() else ""
    parts = [guidance]

    # Inject knowledge pages
    for page_name in list_pages(workdir):
        content = read_page(workdir, page_name)
        if content:
            parts.append(
                f"<knowledgePageContent name={page_name}>\n"
                f"{content}\n"
                f"</knowledgePageContent>"
            )

    return "\n\n".join(parts)
