# Anime Widget for Windows 11

<img src="docs/screenshot.png" alt="Anime Widget on the desktop" width="340" align="right">

A small, dark, semi-transparent desktop widget that sits in the bottom-left corner of your
screen, right above the weather area of the taskbar. It shows the anime from your
**Watching** and **Plan to Watch** lists on MyAnimeList that are about to air or have new
episodes, each with a countdown. It also sends **native Windows notifications** for:

- **a new episode** of an anime you're watching, right when it airs;
- **a premiere**: episode 1 of an anime in Watching / Plan to Watch;
- **a newly announced season** (sequel) of any anime in your list (Watching, Plan to
  Watch, Completed, On-Hold), following chains like S1 → S2 → S3;
- **the premiere of that new season**;
- **reminders before** an episode or premiere airs (1 day before by default; 3 hours,
  1 hour or 15 minutes are also available);
- **"forgot to update your list?"**: episodes that have been out for a couple of days but
  aren't marked as watched on MAL;
- **today's schedule** every morning.

If your PC was off when something happened, you get the notification as soon as you turn
it on.

It also has a **week calendar** view, can add every episode to your **Windows calendar**
(Outlook) or Google Calendar, and links each anime to where you can **watch** it
(Crunchyroll, Netflix, …).

You don't need a developer account, an API key or a password. Your MAL username is
enough, as long as your list is public (the MAL default).

## How it works

| What | Where it comes from |
|---|---|
| Your list (status, episodes watched) | your public list on `myanimelist.net` |
| Exact airing times, new seasons, covers | the public AniList API (every anime is linked to its MAL ID) |
| Notifications | Windows toast notifications (WinRT), through the PowerShell built into Windows |

A full check runs every **60 minutes** (configurable). Episode notifications arrive **on
the minute**, because the widget already knows the airing time and doesn't wait for the
next check.

## Installation (one time)

### Option A: download the ready-made app (no Python needed)

