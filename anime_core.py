"""
anime_core.py - widget logic (no GUI).

  * config + state (stored in %APPDATA%\\AnimeWidget)
  * reads your list from MyAnimeList (public list, no API key) or AniList
  * airing data (countdown, episodes, new seasons) comes from AniList,
    which links every anime to its MyAnimeList ID
  * detects new episodes / premieres / newly announced seasons
  * native Windows notifications (toast) via PowerShell + WinRT

Uses only the Python standard library.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from xml.sax.saxutils import escape

APP_NAME = "Anime Widget"
APP_ID = "Anime Widget"                # AppUserModelID = name shown in the notification header
VERSION = "1.1.0"

ANILIST_GQL = "https://graphql.anilist.co"
MAL_API = "https://api.myanimelist.net/v2"
USER_AGENT = f"AnimeDesktopWidget/{VERSION}"

DATA_DIR = os.environ.get("ANIME_WIDGET_HOME") or os.path.join(
    os.environ.get("APPDATA") or os.path.expanduser("~"), "AnimeWidget")
COVER_DIR = os.path.join(DATA_DIR, "covers")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
STATE_PATH = os.path.join(DATA_DIR, "state.json")
LOG_PATH = os.path.join(DATA_DIR, "widget.log")

log = logging.getLogger("anime_widget")

DEFAULT_CONFIG = {
    "platform": "mal",              # "mal" (MyAnimeList) or "anilist"
    "username": "",
    "mal_client_id": "",            # optional; only if your public MAL list can't be read
    "refresh_minutes": 60,          # how often the lists are checked (minutes)
    "title_language": "romaji",     # romaji | english | native
    "max_items": 6,                 # how many rows the widget shows
    "show_covers": True,
    "show_sequels": True,           # also show announced seasons that aren't in your list yet
    "notifications": True,
    "notify_every_episode": True,   # notify on every new episode of a Watching anime
    "notify_premieres": True,       # notify on episode 1 (Watching / Plan to Watch / new season)
    "notify_sequels": True,         # notify when a new season is announced
    "remind_before_hours": [24],    # reminders before an episode / premiere airs, in hours; [] = off
    "remind_episodes": True,        # reminders for every episode of a Watching anime
    "remind_premieres": True,       # reminders for episode 1 (Watching / Plan to Watch / new seasons)
    "sequel_formats": ["TV", "TV_SHORT", "ONA", "MOVIE"],
    "theme": "dark",                # auto | dark | light | amoled | nord | dracula | sakura
    "always_on_top": False,         # True = stays visible above all windows; False = sits on the desktop
    "opacity": 0.92,
    "width": 340,
    "position": None,               # [x, y_bottom] in pixels; null = bottom-left corner
}

DISPLAY_LISTS = ("CURRENT", "REPEATING", "PLANNING")                   # Watching + Plan to Watch
SEQUEL_SOURCE_LISTS = ("CURRENT", "REPEATING", "PLANNING", "COMPLETED", "PAUSED")
FETCH_LISTS = SEQUEL_SOURCE_LISTS + ("DROPPED",)
UPCOMING = ("RELEASING", "NOT_YET_RELEASED")
MAX_SEQUEL_DEPTH = 3
FAR = 9.0e9            # sort key for "no date"

# --------------------------------------------------------------------------- #
# files
# --------------------------------------------------------------------------- #

def _read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    saved = _read_json(CONFIG_PATH, {})
    if isinstance(saved, dict):
        cfg.update({k: v for k, v in saved.items() if not k.startswith("_")})
    if saved != cfg:
        save_config(cfg)
    return cfg


def save_config(cfg):
    _write_json(CONFIG_PATH, {k: v for k, v in cfg.items() if not k.startswith("_")})


def profile_key(cfg):
    return f"{cfg.get('platform')}:{(cfg.get('username') or '').strip().lower()}"


def load_state(cfg):
    st = _read_json(STATE_PATH, {})
    if not isinstance(st, dict) or st.get("profile") != profile_key(cfg):
        st = {"profile": profile_key(cfg), "initialized": False, "aired": {},
              "known_sequels": [], "snapshot": None}
    st.setdefault("aired", {})
    st.setdefault("known_sequels", [])
    return st


def save_state(st):
    _write_json(STATE_PATH, st)


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #

class ApiError(Exception):
    def __init__(self, message, *, offline=False, fatal=False):
        super().__init__(message)
        self.offline = offline      # no internet -> retry soon
        self.fatal = fatal          # configuration problem (wrong user, private list...)


_req_lock = threading.Lock()
_last_req = {}
_MIN_GAP = {"graphql.anilist.co": 2.05, "myanimelist.net": 1.0, "api.myanimelist.net": 0.5}


def _throttle(url):
    host = urllib.parse.urlsplit(url).hostname or ""
    gap = _MIN_GAP.get(host, 0.0)
    with _req_lock:
        wait = gap - (time.monotonic() - _last_req.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        _last_req[host] = time.monotonic()


def _error_from(code, body, url):
    msg = ""
    if isinstance(body, dict):
        errs = body.get("errors")
        if isinstance(errs, list) and errs:
            msg = str(errs[0].get("message") or "")
        elif body.get("message") or body.get("error"):
            msg = str(body.get("message") or body.get("error"))
    low = msg.lower()
    host = urllib.parse.urlsplit(url).hostname or ""
    if host == "graphql.anilist.co":
        if "private" in low:
            return ApiError("This AniList list is private", fatal=True)
        if code == 404 or "not found" in low:
            return ApiError("User not found on AniList", fatal=True)
    elif host == "myanimelist.net" and code in (400, 403, 404):
        # the public list (load.json) answers 400 "invalid request" both for an unknown user and a private list
        return ApiError("MAL user not found or list is private", fatal=True)
    elif host.endswith("myanimelist.net"):
        if code == 404:
            return ApiError("User not found on MyAnimeList", fatal=True)
        if code == 403 and host == "api.myanimelist.net":
            return ApiError("This MyAnimeList list is private", fatal=True)
        if code in (400, 401) and host == "api.myanimelist.net":
            return ApiError("MAL rejected the request – check your Client ID", fatal=True)
    return ApiError(f"Server error ({code}{': ' + msg[:80] if msg else ''})")


def http_json(url, *, payload=None, headers=None, timeout=25, retries=3):
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    last = None
    for attempt in range(retries):
        _throttle(url)
        req = urllib.request.Request(url, data=data, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            try:
                body = json.loads(e.read().decode("utf-8", "replace"))
            except Exception:
                body = None
            if e.code == 429 and attempt < retries - 1:
                try:
                    delay = int(e.headers.get("Retry-After") or 30)
                except ValueError:
                    delay = 30
                log.info("429 from %s, waiting %ss", url, delay)
                time.sleep(min(max(delay, 1), 65) + 1)
                continue
            if e.code >= 500 and attempt < retries - 1:
                time.sleep(4 * (attempt + 1))
                continue
            raise _error_from(e.code, body, url) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError, ValueError) as e:
            last = e
            if attempt < retries - 1:
                time.sleep(4 * (attempt + 1))
    reason = getattr(last, "reason", None) or last
    raise ApiError(f"No connection ({reason})", offline=True)


def download(url, path, timeout=20):
    _throttle(url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# AniList
# --------------------------------------------------------------------------- #

_MEDIA_FIELDS = """
  id idMal type format status episodes siteUrl bannerImage
  title { romaji english native }
  startDate { year month day }
  nextAiringEpisode { episode airingAt }
  coverImage { medium }
  relations { edges { relationType(version: 2) node { id type format status } } }
