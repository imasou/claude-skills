---
name: "thread-planner"
description: "Load this before starting any thread for a Claude Project request that has several parts, several steps or a broad goal, such as building, adding or overhauling something, or when asked to plan work into threads. It plans the threads with a model and effort level for each, and waits for approval."
---

# Thread planner

Turn a large request into the fewest threads that reach its goal, and get the user's approval before starting them.

## When to plan

Plan when the request has parts that need separate work, or is too large to finish in one job. Do not plan a quick question or a single small job: answer it, or start one thread. Skip the approval step if the user has said to just go ahead.

## Make the plan

1. State the goal in one line: what the user wants to be true at the end. If two readings would lead to different threads, ask one question first.
2. Split the work into threads. Every thread is a full session that uses the user's usage, so merge steps that share files or context. Keep separate the work that needs a different model, can run at the same time, or must be checked before the next step starts.
3. Rate each thread:

| Model | Effort | Use for |
|---|---|---|
| `claude-haiku-5-5` | leave out | lookups, searches, summaries, renames, formatting, running tests and reporting |
| `claude-sonnet-5-6` | `medium` | well-specified features, ordinary bug fixes, tests, routine refactors, documents, research |
| `claude-opus-5-6` | `medium` | architecture, subtle bugs, code that is hard to check, security, irreversible changes, work a cheaper thread already failed |

Opus runs at medium effort. Go higher only when you can name why medium would likely fail, such as a medium attempt that already failed, and say that reason in one line. A level the user asked for always wins. In the plan, put the reason under the table. Project instructions, or a model the user asked for, override this table.

4. Show the plan and stop:

**Goal:** one line.

| # | Thread | Model, effort | Waits on |
|---|---|---|---|

Under it, say in one line how many threads there are, and name anything the user has to decide. Start nothing until they approve.

## After approval

- Start the threads that wait on nothing. Start each later one when what it waits on has finished, and pass on what it needs to know.
- Give each thread the goal, its own task, what counts as done, and the relevant files.
- If a result changes the plan, say what changed. Ask again before adding threads.
- When all are done, report whether the goal was met.

## Limits

- Only the main project conversation can start threads. In a thread, show the plan and hand it to the coordinator if you can.
- This is guidance. Claude can skip it unless the project instructions also ask for a plan.
