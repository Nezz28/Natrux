# Changelog

## Unreleased

- New look on every page and theme: quieter colors with honey yellow as the only accent, a flat top bar with
  Start / Pause / Stop and their keys, lists instead of boxes in boxes, switches drawn by Natrux (the window also
  opens a little faster). Gather shows the whole game picture with the current step under it, and the bag is a
  honeycomb cell that fills with honey.
- The window adapts to its size: in full screen the cards go on two columns, in between the page stays in the
  middle, and Gather gives the game picture all the room without empty bands and shows the last steps of the
  macro. Stretching the window is also much smoother: only the page you see is redrawn.
- Collect/Kill and Beesmas are sorted into groups with full rows: Honeystorm and the Winter Memory Match are no
  longer alone at the bottom.
- Looking for a planter that is gone, Natrux pressed E on whatever was nearby: Bee Bear, or the egg shop. The
  dialogue or the shop stayed open, the camera was stuck there even after a reset, and the character then
  walked anywhere (« Your hive isn't in view », « Cannon not found » again and again). It now reads the text
  next to the E and ignores characters and shops, closes any dialogue or shop before a reset, no longer counts
  a dialogue as a harvest, and forgets a planter it couldn't find 4 times in a row.
- The installer also works on Debian, Ubuntu, Linux Mint, Arch and Manjaro, not only Fedora / Nobara, and the
  messages about a missing package give your system's own command. Background mode needs gamescope, which
  Debian and Ubuntu 24.04 don't have (or too old): Natrux then plays in the normal Roblox window.
- Drift in the field, the main cause: the Haste icon was only recognised while its grey background was still
  mostly full. Once it had drained, Haste ×10 was read as no Haste and every step was twice too long; and
  the music note or the grey petals next to it could be taken for a Haste. Natrux now looks for the running
  man himself, in his place in the icon, down to the last second of the buff. One late screen frame no
  longer makes a whole walk use the normal speed either, and a yellow reflection is no longer a Haste+.
- Walk back stopping short of the hive: when Haste ended on the way, Natrux still counted it for 2 seconds and
  stopped too early. It now reads on the icon how much time is left.
- Honey per hour: the game writes the honey counter in a slightly bigger font since Beesmas, and Natrux
  could no longer read it most of the time. It knows both now. Buying something no longer drops the figure to 0
  for the rest of the session, and an unreadable counter is tried again after 10 seconds.
  The Discord report writes N/A instead of 0 when the counter was never read.
- Beesmas 2026 (ready from the Test Realm):
  - The new bee window (Stats / Use Item tabs) is closed again when a click opens it by mistake.
  - Natrux never clicks the event button on the right edge of the screen (gingerbread and countdown).
  - New quest menu: Natrux recognises it by its « Quest Menu » title (or reads the title), and judges a
    finished objective by the end of its bar, so the flashing greens of a finished objective and the
    green part of an objective in progress no longer fool it. The old menu is still read.
  - Feeding bees for quests goes through View Hive: R at the hive, click a bee, « Use Item », click the
    item, then the usual amount window. No more scrolling through the inventory. If any step fails (for
    example before the update reaches the game), Natrux feeds from the inventory like before.
    Switch and « Test: feed 1 Blueberry » button on the Quests page.
- Quest bars: an objective in progress (green start, red end) was sometimes read as finished.
- Test buttons (paths, movement, reset, feeding) start right away when the game runs in the background:
  there is no Roblox window to press F8 in.
- Natrux waited for Bee Swarm to load forever (« Still not seeing the Honey/Pollen bar »): since mid-December
  Roblox draws the word « Pollen » one pixel off in places, and Natro's picture of it no longer matched.
  Natrux now knows both, and reads the word if Roblox changes it again. The height of the top bar, which
  most readings rely on, is measured again instead of guessed.
- Camera after a reset: Natrux now leaves the hive the way Natro does, facing the hives with the cannon ramp on
  the right. You respawn already facing your hive, so the camera no longer turns at all; it used to spin to
  look for the hive wall, sometimes ended up backwards, then missed the cannon and walked to the wrong field.
  With an empty bag, it no longer spins around looking for the common spawn once it knows you have a hive. The
  cannon is tried 10 times, like Natro, before walking instead. If it's missed, the views and the walk are
  saved in settings/debug_camera.png and settings/debug_cannon.gif.
- Drifting out of the field: since mid-December Natrux read every Haste as x1, because Roblox draws the stack
  numbers slightly differently and Natro's pictures of them no longer matched. At Haste x7 every step was half
  as long again as it should be, with every pattern. The number is now recognised by its shape.
- Auryn pattern: one stretch of the return loop was three times too short (in Natro too), so each pass ended
  about 15 tiles from where it started. It now ends where it began.
- Drift compensation looks further for your sprinkler when it isn't near the middle of the screen; it used to
  give up beyond 5 or 6 tiles and never came back.
- Inventory: with the new « Grid View » ticked, Natrux found no planter at all, because the grid only shows
  icons and Natrux reads names. It now unticks it by itself before looking for an item.
- No more useless reset at the start: after claiming a hive, or when Natrux has just checked yours, it already
  stands in front of it and leaves right away, like Natro.
- Beesmas Feast: the cannon flight lands right at the edge of the ledge, so Natrux ended in the ditch next to the
  table, or walked over the edge. It now steps back in front of the ledge before lining up against the walls. If a
  collection is still missed, its flight is saved in settings/debug_collect_<name>.gif.
- Time left before a collection (« Use the Wealth Clock (58:27) ») is read again in 1080p: Natrux goes there once,
  notes the time and only comes back when it's ready. It used to make a second trip, then return every 15 minutes.
- Honey Wreath: after it, Natrux goes back to the hive with a reset instead of Natro's walk, which ended
  stuck behind a hive. The hive was never found and Natrux reset anyway, 20 s later.
- Claiming a hive: when the chosen hive is taken, Natrux now tries hive 3 first (Natro's paths end in
  front of it), then 2, 4, 5, 6, and hive 1 last. It used to take the first free one from hive 1, in the
  corner by the cannon ramp, where the walk back to the hive gets stuck.

- Stray clicks: Natrux took the game's red « ? » button (in front of a yellow hive) and the « Discard »
  button of a sticker for the close button of a bee's window. It opened the tutorial, which hid the hive
  and the cannon, or asked to throw a sticker away. It now checks the shape of the close button and
  never clicks the « ? ».
- Natrux never answers « Yes » to a question that would make you lose something (« Permanently discard… »).
- The tutorial, the inventory and stickers are closed if they were left open.
- Natrux uses your desktop's mouse cursor theme, even when KDE or GNOME announces an old one to X11 apps.
- Walking back to the hive: Natrux looks for your hive on both sides. It only went left, so when the path
  ended a little too far left it walked away from your hive, then reset.
- Less time away from the field:
  - Inventory: Natrux reads the scrollbar to know where it is, jumps straight to where it last found an
    item, and otherwise searches page by page, starting near the planters (it went down one notch at a
    time from the top).
  - Resets: it carries on as soon as your hive's button shows up (« Respawn delay » is now a maximum)
    and turns the camera faster.
  - Converting: the end is checked 4 times per second, and the 3 s pause afterwards is gone.
  - Start: no second reset right after the hive check, no start delay in background mode.
  - The log sums up each cycle: time in the field, and where the rest went.
- Inventory: items cut off at the bottom of the list are scrolled into view before being dragged (the
  planter wasn't placed), and the scrollbar is no longer read as part of the name, which made Natrux
  miss items that were on screen (Red Clay Planter…).
- Planters: Natrux checks your inventory before walking to the field. A missing planter is skipped for
  30 min and the next one is used; when there is none left to place, it goes straight to gathering.
- Planters: a harvest only counts once the planter is really gone. Before, if E or « Yes » didn't
  register, Natrux forgot the planter and left it in the field. It now waits longer for the question
  (slower under Sober), clicks again if needed, checks the E button then your inventory, and comes
  back in 10 min if the planter is still there. « Full » planters are no longer harvested early when
  the « No » button isn't recognised. If the character walks past the planter it steps back, and the
  search turns properly. « Harvest now » works on planters that aren't full and doesn't wait for the
  next try. Natrux says so when planters are ready but Planters is Off.
  A Yes / No question left open (it darkens the screen, so the hive and the cannon weren't seen any
  more) is now closed before each reset.
- Discord: no more duplicate reports. Two open Natrux windows each sent their own: only one can be
  open now (it offers to close the other, even one left without a window). At most one hourly report
  per hour, and « Send a report now » ignores repeated clicks for 20 s.
- 1920x1080 detection: one failed first look at the top bar (dark or red-tinted screen) made Natrux
  read everything 22 px too high for the whole session, so buffs, Haste, Make Honey and the hive
  were missed. It now keeps looking until the Pollen label is really found, and uses the usual
  position meanwhile. The Roblox "Disconnected" window is also recognised on bigger screens (2560x1440).
- Quests in Clover, Stump and Cactus: no more drifting away. They used a corner pattern that moved
  the character about 9 tiles further at each pass; the new CenterSweep pattern ends where it
  started, and Drift compensation is on there.
- Starting the macro with Roblox closed: Natrux no longer stays on « Waiting for Roblox to load Bee
  Swarm » when the game is loaded but the top bar is in front of something dark (a black hive…).
- Honey / hour tile: a real curve of the honey made this session and the session's total, instead of
  bars that were only decoration while the macro was stopped.
- Open and save windows are your desktop's own (KDE, GNOME…) instead of the old grey one, and start in
  Downloads or the last folder you used.
- Community patterns: import Natro `.ahk` patterns from Gather or Settings → Paths. Each file is
  checked and tried without touching the game first, can only press game keys, and is kept in
  `patterns/` (not touched by updates). If the author's `default.json` is next to it, Natrux offers
  those field settings. If an imported pattern fails in the field, the macro goes on with Snake.
- Gather presets for Blue, Red and White hives: fills your fields for your number of bees.
- Start with the computer: Settings → General opens Natrux when you log in and, if you want, opens
  the game and starts the macro.
- Planters in Pineapple (cannon): the character no longer lands on Mountain Top and walks into the
  Sticker Printer. Natro's path turned the camera in mid-air, which takes longer under Sober, so the
  glider opened too late; it now flies like the gathering path and turns once landed.
- Drift compensation no longer follows another player's Supreme Saturator out of the field. Right
  after placing yours, Natrux notes where the others are; it then keeps the same sprinkler from one
  image to the next, ignores cyan things too big to be one (bubbles, balloons, hives) and anything
  far from the middle of the screen, and stops if it isn't getting closer or has walked far enough.
- Drift compensation at 1080p: the sprinkler search only reads the middle of the screen (about 4x
  faster), so the character overshoots less when it walks fast, and a short second correction
  follows if it did. The sprinkler's glow changes colour, so several images are tried before giving up.
- Live view: the resolution label shows the real size of the game's image, follows the setting, and
  says when a new resolution needs a game restart.
- Amulets: a window found between two gathers follows that amulet's own setting (its name is read
  in the title) instead of always Keep Old. With « I choose », one missed image no longer makes
  Natrux click Keep Old for you. The Replace button is no longer mixed up with green grass behind it.
- Top bar: 6 tabs instead of 8. Beesmas is now inside Collect and Planters inside Boost, with
  sub-tabs next to the page title.
- Stat Monitor: Tide Power (the Tide Popper's stacks, 1 per bubble popped, up to 500) is read from
  the buff bar and shown in the BUFFS panel next to Tide Blessing (the wave). Its reference icon
  was taken from a real capture (`ui/buffs/tidepower.png`); found with the right number on 6
  captures.
- Planters+: Natro's automatic planters, as a third mode of the Planters tab. Nectar priority with
  a minimum % each and Natro's Blue / Red / White presets, allowed planters, allowed fields (by bee
  zone), max planters, harvest every X hours / Auto / Full grown, Gather planter loot. Natrux reads
  your nectars on their buff icons (Natro's colours and fill height), places planters for nectars
  under their minimum in priority order, then tops up the lowest; it rotates between the allowed
  fields of a nectar and takes the best allowed planter for the field (Natro's tables), tries
  another planter or field when one is missing or taken, and in Auto harvests early when a nectar
  is about to overflow. Harvest times use Natro's formulas.
- Planters tab, laid out like Natro's: mode Off / Manual, a grid with one row per slot (S1–S3)
  and one column per cycle (Cycle #1–#3, three pages for 9 cycles), each cycle with its planter,
  field and Full / Timed; on the right the current cycle of each slot (‹ ›), « Gather planter
  loot », « Harvest every » for Timed cycles, and what is planted now with its time left. Natrux
  walks there with Natro's « gtp » paths, takes the planter from the inventory, places it
  (« Yes »), handles « 3 planters already » / « already a planter here », harvests when full grown
  (Natro's grow times; « No » and back in 20 min if the game says it isn't full) or after the
  interval, looks around for the planter if it isn't right there, forgets a planter you took by
  hand, and picks up the loot. The Stat Monitor shows the planters too.
- A bee's info window opened by a stray click is closed (red X next to the bee's name), after
  resets, at the start of gathering and every cycle.
- Quests: gathering for a quest now moves around the field, like Natro, so Bloom petals get picked
  up. Clover, Stump and Cactus used Natro's « Stationary » default (meant for a sprinkler setup) and
  the character stood still; they now use CornerXSnake. A field you set up in Gather keeps your
  own pattern.
- Stat Monitor: new buff reader (`core/buffbar.py`). Natro's tiny pixel templates needed exact
  colours and several were missing, so Focus, Bomb Combo, Balloon Aura, Inspire, Wealth Clock,
  Bubble Bloat and the nectars always read 0 under Sober. Natrux now compares each 38 px icon of the
  buff bar with the full Stat Monitor icons (drawing and outlines only, since the coloured background
  empties as the buff runs out), tells red / blue / white boosts apart, reads the stack numbers
  (« x36 », « x3.84 ») with tesseract in one pass, and gets the nectar % from the background
  height. Tested on 7 real screenshots: every buff found, no false ones. It runs in its own thread
  and saves `settings/debug_buffbar.png` with what it recognised.
- Walking speed: Haste is still counted at the end of the buff, when the icon's light-grey
  background has emptied (it was read as no Haste, so Natrux walked too far). Natrux then looks for
  the running-man drawing (a few ms, at most 4 times a second); stacks x2–x10 still use Natro's
  digits, no number = x1.
- Stat Monitor: the honey graphs' axis no longer shows the same value on every line
  (« 55.5T » × 5 → 55.46T, 55.47T…).
- « Check now » (Settings → About) always says what happened next to the button: checking,
  up to date, update found, or why it failed (no internet, git missing, ZIP install, files changed
  on this PC…). Before, a failure was only written in the Log, and a copy without a tracked branch
  said « up to date » even when it wasn't. git can no longer hang on a password prompt, and a folder
  installed with sudo no longer blocks it.
- AFK kicks (« disconnected for being idle 20 minutes », error 278) are told apart from other
  disconnects: tesseract reads the dialog once it's detected, for the right Discord message.
- Disconnections are seen within ~10 s: Roblox's error window (dark grey box with a white Reconnect
  button) is recognised by its colours, not only by tesseract. If the internet is down, Natrux waits
  for it to come back (up to 3 h) before rejoining, without using up its 5 tries.
- New Christmas themes (Settings → Appearance): « Beesmas » (pine-night green, Beesmas red, honey
  gold) and « Beesmas Red » (Beesmas red background, pine green buttons). Both have a string of
  lights under the top bar and the Christmas logo (`ui/icon_beesmas.png`).
- An amulet window already on screen when the macro starts (or after claiming the hive) gets
  Keep Old.
- Feeding gives only what the quest still needs: Natrux reads the bar (« 12/30 » → feeds 18)
  instead of Natro's 100. If it can't read the bar, or the box doesn't show the right number, it
  feeds nothing.
- No more Update button in the top bar (updates stay in Settings → About).
- Feeding: digits are typed with Shift on AZERTY keyboards (your desktop layout, or Settings →
  Keys → Typing numbers). It only cancels if it clearly reads another number in the box.
- Quests: « Give up a field after (min) » (30 by default). When a quest field takes longer than that
  in total (things that spawn at random, like petals), Natrux leaves it for 2 h, goes back to your
  fields and tells you on Discord. It starts over with the next quest.
- Fewer resets, like Natro's HiveConfirmed: once Natrux knows it's in front of its hive (walk back
  found « Make Honey », or a reset worked), the next reset is skipped until it leaves the hive.
- Facing away from the hives after a reset works better with a decorated hive (the detailed log
  shows the hive wall scores).
- Quests: Feed objectives (e.g. Bucko's « Feed Blueberries »), like Natro's nm_Feed: inventory,
  drag the item onto a bee, type 100, Feed. Under Sober the inventory rows are bigger than Natro's
  pictures, so the item is also found by reading its name with tesseract.
- The pictures in `assets/game/` are now published with Natrux.
- Amulet choice for the Ant Challenge, King Beetle and Stump Snail: Keep old, Best one (reads
  both amulets with tesseract and takes the new one only if it's better on every stat, otherwise
  leaves it to you with a Discord ping) or I choose (leaves the window and pings you).
- Live game view (Gather): the LIVE / resolution tags and the bottom bar are drawn into the game
  picture, so there are no more black boxes around them.
- Amulets: Natrux always clicks Keep Old after the Ant Challenge, King Beetle and Stump Snail
  (Shell; like Natro, the Shell window also tells it the snail is dead). It clicks Keep Old until
  the window is really gone, and checks for a window left open (after a reconnect, too). The Keep Old button is found by its colours (red Keep Old next to green Replace, under
  the yellow panel), or by reading its text with tesseract.
- Quests: while gathering for a quest, the quest log stays open and Natrux goes back as soon as
  that field's bars are Complete (walking or resetting, as set on the Quests page), instead of
  always waiting out the trip time. Can be turned off on the Quests page.
- Quests: after handing in a finished quest, Natrux talks to the bear again right away to take the
  next one, and goes back for it if the quest log is still empty.
- Gather page fits in the window, no more scrolling: field settings on 3 columns, Bag and
  Honey / hour stacked on the left, and a bigger window makes the live game view bigger.
- Pictures on every page: the page titles, the title of every card (Hive, Quests, Settings…)
  and the Settings menu. Natrux draws its own where Natro has none: honey (Honey/hour, Honey
  Dispenser, Honeystorm), Royal Jelly, hive, bag, settings, keys, theme, screen, paths, log,
  Memory Match and hotbar.
- Natrux no longer needs the `assets/` folder: Natro's pictures now cover the fields (Gather,
  Vicious Bee), boosters, bears, Stump Snail, Honey/hour, planters and nectars. The app's own
  fonts and logo moved to `ui/`. `assets/game` and `assets/fields` stay optional for your own
  pictures.
- Every tile and card now has a picture: Natro's icon when there is one, otherwise a coloured
  badge with the initials (dispensers, Beesmas, Memory Match, bug run, Vicious Bee fields,
  machines). Put your own `assets/game/<name>.png` to replace a badge.
- Natro's own pictures (nm_image_assets) now show in the app where you have no game picture of
  your own: Blender and Wind Shrine items (next to each slot), Wealth Clock, Mondo Chick…
- Tiles have a visible outline (it was invisible in the Frutiger Aero theme), and the drop-down
  menus inside tiles stand out from the tile.
- Tidier Collect/Kill and Boost pages: each feature in its own card with its on/off switch at the
  top right, Blender / Wind Shrine slots side by side, all four Memory Matches together, Vicious Bee
  fields as tiles.
- The **Paths** tab moved into Settings → Paths (Natro paths are used by default; record your own
  only if one fails).
- **Scheduled reconnect, like Natro**: Settings → General → *Reconnect every (hours)* leaves and
  rejoins your private server on a schedule; the session and its stats carry on.
- **Hourly report = Natro's StatMonitor**: same layout as StatMonitor v2.3 (honey/sec coloured by
  gather / convert / other, backpack gradient, buff uptime rows with Natro's icons, last hour,
  session with the 12 h honey curve, buffs and nectars, planters, stats). Buffs are read every 6 s
  like StatMonitor; Natrux's own Sober speed detection fills in haste and bear morphs.
- **Bug run, like Natro**: Spider, Ladybugs (Strawberry, Mushroom, Clover), Rhino Beetles (Clover,
  Blue Flower, Bamboo, Pineapple), Mantis (Pineapple, Pine Tree), Werewolf (Pumpkin) and Scorpions
  (Rose), in Natro's order, walking from one field to the next, with the same fight timings and
  token pick-up. Monster respawn bonus setting. Quests that ask for kills add the monster to the
  bug run (and *Get Ant* plays the Ant Challenge).
- **Night**: detects the night like Natro, confirms it, then plays the **Night Memory Match** and
  hunts the **Vicious Bee** (Stinger Hunt) in the fields you pick, reading the game chat.
- **Memory Match, like Natro**: Normal (2 h), Mega (4 h), Extreme (8 h) in Collect/Kill, Winter
  (4 h) in Beesmas. Remembers every item it turns over and plays known pairs first.
- **Natro machines**: Blender (3 slots, crafts in turn, collects what's done), Wind Shrine (2
  donations), Sticker Stack (sticker, skins, vouchers or tickets, reads the Stack Boost time),
  Sticker Printer (choose the egg), Ant Pass with the **Ant Challenge** (buys a pass if you want,
  keeps or replaces the amulet), Robo Pass up to 10, and **Auto Field Boost** (free booster, then
  field dice and glitter from your hotbar until the field is boosted). Same timings, clicks and
  images as Natro; settings in Collect/Kill and Boost.
- Natro's own images (for these detections) ship in `natro/images/natro.zip`;
  `tools/extract_natro_images.py` rebuilds it from a Natro Macro folder.
- **Beesmas, like Natro**: Stockings, Beesmas Feast, Gingerbread House, Snow Machine (then the
  Honeystorm), Candles, Samovar, Lid Art, Gummy Beacon, Robo Bear Party De-Level, and the Honey
  Wreath on the way back to the hive, with the same cooldowns, paths and token pick-up walks as
  Natro. The Beesmas page turns them on; *Auto* follows Natro's own "Beesmas is on" switch.
- **Honeystorm** in Collect/Kill (every 4 h, then sweeps the field for tokens).
- **Discord like Natro Macro**: status messages as they happen (Traveling, Gathering started /
  ended with the time and reason, Converting: Bag / Balloon with a screenshot of the game, Current
  Honey/Pollen), and an **hourly report** image every hour on the hour: honey/sec, backpack, buff
  uptime (haste, coconut haste, haste+, bear morph, oil, super smoothie), last hour (honey earned,
  hourly average, gather / convert / other), session and counters. Settings → Discord to turn each
  one on or off, and *Send a report now*. After an automatic rejoin, the session keeps going.
- **Honey / hour works without tesseract**: Natrux now reads the game's honey counter itself (it
  learned the digits from real Sober screenshots), once a minute while the macro runs. The first
  figure shows after about 2 minutes.
