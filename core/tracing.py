"""Langfuse tracing — all functions are no-ops when LANGFUSE_PUBLIC_KEY is unset."""
import time
from typing import Any, Optional

_langfuse = None


def init_tracing() -> None:
    global _langfuse
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    import os
    pub = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    sec = os.getenv("LANGFUSE_SECRET_KEY", "")
    host = os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com")
    if not pub or not sec:
        return
    try:
        from langfuse import Langfuse
        _langfuse = Langfuse(public_key=pub, secret_key=sec, host=host)
    except Exception:
        pass


def start_trace(name: str, task: str = "") -> Optional[Any]:
    if _langfuse is None:
        return None
    try:
        return _langfuse.trace(name=name, input=task[:2000])
    except Exception:
        return None


def start_generation(trace: Optional[Any], name: str, model: str = "", prompt: str = "") -> tuple:
    t0 = time.monotonic()
    if _langfuse is None or trace is None:
        return None, t0
    try:
        gen = trace.generation(name=name, model=model, input=prompt[:2000])
        return gen, t0
    except Exception:
        return None, t0


def end_generation(
    gen: Optional[Any],
    t0: float,
    output: str = "",
    usage: Any = None,
    total_cost_usd: Optional[float] = None,
    duration_ms: Optional[float] = None,
) -> None:
    if gen is None:
        return
    elapsed_ms = (time.monotonic() - t0) * 1000
    try:
        usage_details = None
        if usage is not None:
            input_t = getattr(usage, "input_tokens", None)
            output_t = getattr(usage, "output_tokens", None)
            if input_t is not None or output_t is not None:
                usage_details = {"input": input_t or 0, "output": output_t or 0}
        gen.end(
            output=output[:2000],
            usage=usage_details,
            metadata={
                "total_cost_usd": total_cost_usd,
                "elapsed_ms": round(elapsed_ms),
            },
        )
    except Exception:
        pass


def end_trace(trace: Optional[Any], output: str = "") -> None:
    if trace is None:
        return
    try:
        trace.update(output=output[:2000])
    except Exception:
        pass


def flush() -> None:
    if _langfuse is None:
        return
    try:
        _langfuse.flush()
    except Exception:
        pass
