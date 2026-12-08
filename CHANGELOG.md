# Changelog

## v1.2 — new look

- **Ultra modern interface**: menus in a bar at the top, rounded tiles, white pill for the
  selected option, Geist fonts. Start becomes Pause / Stop while the macro runs.
- **Themes** (Settings → General → Theme): *Ultra modern* (dark) or *Frutiger Aero* (sky blue,
  white panels, aqua and lime green). Natrux restarts to apply it.
- **Your own game pictures** (Settings → General → Game images): put Bee Swarm pictures in
  `assets/fields/` and `assets/game/` and Natrux shows them for fields, collectibles, boosters,
  bosses and quest givers. These folders are never published.
- **Game pictures recognised automatically**: decals downloaded into `assets/` (named
  `… [number].png`) are matched by their number — field badges, dispensers, boosters, Mondo Chick,
  Stump Snail, quest givers, Beesmas items and a picture next to each page title. Never published.
- **Switches** redrawn: the knob now sits inside its track.
- **Gather page in tiles**: your 3 fields (click one to edit it), the live game view, the bag
  as a ring, honey per hour with a small chart, time and cycles, and the selected field's settings.
- **Honey per hour**: read from the game's honey counter after each cycle (needs `tesseract`).
- **Drift compensation** per field, like Natro: after each pass of the pattern, the macro walks
  back to its Supreme Saturator if you drifted away from it.
- **Walking back from a field**: the macro first goes back to its Supreme Saturator, so Natro's
  path home starts from inside the field. Keys are held at least 40 ms (quick presses, like E to
  get into a cannon, could be missed under Sober). If the hive still isn't found, the macro saves
  where the walk ended in `settings/debug_walkback.png`.

## v1.1 — bosses

- **Bosses**, like Natro: Mondo Chick (Buff or Kill, with loot), King Beetle, Stump Snail and
  Coconut Crab. They are found by their health bar, which also works under Sober.
- New **Beesmas** menu (coming soon).
- Menus named like Natro: **Collect/Kill** (collectibles and bosses) and **Boost** (field
  boosters and hotbar).
- **Reset under Sober:** keys are sent more slowly, and if the Roblox menu stays open the
  macro closes it and tries again.
- **At the hive under Sober:** the macro also recognizes the "Make Honey" / "Collect Pollen"
  button, and turns the camera away from the hives by looking for the honeycomb wall.
- **Cannon:** if it isn't found 4 times, the macro walks instead of stopping.
- **natro/paths** is now included in the download (v1.0 was missing it).
- Closing the game screen stops the macro cleanly instead of showing an error.

## v1.0 — first release

Natrux is a Bee Swarm Simulator macro for Linux (Sober), based on Natro Macro.

- **Gathering like Natro:** Natro's field paths, gather patterns and per-field settings,
  sprinklers, converting, hive balloon, collectibles (Wealth Clock, dispensers, Ant Pass,
  Robo Pass) and field boosters. The collecting tool clicks continuously while gathering.
- **Quests:** repeatable quests from Black Bear, Polar Bear, Bucko Bee and Riley Bee.
- **Screen capture on Wayland:** PipeWire screen sharing (same method as OBS), Spectacle as backup.
- **Background mode:** Roblox runs in its own virtual screen (gamescope) so you can keep using
  your PC. Live game view, automatic hive claim, private server link, and **F1 starts Roblox**
  if it isn't open.
- **Easier to use:** 6 menus, Settings in tabs (General, Detection, Background, Log, About),
  field icons, import / export of your settings.
- **Safety:** Natro scripts run in a restricted mode, personal settings are never published,
  `uninstall.sh` removes the keyboard permissions.

Unofficial project, not made or supported by the NatroTeam. Made by Nezz27, with Claude (Anthropic).
