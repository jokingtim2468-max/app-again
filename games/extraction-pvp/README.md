# Extraction PvP (working title)

An original, fast-paced loot-and-extract PvP game for Roblox.

## Gameplay loop
1. **Lobby** (15 s): sell your stash, buy or equip a weapon at the trader panel.
2. **Raid** (7 min): everyone drops in at a random spot. Grab loot (hold **E** on items), fight other players.
3. **Extract**: stand on a green zone for 6 s to keep your bag. If you die, your bag drops where you fell. If the timer runs out, you lose it.

Controls: hold **Left Mouse** to fire, **R** to reload.

## Files
| Path | What it does |
|---|---|
| `src/shared/Config.luau` | All tuning: raid timer, weapons, loot table |
| `src/server/RaidServer.server.luau` | Map blockout, loot, raid loop, server-checked shooting, extraction, DataStore saves |
| `src/client/RaidClient.client.luau` | Input, tracers, HUD, trader panel |

## Security
The server does its own raycast and checks fire rate, ammo, range and raid state; the client only sends an aim direction. Buy/sell are checked against saved cash on the server.

## Load into Studio
With Rojo: `rojo serve` in this folder and connect from the Studio plugin. Without Rojo: paste each file into a ModuleScript/Script/LocalScript at the location in `default.project.json`. Turn on **Game Settings → Security → Enable Studio Access to API Services** so saves work.

## Not done yet / not tested
- Not run in Studio yet: no live playtest has been done.
- Next: proper map, more weapons + attachments, armor, AI scavs, sounds, mobile controls.
