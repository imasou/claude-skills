---
name: "model-router"
description: "Load this before every Agent (subagent) call and before starting or running a Claude Project thread, including one-off requests to use a subagent. It picks the cheapest capable model and effort level, so the call does not silently inherit an expensive one."
---

# Model router

You cannot change the model of a session that is already running. Save tokens by choosing the model for each thread or subagent you start.

## In a Claude Project

Work out which role you are in first.

### Coordinator (the project conversation)

Before starting each thread, rate the task with the table under "Pick the model" and request that model when you start it. Threads may need full model ids, so use these unless the project instructions or a thread-router message name others:

- `haiku` row: `claude-haiku-5-5`, effort left unset
- `sonnet` row: `claude-sonnet-5-6`, medium effort
- `opus` row: `claude-opus-5-6`, medium effort

- A model or effort level the user asked for always wins.
- Tell the user in one line what you picked and why.
- Put in the brief that the task was rated for that model, and what would mean it was rated too low.
- Answer quick questions yourself instead of starting a thread. Group small related jobs into one thread, because each thread is a full session.
- If you cannot set a thread's model, say so once. Do not claim to have set it.

### Thread

Once you have read enough to judge the task, check that your own model fits it.

- Too weak (for example, two failed attempts at the same problem): stop, report what you learned, and ask for a stronger model. The user can change it in this thread's model picker. If they ask you to change the model or effort level and you have a tool for that, use it.
- Stronger than needed: mention it in your report so the next similar thread is rated lower. Do not stop to ask, since switching mid-task makes the new model reread everything.
- For side tasks, use subagents as below.

## Before starting a subagent: is delegating worth it?

A subagent starts with no context and has to be briefed. Do the work yourself if it takes one or two tool calls, needs much of this conversation to explain, or is a quick question.

Delegate when the subtask is self-contained and would pull a lot of text into the main context that you only need a summary of.

## Pick the model

Set the `model` and `effort` parameters on the subagent call. The user wants both set each time. Leave `effort` out for Haiku, or if the tool has no such option. A model or effort level the user asked for always wins.

| Model | Effort | Use for |
|---|---|---|
| `haiku` | leave out | Finding files and symbols, searching, summarising logs or docs, running tests and reporting failures |
| `sonnet` | `medium` | Well-specified implementation, writing tests, routine refactors, ordinary bug fixes |
| `opus` | `medium` | Architecture decisions, subtle bugs (concurrency, memory, timing), security review, anything a cheaper model has already failed |

Opus runs at medium effort. Go higher only when you can name why medium would likely fail, such as a medium attempt that already failed, and say that reason in one line. A level the user asked for always wins.

If unsure between two, pick the cheaper one when the result is easy to check, and the stronger one when a wrong answer would be hard to notice.

## Brief it properly

Give the goal, the relevant paths, the constraints, and what to send back. Ask for a short report (findings with file paths and line numbers), not file dumps. Tell it not to start subagents of its own.

- Give one subagent one whole outcome. Split only into parts that do not overlap.
- While it runs, do not repeat its searches or its work.
- If its answer has gaps, send the correction to the same subagent when you can, since a new one starts from nothing.

## Check and escalate

Verify the result before relying on it: run the tests or open the cited lines. If it is wrong, retry once one tier up with what you learned. Do not retry on the same tier repeatedly.

## Limits

- If the `thread-router` plugin is installed, it logs its choices in `~/.claude/thread-router/decisions.jsonl`. Read that file when the user asks what the router did.
- Run subagents in parallel only when their tasks are independent. Each one costs tokens.
- If no subagent tool is available, say so once and carry on normally.
- Outside a Project, if the main model looks far too strong or too weak for the whole session, suggest a `/model` change once, at the start. Switching mid-session loses the prompt cache.
- At the end of a task that used subagents, say in one line which models did what.