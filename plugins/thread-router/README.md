# thread-router

Holds every new Claude Projects thread until the coordinator has chosen a model for it.

- No model, or no effort level (Haiku is exempt): held, with the choices from `routes.json`.
- Haiku for risky-sounding work, Opus for plainly light work, or Fable/Mythos: questioned once. The same call again goes through.
- After three holds in a row for a missing choice, the call goes through, so it cannot block a project. Errors also let it through.

It never approves a call, uses the network or stores task text. It keeps hold times and hashes in the system temp folder.

Edit `routes.json` to change models, for example when new ones come out.

## Limits

- It relies on `mcp__hearthbot__start_thread`, an undocumented internal tool name. If that changes, the plugin does nothing.
- It only works if the coordinator loads account plugins. Reports on that conflict.
- It cannot change the model of a thread that is already running, or the coordinator's own model.

Tests: `python3 -m unittest discover -s tests`

## Install

From this folder, package the plugin and upload the resulting file to Claude:

```
zip -r ../thread-router.plugin . -x '*__pycache__*'
```

Make sure it is enabled for your account, then restart Claude in the project.

## Status

The tests pass with simulated tool calls. It has not yet been verified in a real project.
