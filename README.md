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
- **the premiere of that new season**.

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
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`, your user's list of startup programs.
No admin rights needed. To turn it off, uncheck the same option.

**B. From the Startup folder (manual).**
1. Press `Win + R`, type `shell:startup` and press Enter. The Startup folder opens.
2. In another window, open `%LOCALAPPDATA%\Programs\AnimeWidget`.
3. Right-click `AnimeWidget.exe` → **Show more options** → **Create shortcut**, then move the
   shortcut into the Startup folder.

Use only one of A and B. Even if both are on, only one instance runs.

**Check it.** Open Task Manager (`Ctrl + Shift + Esc`) → **Startup apps**. "AnimeWidget"
should be listed as Enabled. You can also disable it from there.

## Usage

- **Click an anime** to open its page on MyAnimeList.
- **Drag the header** (the "Anime" area) to move the widget. Its position is saved.
  Right-click → "Reset position" puts it back in the bottom-left corner.
- **Right-click anywhere** for the menu: Refresh now, Always on top, Start with Windows,
  Notifications on/off, Account settings, Send a test notification, Exit.
- **Two display modes:**
  - *default*: the widget sits **on the desktop, below all windows**. Press `Win + D` to
    see it;
  - **Always on top** (right-click → "Always on top"): the widget **stays visible above
    every window**.
- The colored bar on the left of each row: **blue** = Watching, **gray** = Plan to Watch,
  **orange** = newly announced season (not in your list yet).
- **"+3 new"** on the right of a row means 3 episodes have aired that you haven't marked as
  watched on MAL yet.

## Advanced options (`config.json`)

Right-click → "Advanced options (config.json)…" opens the file in Notepad. Save it and the
widget applies the changes on its own.

| Key | Default | What it does |
|---|---|---|
| `refresh_minutes` | `60` | how often the lists are checked (minimum 15) |
| `max_items` | `6` | how many rows are shown |
| `title_language` | `"romaji"` | `"romaji"`, `"english"` or `"native"` |
| `always_on_top` | `false` | `true` = stays visible above all windows |
| `opacity` | `0.92` | transparency (0.3 – 1.0) |
| `width` | `340` | width in pixels (at 100% display scaling) |
| `show_covers` | `true` | the small cover images |
| `show_sequels` | `true` | also show new seasons that aren't in your list yet |
| `notify_every_episode` | `true` | notify on every new episode of a Watching anime |
| `notify_premieres` | `true` | notify on episode 1 |
| `notify_sequels` | `true` | notify when a new season is announced |
| `sequel_formats` | `["TV","TV_SHORT","ONA","MOVIE"]` | which kinds of sequels count (you can add `"OVA"`, `"SPECIAL"`) |
| `mal_client_id` | `""` | only if your MAL list is private (see below) |

Data lives in `%APPDATA%\AnimeWidget`: `config.json`, `state.json` (what you've already
been notified about), `covers\`, and `widget.log` for troubleshooting.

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
- **"MAL user not found or list is private"**: check the username, exactly as it appears in
  your profile URL (`myanimelist.net/profile/<username>`), and that your list is public.
- **Windows Defender / SmartScreen warns about the exe**: this is normal for locally built,
  unsigned PyInstaller executables. The exe is built on your own PC from the code in this
  folder.
- **The first check takes ~20–60 s** for big lists, because AniList allows 30 requests per
  minute. After that everything runs in the background.

## License

[MIT](LICENSE)