- **Quests: no more pointless trips to the quest giver.** Natrux reads the quest log at the hive and
  only goes to Polar Bear (or the others) when there is no quest at all (to take one) or when every
  bar is green (to hand it in). If it can't read the name of the quest, it still reads the bars and
  shows them in the Quests page instead of walking to the bear. If the quest log can't be read, it
  doesn't move. Reading quest names needs tesseract: `sudo dnf install tesseract`.
- **Smoother, no more visual glitches at launch**: the window stays hidden while it's built and
  appears in one go, already drawn (before, you saw cards and buttons pop in for 1–3 s). Scrollbars
  no longer force the whole window to redraw on every move, the page no longer jumps after each
  wheel step, pop-ups open already centred, and the clock / status / cycles only redraw when they
  change. All animations and corner notifications are gone.
- **Natrux-style pop-ups**: messages, errors and questions (like *Update available*) now open in a
  rounded card in Natrux's colours, instead of the system's grey boxes.
- **Smoother menus**: all pages (and settings sections) are built once and stacked; switching just
  brings the right one to the front, so nothing is laid out or redrawn again.
- **Settings reorganised**: a menu on the left (General, Keys, Discord, Appearance, Detection,
  Background, Log, About) with short pages, instead of tabs with everything piled up in General.
  The automatic things (rejoin, focused hotkeys, update check) are together at the top of General.
