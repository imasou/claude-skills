# thread-router

Holds every new Claude Projects thread, and every general-purpose subagent, until a model and effort level have been chosen for it.

- Thread with no model or no effort level (Haiku is exempt): held, with the choices from `routes.json`.
- Subagent with no model: held, with the same choices.
- Subagent with a model but no effort level (Haiku is exempt): held once. The same call again goes through, since not every version of the tool takes an effort level.
- Haiku for risky-sounding work, Opus for plainly light work, or Fable/Mythos: questioned once. The same call again goes through.
- Subagent whose model costs as much as or more than the session's: questioned once. Haiku is exempt, and so are models the plugin cannot rank.
- A subagent starting its own subagent: always blocked. `"block_nested_subagents": false` allows it.
- Opus above medium effort: questioned once, asking for the reason medium would not do.
- After three holds for a missing choice, the call goes through, so it cannot block a project. Errors also let it through.

It never approves a call, uses the network or stores task text. When a thread is started on a user's message, it reads that message from the local session transcript to judge the choice. It keeps hold times and hashes in the system temp folder.

Each decision is added to `~/.claude/thread-router/decisions.jsonl`: time, tool, session model, chosen model and effort, and the result. No task text is logged, and `"log": false` turns it off. In cloud sessions the file is lost when the session's container is removed.

Edit `routes.json` to change models, for example when new ones come out. Set `"subagent_price_check": false` to skip the price question. Set `"subagents": false` to leave subagents alone, or `"subagent_effort": false` to require only a model for them.

## Limits

- The checks match keywords. A hard task described in plain words is not spotted.
- Subagent types that can define their own model, forks, and calls covered by `CLAUDE_CODE_SUBAGENT_MODEL` are not held.
- It relies on `mcp__hearthbot__start_thread`, an undocumented internal tool name, and on the transcript format. If the first changes, threads are no longer held. If the second changes, only titles and instructions are checked.
- It cannot change the model of a session that is already running.

Tests: `python3 -m unittest discover -s tests`

## Install

From this folder, package the plugin and upload the resulting file to Claude:

```
zip -r ../thread-router.plugin . -x '*__pycache__*'
```

Make sure it is enabled for your account, then restart Claude in the project.

## Status

- Unit tests pass with simulated tool calls.
- In a Claude Project, version 0.1.0 held a thread with no model, one with no effort level, and a Haiku thread for a deadlock.
- In Claude Code, with a stand-in thread tool, version 0.2.0 held a subagent with no model, and questioned a thread using the wording of the user's message.
- The subagent effort level (0.3.0), medium effort for Opus (0.4.0) the price check (0.5.0), and the nested block and log (0.6.0) are covered by unit tests only.
- Versions 0.2.0 to 0.6.0 have not yet been run in a Claude Project.
