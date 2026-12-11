---
name: tiktok-favorites-watchparty
description: >-
  Scrape all TikTok Favorites video links from the logged-in Google Chrome session,
  deduplicate existing Watch Party playlist items (/api/playlist), and ingest each
  new MP4 into the open TinCan Mesh OS Watch Party browser window
  (#newVideoInput / + Ingest MP4) with automatic duplicate detection and S3 MP4 fallback.
  Use when the user says "/tiktok-favorites-watchparty", "/tiktok-watchparty",
  "scrape tiktok favorites to watchparty", "dedupe watchparty",
  "ingest my tiktok favorites into watchparty", or asks to copy TikTok favorites into Watch Party.
---

# TikTok Favorites → TinCan Watch Party MP4 Ingestor & Deduplicator (`tiktok-favorites-watchparty`)

Automatically locates your logged-in **TikTok** tab (or opens one and navigates to `Profile → Favorites`) and your open **TinCan Mesh OS Watch Party** tab in Google Chrome, **deduplicates any duplicate videos already in the Watch Party playlist** (`/api/playlist` + `/api/playlist/remove`), scrapes every saved TikTok Favorite video link, deduplicates against the active Watch Party queue, and ingests each new MP4 directly through the Watch Party UI (`#newVideoInput` + `+ Ingest MP4`) with local `yt-dlp` / TikWM + Railway S3 fallback.

## Trigger Phrases
- `/tiktok-favorites-watchparty`
- `/tiktok-watchparty`
- `"scrape my tiktok favorites into watchparty"`
- `"dedupe watchparty"`
- `"ingest tiktok favorites in watch party"`
- `"run tiktok favorites watchparty"`

## Prerequisites
1. **Google Chrome** open on macOS with `View → Developer → Allow JavaScript from Apple Events` enabled.
2. **Watch Party** open in a Chrome tab (e.g., `https://iot-federated-agent-memory-production.up.railway.app/mesh` or local relay `/mesh` containing `#newVideoInput` and `+ Ingest MP4`).
3. Logged into **TikTok** in Google Chrome (if no TikTok tab is open or if the tab is on the home feed, the script automatically navigates to your `Profile → Favorites` tab).

## Execution Commands

### 1. Dedupe Existing Watch Party Playlist + Scrape & Ingest All New TikTok Favorites (Default)
```bash
python3 "$HOME/dev/iot-federated-agent-memory/scripts/ingest_tiktok_favorites.py"
```

### 2. Deduplicate Existing Watch Party Playlist Only (`--dedupe-only`)
```bash
python3 "$HOME/dev/iot-federated-agent-memory/scripts/ingest_tiktok_favorites.py" --dedupe-only
```

### 3. Dry-Run Preview (Inspect Duplicates & List Queued Favorites Without Modifying Watch Party)
```bash
python3 "$HOME/dev/iot-federated-agent-memory/scripts/ingest_tiktok_favorites.py" --dry-run --save-urls /tmp/tiktok_favorites.txt
```

### 4. Ingest a Fixed Batch Limit (e.g. Latest 10 New Favorites)
```bash
python3 "$HOME/dev/iot-federated-agent-memory/scripts/ingest_tiktok_favorites.py" --limit 10
```

### 5. Step Through an Open TikTok Video Modal Instead of Grid Scrolling
```bash
python3 "$HOME/dev/iot-federated-agent-memory/scripts/ingest_tiktok_favorites.py" --mode modal
```

### 6. Pre-Stage Native MP4s Locally (`yt-dlp` / TikWM → Railway S3 `tincan-videos`) Before UI Ingest
```bash
python3 "$HOME/dev/iot-federated-agent-memory/scripts/ingest_tiktok_favorites.py" --prestage-mp4
```

## CLI Flags Reference (`scripts/ingest_tiktok_favorites.py`)

| Flag | Description |
| :--- | :--- |
| `--dedupe-only` | Deduplicate existing videos in Watch Party (`/api/playlist`) and refresh the UI without scraping TikTok. |
| `--no-dedupe` | Skip deduplicating existing Watch Party playlist items before scraping/ingesting. |
| `--mode {grid,modal}` | `grid` (default): scrolls your Favorites grid (`[data-e2e="favorites-item"]`). `modal`: steps through an open video player modal via `[data-e2e="arrow-right"]`. |
| `--dry-run` | Reports duplicates in Watch Party and lists scraped TikTok Favorite links without modifying Watch Party. |
| `--limit <N>` | Maximum number of new videos to ingest in this run. |
| `--save-urls <path>` | Save all scraped TikTok video URLs to a text file. |
| `--from-file <path>` | Ingest TikTok URLs from a saved file instead of scraping Chrome. |
| `--prestage-mp4` | Download MP4 locally via `yt-dlp`/TikWM and upload to S3 before triggering UI ingest. |
| `--include-existing` | Re-ingest videos even if their `video_id` is already present in `/api/playlist`. |
| `--tiktok-tab W:T` | Explicitly target Chrome window/tab `W:T` for TikTok. |
| `--watchparty-tab W:T` | Explicitly target Chrome window/tab `W:T` for Watch Party. |