"""

Q_LISTS = """
query ($user: String, $statuses: [MediaListStatus]) {
  MediaListCollection(userName: $user, type: ANIME, status_in: $statuses) {
    user { name siteUrl }
    lists { isCustomList entries { status progress media { %s } } }
  }
}""" % _MEDIA_FIELDS

Q_MEDIA = """
query ($ids: [Int]) {
  Page(page: 1, perPage: 50) { media(%s: $ids, type: ANIME) { %s } }
}"""

Q_USER = "query ($n: String) { User(name: $n) { id name siteUrl } }"


def anilist(query, variables):
    res = http_json(ANILIST_GQL, payload={"query": query, "variables": variables})
    errs = res.get("errors")
    if errs:
        try:
            code = int(errs[0].get("status") or 400)
        except (TypeError, ValueError):
            code = 400
        raise _error_from(code, res, ANILIST_GQL)
    return res.get("data") or {}


def fetch_media(ids, by_mal=False):
    """AniList details for a list of IDs (AniList or MAL), in batches of 50."""
    ids = list(dict.fromkeys(i for i in ids if i))
    query = Q_MEDIA % ("idMal_in" if by_mal else "id_in", _MEDIA_FIELDS)
    out = []
    for i in range(0, len(ids), 50):
        data = anilist(query, {"ids": ids[i:i + 50]})
        out.extend((data.get("Page") or {}).get("media") or [])
    return out


def _fetch_anilist_entries(username):
    data = anilist(Q_LISTS, {"user": username, "statuses": list(FETCH_LISTS)})
    coll = data.get("MediaListCollection") or {}
    user = coll.get("user") or {}
    entries, seen = [], set()
    for lst in coll.get("lists") or []:
        if lst.get("isCustomList"):
            continue
        for e in lst.get("entries") or []:
            m = e.get("media")
            if not m or m["id"] in seen:
                continue
            seen.add(m["id"])
            entries.append((e.get("status"), e.get("progress") or 0, m))
    info = {"name": user.get("name") or username,
            "url": user.get("siteUrl") or f"https://anilist.co/user/{urllib.parse.quote(username)}"}
    return entries, info


# --------------------------------------------------------------------------- #
# MyAnimeList
# --------------------------------------------------------------------------- #

# statuses used by the public MAL list (load.json)
_MAL_NUM_STATUS = {1: "CURRENT", 2: "COMPLETED", 3: "PAUSED", 4: "DROPPED", 6: "PLANNING"}
# statuses used by the official MAL API v2
_MAL_STR_STATUS = {"watching": "CURRENT", "completed": "COMPLETED", "on_hold": "PAUSED",
                   "dropped": "DROPPED", "plan_to_watch": "PLANNING"}


def _mal_public_list(username):
    """The public list on myanimelist.net – no developer account / API key needed."""
    wanted, offset = {}, 0
    base = f"https://myanimelist.net/animelist/{urllib.parse.quote(username)}/load.json"
    for _ in range(40):                       # up to 12,000 entries
        page = http_json(f"{base}?status=7&offset={offset}")
        if not isinstance(page, list):
            raise ApiError("Unexpected response from MyAnimeList")
        for it in page:
            st = _MAL_NUM_STATUS.get(it.get("status"))
            if st == "CURRENT" and it.get("is_rewatching"):
                st = "REPEATING"
            if st and it.get("anime_id"):
                wanted[it["anime_id"]] = (st, it.get("num_watched_episodes") or 0)
        if len(page) < 300:
            break
        offset += 300
    return wanted


def _mal_api_list(username, client_id):
    """Fallback through the official MAL API (needs a free Client ID)."""
    wanted, pages = {}, 0
    url = (f"{MAL_API}/users/{urllib.parse.quote(username)}/animelist?"
           + urllib.parse.urlencode({"fields": "list_status", "limit": 1000, "nsfw": "true"}))
    while url and pages < 20:
        res = http_json(url, headers={"X-MAL-CLIENT-ID": client_id})
        for item in res.get("data") or []:
            node, ls = item.get("node") or {}, item.get("list_status") or {}
            st = _MAL_STR_STATUS.get(ls.get("status"))
            if st == "CURRENT" and ls.get("is_rewatching"):
                st = "REPEATING"
            if st and node.get("id"):
                wanted[node["id"]] = (st, ls.get("num_episodes_watched") or 0)
        url = (res.get("paging") or {}).get("next")
        pages += 1
    return wanted


def _fetch_mal_entries(username, client_id=""):
    try:
        wanted = _mal_public_list(username)
    except ApiError as e:
        if e.offline:
            raise
        if not client_id:
            if e.fatal:          # e.g. unknown user
                raise
            raise ApiError(f"Can't read the MAL list ({e}). If it's private, add a "
                           "MAL Client ID in Settings.", fatal=True) from None
        log.info("load.json failed (%s), trying the official MAL API", e)
        wanted = _mal_api_list(username, client_id)
    entries, seen = [], set()
    for m in fetch_media(list(wanted), by_mal=True):
        mal_id = m.get("idMal")
        if mal_id in wanted and m["id"] not in seen:
            seen.add(m["id"])
            st, prog = wanted[mal_id]
            entries.append((st, prog, m))
    info = {"name": username,
            "url": f"https://myanimelist.net/animelist/{urllib.parse.quote(username)}"}
    return entries, info


def validate_account(cfg):
    """Quick check used by the settings window. Raises ApiError if it doesn't work."""
    user = (cfg.get("username") or "").strip()
    if not user:
        raise ApiError("Enter your username", fatal=True)
    if cfg.get("platform") == "anilist":
        anilist(Q_USER, {"n": user})
        return
    base = f"https://myanimelist.net/animelist/{urllib.parse.quote(user)}/load.json?status=7&offset=0"
    try:
        http_json(base, retries=2)
    except ApiError as e:
        cid = (cfg.get("mal_client_id") or "").strip()
        if e.offline or not cid:
            raise
        http_json(f"{MAL_API}/users/{urllib.parse.quote(user)}/animelist?limit=1",
                  headers={"X-MAL-CLIENT-ID": cid}, retries=2)