1. Go to [**Releases**](https://github.com/adi839/anime-widget/releases/latest) and download
   `AnimeWidget-vX.Y.Z-win64.zip`.
2. Unzip it into a folder that will stay put, for example
   `%LOCALAPPDATA%\Programs\AnimeWidget` (not your Downloads folder, so the startup entry
   keeps working).
3. Double-click **`AnimeWidget.exe`**. If SmartScreen says "Windows protected your PC",
   click **More info → Run anyway** (the exe isn't code-signed). On its first start the
   widget adds an "Anime Widget" shortcut to the Start menu: Windows needs it to show the
   notifications as pop-ups, with the app's name and icon.
4. Continue with step 3 below ("Connect your anime list").

### Option B: build it yourself from source

1. Download the project: the green **Code → Download ZIP** button on GitHub, then unzip it
   wherever you like, for example in Documents. `git clone` works too.
2. Double-click **`install.bat`**. The script:
   - checks whether Python is installed. If it isn't, it asks first, then installs it with
     `winget` (Python 3.12 from python.org, for your user only, no admin rights);
   - installs Pillow (for covers) and PyInstaller in a separate environment (`.venv`);
   - builds **`AnimeWidget.exe`** and copies it to `%LOCALAPPDATA%\Programs\AnimeWidget`;
   - adds an "Anime Widget" shortcut to the Start menu and starts the widget.
3. On first launch the **"Connect your anime list"** window opens:
   - Platform: **MyAnimeList**
   - Username: your MAL username
   - Keep **"Start automatically with Windows"** checked if you want it to start on its own
   - Check **"Always on top"** if you want it to stay visible above your windows
   - Click **Save**. You'll get an "Anime Widget is running" notification.

## Start with Windows

Pick one of these:

**A. From the widget (easiest).** Right-click the widget → check **"Start with Windows"**.
This adds `AnimeWidget.exe` to
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, your user's list of startup programs,
and marks it **Enabled** in Task Manager → Startup apps (recent Windows 11 builds skip
startup programs that aren't marked there). No admin rights needed. To turn it off, uncheck
the same option.

**B. From the Startup folder (manual).**
1. Press `Win + R`, type `shell:startup` and press Enter. The Startup folder opens.
2. In another window, open `%LOCALAPPDATA%\Programs\AnimeWidget`.
3. Right-click `AnimeWidget.exe` → **Show more options** → **Create shortcut**, then move the
   shortcut into the Startup folder.

Use only one of A and B. Even if both are on, only one instance runs.

**Check it.** Open Task Manager (`Ctrl + Shift + Esc`) → **Startup apps**. "AnimeWidget"
should be listed as Enabled. You can also disable it from there.

## Usage

| Right-click an anime | Filter: “New season” hidden |
| :---: | :---: |
| <img src="docs/menu.png" alt="Right-click menu on an anime with Watch on Crunchyroll" width="340"> | <img src="docs/filter.png" alt="The widget with the New season category hidden" width="340"> |

- **Click an anime** to open its page on MyAnimeList. **Right-click it** for
  **▶ Watch on Crunchyroll / Netflix / …** (official streaming links from AniList).
- **Calendar button** in the header (next to refresh): switches between the list and the
  week calendar.
- **Drag the header** (the "Anime" area) to move the widget. Its position is saved.
  Right-click → "Reset position" puts it back in the bottom-left corner.
- **Right-click anywhere** for the menu: Refresh now, Theme, Week calendar, Always on top,
  Start with Windows, Notifications on/off, Reminders, Add to Windows calendar, Account
  settings, Send a test notification, Exit.
- **Two display modes:**
  - *default*: the widget sits **on the desktop, below all windows**. Press `Win + D` to
    see it;
  - **Always on top** (right-click → "Always on top"): the widget **stays visible above
    every window**.
- The colored bar on the left of each row shows where the anime comes from: Watching,
  Plan to Watch, or a newly announced season that isn't in your list yet. The legend at the
  bottom of the widget shows each color (in the default Dark theme: blue, gray, orange).
- **Filter:** click **Watching**, **Plan** or **New season** in that legend to hide or show
  that category (a hidden one is crossed out). The same options are in right-click →
  **Show (filter)**. The filter applies to the list, the week calendar, today's schedule and
  the calendar file; notifications and reminders keep working for everything.
- **"+3 new"** on the right of a row means 3 episodes have aired that you haven't marked as
  watched on MAL yet.
- **What you can watch now** comes first, marked **out**: anime in Watching that finished
  airing but you haven't finished (*"Finished airing · watched 10/12"*), and the next season
  of an anime you're watching if it has already aired and isn't in your list
  (*"New season · already out"*). Turn it off with `"show_available": false`.

## Reminders

<img src="docs/notification.png" alt="A reminder notification with Watch on Netflix and Open on MAL buttons" width="340" align="right">

Right-click → **Reminders** to choose when you get a heads-up before something airs. You
can check several at once:

- **1 day before** (on by default), **3 hours before**, **1 hour before**, **15 minutes
  before**;
- **Every episode of anime I'm watching**: e.g. *"Reminder: Ao no Hako Season 2 – Episode
  11/12 airs tomorrow 09:30 (in 23h 59m)"*;
- **Premieres and new seasons**: episode 1 of anime in Watching / Plan to Watch and of
  new seasons that aren't in your list yet. Movies that only have a release date get a
  *"Releases tomorrow"* reminder the day before.
- **Episodes not marked as watched (forgot to update MAL?)**: when an anime in Watching
  has episodes that have been out for 2+ days but aren't marked as watched, you get
  *"Not marked as watched: Ao no Hako Season 2 – Episodes 8–9/12 are out. Seen already?
  Update your MAL list."* The **Update on MAL** button opens the anime's page. Several
  anime are grouped into one notification. It comes at most once a day, and the same anime
  comes up again only after a new episode airs (or after you update it and are still
  behind).
- **Today's schedule every morning**: at the first check after 8:00, *"Today: 2 anime
  airing – 09:30 · Ao no Hako Season 2 – Ep 10/12 …"*. Nothing is sent on days when
  nothing airs.

**When the PC was off.** The widget remembers what it has already told you, so nothing is
lost while the PC is off or asleep:

- an episode or premiere that aired in the meantime → you get the "is out" notification
  as soon as the PC is on again (several missed episodes are grouped:
  *"Episodes 5–6/12 are out"*);
- a reminder whose time passed, for something that **hasn't aired yet** → you still get
  it (only the most recent one, not one per option);
- a reminder for something that **already aired** → skipped, you get the "is out"
  notification instead.

Right after Windows starts, the widget waits a minute and fetches fresh data before sending
these, so the episode numbers and times are up to date.

## Week calendar

<img src="docs/week.png" alt="Week calendar view" width="340" align="right">

Click the **calendar button** in the header (or right-click → **Week calendar**) to see
the next 7 days: every day with the anime that air that day, the time and the episode.
Episodes that already aired today get a ✓. Click the same button again to go back to the
list. Your choice is remembered.

## Windows calendar (Outlook) and Google Calendar

Right-click → **Add to Windows calendar…**. The widget keeps a calendar file,
**`Documents\Anime Widget\anime_calendar.ics`**, with every episode of the next 4 months at
its airing time (future episodes are estimated from the weekly schedule):

**Outlook** (the calendar app in Windows 11), 3 steps; the window has a button for each:

1. **Open Outlook** and click the **Calendar** icon in the bar on the left.
2. Click **Add calendar** (on the left, under the small month), then **Upload from file**.
3. Click **Copy file path** in the widget's window. In Outlook click **Browse**, paste with
   `Ctrl + V` into the **File name** box, press Enter, pick your calendar and click
   **Import**.

<p align="center"><img src="docs/calendar_window.png" alt="The Add to Windows calendar window with its 3 steps" width="457"></p>

**Google Calendar**: calendar.google.com → Settings → Import & export → **Import** → the
same file.

To add new episodes later, add the file again: every episode keeps the same ID, so apps
that support it update it instead of adding a copy. The calendar next to the taskbar clock
doesn't accept events from other apps, so use Outlook or Google Calendar.

## Updates

Once a day the widget checks this repository's latest release (a single request to the
GitHub API, nothing about you is sent). When there's a newer version you get a
notification and an **⬆ Update available** item at the top of the right-click menu. Turn
it off with `"check_updates": false`.

## Themes

![All themes](docs/themes.png)

Right-click the widget → **Theme** and pick one. The change applies instantly and is saved.

| Theme | Style |
|---|---|
| **Auto** | follows Windows: Dark when Windows is in dark mode, Light otherwise |
| **Dark** | the default: neutral dark gray, blue accents |
| **Light** | light gray, for light wallpapers |
| **AMOLED black** | pure black, minimal |
| **Sakura** 🌸 | cherry-blossom pinks, flower emblem |
| **Neon Tokyo** | magenta → cyan neon on deep purple, star emblem |
| **Matcha** | soft greens, leaf emblem |
| **Sunset** | warm orange and coral, sun emblem |
| **Ocean** | deep blue and teal, wave emblem |
| **Lavender** | light pastel purple, sparkle emblem |
| **Nord** | cool arctic blue-gray, snowflake emblem |
| **Dracula** | the classic purple/pink dark palette, moon emblem |

The colorful themes add a small emblem next to the title and a gradient line under the
header.

## Advanced options (`config.json`)

Right-click → "Advanced options (config.json)…" opens the file in Notepad. Save it and the
widget applies the changes on its own.

| Key | Default | What it does |
|---|---|---|
| `refresh_minutes` | `60` | how often the lists are checked (minimum 15) |
| `max_items` | `6` | how many rows are shown |
| `title_language` | `"romaji"` | `"romaji"`, `"english"` or `"native"` |
| `theme` | `"dark"` | `auto`, `dark`, `light`, `amoled`, `sakura`, `neon`, `matcha`, `sunset`, `ocean`, `lavender`, `nord`, `dracula` |
| `always_on_top` | `false` | `true` = stays visible above all windows |
| `opacity` | `0.92` | transparency (0.3 – 1.0) |
| `width` | `340` | width in pixels (at 100% display scaling) |
| `show_covers` | `true` | the small cover images |
| `show_watching` | `true` | filter: show anime from Watching |
| `show_planning` | `true` | filter: show anime from Plan to Watch |
| `show_sequels` | `true` | filter: show new seasons that aren't in your list yet |
| `show_available` | `true` | also show what's out now: finished Watching anime with episodes left, and their next season if it already aired |
| `notify_every_episode` | `true` | notify on every new episode of a Watching anime |
| `notify_premieres` | `true` | notify on episode 1 |
| `notify_sequels` | `true` | notify when a new season is announced |
| `remind_before_hours` | `[24]` | reminder times in hours before airing, e.g. `[24, 1]`; any value works (`0.5` = 30 min); `[]` = no reminders |
| `remind_episodes` | `true` | reminders for every episode of a Watching anime |
| `remind_premieres` | `true` | reminders for episode 1 and new seasons |
| `nudge_unwatched` | `true` | "forgot to update your list?" for aired episodes not marked as watched |
| `nudge_after_days` | `2` | how many days an episode has to be out before that reminder |
| `daily_digest` | `true` | "Today: …" notification with the day's schedule |
| `daily_digest_hour` | `8` | it's sent at the first check after this hour (0–23) |
| `view` | `"list"` | `"list"` or `"week"` (the week calendar) |
| `check_updates` | `true` | notify when a new version is released on GitHub |
| `sequel_formats` | `["TV","TV_SHORT","ONA","MOVIE"]` | which kinds of sequels count (you can add `"OVA"`, `"SPECIAL"`) |
| `mal_client_id` | `""` | only if your MAL list is private (see below) |

Data lives in `%APPDATA%\AnimeWidget`: `config.json`, `state.json` (what you've already
been notified about), `covers\`, and `widget.log` for troubleshooting. The calendar file
is in `Documents\Anime Widget` so it's easy to find.

### If your MAL list is private

The easiest fix: on MAL → Settings → **List** → make your list public. Otherwise, you can
use the official MAL API:
1. Go to <https://myanimelist.net/apiconfig> → **Create ID**.
2. App Type: `other`, App Redirect URL: `http://localhost`, fill in the rest as you like.
3. Paste the **Client ID** into Account settings → "MAL Client ID".

## Running from source (without the .exe)

```powershell
.\.venv\Scripts\pythonw.exe anime_widget.py
```

`pythonw` runs without a console window. Without Pillow everything still works, just
without covers.

## Uninstall

Right-click → Exit, then double-click `uninstall.bat`. It removes the exe, the startup
entry and the Start menu shortcut. At the end it asks whether to delete your settings
too.

## Troubleshooting

- **No notifications**: Settings → System → Notifications → make sure they're on and that
  "Do not disturb" is off. Right-click the widget → "Send a test notification".
- **Notifications only show up in the Notification Center, with no pop-up and no icon**:
  Windows does this for desktop apps without a Start menu shortcut. Restart the widget
  (right-click → Exit, then open `AnimeWidget.exe`): it re-creates its "Anime Widget"
  shortcut in the Start menu. Keep that shortcut.
- **"MAL user not found or list is private"**: check the username, exactly as it appears in
  your profile URL (`myanimelist.net/profile/<username>`), and that your list is public.
- **Windows Defender / SmartScreen warns about the exe**: this is normal for unsigned
  PyInstaller executables. Click **More info → Run anyway**. If you'd rather not trust a
  downloaded exe, use Option B: `install.bat` builds it on your own PC from the code in
  this repository.
- **It doesn't start with Windows**: update to v1.3.2 or newer and run it once; it marks
  itself Enabled in Task Manager → **Startup apps** (older versions didn't, and recent
  Windows 11 builds skip startup programs without that mark). If it shows as Disabled
  there, you switched it off: right-click the widget and check **Start with Windows**
  again, or enable it in Task Manager.
- **The first check takes ~20–60 s** for big lists, because AniList allows 30 requests per
  minute. After that everything runs in the background.

## License

[MIT](LICENSE)
