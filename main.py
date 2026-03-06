#!/usr/bin/env python3
import argparse
import asyncio
import signal
import sys
from pathlib import Path
from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions
from core.tools import create_tools_server, set_workdir
from core.prompts import build_system_prompt
from core.streaming import stream_response
from core.tracing import init_tracing, flush

ALLOWED_TOOLS = [
    # Knowledge tools
    "mcp__agent_tools__learn",
    "mcp__agent_tools__append_chapter",
    "mcp__agent_tools__update_chapter",
    "mcp__agent_tools__delete_chapter",
    "mcp__agent_tools__recall",
    "mcp__agent_tools__search_knowledge",
    "mcp__agent_tools__list_knowledge",
]


def _sessions_dir(workdir: str) -> Path:
    encoded = workdir.replace("/", "-")
    return Path.home() / ".claude" / "projects" / encoded


def _latest_session_id(workdir: str) -> str | None:
    d = _sessions_dir(workdir)
    if not d.exists():
        return None
    files = sorted(d.glob("*.jsonl"), key=lambda f: f.stat().st_mtime, reverse=True)
    return files[0].stem if files else None


def _load_saved_session(workdir: str) -> str | None:
    p = Path(workdir) / ".al" / "session_id"
    if not p.exists():
        return None
    sid = p.read_text().strip()
    if (_sessions_dir(workdir) / f"{sid}.jsonl").exists():
        return sid
    return None


def _save_session(workdir: str, session_id: str) -> None:
    p = Path(workdir) / ".al" / "session_id"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(session_id)


def parse_args():
    parser = argparse.ArgumentParser(
        prog="agentic-learner",
        description="Single coding agent with persistent knowledge DB",
    )
    parser.add_argument("workdir", nargs="?", default=".", help="directory to work in (default: cwd)")
    parser.add_argument("-p", "--prompt", help="run a single prompt non-interactively, then exit")
    parser.add_argument("-m", "--model", default=None, help="model override (e.g. claude-sonnet-4-6)")
    parser.add_argument("--resume", action="store_true", help="resume previous session")
    return parser.parse_args()


async def send_and_print(client, prompt: str, model: str, workdir: str):
    await stream_response(client, prompt, model)
    sid = _latest_session_id(workdir)
    if sid:
        _save_session(workdir, sid)


async def run_interactive(client, model: str, workdir: str):
    loop = asyncio.get_event_loop()
    print("Type 'exit' to quit. Press Ctrl-C to interrupt the agent.\n")

    while True:
        try:
            line = await loop.run_in_executor(None, lambda: input("You: "))
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye!")
            break

        line = line.strip()
        if not line:
            continue
        if line.lower() in ("exit", "quit"):
            print("Goodbye!")
            break

        task = asyncio.create_task(send_and_print(client, line, model, workdir))
        loop.add_signal_handler(signal.SIGINT, task.cancel)
        try:
            await task
        except asyncio.CancelledError:
            sys.stdout.write("\n\033[33mAgent interrupted.\033[0m\n")
            sys.stdout.flush()
        finally:
            loop.remove_signal_handler(signal.SIGINT)


async def main():
    init_tracing()
    args = parse_args()
    workdir = str(Path(args.workdir).resolve())
    set_workdir(workdir)

    model = args.model or "claude-sonnet-4-6"
    system_prompt = build_system_prompt(workdir)
    saved_sid = _load_saved_session(workdir) if args.resume else None

    options = ClaudeAgentOptions(
        allowed_tools=ALLOWED_TOOLS,
        continue_conversation=False,
        resume=saved_sid,
        cwd=workdir,
        system_prompt=system_prompt,
        mcp_servers={"agent_tools": create_tools_server()},
        model=model,
        effort="low",
    )

    if saved_sid:
        print(f"Resuming session {saved_sid[:8]}...")
    print(f"Agent ready. Working in: {workdir}")

    try:
        async with ClaudeSDKClient(options) as client:
            if args.prompt:
                await send_and_print(client, args.prompt, model, workdir)
            else:
                await run_interactive(client, model, workdir)
    finally:
        flush()


def cli():
    asyncio.run(main())


if __name__ == "__main__":
    cli()