# --------------------------------------------------------------------------- #
# snapshot = everything the widget shows + everything notifications track
# --------------------------------------------------------------------------- #

def norm_media(m):
    nae = m.get("nextAiringEpisode")
    return {
        "id": m["id"],
        "idMal": m.get("idMal"),
        "format": m.get("format"),
        "status": m.get("status"),
        "episodes": m.get("episodes"),
        "siteUrl": m.get("siteUrl") or f"https://anilist.co/anime/{m['id']}",
        "title": m.get("title") or {},
        "start": m.get("startDate") or {},
        "next": {"episode": nae["episode"], "airingAt": nae["airingAt"]} if nae else None,
        "cover": (m.get("coverImage") or {}).get("medium"),
        "banner": m.get("bannerImage"),
    }


def _sequel_nodes(m):
    for edge in (m.get("relations") or {}).get("edges") or []:
        node = edge.get("node") or {}
        if (edge.get("relationType") == "SEQUEL" and node.get("type") == "ANIME"
                and node.get("id") and node.get("format") != "MUSIC"):
            yield node


def fetch_snapshot(cfg):
    user = (cfg.get("username") or "").strip()
    if not user:
        raise ApiError("Set your username (right-click → Account settings)", fatal=True)
    if cfg.get("platform") == "anilist":
        raw, info = _fetch_anilist_entries(user)
    else:
        raw, info = _fetch_mal_entries(user, (cfg.get("mal_client_id") or "").strip())

    list_ids = {m["id"] for _, _, m in raw}
    entries = [{"list": st, "progress": prog, "media": norm_media(m)}
               for st, prog, m in raw if st in DISPLAY_LISTS]

    # new seasons: follow the chain of SEQUEL relations starting from everything in
    # your list (Completed included) up to the seasons that are NOT in your list.
    parent, frontier = {}, []
    for st, _, m in raw:
        if st not in SEQUEL_SOURCE_LISTS:
            continue
        for node in _sequel_nodes(m):
            nid = node["id"]
            if nid not in list_ids and nid not in parent:
                parent[nid] = m
                frontier.append(nid)
    found, depth = {}, 0
    while frontier and depth < MAX_SEQUEL_DEPTH:
        nxt = []
        for m in fetch_media(frontier):
            found[m["id"]] = m
            for node in _sequel_nodes(m):
                nid = node["id"]
                if nid not in list_ids and nid not in parent:
                    parent[nid] = m
                    nxt.append(nid)
        frontier, depth = nxt, depth + 1

    formats = set(cfg.get("sequel_formats") or DEFAULT_CONFIG["sequel_formats"])
    sequels = []
    for sid, m in found.items():
        if m.get("format") not in formats:
            continue
        p = parent[sid]
        sequels.append({"media": norm_media(m), "parent_id": p["id"],
                        "parent_title": p.get("title") or {}})
    return {"user": info, "fetched_at": time.time(), "list_count": len(raw),
            "entries": entries, "sequels": sequels}


