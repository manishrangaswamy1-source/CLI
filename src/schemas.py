from __future__ import annotations

from typing import Any

TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",#the one for listing the files
        "function": {
            "name": "list_files",
            "description": "List files in the target workspace directory, skipping build and VCS folders.",
            "parameters": {
                "type": "object",
                "properties": {
                    "directory": {
                        "type": "string",
                        "description": "Relative directory inside the workspace (default: '.').",
                    },
                    "max_depth": {
                        "type": "integer",
                        "description": "Maximum folder depth to traverse (default: 4).",
                    },
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",#this one for reading the file...
            "description": "Read a UTF-8 file from the workspace with 1-indexed line numbers.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file path inside the workspace.",
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "1-based starting line number (default: 1).",
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "1-based ending line number inclusive (default: 250).",
                    },
                },
                "required": ["path"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",#this one for  is for searching the file.
            "description": "Search for a literal string or regular expression across workspace files.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Literal substring or regex pattern to search for.",
                    },
                    "directory": {
                        "type": "string",
                        "description": "Relative directory or file path to scope the search (default: '.').",
                    },
                    "is_regex": {
                        "type": "boolean",
                        "description": "Treat query as a Python regular expression (default: false).",
                    },
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "git_inspect",#git operation to done
            "description": "Run a read-only git inspection subcommand (status, log, diff, branch, show).",
            "parameters": {
                "type": "object",
                "properties": {
                    "subcommand": {
                        "type": "string",
                        "enum": ["status", "log", "diff", "branch", "show"],
                        "description": "Read-only git subcommand to execute.",
                    },
                    "args": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional flags or revisions, e.g. ['-n', '5', '--oneline'] or ['HEAD~1'].",
                    },
                },
                "required": ["subcommand"],
            },
        },
    },
]