# Farmerville

A Roblox farming game. Code lives in this repo and is synced into Roblox Studio with [Rojo](https://rojo.space).

## One-time setup

1. Install [Roblox Studio](https://create.roblox.com).
2. Install [Rokit](https://github.com/rojo-rbx/rokit) (a tool manager), then run `rokit install` in this folder to get Rojo.
3. Install the Rojo plugin in Studio: run `rojo plugin install`, or get it from the Creator Store.
4. Optional: install the Rojo extension for VS Code.

## Working on the game

1. Open a terminal in this folder and run `rojo serve`.
2. Open Roblox Studio with a new Baseplate place.
3. In the Rojo plugin, click **Connect**.
4. Press **Play**. The Output window should show "Farmerville server started" and "Farmerville client started".

Edits you save in `src/` appear in Studio right away.

## Where code goes

| Folder        | Shows up in Studio as                         | Runs on        |
|---------------|-----------------------------------------------|----------------|
| `src/server`  | `ServerScriptService.Server`                  | Server         |
| `src/client`  | `StarterPlayer.StarterPlayerScripts.Client`   | Each player    |
| `src/shared`  | `ReplicatedStorage.Shared`                    | Both (modules) |

File names decide the script type: `*.server.luau` is a Script, `*.client.luau` is a LocalScript, and plain `*.luau` is a ModuleScript.

To build a place file without Studio syncing: `rojo build -o Farmerville.rbxlx`.
