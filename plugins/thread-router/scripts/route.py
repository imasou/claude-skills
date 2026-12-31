"""PreToolUse hook: no project thread or subagent starts until its model is chosen.
It also stops subagents starting their own, and logs what it decided.

Claude judges how hard the task is; this script only checks that it did, and
questions choices that look clearly wrong. It reads the tool call on stdin and
prints either nothing (allow the normal flow) or a denial with instructions.
It never approves a call, uses the network, or stores task text.
The log holds only the time, tool, models, effort level and result. To judge a
thread started on a user's message, it reads that message from the local session
transcript.
Any error lets the call through, so a fault here cannot block a project.
"""

import hashlib
import html
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_DENIALS = 3  # in a row, in case the tool stops accepting a model
WINDOW = 600  # seconds a denial is remembered
LOG_BYTES = 1_000_000  # then the log is moved aside, keeping one old copy
NESTED = ("thread-router: a subagent cannot start another subagent. Do this part of the "
          "task yourself, and report back anything too large to finish.")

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


# Subagent types with no model of their own. Others may set one in their definition.
GENERIC_AGENTS = ("", "general-purpose", "claude", "Explore", "Plan")
ALIASES = {"small": "haiku", "mid": "sonnet", "top": "opus"}
# Model families from cheapest to dearest.
PRICE_RANK = {"haiku": 0, "sonnet": 1, "opus": 2, "fable": 3, "mythos": 3}


def strings(entry):
    """Text a transcript entry delivered to Claude. Tool results are left out."""
    kind = entry.get("type")
    if kind == "queue-operation":
        content = entry.get("content")
    elif kind == "user":
        content = (entry.get("message") or {}).get("content")
    elif kind == "attachment":
        content = (entry.get("attachment") or {}).get("prompt")
    else:
        return
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                yield str(block.get("text", ""))


def message_text(transcript, ids):
    """The user's own words for these message ids, or "" if they cannot be read."""
    found = {}
    try:
        with open(transcript, encoding="utf-8", errors="replace") as lines:
            for line in lines:
                if not any(i in line for i in ids):
                    continue
                for text in strings(json.loads(line)):
                    if not text.lstrip().startswith(("<wake", "<coordinator-relay")):
                        continue
                    for attrs, body in re.findall(r"<message ([^>]*)>(.*?)</message>", text, re.S):
                        msg = re.search(r'(?<![\w-])id="([^"]+)"', attrs)
                        if msg and msg.group(1) in ids and 'from="human"' in attrs:
                            found[msg.group(1)] = html.unescape(body.strip())
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return " ".join(found.values())


def task_text(args, transcript=""):
    parts = [str(args.get(k) or "") for k in ("title", "name", "description", "instructions", "prompt")]
    ids = [args.get("message_id")]
    if isinstance(args.get("context_message_ids"), list):
        ids += args["context_message_ids"]
    ids = [i for i in ids if isinstance(i, str) and i]
    if ids and transcript:
        parts.append(message_text(transcript, ids))
    return " ".join(p for p in parts if p)


def rubric(routes, subagent=False, with_effort=True):
    lines = []
    for tier in ("small", "mid", "top"):
        r = routes[tier]
        model = ALIASES[tier] if subagent else r["model"]
        effort = ""
        if with_effort:
            effort = f', effort "{r["effort"]}"' if r.get("effort") else ", leave effort out"
        lines.append(f'- model "{model}"{effort}: {r["use_for"]}')
    return "\n".join(lines)


