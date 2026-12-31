# Evaluation

Claude Code 2.1.358, Sonnet main model, three one-line requests to use a subagent (a search, writing tests, a race condition), three runs of each per setup. The wording of the test-writing and race-condition requests differed slightly between setups. Subagent calls were recorded and not run.

| Setup | Subagent calls with the expected model |
|---|---|
| Nothing installed | 0 of 9 (all inherited the main model) |
| Skill installed, previous description | 0 of 9 (the skill never loaded) |
| Skill installed, current description | 9 of 9 |
| Skill text added to the system prompt | 9 of 9 |
| `thread-router` only | 9 of 9 |

These runs used the description before effort levels were added to it.

A later comparison of cost on three small tasks showed no clear saving from the skill or the plugin.

Not measured: token savings on real work, longer or less clear-cut tasks, Claude Projects threads, or the effect beside project instructions that already ask for a model choice.
