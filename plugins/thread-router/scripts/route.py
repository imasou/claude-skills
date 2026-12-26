"""PreToolUse hook: no project thread starts until its model has been chosen.

Claude judges how hard the task is; this script only checks that it did, and
questions choices that look clearly wrong. It reads the tool call on stdin and
prints either nothing (allow the normal flow) or a denial with instructions.
It never approves a call, uses the network, or stores task text.
Any error lets the call through, so a fault here cannot block a project.
"""

import hashlib
import json
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_DENIALS = 3  # in a row, in case the tool stops accepting a model
WINDOW = 600  # seconds a denial is remembered

RISKY = re.compile(
    r"\b(architect\w*|race condition|deadlock|concurren\w*|memory (leak|corruption)"
    r"|segfault|security (review|audit|fix|bug|hole)|vulnerabilit\w+|encrypt\w*"
    r"|(database|schema|data) migration|drop table|deploy \w*\s*to production"
    r"|root cause|live trad\w+|real money)\b", re.I)
LIGHT = re.compile(
    r"\b(typos?|spelling|rename|reformat|summari[sz]e|look up|list (all|the)"
    r"|where is|run the tests?|bump the version)\b", re.I)
WORK = re.compile(
    r"\b(implement|build|design|debug|fix the bug|investigate|refactor|rewrite"
    r"|prove|derive|optimi[sz]e)\b", re.I)


def family(model):
    for name in ("haiku", "sonnet", "opus", "fable", "mythos"):
        if name in model.lower():
            return name
    return ""


def task_text(args):
    return " ".join(str(args.get(k) or "") for k in ("title", "name", "instructions", "prompt"))


def rubric(routes):
    lines = []
    for tier in ("small", "mid", "top"):
        r = routes[tier]
        effort = f', effort "{r["effort"]}"' if r.get("effort") else ", leave effort out"
        lines.append(f'- model "{r["model"]}"{effort}: {r["use_for"]}')
    return "\n".join(lines)


def check(tool, args, routes):
    """Return (kind, message) when the call should be held, else None."""
    model = str(args.get("model") or "").strip()
    fam = family(model)
    if not model or (tool == "start_thread" and fam != "haiku" and not args.get("effort")):
        missing = "model" if not model else "effort level"
        return "missing", (
            f"thread-router: this thread has no {missing}. Judge how hard the task is, "
            "pick the cheapest row that can do it, then make the same call again with it set:\n"
            f"{rubric(routes)}\n"
            "Between two rows, take the cheaper if the result is easy to check and the stronger "
            "if a mistake would be hard to notice. A model or effort the user asked for always "
            "wins. Tell the user in one short line which model you chose and why. "
            "Do this up front for later threads.")
    text = task_text(args)
    again = " If this is what the user asked for, or you still judge it right, make the same call again unchanged."
    if fam in ("fable", "mythos"):
        return "costly", f'thread-router: "{model}" is above the usual top choice, "{routes["top"]["model"]}".' + again
    risky = RISKY.search(text)
    if fam == "haiku" and risky:
        return "weak", (f'thread-router: the brief mentions "{risky.group(0)}", which is often too hard for '
                        f'"{model}". Consider "{routes["mid"]["model"]}" or "{routes["top"]["model"]}".' + again)
    if fam == "opus" and LIGHT.search(text) and len(text) < 400 and not risky and not WORK.search(text):
        return "strong", (f'thread-router: this looks like light work for "{model}". '
                          f'Consider "{routes["small"]["model"]}" or "{routes["mid"]["model"]}".' + again)
    return None


def state_file(session):
    folder = Path(tempfile.gettempdir()) / "thread-router"
    folder.mkdir(mode=0o700, exist_ok=True)
    return folder / (hashlib.sha256(session.encode()).hexdigest()[:24] + ".json")


def main():
    call = json.load(sys.stdin)
    tool = str(call.get("tool_name", "")).rsplit("__", 1)[-1]
    args = call.get("tool_input") or {}
    if tool not in ("start_thread", "start_remote_control"):
        return
    routes = json.loads((ROOT / "routes.json").read_text("utf-8"))
    held = check(tool, args, routes)
    path = state_file(str(call.get("session_id", "")))
    now = time.time()
    try:
        old = json.loads(path.read_text("utf-8"))
        state = {k: [t for t in v if now - t < WINDOW] for k, v in old.items()}
    except (OSError, ValueError, AttributeError, TypeError):
        state = {}
    if held:
        kind, message = held
        if kind == "missing":
            key, limit = "missing", MAX_DENIALS
        else:  # a question is asked once for the same call
            body = json.dumps([kind, tool, args], sort_keys=True)
            key, limit = hashlib.sha256(body.encode()).hexdigest()[:24], 1
        seen = state.get(key, [])
        if len(seen) >= limit:
            return
        state[key] = seen + [now]
    else:
        state.pop("missing", None)
    # Saved before denying: if it cannot be saved, the call goes through.
    path.write_text(json.dumps(state), "utf-8")
    if held:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": message}}))


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # fail open
        print(f"thread-router: skipped ({type(err).__name__})", file=sys.stderr)