- **Updates from GitHub**: when Natrux opens, then every 5 minutes, it checks GitHub for a new
  version and offers to update (git pull) and restart; a yellow *Update* button stays at the top
  until it's done. Settings → About → *Check now* / *Update now*, and a switch to
  turn the check off. Settings, paths and logs are kept.
- **Discord pings**: with your Discord user ID (Settings → General → Discord), the webhook mentions
  you when the macro has to reset your character unexpectedly (walk back missed the hive, cannon
  not found), when Roblox disconnects you, kicks you for being AFK or crashes, and when it can't
  get back into the game.
- **Rejoin after a disconnect or a crash** (Settings → General, on by default): every 20 s the
  macro looks for Roblox's error window (disconnected, kicked, idle…). When it's there, or when the
  game closes by itself, Natrux closes Roblox, joins your private server again and starts again
  once Bee Swarm has loaded (up to 5 tries in a row).
- Bee Swarm is recognised as loaded whatever the bag (empty, half full or full with a red pollen
  bar): the macro no longer waits forever on “Waiting for Roblox to load Bee Swarm…”.
- While the macro waits for Bee Swarm to load, F1 (or Start) starts right away if you are
  already in the game. Every 30 s of waiting it saves what it sees (`settings/debug_loading.png`).
- **Hotkeys only when Natrux is focused** (Settings → General, on by default): F1, F2 and F3 do
  nothing while you are in another window (F8 and F9, used from inside Roblox, still work); the log says so when one is ignored.