# --------------------------------------------------------------------------- #
# formatting
# --------------------------------------------------------------------------- #

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def pick_title(title, lang="romaji"):
    title = title or {}
    return (title.get(lang) or title.get("romaji") or title.get("english")
            or title.get("native") or "?")


def media_url(m, platform):
    if platform == "mal" and m.get("idMal"):
        return f"https://myanimelist.net/anime/{m['idMal']}"
    return m.get("siteUrl") or f"https://anilist.co/anime/{m['id']}"


def fmt_countdown(secs):
    secs = int(secs)
    if secs <= 0:
        return "now"
    d, r = divmod(secs, 86400)
    h, r = divmod(r, 3600)
    m = r // 60
    if d >= 7:
        return f"{d}d"
    if d:
        return f"{d}d {h}h"
    if h:
        return f"{h}h {m:02d}m"
    return f"{max(m, 1)}m"


def fmt_airing(ts, now):
    dt = datetime.fromtimestamp(ts)
    delta = (dt.date() - datetime.fromtimestamp(now).date()).days
    hm = dt.strftime("%H:%M")
    if delta == 0:
        return f"today {hm}"
    if delta == 1:
        return f"tomorrow {hm}"
    if delta == -1:
        return f"yesterday {hm}"
    if 1 < delta < 7:
        return f"{WEEKDAYS[dt.weekday()]} {hm}"
    return f"{MONTHS[dt.month - 1]} {dt.day} {hm}"


