# Thread model choice

Text for **Project settings > General > Project instructions** in a Claude Project. It does the job of `thread-router` as an instruction only, and works alongside it. Changes apply to new threads.

```
Model choice for threads

Coordinator: before starting any thread, judge how hard the task is and set the thread's model and effort yourself:
- claude-haiku-5-5 (leave effort unset): lookups, searches, summaries, typos, renames, formatting, running tests and reporting.
- claude-sonnet-5-6, medium effort: well-specified features, ordinary bug fixes, tests, routine refactors, documents, research.
- claude-opus-5-6, medium effort: architecture, subtle bugs (concurrency, memory, timing), numerical or control code that is hard to check, security, irreversible changes, or work a cheaper thread already failed.

Opus runs at medium effort. Go higher only when you can name why medium would likely fail, such as a medium attempt that already failed, and say that reason in one line. A level I ask for always wins.

If unsure between two, pick the cheaper one when the result is easy to check, and the stronger one when a mistake would be hard to notice. A model or effort I ask for always wins. Tell me in one short line which you picked and why. Answer quick questions yourself instead of starting a thread, and group small related jobs into one thread.

Threads: use the model-router skill, if available, when choosing models for subagents. If you fail twice at the same problem, stop, report what you learned and say a stronger model is needed.
```

When model names change, update them here, in `skills/model-router/SKILL.md` and in `plugins/thread-router/routes.json`.
