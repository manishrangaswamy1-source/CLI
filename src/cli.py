from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text

from src.agents import DEFAULT_MODEL, MAX_ITERATIONS, run_audit

console = Console()

TOOL_COLORS: dict[str, str] = {
    "list_files": "cyan",
    "read_file": "green",
    "search_code": "yellow",
    "git_inspect": "magenta",
}


def _format_args_summary(args: dict[str, Any]) -> str:
    parts = [f"{k}={v!r}" for k, v in args.items()]
    summary = ", ".join(parts)
    return summary if len(summary) <= 90 else f"{summary[:87]}..."


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reposentry",
        description="Autonomous local Git and codebase auditor CLI.",
    )
    parser.add_argument(
        "prompt",
        nargs="?",
        default="Perform a concise engineering audit of this repository: structure, git health, risks, and quick wins.",
        help="Audit objective or question for RepoSentry.",
    )
    parser.add_argument(
        "--path",
        default=".",
        help="Target repository or directory path to audit (default: '.').",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=f"Groq model ID (default: REPOSENTRY_MODEL env or {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=MAX_ITERATIONS,
        help=f"Maximum tool-calling iterations (default: {MAX_ITERATIONS}).",
    )
    return parser


async def _main_async(args: argparse.Namespace) -> int:
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        console.print("[bold red]Missing GROQ_API_KEY.[/bold red] Set it in your environment or `.env` file.")
        return 1

    workspace_root = Path(args.path).resolve()
    if not workspace_root.exists() or not workspace_root.is_dir():
        console.print(f"[bold red]Workspace directory not found:[/bold red] {workspace_root}")
        return 1

    model = args.model or os.getenv("REPOSENTRY_MODEL", DEFAULT_MODEL)

    header = Text.assemble(
        ("RepoSentry ", "bold white on blue"),
        (" target=", "dim"),
        (str(workspace_root), "bold cyan"),
        ("  model=", "dim"),
        (model, "bold green"),
    )
    console.print(Panel(header, expand=False))
    console.print(f"[bold]Task:[/bold] {args.prompt}\n")

    with console.status("[bold cyan]Auditing repository...[/bold cyan]", spinner="dots") as status:

        def on_tool_call(name: str, call_args: dict[str, Any]) -> None:
            color = TOOL_COLORS.get(name, "white")
            status.update(f"[{color}]Running {name}...[/{color}]")
            console.print(f"  [{color}]▶ {name}[/{color}]({_format_args_summary(call_args)})")

        def on_tool_result(name: str, payload: dict[str, Any]) -> None:
            if "error" in payload:
                console.print(f"    [bold red]↳ error:[/bold red] {payload['error']}")
                return
            if name == "list_files":
                console.print(f"    [dim]↳ {payload.get('count', 0)} files listed[/dim]")
            elif name == "read_file":
                console.print(f"    [dim]↳ lines {payload.get('returned_lines', '?')} of {payload.get('total_lines', '?')}[/dim]")
            elif name == "search_code":
                console.print(f"    [dim]↳ {payload.get('match_count', 0)} matches[/dim]")
            elif name == "git_inspect":
                console.print(f"    [dim]↳ {payload.get('command', 'git')}[/dim]")

        result = await run_audit(
            prompt=args.prompt,
            workspace_root=workspace_root,
            api_key=api_key,
            model=model,
            max_iterations=args.max_iterations,
            on_tool_call=on_tool_call,
            on_tool_result=on_tool_result,
        )

    console.print()
    console.print(
        Panel(
            Markdown(result.report),
            title=f"Audit Report ({result.iterations} iteration{'s' if result.iterations != 1 else ''})",
            border_style="green" if not result.reached_max_iterations else "yellow",
        )
    )
    return 0


def main() -> None:
    parser = _build_parser()
    parsed = parser.parse_args()
    sys.exit(asyncio.run(_main_async(parsed)))


if __name__ == "__main__":
    main()