# 🐝 Natrux — Natro Macro for Linux

> **Unofficial project**, not made or supported by the NatroTeam. Made by Nezz27, with Claude (Anthropic).

A Bee Swarm Simulator macro for Nobara / Fedora, with Roblox running through **Sober**.

It reuses **Natro Macro's paths, patterns and logic** directly. Natro's original `.ahk`
files live in `natro/`, and Natrux runs them as they are:
- all 17 fields, going there (`gtf`) and walking back (`wf`);
- the 12 patterns: CornerXSnake, e_lol, Snake, XSnake, Squares, Diamonds, Lines, Fork,
  Auryn, SuperCat, Slimline, Stationary;
- Natro's default settings for each field: pattern, size, width, sprinkler position and
  distance, camera rotation;
- the Cannon or Walk method, the hive slot (1 to 6) and the number of bees;
- placing Basic, Silver, Golden, Diamond and Supreme sprinklers;
- resetting with camera alignment, converting, the hive balloon;
- collectibles (Wealth Clock, dispensers, Ant Pass, Robo Pass) and field boosters;
- reading the bag from the color of its bar, like Natro;
- repeatable quests from Black Bear, Polar Bear, Bucko Bee and Riley Bee (Quests page);
- the collecting tool clicks continuously while gathering (Hive page: Click / Hold / Off).

Not there yet: Brown Bear and Honey Bee quests, and planters.

## Screenshots

### Gather
![Gather: fields, live game view, bag, honey per hour and field settings](docs/screenshots/gather.png)

### Hive
![Hive: hive slot, movement and gear](docs/screenshots/hive.png)

### Collect/Kill
![Collect/Kill: clock, dispensers, Memory Match, bug run and bosses](docs/screenshots/collect.png)

### Boost
![Boost: field boosters, hotbar and Sticker Stack](docs/screenshots/boost.png)

### Quests
![Quests: Polar Bear, Black Bear, Bucko Bee and Riley Bee](docs/screenshots/quests.png)

### Beesmas
![Beesmas: collectibles and the Honey Wreath](docs/screenshots/beesmas.png)

### Settings
![Settings: automation, keys, Discord, look, detection, background mode, paths, log](docs/screenshots/settings.png)

## Installation