def fmt_start(start):
    y, m, d = (start or {}).get("year"), (start or {}).get("month"), (start or {}).get("day")
    if y and m and d:
        return f"{MONTHS[m - 1]} {d}, {y}"
    if y and m:
        return f"{MONTHS[m - 1]} {y}"
    if y:
        return str(y)
    return None


def start_ts(start):
    """(timestamp, exact_date?) used for sorting."""
    y, m, d = (start or {}).get("year"), (start or {}).get("month"), (start or {}).get("day")
    try:
        if y and m and d:
            return datetime(y, m, d).timestamp(), True
        if y and m:
            return datetime(y, m, 15).timestamp(), False
        if y:
            return datetime(y, 12, 31).timestamp(), False
    except (ValueError, OverflowError, OSError):
        pass
    return None, False


# --------------------------------------------------------------------------- #
# what the widget shows
# --------------------------------------------------------------------------- #

def aired_count(m, now, prev=None):
    """How many episodes have aired so far (using the exact airing time)."""
    nxt = m.get("next")
    if nxt:
        n = nxt["episode"] if now >= nxt["airingAt"] else nxt["episode"] - 1
        return max(n, 0)
    st = m.get("status")
    if st == "FINISHED":
        return m.get("episodes") or max(prev or 0, 1)
    if st in ("RELEASING", "HIATUS"):
        return max(prev or 0, 1)
    return prev or 0


def _make_item(m, kind, progress, parent_title, cfg, now):
    lang = cfg.get("title_language", "romaji")
    nxt, eps = m.get("next"), m.get("episodes")
    parts, badge = [], None
    if kind == "SEQUEL":
        parts.append("New season")
    if nxt:
        at = nxt["airingAt"]
        left = at - now
        if left <= 0:
            countdown, urgency = "aired", "aired"
        else:
            countdown = fmt_countdown(left)
            urgency = "soon" if left < 3600 else "today" if left < 86400 else "later"
        parts.append(f"Ep {nxt['episode']}" + (f"/{eps}" if eps else ""))
        parts.append(fmt_airing(at, now))
        sort = float(at)
    elif m.get("status") == "RELEASING":
        countdown, urgency, sort = "—", "tba", FAR
        parts.append("Airing")
    else:
        ts, exact = start_ts(m.get("start"))
        label = fmt_start(m.get("start"))
        parts.append(f"Premieres {label}" if label else "Date TBA")
        if ts and exact and ts > now:
            countdown, urgency = fmt_countdown(ts - now), "later"
        elif ts and exact:
            countdown, urgency = "soon", "today"
        else:
            countdown, urgency = "TBA", "tba"
        sort = ts if ts else FAR + 1
    if kind in ("CURRENT", "REPEATING") and (nxt or m.get("status") == "FINISHED"):
        behind = aired_count(m, now) - (progress or 0)
        if behind > 0:
            badge = f"+{behind} new"
    return {
        "id": m["id"], "kind": kind,
        "title": pick_title(m.get("title"), lang),
        "url": media_url(m, cfg.get("platform")),
        "cover": m.get("cover"),
        "countdown": countdown, "urgency": urgency,
        "sub": " · ".join(parts), "badge": badge,
        "parent": pick_title(parent_title, lang) if parent_title else None,
        "sort": sort,
    }


