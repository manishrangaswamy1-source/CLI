from __future__ import annotations
import os
from dotenv import load_dotenv

import json
from collections.abc import Awaitable, Callable #used for asunc operation
from dataclasses import dataclass #to record data reliably and called has data containers
from pathlib import Path
from typing import Any

from groq import AsyncGroq

from src.schemas import TOOLS_SCHEMA
from src.tools import execute_tool

DEFAULT_MODEL = "openai/gpt-oss-20b"
MAX_ITERATIONS = 10

SYSTEM_PROMPT = """You are RepoSentry, a senior software engineer and autonomous codebase auditor.
Inspect the local repository using your read-only tools (`list_files`, `read_file`, `search_code`, `git_inspect`).
Work methodically:
1. Map the repository layout and recent git context.
2. Search for high-risk patterns, secrets, brittle error handling, or architectural flaws relevant to the user's prompt.
3. Read exact file sections before making claims; cite file paths and line numbers.
4. Deliver a clear, prioritized Markdown audit report once you have enough evidence."""

OnToolCall = Callable[[str, dict[str, Any]], Awaitable[None] | None]
OnToolResult = Callable[[str, dict[str, Any]], Awaitable[None] | None]


@dataclass#Data container
class AuditResult:
    report: str
    iterations: int
    reached_max_iterations: bool


async def _maybe_await(cb_result: Any) -> None:#callback helper , whether it used tell sync and async 
    if cb_result is not None and hasattr(cb_result, "__await__"):#hasattar is buildin to check whether a object is been declared and has same attribute 
        await cb_result


async def run_audit(
    prompt: str,
    workspace_root: Path,
    API_KEY: str,
    model: str = DEFAULT_MODEL,
    max_iterations: int = MAX_ITERATIONS,
    on_tool_call: OnToolCall | None = None,
    on_tool_result: OnToolResult | None = None,
) -> AuditResult:
    load_dotenv()
    client = AsyncGroq(api_key=API_KEY)
    
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]

    for step in range(1, max_iterations + 1):
        response = await client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOLS_SCHEMA,
            tool_choice="auto",
            temperature=0.2,
        )

        choice = response.choices[0]
        message = choice.message
        tool_calls = message.tool_calls or []

        assistant_entry: dict[str, Any] = {
            "role": "assistant",
            "content": message.content or "",
        }
        if tool_calls:
            assistant_entry["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in tool_calls
            ]
        messages.append(assistant_entry)

        if not tool_calls:
            return AuditResult(
                report=(message.content or "").strip() or "Audit completed with no text output.",
                iterations=step,
                reached_max_iterations=False,
            )

        for tc in tool_calls:
            fn_name = tc.function.name
            raw_args = tc.function.arguments or "{}"
            try:
                parsed_args = json.loads(raw_args)
                if not isinstance(parsed_args, dict):
                    parsed_args = {"_raw": parsed_args}
            except json.JSONDecodeError as exc:
                parsed_args = {}
                result_payload: dict[str, Any] = {"error": f"Malformed JSON arguments: {exc}"}
            else:
                if on_tool_call:
                    await _maybe_await(on_tool_call(fn_name, parsed_args))
                result_payload = await execute_tool(workspace_root, fn_name, parsed_args)

            if on_tool_result:
                await _maybe_await(on_tool_result(fn_name, result_payload))

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result_payload, ensure_ascii=False),
                }
            )

    # Final synthesis pass without tools if iteration cap is hit
    final_response = await client.chat.completions.create(
        model=model,
        messages=[
            *messages,
            {
                "role": "user",
                "content": "Iteration limit reached. Synthesize the best audit report possible from the evidence gathered so far.",
            },
        ],
        temperature=0.2,
    )
    fallback_text = (final_response.choices[0].message.content or "").strip()
    return AuditResult(
        report=fallback_text or "Reached maximum audit iterations without a final summary.",
        iterations=max_iterations,
        reached_max_iterations=True,
    )