- **Collectible timers**: when the Wealth Clock (or a dispenser) isn't ready, the macro reads the
  time left shown in the game and comes back right then, instead of waiting a whole cooldown. The
  Collect/Kill page shows *ready* or *in 41 min* next to each enabled collectible.
- Quests: when Natro's pictures of the quest titles don't match under Sober, the title is read
  with OCR and matched to the closest known quest. The quest log is scrolled more patiently
  until the bear (Polar Bear, Black Bear, Bucko, Riley) is found, reading the names as text too. A picture is saved
  (`settings/debug_quest_<giver>.png`) when the quest log still can't be read.
- Pine Tree: back to the older Natro return path (v1.0.0.3): along the top towards Polar Bear,
  then the glider down to the hive. The newer cannon path got stuck in the corner tree or missed
  the jump to the cannon under Sober.
- Speed buffs: a haste or bear icon hidden for a moment (damage numbers, effects) no longer makes
  the speed jump back and forth every second; the last reading is kept for 2 s.
- The Gather live tile shows the speed the macro reads right now (e.g. *Speed 50 · haste x5, bear
  morph*), to check the speed buffs at a glance.
- **Detailed log** (Settings → Log, on by default): every step is written down — each path and
  how long it took, every walk of a path, camera turns, each pattern pass with the bag, drift
  compensation (where the sprinkler was, which way, whether it got back), bag every 10 % and every
  speed buff change.