def display_items(snapshot, cfg, now=None):
    now = time.time() if now is None else now
    if not snapshot:
        return []
    items, list_ids = [], set()
    for e in snapshot.get("entries") or []:
        m = e["media"]
        list_ids.add(m["id"])
        if m.get("status") in UPCOMING or m.get("next"):
            items.append(_make_item(m, e["list"], e.get("progress"), None, cfg, now))
    if cfg.get("show_sequels", True):
        for s in snapshot.get("sequels") or []:
            m = s["media"]
            if m["id"] not in list_ids and m.get("status") in UPCOMING:
                items.append(_make_item(m, "SEQUEL", 0, s.get("parent_title"), cfg, now))
    items.sort(key=lambda it: (it["sort"], it["title"].lower()))
    return items


def soonest_airing(snapshot, now=None):
    now = time.time() if now is None else now
    best = None
    for group in ("entries", "sequels"):
        for e in (snapshot or {}).get(group) or []:
            nxt = e["media"].get("next")
            if nxt and nxt["airingAt"] > now and (best is None or nxt["airingAt"] < best):
                best = nxt["airingAt"]
    return best


# --------------------------------------------------------------------------- #
# notification events
# --------------------------------------------------------------------------- #

def compute_events(snapshot, state, cfg, now=None):
    """Compare the snapshot with what we already know and return the new events.
    Updates `state` in place. On the first run (initialized=False) it only records."""
    now = time.time() if now is None else now
    if not snapshot:
        return []
    init = bool(state.get("initialized"))
    lang = cfg.get("title_language", "romaji")
    platform = cfg.get("platform")
    aired = state.setdefault("aired", {})
    known = set(state.get("known_sequels") or [])
    events = []

    def ev(kind, m, title, body):
        events.append({"kind": kind, "media_id": m["id"], "title": title, "body": body,
                       "url": media_url(m, platform), "cover": m.get("cover"),
                       "banner": m.get("banner")})

    tracked = [(e["media"], e["list"], None) for e in snapshot.get("entries") or []]
    tracked += [(s["media"], "SEQUEL", s.get("parent_title")) for s in snapshot.get("sequels") or []]
    for m, kind, ptitle in tracked:
        key = str(m["id"])
        prev = aired.get(key)
        a = aired_count(m, now, prev)
        if prev is None:
            aired[key] = a
            continue
        if a <= prev:
            continue
        aired[key] = a
        if not init:
            continue
        name = pick_title(m.get("title"), lang)
        if prev == 0 and cfg.get("notify_premieres", True):
            if m.get("format") == "MOVIE":
                ev("premiere", m, f"Released: {name}", "The movie is out!")
            elif kind == "SEQUEL":
                ev("premiere", m, f"New season: {name}",
                   f"Episode 1 is out! (sequel to {pick_title(ptitle, lang)})")
            else:
                ev("premiere", m, f"Premiere: {name}", "Episode 1 is out!")
        elif kind in ("CURRENT", "REPEATING") and cfg.get("notify_every_episode", True):
            eps = m.get("episodes")
            tot = f"/{eps}" if eps else ""
            body = (f"Episode {a}{tot} is out" if a - prev == 1
                    else f"Episodes {prev + 1}–{a}{tot} are out")
            ev("episode", m, name, body)

    for s in snapshot.get("sequels") or []:
        m = s["media"]
        if m["id"] in known:
            continue
        known.add(m["id"])
        if init and m.get("status") in UPCOMING and cfg.get("notify_sequels", True):
            name = pick_title(m.get("title"), lang)
            parent = pick_title(s.get("parent_title"), lang)
            if m.get("status") == "RELEASING":
                when = "Already airing!"
            elif m.get("next"):
                when = "Premieres " + fmt_airing(m["next"]["airingAt"], now)
            else:
                label = fmt_start(m.get("start"))
                when = f"Premieres {label}" if label else "Release date: TBA"
            ev("sequel", m, f"New season announced: {name}", f"Sequel to {parent}. {when}")
    state["known_sequels"] = sorted(known)
    _compute_reminders(snapshot, state, cfg, now, init, ev, {e["media_id"] for e in events})
    return events


