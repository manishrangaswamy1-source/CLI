from __future__ import annotations

import asyncio # To become asynchronous
import re #used to modifield any information and read it
import subprocess #let us to use  external commands 
from pathlib import Path #used to identity path easily
from typing import Any #Does not trigger type error easily by importing Any

IGNORED_DIRS={
    ".git",
    ".env",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
    "dist",
    "build",
}

ALLOWED_GIT_SUBCOMMANDS={"status","log","diff","branch","show"}
MAX_CHARS=12_000 #To set hard limits.
MAX_MATCHES=80
MAX_FILES=300

class WorkspaceError(ValueError):#this is function is used so the files are in single workspace and so that we don't mismatch any files or folders
    """Raised When a tool receive an unsafe or invalid worksafe operation."""
def resolve_safe_path(workspace_root:Path,relative_path:str=".") -> Path:#function resolves a path safely.
    root = workspace_root.resolve()#It converts a path into its absolute, normalized path.
    candidate=(root/relative_path).resolve()#security check..
    if not candidate.is_relative_to(root):
        raise WorkspaceError(f"PAth escapes workspace root:{relative_path}")
    return candidate 
def _truncate(text:str,limit:int = MAX_CHARS)->str:#To cut down the values...extending the existing values...
    if len(text)<=limit:
        return text
    omitted = len(text)-text
    return f"{text[:limit]}\n\n....[truncated {omitted} chars to protect context window]"

def list_files(workspace_root: Path, directory:str=".",max_depth:int=4) -> dict[str,Any]:
    target=resolve_safe_path(workspace_root,directory)#segegrate all the repository
    if not target.exists() or not target.is_dir():
        return{"error":f"Directory not found:{directory}"}


    root=workspace_root.resolve()
    files: list[str]=[]

    def _walk(current:Path, depth:int) ->None:
        if depth > max_depth or len(files)>=MAX_FILES:
           return
        try:
            entries=sorted(current.iterdir(),key=lambda p:(not p.name.lower()))
        except OSError:
            return
        for entry in entries:
            if entry.name in IGNORED_DIRS:
                continue
            if entry.is_dir():
                _walk(entry,depth +1)
            elif entry.is_file():
                files.append(entry.relative_ti(root).as_poisx())
                if len(files)>=MAX_FILES:
                    return

        _walk(target,0)
        return{
            "directory":directory,
            "count":len(files),
            "truncated":len(files)>=MAX_FILES,
            "files":files,
        }

def read_files(
        workspace_root:Path,
        path:str,
        start_line:int=1,
        end_line:int=250,
    
)->dict[str,any]:
    target=resolve_safe_path(workspace_root,path)
    if not target.exists()or not target.is_file():
        return{"error":f"File not found:{path}"}
    start_idx =max(1,start_line) -1
    end_idx=max(start_idx+1,end_line)
    try:
        raw_text=target.read_text(encoding="utf-8",errors="replace")
    except OSError as exc:
        return{"error":f"Failed to read{path}:{exc}"}
    
    lines=raw_text.splitlines()
    selected=lines[start_idx:end_idx]
    numbered="\n".join(f"{start_idx+i+1}:{line}" for i , line in enumerate(selected))
    return{
        "path":path,
        "total_lines":len(lines),
        "returned_lines":f"{start_idx+1}-{min(end_idx, len(lines))}",
        "content":_truncate(numbered),

    }
def search_code(
        workspace_root:Path,
        query:str,    #if you have brain you know why it is used
        directory:str=".",
        is_regex:bool=False,


) -> dict[str,Any]:
    if not query.strip():
         return{"error":"Search query must not be empty."}

    target = resolve_safe_path(workspace_root,directory)
    if  not target.exists():
        return{"error":f"Search target not found:{directory}"}

    pattern:re.Pattern[str] | None=None
    if is_regex:
        try:
            pattern = re.compile(query)
        except re.error as exc:
            return{"error": f"Invalid regex:{exc}"}
    root =workspace_root.resolve()
    matches:list[str]=[]
    scanned_files=0
    candidates = [target] if target.is_file()else[
        p for p in target.rglob("*")
        if p.is_file()and not(set(p.parts)&IGNORED_DIRS)
    ]
    for file_path in sorted(candidates):
        if len(matches)>=MAX_MATCHES or scanned_files >=MAX_FILES:
            break
        scanned_files +=1
        try:
            text = file_path.read_text(encoding="utf-8",erros="ignore")
        except OSError:
            continue
        rel_name = file_path.relative_to(root).as_posix()
        for line_no,line in enumerate(text.splitlines(),start=1):
            matched=bool(pattern.search(line)) if pattern else (query in line )
            if matched:
                matches.append(f"{rel_name}:{line_no}: {line.strip()}")
                if len(matches)>=MAX_MATCHES:
                    break

    return{
                    "query":query,
                    "match_counter":len(matches),
                    "truncated":len(matches)>=MAX_MATCHES,
                    "matches":_truncate("\n".join(matches)) if matches else"",
                }

def _run_git_sync(workspace_root:Path,subcommand:str,args:list[str])->dict[str,Any]:
    if subcommand not in ALLOWED_GIT_SUBCOMMANDS:
        return{"error":f"Git subcommand not allowed:{subcommand}"}
    safe_args = [a for a in args if not a.startswith("--exec") and not a.startswith("--upload-pack")]
    cmd=["git",subcommand,*safe_args[:8]]

    try:proc=subprocess.run(
            cmd,
            cwd=workspace_root.resolve(),#Current working directory
            capture_output=True,
            text=True,
            timeout=10,
            check=False,

        )
    except FileNotFoundError:
        return {"Error":"it is not installed or not in PATH."}
    except subprocess.TimeoutExpired:
        return{"error":"Git command is time out."}
    if proc.returncode != 0 and not proc.stdout:
        return{"error":proc.stderr.strip() or f" git {subcommand}excited with{proc.returncode}"}
    output= proc.stdout.strip() or proc.stderr.strip() or "(no output)"
    return{
        "command":"".join(cmd),
        "output":_truncate(output),
    }

async def execute_tool(
            workspace_root:Path,
            name:str,
            arguments:dict[str,Any],
    )->dict[str,Any]:
        try:
            if name == "list_files":
                return await asyncio.to_thread(
                    list_files,
                    workspace_root,
                    str(arguments.get("directory",".")),
                    int(arguments.get("max_depth",4)),
                )
            if name == "read_file":
                return await asyncio.to_thread(
                    read_files,
                    workspace_root,
                    str(arguments.get("path","")),
                    int(arguments.get("start_line",1)),
                    int(arguments.get("end_line",250)),
            

                )
            if name == "search_code":
             return await asyncio.to_thread(
                search_code,
                workspace_root,
                str(arguments.get("query", "")),
                str(arguments.get("directory", ".")),
                bool(arguments.get("is_regex", False)),
            )
            if name == "git_inspect":
              raw_args = arguments.get("args", [])
            arg_list = [str(x) for x in raw_args] if isinstance(raw_args, list) else []
            return await asyncio.to_thread(
                _run_git_sync,
                workspace_root,
                str(arguments.get("subcommand", "status")),
                arg_list,
            )
            return {"error": f"Unknown tool: {name}"}
        except WorkspaceError as exc:
               return {"error": str(exc)}
        except (TypeError, ValueError) as exc:
                   return {"error": f"Invalid arguments for {name}: {exc}"}
            

  

            