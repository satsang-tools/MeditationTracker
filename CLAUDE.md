# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A single-screen meditation/sitting timer ("Sitting") shipped as an installable, offline PWA.
There is **no build step, no framework, no dependencies, and no tests** — the entire app is
inline HTML/CSS/JS in `index.html`. All user data is local to the device.

## Commands

- **Run locally** (a service worker needs `http`/`localhost`, not `file://`):
  ```sh
  python -m http.server 8000   # or: npx serve .
  ```
  then open the printed `http://localhost:…` URL.
- **Regenerate app icons** (after editing `icon.svg`): `python make_icons.py` (needs `pip install Pillow`).
  `icon.svg` is the master; everything in `icons/` is generated from it.
- **Regenerate the review mock**: `python3 preview/render.py` writes `preview/preview.png`. This is a
  Pillow render of the whole screen used to eyeball changes without a browser (the environment can't
  install one). `preview/` is gitignored and is **not** part of the app — keep it in sync manually when
  the chart/layout changes.
- **Deploy**: static site served by GitHub Pages ("Deploy from a branch", root) at
  `https://satsang-tools.github.io/MeditationTracker/`. A pushed change to the served branch redeploys
  automatically.
- **Regenerate the bell**: `python make_bell.py 196 bell.wav` (numpy + scipy), then
  `ffmpeg -i bell.wav -b:a 96k bell.mp3`. The first argument is the fundamental in Hz.
- **Verify logic headlessly** (no browser is installable here): extract the first inline `<script>` from
  `index.html` and run it in Node against a stubbed `document`/`localStorage`/`window`, driving real
  button clicks and a controllable `Date.now`. This is how the `finish()` / overlay / persistence paths
  get exercised without a browser; `node --check` catches syntax errors first.

## Critical convention: bump the service-worker cache

`sw.js` precaches a fixed app shell. After **any** change to `index.html`/`manifest`/icons/`bell.mp3`,
increment the `CACHE` string in `sw.js` (e.g. `sitting-v8` → `sitting-v9`) and `APP_V` in `index.html`.
Navigations are **network-first** (3 s timeout, then the cached `index.html`), so a new page appears on
the next online open; other files are cache-first. The install step fetches the shell with
`{cache:"reload"}`: GitHub Pages sends `max-age=600`, and a plain `addAll()` once stored stale copies
under the new cache name, leaving installed phones stuck on an old version.

## Architecture (all in `index.html`)

One IIFE holds the app; a tiny second `<script>` registers the service worker.

- **Data model** — `localStorage["mt_state"] = { sessions:[{s,e}], active:startMs|null, savedAvg5d, pending }`.
  - **Time is timestamp-based, never counter-based.** `begin()` stores `Date.now()` as `active` and
    persists immediately; durations are always derived from wall-clock timestamps, so a long sit stays
    correct across screen-off, backgrounding, or PWA eviction. The `pace()` interval only triggers
    re-renders — it never accumulates elapsed time.
  - Recorded times are rounded to the nearest minute (`roundMin`). `pruneOld(now)` drops sessions that
    ended more than `NWIN` (5) days ago — the longest window the chart uses — and runs on load, on
    `finish()`, and on `resume()`.

