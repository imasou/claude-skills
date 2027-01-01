# claude-skills

A directory of custom Claude skills, plugins and related instructions.

## Skills

| Name | What it does | Status |
|---|---|---|
| [model-router](skills/model-router/SKILL.md) | Picks the cheapest capable model and effort for project threads and subagents. | Small test of model choice passed; no clear token saving measured |
| [thread-planner](skills/thread-planner/SKILL.md) | Plans a large request as threads, with a model and effort for each, and waits for approval. | Not yet tested |

## Plugins

| Name | What it does | Status |
|---|---|---|
| [thread-router](plugins/thread-router/) | Holds each new Claude Projects thread or subagent until a model and effort have been chosen for it. | Live-tested; see its README |

## Instructions

| Name | What it does |
|---|---|
| [thread-model-choice](instructions/thread-model-choice.md) | Project instructions for choosing each thread's model and effort. |
| [plan-before-threads](instructions/plan-before-threads.md) | Project instructions for planning threads before starting them. |

## Using a skill

For Claude Code, copy the skill's folder into `~/.claude/skills/`. For claude.ai, zip the folder and upload it as a skill.

## Adding an entry

1. Put a skill in `skills/<name>/SKILL.md`, with `name` and `description` frontmatter. Put a plugin in `plugins/<name>/`, with its own README.
2. Add a row to the matching table above, including what has and has not been tested.
3. Leave out personal details and credentials. This repository is public.

## License

Released under the [MIT License](LICENSE).
