# 🐝 Natrux — Natro Macro for Linux

🌐 **Website and guide:** https://nezz28.github.io

> **Unofficial project**, not made or supported by the NatroTeam. Made by Nezz27, with Claude (Anthropic).

A Bee Swarm Simulator macro for **Linux**, with Roblox running through **Sober**.
It reuses **Natro Macro's paths, patterns and logic** directly, with its own interface, and can
play in the background while you use your PC.

<p align="center">
  <img src="docs/screenshots/gather.png" alt="Natrux, Gather page: fields, live game view, bag, honey per hour and field settings" width="820">
</p>

<p align="center">
  <a href="#installation">Installation</a> ·
  <a href="#features">Features</a> ·
  <a href="#screenshots">Screenshots</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#common-problems">Common problems</a>
</p>

## Installation

Needs [Sober](https://sober.vinegarhq.org) and git (`sudo dnf install git`, `sudo apt install git` or
`sudo pacman -S git`). The installer knows these systems and their variants:

| System | Background mode |
|---|---|
| Fedora, Nobara (what Natrux is played and tested on) | yes |
| Arch, Manjaro | yes |
| Ubuntu 25.10 and later | yes |
| Debian, Ubuntu 24.04, Linux Mint 22 | no: gamescope is missing or too old, so Roblox stays in front |

```bash
git clone https://github.com/Nezz28/Natrux.git
cd Natrux
bash install.sh
```

Then **log out and log back in**. Start "Natrux" from the app menu, or run `./lancer.sh`.