def check(tool, args, routes, transcript="", main_model=""):
    """Return (kind, message) when the call should be held, else None."""
    subagent = tool in ("Agent", "Task")
    model = str(args.get("model") or "").strip()
    fam = family(model)
    wants_effort = tool == "start_thread" or (subagent and routes.get("subagent_effort", True))
    no_effort = wants_effort and fam != "haiku" and not args.get("effort")
    if not model or no_effort:
        missing = "model" if not model else "effort level"
        what = "subagent" if subagent else "thread"
        report = "" if subagent else " Tell the user in one short line which model you chose and why."
        if subagent and wants_effort:
            report += (" The user installed this plugin so that every subagent gets an effort level. "
                       "If this tool has no effort option, make the same call again without it.")
        return "missing" if not model else "no effort", (
            f"thread-router: this {what} has no {missing}. Judge how hard the task is, "
            "pick the cheapest row that can do it, then make the same call again with it set:\n"
            f"{rubric(routes, subagent, not subagent or wants_effort)}\n"
            "Between two rows, take the cheaper if the result is easy to check and the stronger "
            "if a mistake would be hard to notice. A model or effort the user asked for always "
            f"wins.{report} Do this up front for later {what}s.")
    text = task_text(args, transcript)
    name = (lambda tier: ALIASES[tier]) if subagent else (lambda tier: routes[tier]["model"])
    again = " If this is what the user asked for, or you still judge it right, make the same call again unchanged."
    if fam in ("fable", "mythos"):
        return "costly", f'thread-router: "{model}" is above the usual top choice, "{name("top")}".' + again
    risky = RISKY.search(text)
    if fam == "haiku" and risky:
        return "weak", (f'thread-router: the brief mentions "{risky.group(0)}", which is often too hard for '
                        f'"{model}". Consider "{name("mid")}" or "{name("top")}".' + again)
    if fam == "opus" and LIGHT.search(text) and len(text) < 400 and not risky and not WORK.search(text):
        return "strong", (f'thread-router: this looks like light work for "{model}". '
                          f'Consider "{name("small")}" or "{name("mid")}".' + again)
    effort = str(args.get("effort") or "").lower()
    if fam == "opus" and effort in ("high", "xhigh", "max"):
        return "effort", (f'thread-router: "{model}" normally runs at "{routes["top"]["effort"]}" effort, not "{effort}". '
                          "Lower it unless the user asked for this level, or you can name why medium would likely fail, "
                          "such as a medium attempt that already failed. To keep it, tell the user that reason in one "
                          "line and make the same call again unchanged.")
    # Nothing is cheaper than the bottom family, and an unknown price is not compared.
    main_fam = family(main_model)
    if (subagent and routes.get("subagent_price_check", True) and main_fam
            and PRICE_RANK.get(fam, 0) > 0 and PRICE_RANK[fam] >= PRICE_RANK[main_fam]):
        return "price", (f'thread-router: a "{model}" subagent costs as much as or more than this '
                         f'session\'s model, "{main_model}". Do the task yourself or pick a cheaper model. '
                         "To keep it, because the user asked for this model or the work needs it, "
                         "make the same call again unchanged.")
    return None


def state_file(session):
    folder = Path(tempfile.gettempdir()) / "thread-router"
    folder.mkdir(mode=0o700, exist_ok=True)
    return folder / (hashlib.sha256(session.encode()).hexdigest()[:24] + ".json")


def record(routes, call, tool, args, result):
    """Append one line about a decision. A log that cannot be written changes nothing."""
    if not routes.get("log", True):
        return
    entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "tool": tool,
             "session_model": str(call.get("model") or ""), "model": str(args.get("model") or ""),
             "effort": str(args.get("effort") or ""), "result": result}
    try:
        path = Path.home() / ".claude" / "thread-router" / "decisions.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > LOG_BYTES:
            path.replace(path.with_suffix(".old.jsonl"))
        with open(path, "a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
    except (OSError, RuntimeError):
        pass


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": reason}}))


def main():
    call = json.load(sys.stdin)
    tool = str(call.get("tool_name", "")).rsplit("__", 1)[-1]
    args = call.get("tool_input") or {}
    subagent = tool in ("Agent", "Task")
    if not subagent and tool not in ("start_thread", "start_remote_control"):
        return
    routes = json.loads((ROOT / "routes.json").read_text("utf-8"))
    # Claude Code sets agent_id only on calls made from inside a subagent.
    if subagent and call.get("agent_id") and routes.get("block_nested_subagents", True):
        record(routes, call, tool, args, "blocked: nested")
        deny(NESTED)
        return
    if subagent:
        # A fork always runs on its parent's model, and a default set for all
        # subagents is already a choice.
        if (not routes.get("subagents", True)
                or str(args.get("subagent_type") or "") not in GENERIC_AGENTS
                or (not args.get("model") and os.environ.get("CLAUDE_CODE_SUBAGENT_MODEL"))):
            return
    held = check(tool, args, routes, str(call.get("transcript_path") or ""),
                 str(call.get("model") or ""))
    path = state_file(str(call.get("session_id", "")))
    now = time.time()
    try:
        old = json.loads(path.read_text("utf-8"))
        state = {k: [t for t in v if now - t < WINDOW] for k, v in old.items()}
    except (OSError, ValueError, AttributeError, TypeError):
        state = {}
    if held:
        kind, message = held
        digest = hashlib.sha256(json.dumps([kind, tool, args], sort_keys=True).encode()).hexdigest()[:24]
        if subagent and kind == "no effort":  # asked once: not every tool takes effort
            key, limit = digest, 1
        elif kind not in ("missing", "no effort"):  # a question is asked once for the same call
            key, limit = digest, 1
        elif subagent:  # counted per call, as subagents often start in parallel
            key, limit = digest, MAX_DENIALS
        else:
            key, limit = "missing", MAX_DENIALS
        seen = state.get(key, [])
        if len(seen) >= limit:
            record(routes, call, tool, args, f"let through: {kind}")
            return
        state[key] = seen + [now]
    elif not subagent:
        state.pop("missing", None)
    # Saved before denying: if it cannot be saved, the call goes through.
    path.write_text(json.dumps(state), "utf-8")
    record(routes, call, tool, args, f"held: {held[0]}" if held else "passed")
    if held:
        deny(message)


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # fail open
        print(f"thread-router: skipped ({type(err).__name__})", file=sys.stderr)