def remind_leads(cfg):
    """The reminder lead times from the config, in hours, largest first."""
    raw = cfg.get("remind_before_hours", [])
    if isinstance(raw, (int, float)):
        raw = [raw]
    leads = set()
    for x in raw if isinstance(raw, list) else []:
        try:
            x = float(x)
        except (TypeError, ValueError):
            continue
        if 0 < x <= 24 * 14:
            leads.add(x)
    return sorted(leads, reverse=True)


def _reminder_targets(snapshot, cfg):
    """(media, kind, parent_title, airing_ts, episode, exact_time) for everything worth a reminder."""
    eps_on = cfg.get("remind_episodes", True)
    prem_on = cfg.get("remind_premieres", True)
    seen, tracked = set(), []
    for e in snapshot.get("entries") or []:
        seen.add(e["media"]["id"])
        tracked.append((e["media"], e["list"], None))
    for s in snapshot.get("sequels") or []:
        if s["media"]["id"] not in seen:
            tracked.append((s["media"], "SEQUEL", s.get("parent_title")))
    for m, kind, ptitle in tracked:
        nxt = m.get("next")
        if nxt:
            ep = nxt["episode"]
            if (ep == 1 and prem_on) or (ep > 1 and eps_on and kind in ("CURRENT", "REPEATING")):
                yield m, kind, ptitle, nxt["airingAt"], ep, True
        elif prem_on and m.get("status") == "NOT_YET_RELEASED":
            ts, exact = start_ts(m.get("start"))      # only a date, no time (often movies)
            if ts and exact:
                yield m, kind, ptitle, ts, 1, False


def _compute_reminders(snapshot, state, cfg, now, init, ev, already):
    """Reminders before an episode / premiere airs. A reminder whose time passed while the PC
    was off is still sent when the widget runs again, as long as the episode hasn't aired yet;
    if several were missed, only the most recent one is sent."""
    if "reminded" not in state:     # first run with reminders (e.g. after an update): only record
        init = False
    reminded = state.setdefault("reminded", {})
    for k in [k for k, v in reminded.items()
              if not isinstance(v, (int, float)) or v < now - 3 * 86400]:
        del reminded[k]
    leads = remind_leads(cfg)
    if not leads:
        return
    lang = cfg.get("title_language", "romaji")
    for m, kind, ptitle, ts, ep, exact in _reminder_targets(snapshot, cfg):
        if now >= ts:
            continue
        if exact:
            keys = [f"{m['id']}:{ep}:{lead:g}" for lead in leads if now >= ts - lead * 3600]
        else:   # date only: one reminder, from the start of the day before
            keys = [f"{m['id']}:{ep}:date"] if now >= ts - 86400 else []
        keys = [k for k in keys if k not in reminded]
        if not keys:
            continue
        for k in keys:
            reminded[k] = ts
        if not init or m["id"] in already:
            continue
        name = pick_title(m.get("title"), lang)
        parent = pick_title(ptitle, lang) if ptitle else None
        movie = m.get("format") == "MOVIE"
        if exact:
            when = f"{fmt_airing(ts, now)} (in {fmt_countdown(ts - now)})"
            if movie and ep == 1:
                body = f"Releases {when}"
            elif ep == 1 and kind == "SEQUEL":
                body = f"New season (sequel to {parent}). Episode 1 airs {when}"
            elif ep == 1:
                body = f"Premiere! Episode 1 airs {when}"
            else:
                eps = m.get("episodes")
                body = f"Episode {ep}{f'/{eps}' if eps else ''} airs {when}"
        else:
            day = fmt_start(m.get("start"))
            if movie:
                body = f"Releases tomorrow ({day})"
            elif kind == "SEQUEL":
                body = f"New season (sequel to {parent}) premieres tomorrow ({day})"
            else:
                body = f"Premieres tomorrow ({day})"
        ev("reminder", m, f"Reminder: {name}", body)


def prune_state(snapshot, state):
    """Keep only what is still tracked (after a successful fetch)."""
    ids = {str(e["media"]["id"]) for e in snapshot.get("entries") or []}
    ids |= {str(s["media"]["id"]) for s in snapshot.get("sequels") or []}
    state["aired"] = {k: v for k, v in state.get("aired", {}).items() if k in ids}


