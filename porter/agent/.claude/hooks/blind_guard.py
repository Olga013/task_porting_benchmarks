#!/usr/bin/env python3
"""PreToolUse hook for file access, searches and shell commands.
.claude/blind_paths.txt accepts run-relative directories ending in '/' and globs, one per line.
Denials for a valid run are appended to OP_RUN_DIR/notes/blind_guard.jsonl.

Best effort, not a sandbox: it checks paths named in the call and recursive searches rooted
above a blinded folder. Subagents run the same hooks. Fallback = the rule in CLAUDE.md.
Test: echo '{"tool_name":"Read","tool_input":{"file_path":"$OP_RUN_DIR/external/orig/plots/x.pdf"}}' | blind_guard.py
"""
import fnmatch
import json
import os
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path

log_path = None  # Only log after validating the run and reading the hook input.


def deny(why):
    response = {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": f"Blind-to-results rule (CLAUDE.md, .claude/blind_paths.txt): {why}. "
                                    "Read code and methods only. Narrow the path to a source directory."}}
    if log_path is not None:
        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "run_id": run_id,
            "session_id": data.get("session_id"),
            "tool_use_id": data.get("tool_use_id"),
            "tool_name": tool,
            **response,
        }
        try:
            if log_path.parent.is_symlink() or log_path.is_symlink():
                raise OSError("refusing to log through a symlink")
            log_path.parent.mkdir(exist_ok=True)
            with log_path.open("a", encoding="utf-8") as log:
                log.write(json.dumps(event) + "\n")
        except OSError as exc:
            print(f"Cannot log blind guard denial: {exc}", file=sys.stderr)
    print(json.dumps(response))
    sys.exit(0)


if not all(os.environ.get(key) for key in ("OP_AGENT_DIR", "OP_RUN_DIR", "OP_RUN_ID")):
    deny("start the porter with run.sh -r run_003")

agent_dir = Path(os.environ["OP_AGENT_DIR"]).resolve()
run_dir = Path(os.environ["OP_RUN_DIR"]).resolve()
run_id = os.environ["OP_RUN_ID"]
workspace = (agent_dir.parent / "workspace").resolve()
if not re.fullmatch(r"run_[0-9]+", run_id) or run_dir != workspace / run_id:
    deny("invalid active run")

repo_dir = agent_dir.parent.parent
eval_suite = (repo_dir / "eval_suite").resolve()
extractor = (repo_dir / "extractor").resolve()
extractor_workspace = (extractor / "workspace").resolve()
try:
    lines = (agent_dir / ".claude/blind_paths.txt").read_text().splitlines()
except FileNotFoundError:
    lines = []  # Still check run access.
pats = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
prefixes = [p.rstrip("/") for p in pats if p.endswith("/")]
globs = [p for p in pats if not p.endswith("/")]

try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
cwd = Path(data.get("cwd") or agent_dir)
log_path = run_dir / "notes" / "blind_guard.jsonl"


def is_other_run(path):
    return path.is_relative_to(workspace) and not path.is_relative_to(run_dir)


def rel(path, recursive=False):
    path = (cwd / os.path.expanduser(os.path.expandvars(path))).resolve()
    if tool in ("Write", "Edit", "NotebookEdit") and (
        path.is_relative_to(agent_dir / ".claude") or path.is_relative_to(agent_dir / "inputs")
    ):
        deny("agent settings, rules and inputs are read-only")
    if recursive and any(root.is_relative_to(path) for root in (
        agent_dir.parent / "workspace", workspace, eval_suite, extractor, extractor_workspace
    )):
        deny("recursive search covers restricted directories")
    if is_other_run(path):
        deny("access outside the active run")
    if path.is_relative_to(eval_suite):
        deny("access to eval_suite")
    if path.is_relative_to(extractor) or path.is_relative_to(extractor_workspace):
        deny("access to extractor")
    return str(path.relative_to(run_dir)) if path.is_relative_to(run_dir) else None


def blinded(r):
    if r is None:
        return False
    if any(r == p or r.startswith(p + "/") for p in prefixes):
        return True
    return any(fnmatch.fnmatch(r, g) or fnmatch.fnmatch(r, g.replace("**/", "")) for g in globs)


def search_hits_blinded(path, file_glob=None):
    """Check the directory before the first wildcard in a search path."""
    path = os.path.expandvars(path)
    prefix = re.split(r"[*?\[{]", path, 1)[0]
    if prefix != path:
        path = os.path.dirname(prefix) or "."
    r = rel(path, recursive=True)
    if r is None:
        return False
    if blinded(r):
        return True
    base = "" if r == "." else r + "/"
    if any((p + "/").startswith(base) for p in prefixes):
        return True
    for g in globs:
        gbase = g.split("**")[0].rstrip("/")
        if not ((gbase + "/").startswith(base) or r.startswith(gbase)):
            continue
        name_pat = os.path.basename(g)
        if file_glob is not None and not fnmatch.fnmatch("x" + os.path.splitext(g)[1], file_glob):
            continue
        walk_root = os.path.join(run_dir, gbase if len(gbase) > len(r) else r)
        for d, _, files in os.walk(walk_root):
            if any(fnmatch.fnmatch(f, name_pat) for f in files):
                return True
    return False


if tool in ("Read", "Write", "Edit", "NotebookEdit"):
    r = rel(inp.get("notebook_path") or inp.get("file_path", ""))
    if blinded(r):
        deny(f"{r} is a result path")
elif tool in ("Grep", "Glob"):
    path = inp.get("path") or "."
    g = inp.get("glob") or (f"*.{inp['type']}" if inp.get("type") else None)
    if tool == "Glob":
        path = os.path.join(path, inp.get("pattern", ""))
        if blinded(rel(path.replace("**/", ""))):
            deny("glob targets result files")
    if search_hits_blinded(path, g):
        deny("search covers restricted result paths")
elif tool == "Bash":
    cmd = inp.get("command", "")
    try:
        toks = shlex.split(cmd, comments=False)
    except ValueError:
        toks = cmd.split()
    paths = [t for t in toks if ("/" in t or (cwd / os.path.expandvars(t)).exists()) and not t.startswith("-")]
    for t in paths:
        if blinded(rel(t)):
            deny(f"command names result path {t}")
    recursive = re.search(r"\b(grep|egrep|zgrep|ls)\b[^|;&]*\s(-[a-zA-Z]*[rR]|--recursive)"
                          r"|\b(rg|ag|find|fd|tree)\b|\*\*/", cmd)
    if recursive and any(search_hits_blinded(t) for t in paths or ["."]):
        deny("recursive search covers restricted result paths")
sys.exit(0)