- **Speed buffs handled while walking** (like Natro's *NewWalk*): haste (and its stacks),
  coconut haste, haste+, bear morph, oil and super smoothie are read on screen during every walk,
  so patterns no longer carry you out of the field and return paths no longer overshoot (e.g. into
  the shop next to Pine Tree). The log says when speed buffs are seen. Hive → Movement →
  *Adjust for speed buffs* to turn it off.
- Fixed: camera turns were sent 10 ms apart, and Roblox under Sober drops a turn when they come
  that fast. The camera ended up 45° off: patterns left the field and the walk back to the hive
  went the wrong way (Pine Tree → Rose field), so the macro reset and lost the bag. Camera turns
  are now 150 ms apart, and Natro's `SetKeyDelay` in paths is honoured for every key, as in Natro.
- Speed buffs: the bear morph is now recognised under Sober (colours differ a little from
  Windows). Haste is now recognised from the real Sober icon (light grey with the running man, stacks
  read in the corner): Natro's search mistook the “?” button, the grey “E” box and white text for
  haste under Sober, so every move was cut short.
- **Debug recordings**: the start of each gathering is saved as `settings/debug_gather_start.gif`,
  and the last walk back as `settings/debug_walkback.gif` (2 images/s), to see
  exactly where it goes wrong.
- Fixed: the bag can hold more inside a field (gear, field boosts) than outside. After drifting
  out of the field the pollen went over the normal capacity, the bag looked full and the macro
  left early. Now, when the bag looks full, it first goes back to the sprinkler and reads the bag
  again; it keeps gathering if the bag isn't really full.
- Fixed: time spent reading the screen (bag, hotbar) while a key was held wasn't counted, so every
  move went a bit further than planned.
- **Smooth live view**: the Gather live tile and the game view in Settings → Log now show the game at up to 60 images per second
  (Settings → Background → *Live view speed*: 10, 20, 30 or 60; 30 by default).
- **Pop-out live view**: *Pop out* on the Gather live tile (or *Open live view* in
  Settings → Background) opens the game view in its own resizable window. You can't click in it,
  so it never freezes the mouse. Switch *Open the live view in its own window* to open it
  automatically when the game runs without its window.
- Fixed: the live game view stayed blank on the Gather tile (the picture was drawn behind the
  tile's background). It now has rounded corners too.
- Fixed: black bands and cut tiles after switching page, scrolling or resizing on Wayland.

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
