import json
from pathlib import Path
from claude_agent_sdk import tool, create_sdk_mcp_server
from core.models import LearnInput, RecallInput, SearchKnowledgeInput, ChapterInput
from core.knowledge import (
    KNOWLEDGE_DIR, write_page, read_page, list_pages, search_pages,
    get_chapter_titles, append_chapter as _append_chapter,
    update_chapter as _update_chapter, delete_chapter as _delete_chapter,
)

_workdir: str = "."


def set_workdir(path: str):
    global _workdir
    _workdir = path


def _schema(model) -> dict:
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def resolve(obj):
        if isinstance(obj, dict):
            if "$ref" in obj:
                name = obj["$ref"].split("/")[-1]
                return resolve(defs[name])
            return {k: resolve(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [resolve(i) for i in obj]
        return obj

    return resolve(schema).get("properties", {})


@tool(
    "learn",
    "Save something you learned to the knowledge DB. Use for patterns, conventions, or insights worth remembering across sessions.",
    _schema(LearnInput),
)
async def learn(args):
    if isinstance(args.get("covers"), str):
        try:
            args["covers"] = json.loads(args["covers"])
        except json.JSONDecodeError:
            return {"content": [{"type": "text", "text": f"'covers' must be a JSON array. Got: {args['covers']!r}"}], "isError": True}
    inp = LearnInput(**args)
    path = write_page(_workdir, inp.topic, inp.information,
                      description=inp.description,
                      covers=inp.covers if inp.covers else None)
    return {"content": [{"type": "text", "text": f"Knowledge saved to {path}"}]}


def _chapter_not_found_msg(topic: str, chapter_title: str) -> str:
    titles = get_chapter_titles(_workdir, topic)
    if titles is None:
        pages = list_pages(_workdir)
        return f"Knowledge page '{topic}' not found. Available pages: {pages}"
    return f"Chapter '{chapter_title}' not found in '{topic}'. Existing chapters: {titles}"


@tool(
    "append_chapter",
    "Append a new ## chapter to an existing knowledge page.",
    _schema(ChapterInput),
)
async def append_chapter_tool(args):
    inp = ChapterInput(**args)
    if not read_page(_workdir, inp.topic):
        return {"content": [{"type": "text", "text": f"Page '{inp.topic}' not found. Available: {list_pages(_workdir)}"}]}
    path = _append_chapter(_workdir, inp.topic, inp.chapter_title, inp.content)
    return {"content": [{"type": "text", "text": f"Chapter '{inp.chapter_title}' appended to {path}"}]}


@tool(
    "update_chapter",
    "Replace the body of an existing ## chapter in a knowledge page.",
    _schema(ChapterInput),
)
async def update_chapter_tool(args):
    inp = ChapterInput(**args)
    if not read_page(_workdir, inp.topic):
        return {"content": [{"type": "text", "text": f"Page '{inp.topic}' not found. Available: {list_pages(_workdir)}"}]}
    path = _update_chapter(_workdir, inp.topic, inp.chapter_title, inp.content)
    if path is None:
        return {"content": [{"type": "text", "text": _chapter_not_found_msg(inp.topic, inp.chapter_title)}]}
    return {"content": [{"type": "text", "text": f"Chapter '{inp.chapter_title}' updated in {path}"}]}


@tool(
    "delete_chapter",
    "Delete a ## chapter from a knowledge page.",
    _schema(ChapterInput),
)
async def delete_chapter_tool(args):
    inp = ChapterInput(**args)
    if not read_page(_workdir, inp.topic):
        return {"content": [{"type": "text", "text": f"Page '{inp.topic}' not found. Available: {list_pages(_workdir)}"}]}
    path = _delete_chapter(_workdir, inp.topic, inp.chapter_title)
    if path is None:
        return {"content": [{"type": "text", "text": _chapter_not_found_msg(inp.topic, inp.chapter_title)}]}
    return {"content": [{"type": "text", "text": f"Chapter '{inp.chapter_title}' deleted from {path}"}]}


@tool(
    "recall",
    "Read a specific knowledge page.",
    _schema(RecallInput),
)
async def recall(args):
    inp = RecallInput(**args)
    content = read_page(_workdir, inp.topic)
    if content:
        return {"content": [{"type": "text", "text": content}]}
    return {"content": [{"type": "text", "text": f"Page '{inp.topic}' not found. Available: {list_pages(_workdir)}"}]}


@tool(
    "search_knowledge",
    "Search across all knowledge pages for a query string.",
    _schema(SearchKnowledgeInput),
)
async def search_knowledge(args):
    inp = SearchKnowledgeInput(**args)
    results = search_pages(_workdir, inp.query)
    if not results:
        return {"content": [{"type": "text", "text": "No matches found."}]}
    return {"content": [{"type": "text", "text": json.dumps(results, indent=2)}]}


@tool(
    "list_knowledge",
    "List all knowledge page topics.",
    {},
)
async def list_knowledge(args):
    pages = list_pages(_workdir)
    return {"content": [{"type": "text", "text": json.dumps(pages) if pages else "No knowledge pages yet."}]}


def create_tools_server():
    return create_sdk_mcp_server(
        "agent_tools",
        tools=[learn, append_chapter_tool, update_chapter_tool, delete_chapter_tool,
               recall, search_knowledge, list_knowledge],
    )