- **Stats → chart** — `computeWindows(now)` returns 5 trailing moving averages (avg hours/day over the
  last N=1..5 days), `vals[0]`=today … `vals[4]`=5d, including any in-progress sit. `drawVals()` plots
  them left→right (5d→today) as a smooth Catmull-Rom curve (`smoothPath`) with an area fill and circle
  nodes (today's node glows).

- **Adaptive vertical axis** — `computeTop(vals) = max(1, floor(maxAvg)+1)` hours, so the scale grows
  one hour at a time and always keeps headroom. `buildGrid()` redraws gridlines, hour labels, day
  labels, and the 10-minute right-edge ticks (drawn at every 10 min for every hour, always present).

- **Responsive layout** — CSS splits the screen: `.chart-wrap` is the top **two-thirds**, `.middle`
  (the round control) is the bottom **third**. The SVG carries `preserveAspectRatio="none"`; `layout()`
  measures the SVG's real pixel box and sets the `viewBox` 1:1 to those pixels, so strokes/text never
  distort at any aspect ratio. `layout()` + `buildGrid()` + `drawVals()` re-run on resize,
  orientationchange, and `resume()` (`visibilitychange`/`pageshow`/`focus`).

- **Render loop** — `render(animate)` recomputes the windows, updates `TOP` (rebuilding the grid if it
  changed), then eases `disp` toward the target (easeOutCubic) and calls `drawVals`. `reflectState()`
  flips the control label between **Begin**/**Finish**.

- **Forgotten-Finish guard** — to catch a sit left running by accident, `finish()` records straight away
  only for a normal-length sit. If it ran **> 1h AND > 2× the saved 5-day average** (`savedAvg5d`,
  snapshotted in `begin()` *before* the sit exists so the in-progress time can't inflate it;
  `cleanFiveDay()` is the fallback baseline), the time is frozen into
  `state.pending = {start,end,baseline}` and a blocking overlay (`#phantom`) asks the user to record the
  **actual** time or their **average** instead — both via `resolvePhantom()`. `pending` is persisted, so
  the choice survives reload (re-shown via `showPhantom()` on load and `resume()`); the control is inert
  while it's outstanding.

- **Hour bell (follows the chart)** — while sitting, each time the **24-hour total** (`computeWindows()[0]`,
  the curve's right-hand point) rises across an hour line, `bell.mp3` rings that many times (1× crossing 1h,
  2× crossing 2h, …), strikes `BELL_GAP` (7 s) apart. `state.bellLine` (persisted) is the highest line
  already accounted for this sit: set in `begin()` to the current floor so lines already passed don't ring.
  While sitting the 24h total never falls (the sit adds a minute per minute; an older sit leaving the
  window removes at most that), so each line rings at most once per sit. `checkBell()`
  runs on a timeout aimed at the predicted crossing (capped at 10 min), every 5 s `pace()` tick, and via
  `sitEffects()`. A crossing noticed more than `LATE` (2 min) late is skipped, never rung stale.
  Audio needs a gesture each page load: `touched` tracks it; after a reload mid-sit, `sitEffects()` keeps the
  screen lit and shows a "touch the screen once" hint until the first touch (document capture listener).
  `ringBell()` never creates the `AudioContext` itself. `bell.mp3` is synthesized by `make_bell.py`
  (bronze-bowl partials with beating doublets, mallet noise, small room); replace the file to use a recording.

- **Hidden diagnostics** — tapping the "Last 5 days" header plays one test strike; tapping "Hours a day"
  opens `#diag`, a log (newest first) kept in `localStorage["mt_log"]` (last 150 entries) via `log()`:
  app opened (with `APP_V`, keep in step with the `sw.js` CACHE number), Begin/Finish with the 24h total,
  wake-lock acquired/released/failed, bell sound loaded/failed, app hidden/visible mid-sit, each line
  crossed and whether the bell played or why not.

- **Keep awake, go dark** — a sit holds a screen Wake Lock (so timers and the bell stay on time) and,
  `DIM_AFTER` (8 s) after Begin, fades in a full black `#veil` (OLED ≈ screen off). A tap on the veil
  only lifts it (never presses Finish) and it re-darkens after `REDIM_AFTER` (15 s). The wake lock is
  released by the browser when hidden and re-taken in `resume()`. `sitEffects()` starts/stops all of
  this; it is called from `begin()`, `finish()`, the long-sit branch, boot, and `resume()`.

## Visual language (CSS custom properties in `:root`)

Cool near-black background (`--bg #0B0D11`); electric-blue glow (`--blue #2E86FF`) for the curve and the
control ring; cream-white (`--ink #EFE6D4`) for the button label **and** all chart numbers/labels. The
horizontal gridlines and the 10-minute right-edge ticks share `--faint` (ticks are deliberately the same
color as the lines). Keep `manifest.webmanifest` `theme_color`/`background_color` and the
`<meta name="theme-color">` in sync with `--bg`.