No git? Download the ZIP of the latest release on the
[Releases page](https://github.com/Nezz28/Natrux/releases), unzip it, then run `bash install.sh`
inside the folder.

### Updating

Natrux checks GitHub when it opens and offers the update (also in Settings → About). By hand:

```bash
cd Natrux
git pull
```

Your settings (`settings/`), recorded paths (`paths/`) and imported patterns (`patterns/`) are kept. You can also save your setup
first: Settings → General → **Export settings…** With a ZIP: download the new release and copy
your old `settings/`, `paths/` and `patterns/` folders into it.

## Features

**Gathering** — Natro's original `.ahk` files live in `natro/` and Natrux runs them as they are:
- all 17 fields, going there (`gtf`) and walking back (`wf`), with the Cannon or Walk method;
- the 12 patterns (CornerXSnake, e_lol, Snake, XSnake, Squares, Diamonds, Lines, Fork, Auryn,
  SuperCat, Slimline, Stationary) and Natro's defaults for each field;
- community patterns: import Natro `.ahk` patterns (Gather, or Settings → Paths);
- presets for Blue, Red and White hives;
- sprinklers (Basic to Supreme), drift compensation, hive balloon, the collecting tool
  (Click / Hold), bag reading from its bar, speed buffs (haste, bear morph, coconut haste).

**Collect / Kill** — Wealth Clock, dispensers, Ant Pass and Ant Challenge, Robo Pass, Memory
Match (Normal, Mega, Extreme, Night), Blender, Sticker Printer, bug run (spiders, ladybugs, rhinos,
mantis, scorpions, werewolf), Vicious Bee, and the bosses: Mondo Chick, King Beetle, Stump Snail,
Coconut Crab. For new amulets you choose: **Keep old**, **Best one** (Natrux compares both) or
**I choose**.

**Boost** — field boosters, Auto Field Boost, hotbar items, Sticker Stack and Wind Shrine.

**Planters** (Boost tab) — like Natro: **Manual** (you pick the planter and field of each of your 3 planters,
with cycles) or **Planters+** (Natrux picks them from your nectars, priorities and allowed
planters / fields). Places them from your inventory, harvests them and picks up the loot.

**Quests** — Black Bear, Polar Bear, Bucko Bee and Riley Bee: reads the quest log, hands in
finished quests, takes new ones, gathers where they need it (and comes back as soon as it's done),
feeds bees exactly what's missing, gives up on fields that take too long (random petals…).

**Beesmas** (Collect tab) — Beesmas collectibles, the snow machine, the Honey Wreath. Two Christmas themes too.

**Always running** — background mode (gamescope), reconnects on disconnects and AFK kicks, waits
for the internet to come back, optional scheduled reconnect.

**Discord** — status messages and an hourly report in the style of Natro's StatMonitor, pings
when something needs you.

Not there yet: Brown Bear and Honey Bee quests.

## Screenshots

Click a picture to see it full size.

| Gather | Hive |
|:---:|:---:|
| <a href="docs/screenshots/gather.png"><img src="docs/screenshots/gather.png" alt="Gather" width="400"></a> | <a href="docs/screenshots/hive.png"><img src="docs/screenshots/hive.png" alt="Hive" width="400"></a> |
| **Collect/Kill** | **Boost** |
| <a href="docs/screenshots/collect.png"><img src="docs/screenshots/collect.png" alt="Collect/Kill" width="400"></a> | <a href="docs/screenshots/boost.png"><img src="docs/screenshots/boost.png" alt="Boost" width="400"></a> |
| **Quests** | **Beesmas** |
| <a href="docs/screenshots/quests.png"><img src="docs/screenshots/quests.png" alt="Quests" width="400"></a> | <a href="docs/screenshots/beesmas.png"><img src="docs/screenshots/beesmas.png" alt="Beesmas" width="400"></a> |
| **Settings** | |
| <a href="docs/screenshots/settings.png"><img src="docs/screenshots/settings.png" alt="Settings" width="400"></a> | |

## Getting started

1. **Roblox settings** (same as for Natro): camera mode **Classic**, movement mode **Default
   (keyboard)**, shift lock off. Play **in fullscreen** if you can (F11 in Sober).
   **Use 1920×1080 (1080p)**: it is the resolution Natrux is tested at, and every button position is
   measured there.
2. **Hive** page: your hive slot (1 = closest to the ramp), your speed (Esc → stats, without
   boosts), your sprinkler and your number of bees.
3. **Settings → Detection** → "Test", in front of your hive. If the hive and the Make Honey button
   are detected, everything works like Natro. Otherwise see Blind mode below.
4. **Settings → Keys** → "Test movement" (F8 in Roblox). If a direction is wrong, click "Detect"
   next to that key.
5. **Gather** page: pick your fields (Natro's settings load by themselves), then press **F1**.
   **F2** pauses, **F3** stops.

<details>
<summary><b>More: background mode, quests, bosses, custom paths, blind mode, screen capture</b></summary>

### Background mode (use your PC while the macro plays)

Settings → **Background** → **Start game in background**. Roblox (Sober) starts in its own
virtual screen made by **gamescope** and joins Bee Swarm by itself. Keys and clicks go into that
screen only, and the image is read from gamescope's own video stream: your keyboard and mouse
stay free. F1 / F2 / F3 work from any window.

- If you don't have a hive yet, the macro claims one (your slot first, otherwise the first free
  one) and saves the slot it took.
- The Gather page shows a live view of the game.
- Close your normal Roblox first. Needs `gamescope` and `python3-xlib` (installed by `install.sh`).
- If something goes wrong, the game screen's log is in `settings/gamescope.log`.

### Quests

Quests page: turn on the quest givers you want. Before each gather, the macro opens the quest log,
reads your quests like Natro does, hands in finished ones, takes new ones and gathers where the
quest needs it. While gathering, the quest log stays open and it comes back as soon as that field
is done. Red / blue / white pollen goes to a field picked from your number of bees. For monster
objectives, it gathers in that monster's field so your bees fight it.

### Bosses and amulets

Collect/Kill page → **Bosses**, with Natro's paths and dodging moves: **Mondo Chick** (Buff or
Kill), **King Beetle** (every 24 h), **Stump Snail** (every 4 days) and **Coconut Crab** (every
36 h). Bosses are found by their health bar, so this needs screen detection. If a boss isn't
there, it tries again 2 hours later.

New amulets (Ant Challenge, King Beetle, Stump Snail shell): **Keep old**, **Best one** (reads both
and takes the new one only if it's better on every stat, otherwise asks you on Discord) or
**I choose** (leaves the window to you). An amulet window found when the macro starts gets Keep Old.

### Custom paths

If a Natro path doesn't work for you (Sober can behave a bit differently from Roblox on Windows),
record your own: Settings → **Paths** → "Record", F8 in Roblox, walk to the field, then F9. Your
path replaces Natro's for that field.

### Blind mode

If screen capture doesn't work or is too slow, the macro keeps going with fixed timings: walking
paths only (the Cannon needs to see its button), a fixed number of camera turns after a reset
(Settings → Detection → "Test a reset"), gathering for the chosen time, then converting for a
fixed time.

### Screen capture on Wayland

On Wayland, apps can't read the screen directly. Natrux uses **PipeWire screen sharing**, like
OBS or Discord: the first time, KDE opens a "Share screen" window; pick your screen and click
**Share**. Your choice is remembered. To pick another screen: Settings → Detection → "Share screen
again". Without the PipeWire packages (`python3-gobject`, `gstreamer1-plugins-base`,
`pipewire-gstreamer`, installed by `install.sh`), it falls back to Spectacle, which is much
slower (about 1 s per picture).

</details>

## Common problems

| Problem | Fix |
|---|---|
| "Cannot open /dev/uinput" | Run `install.sh` again, then log out and back in. |
| F1/F2/F3 do nothing | Same thing: the `input` group isn't active yet. |
| The character doesn't move | The Roblox window must be in front (or use background mode). |
| The camera faces the wrong way after a reset | Settings → Detection → "Test a reset". |
| Stuck at the hive, camera moving up and down | Settings → Detection → "Test": the capture should say `pipewire (Wayland)`. If not, run `install.sh` again. |
| It misses the cannon | Use the "Walk" method (Hive page). |
| It doesn't end up in exactly the right spot | Check the speed; otherwise record a custom path. |
| Wrong amount typed when feeding bees | Settings → Keys → Typing numbers: "With Shift (AZERTY)". |

## Security and privacy

- **No account access.** The only network use: GitHub (updates, read only)
  and your optional Discord webhook (HTTPS), which only receives short status messages.
- **Screen:** the macro only reads the screen you share (PipeWire) or the gamescope screen. Images
  stay on your PC; debug screenshots go to `settings/`, which is not published (`.gitignore`).
- **Keyboard permissions (important):** `install.sh` adds your user to the `input` group and lets
  it use `/dev/uinput`. That is what allows the virtual keyboard and the F1/F2/F3 hotkeys, but it
  also means **any program you run can read every key you type and simulate input**. Only run
  programs you trust while this is set up. To undo it, run `bash uninstall.sh`.
- **Natro scripts:** `.ahk` files are translated to Python and run in a restricted mode: they can
  only use the macro's own actions (walk, keys, waits), not files, the network or other programs.
  Imported patterns are tried without the game first and can only press game keys.
  Still, only use path/pattern files from sources you trust.
- **Your settings** (`settings/`: webhook URL, screen-sharing permission, logs) and your recorded
  paths (`paths/`) are excluded from git.

## License and credits

The paths, patterns and default values come from **Natro Macro** by the NatroTeam
(https://github.com/NatroTeam/NatroMacro), under the GNU GPL v3. Natrux is therefore also
distributed under the **GPL v3** (`LICENSE` file).

The interface uses the **Geist** and **Geist Mono** fonts by Vercel, under the SIL Open Font
License (`ui/fonts/OFL.txt`). Natrux copies them to `~/.local/share/fonts/natrux` the first time
it starts.