# --------------------------------------------------------------------------- #
# local images (covers / banners)
# --------------------------------------------------------------------------- #

def image_path(media_id, url, suffix=""):
    ext = os.path.splitext(urllib.parse.urlsplit(url or "").path)[1].lower()
    if ext not in (".jpg", ".jpeg", ".png", ".gif", ".webp"):
        ext = ".jpg"
    return os.path.join(COVER_DIR, f"{media_id}{suffix}{ext}")


def ensure_image(media_id, url, suffix=""):
    if not url:
        return None
    path = image_path(media_id, url, suffix)
    if not os.path.exists(path):
        try:
            download(url, path)
        except Exception as e:  # noqa: BLE001 - a missing image is not a big deal
            log.warning("could not download %s: %s", url, e)
            return None
    return path


def download_covers(snapshot, cfg):
    for it in display_items(snapshot, cfg)[: max(int(cfg.get("max_items", 6)), 1) + 4]:
        ensure_image(it["id"], it["cover"])


# --------------------------------------------------------------------------- #
# Windows notifications (toast)
# --------------------------------------------------------------------------- #

CREATE_NO_WINDOW = 0x08000000


def _x(s):
    return escape(str(s), {'"': "&quot;"})


def toast_xml(title, body, url=None, logo=None, hero=None, button="Open"):
    launch = f' activationType="protocol" launch="{_x(url)}"' if url else ""
    imgs = ""
    if hero:
        imgs += f'<image placement="hero" src="{_x(pathlib.Path(hero).as_uri())}"/>'
    if logo:
        imgs += f'<image placement="appLogoOverride" src="{_x(pathlib.Path(logo).as_uri())}"/>'
    actions = ""
    if url:
        actions = (f'<actions><action content="{_x(button)}" activationType="protocol" '
                   f'arguments="{_x(url)}"/></actions>')
    return (f'<toast{launch}><visual><binding template="ToastGeneric">'
            f'<text>{_x(title)}</text><text>{_x(body)}</text>{imgs}</binding></visual>'
            f'{actions}<audio src="ms-winsoundevent:Notification.Default"/></toast>')


def show_toast(title, body, url=None, logo=None, hero=None, button="Open"):
    xml = toast_xml(title, body, url, logo, hero, button)
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]\n"
        "[void][Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime]\n"
        "$x = New-Object Windows.Data.Xml.Dom.XmlDocument\n"
        f"$x.LoadXml(@'\n{xml}\n'@)\n"
        "$t = New-Object Windows.UI.Notifications.ToastNotification $x\n"
        f"[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{APP_ID}').Show($t)\n"
    )
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                      r"System32\WindowsPowerShell\v1.0\powershell.exe")
    subprocess.Popen([ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                      "-EncodedCommand", encoded],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)


def send_events(events, profile_url=None, button="Open"):
    """Send the notifications (runs in a separate thread)."""
    if not events:
        return
    if len(events) > 4:
        lines = [e["title"] for e in events[:3]]
        show_toast(f"{len(events)} anime updates", "\n".join(lines) + "\n…", profile_url, button=button)
        return
    for e in events:
        try:
            logo = ensure_image(e["media_id"], e.get("cover"))
            hero = ensure_image(e["media_id"], e.get("banner"), "_banner")
            show_toast(e["title"], e["body"], e.get("url"), logo, hero, button)
            log.info("notification: %s – %s", e["title"], e["body"])
        except Exception:  # noqa: BLE001
            log.exception("notification failed")
        time.sleep(0.8)


# --------------------------------------------------------------------------- #
# start with Windows (HKCU\...\Run, no admin needed)
# --------------------------------------------------------------------------- #

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "AnimeWidget"


def autostart_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(pyw):
        pyw = sys.executable
    script = os.path.abspath(sys.argv[0])
    return f'"{pyw}" "{script}"'


def is_autostart():
    if sys.platform != "win32":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_VALUE)
            return True
    except OSError:
        return False


def set_autostart(enabled):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if enabled:
            winreg.SetValueEx(k, RUN_VALUE, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_VALUE)
            except FileNotFoundError:
                pass
