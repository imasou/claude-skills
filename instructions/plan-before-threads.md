# Plan before starting threads

Text to add to **Project settings > General > Project instructions** in a Claude Project. It asks for the plan that the [thread-planner](../skills/thread-planner/SKILL.md) skill describes.

```
Planning: before starting threads for a request with several parts or a broad goal, use the thread-planner skill if available. Show me the goal and a short table of threads (task, model, effort, what each waits on), using as few threads as possible, and start none until I approve. Skip this for quick questions and single small jobs, or when I say to just go ahead.
```
