"""Streaming helper — minimalist terminal display of thoughts, tool calls, and text."""
import sys
import json
from claude_agent_sdk import AssistantMessage, TextBlock, ThinkingBlock, ToolUseBlock, ToolResultBlock, ResultMessage
from core.tracing import start_trace, end_trace, start_generation, end_generation

DIM = "\033[2m"
CYAN = "\033[36m"
YELLOW = "\033[33m"
RED = "\033[31m"
GREEN = "\033[32m"
RESET = "\033[0m"


def _format_tool_input(inp: dict) -> str:
    """Compact one-line summary of tool input."""
    parts = []
    for k, v in inp.items():
        s = str(v)
        if len(s) > 60:
            s = s[:57] + "..."
        parts.append(f"{k}={s}")
    return ", ".join(parts)


async def stream_response(client, prompt: str, model: str) -> str:
    """Send a prompt and stream the response with minimal terminal output.
    Returns the full output text."""
    await client.query(prompt)
    output = []
    result_msg = None
    trace = start_trace("agent", prompt)
    gen, t0 = start_generation(trace, "stream", model, prompt)

    try:
        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if isinstance(block, TextBlock) and block.text:
                        sys.stdout.write(block.text)
                        sys.stdout.flush()
                        output.append(block.text)
                    elif isinstance(block, ThinkingBlock):
                        sys.stdout.write(f"\n{DIM}thinking: {block.thinking}{RESET}\n")
                        sys.stdout.flush()
                    elif isinstance(block, ToolUseBlock):
                        label = f"{CYAN}{block.name}{RESET}"
                        args = _format_tool_input(block.input) if block.input else ""
                        sys.stdout.write(f"\n  {YELLOW}tool{RESET} {label}({args})\n")
                        sys.stdout.flush()
                    elif isinstance(block, ToolResultBlock):
                        content = block.content if isinstance(block.content, str) else json.dumps(block.content)[:200]
                        if block.is_error:
                            sys.stdout.write(f"  {RED}error{RESET} {content}\n")
                        else:
                            sys.stdout.write(f"  {GREEN}result{RESET} {content[:200]}\n")
                        sys.stdout.flush()
            elif isinstance(msg, ResultMessage):
                result_msg = msg
                if msg.subtype == "error":
                    sys.stdout.write(f"\n{RED}[Error]{RESET}\n")
                    sys.stdout.flush()
    finally:
        sys.stdout.write("\n")
        sys.stdout.flush()
        output_text = "".join(output)
        end_generation(gen, t0, output=output_text,
                       usage=getattr(result_msg, "usage", None) if result_msg else None,
                       total_cost_usd=getattr(result_msg, "total_cost_usd", None) if result_msg else None,
                       duration_ms=getattr(result_msg, "duration_ms", None) if result_msg else None)
        end_trace(trace, output_text)
    return output_text