Needs Nobara / Fedora, [Sober](https://sober.vinegarhq.org) and git (`sudo dnf install git`).

```bash
git clone https://github.com/Nezz28/Natrux.git
cd Natrux
bash install.sh
```

Then **log out and log back in**. Start "Natrux" from the app menu, or run `./lancer.sh`.

No git? Download the ZIP of the latest release on the
[Releases page](https://github.com/Nezz28/Natrux/releases), unzip it, then run `bash install.sh`
inside the folder.

## Updating

```bash
cd Natrux
git pull
```

Your settings (`settings/`) and recorded paths (`paths/`) are kept. Restart Natrux after updating.
You can also save your setup first: Settings → General → **Export settings…**

With a ZIP: download the new release and copy your old `settings/` and `paths/` folders into it.

### Messages from the developer

Natrux (installed with `git clone`) checks GitHub when it opens and every 5 minutes. If the
developer posted a message in `notices.json`, it shows up once in a window and in the log. Nothing
is sent from your PC: Natrux only reads that file. To post one (maintainer):

```bash
python3 tools/notify.py "Title" "Message"        # add --warning for an important one, --days 3 to expire
git add notices.json && git commit -m "Message for Natrux users" && git push
```

## Roblox settings (same as for Natro)

- Camera mode: **Classic**, movement mode: **Default (keyboard)**.
- Shift lock off (unless you turn it on for a field).
- Play **in fullscreen** if you can (F11 in Sober).

## Screen capture on Wayland

On Wayland, apps can't read the screen directly. Natrux uses **PipeWire screen
sharing**, the same method as OBS or Discord: the first time it needs the screen, KDE opens
a "Share screen" window. Pick your screen and click **Share**. Your choice is remembered,
so it won't ask again. To pick another screen: Settings → Detection → "Share screen again".

If the PipeWire packages are missing (`python3-gobject`, `gstreamer1-plugins-base`,
`pipewire-gstreamer`, installed by `install.sh`), the macro falls back to Spectacle, which is
much slower (about 1 s per ).

## Getting started

1. **Hive** page: your hive slot (1 = closest to the ramp), your speed
   (Esc → stats, without boosts), your sprinkler type and your number of bees.
2. **Settings → Detection** → "Test". Switch to Roblox, in front of your hive. If the hive and the
   Make Honey button are detected, the macro works like Natro. Otherwise it switches to
   blind mode (see below).
3. **Settings → General** → "Test movement" (F8 in Roblox). If a direction is wrong, click
   "Detect" next to that key.
4. **Paths** page → "Test" on your field (F8 in Roblox): the macro goes there and back.
5. **Gather** page: pick your fields (Natro's settings load automatically), then press
   **F1** in Roblox. **F2** pauses, **F3** stops.

## Blind mode (no screen detection)

If screen capture doesn't work or is too slow, the macro keeps going with fixed timings:
- walking paths only (the Cannon method needs to see the cannon button);
- after a reset, as many camera rotations as you chose (Settings → Detection →
  "Test a reset"): the camera must face away from your hive;
- gathering for the chosen time, then converting for a fixed time.

## Background mode (use your PC while the macro plays)

Settings → **Background** → **Start game in background**. Roblox (Sober) starts in its
own virtual screen made by **gamescope** and joins Bee Swarm by itself. The macro sends its keys
and clicks into that screen only, and reads the image from gamescope's own video stream: your
keyboard and mouse stay free. Press **F1** once Bee Swarm has loaded (F1 / F2 / F3 work from any
window).

- If you don't have a hive yet, the macro claims one (Hive page: your slot first, otherwise the
  first free one) and saves the slot it took.
- Settings → **Log** shows a live view of the game, so you can check that everything goes well.
- Close your normal Roblox first.
- "Show the game window" off = fully invisible (gamescope headless).
- Needs `gamescope` and `python3-xlib` (installed by `install.sh`).
- If something goes wrong, the log of the game screen is in `settings/gamescope.log`.

## Quests

Quests page: turn on the quest givers you want. Before each gather, the macro opens the
quest log (top-left menu), reads your quests like Natro does, hands in finished quests, takes
new ones and gathers where the quest needs it (for 5 minutes by default). Red / blue / white
pollen goes to a field picked from your number of bees (Hive page). For monster objectives,
it gathers in that monster's field so your bees fight it.

To click in the game menus, the macro uses a virtual pointer (like a tablet). It works best
with Roblox in fullscreen on your main screen.

## Bosses

Collect/Kill page → **Bosses**, with Natro's paths and dodging moves:

- **Mondo Chick** (every hour, during the first 14 minutes): *Buff* stays 2 minutes for the
  Mondo buff, *Kill* fights it and then picks up the loot (left, right, random or not at all).
- **King Beetle** (every 24 h), **Stump Snail** (every 4 days, fought for 10 minutes per try
  by default) and **Coconut Crab** (every 36 h).

The macro finds a boss by its health bar, so this needs screen detection. If a boss isn't
there, it tries again 2 hours later. For new amulets (Ant, King Beetle, Stump Snail shell) you choose: Keep old, Best one (Natrux
compares both and asks you when it's unsure) or I choose (it leaves the window and pings you).

The **Beesmas** menu (Beesmas collectibles) is coming soon.

## Custom paths

If a Natro path doesn't work for you (Sober can behave a bit differently from Roblox on
Windows), record your own. Paths page → "Record", F8 in Roblox, walk to the field, then
F9. Your path replaces Natro's for that field.

## Common problems

| Problem | Fix |
|---|---|
| "Cannot open /dev/uinput" | Run `install.sh` again, then log out and back in. |
| F1/F2/F3 do nothing | Same thing: the `input` group isn't active yet. |
| The character doesn't move | The Roblox window must be in front. |
| The camera is facing the wrong way after a reset | Settings → Detection → "Test a reset". |
| Stuck at the hive, camera moving up and down | Settings → Detection → "Test": the capture should say `pipewire (Wayland)`. If not, run `install.sh` again. |
| It misses the cannon | Use the "Walk" method (Hive page). |
| It doesn't end up in exactly the right spot | Check the speed; otherwise record a custom path. |

## Security and privacy

- **No account access, no network** except the optional Discord webhook (HTTPS only), which
  only receives short status messages. Nothing is sent anywhere else.
- **Screen:** the macro only reads the screen you share (PipeWire) or the gamescope screen.
  Images stay on your PC; debug screenshots go to `settings/`, which is not published (`.gitignore`).
- **Keyboard permissions (important):** `install.sh` adds your user to the `input` group and lets
  it use `/dev/uinput`. That is what allows the virtual keyboard and the F1/F2/F3 hotkeys, but it
  also means **any program you run can read every key you type and simulate input**. Only run
  programs you trust while this is set up. To undo it, run `bash uninstall.sh`.
- **Natro scripts:** `.ahk` files are translated to Python and run in a restricted mode: they can
  only use the macro's own actions (walk, keys, waits), not files, the network or other programs.
  Still, only use path/pattern files from sources you trust.
- **Your settings** (`settings/`: webhook URL, screen-sharing permission, logs) and your recorded
  paths (`paths/`) are excluded from git.

## License and credits

The paths, patterns and default values come from **Natro Macro** by the NatroTeam
(https://github.com/NatroTeam/NatroMacro), under the GNU GPL v3. Natrux is therefore
also distributed under the **GPL v3** (`LICENSE` file).

The interface uses the **Geist** and **Geist Mono** fonts by Vercel, under the SIL Open Font
License (`ui/fonts/OFL.txt`). Natrux copies them to `~/.local/share/fonts/natrux` the first
time it starts.
