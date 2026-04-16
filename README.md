# 📱 Social Media Scheduler

A Python tool that automatically uploads and schedules posts to **Facebook**, **Instagram**, **TikTok**, and **YouTube** from a single content folder. Configure posting times via a YAML file, manage authentication once, and let it run.

---

## Features

- **4-platform support** — Facebook, Instagram (Reels + photos), TikTok (video), YouTube (video with scheduling)
- **Content folder** — drop in media files with companion `.json` or `.txt` caption files
- **Schedule config** — `config/schedule.yaml` with daily, weekly, or one-time posting
- **OAuth 2.0** for all platforms — tokens stored securely and auto-refreshed
- **Retry logic** — exponential backoff with jitter on API failures
- **Rotating logs** — saved to `logs/` with configurable verbosity
- **Web UI** — optional Gradio interface for manual posting, schedule editing, and log viewing
- **CLI** — full command-line interface for automation and scripting

---

## Project Structure

```
social-media-scheduler/
├── main.py                     # CLI entry point
├── requirements.txt
├── .env.example                # Template for environment variables
├── config/
│   ├── schedule.yaml           # Posting schedule configuration
│   └── platforms.yaml          # API credentials (gitignored)
├── content/                    # Drop your media files here
│   └── README.md
├── src/
│   ├── auth/
│   │   ├── meta_auth.py        # Facebook + Instagram OAuth
│   │   ├── tiktok_auth.py      # TikTok OAuth (PKCE)
│   │   ├── youtube_auth.py     # YouTube / Google OAuth
│   │   └── token_store.py      # Persistent token storage
│   ├── platforms/
│   │   ├── facebook.py         # Facebook Graph API posting
│   │   ├── instagram.py        # Instagram Content Publishing API
│   │   ├── tiktok.py           # TikTok Content Posting API
│   │   └── youtube.py          # YouTube Data API v3
│   ├── scheduler/
│   │   ├── engine.py           # APScheduler-based scheduling engine
│   │   └── poster.py           # Orchestrates cross-platform posting
│   └── utils/
│       ├── config.py           # YAML config loader with env var support
│       ├── content_loader.py   # Content folder scanner
│       ├── logger.py           # Centralized logging setup
│       └── retry.py            # Retry decorator with exponential backoff
├── ui/
│   └── app.py                  # Gradio web UI
├── tests/                      # Unit tests
└── logs/                       # Auto-created log files
```

---

## Prerequisites

- Python 3.10+
- API credentials for each platform you want to use (see [API Setup](#api-setup) below)

---

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/HillzKillzIt/social-media-scheduler.git
cd social-media-scheduler

# 2. Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy and fill in environment variables
cp .env.example .env
# Edit .env with your API credentials

# 5. Copy and customize config files
cp config/platforms.yaml.example config/platforms.yaml   # or set env vars in .env
# Edit config/schedule.yaml to set your posting times
```

---

## API Setup

### Meta (Facebook + Instagram)

1. Go to [Meta for Developers](https://developers.facebook.com/) → Create App → Business type
2. Add **Facebook Login** and **Instagram Graph API** products
3. In App Settings → Basic, copy your **App ID** and **App Secret**
4. Add `http://localhost:8765/callback` to Valid OAuth Redirect URIs
5. Request permissions: `pages_manage_posts`, `pages_read_engagement`, `instagram_basic`, `instagram_content_publish`
6. For Instagram: your Instagram account must be a **Business** or **Creator** account linked to a Facebook Page

```bash
META_APP_ID=your_app_id
META_APP_SECRET=your_app_secret
```

### TikTok

1. Go to [TikTok for Developers](https://developers.tiktok.com/) → Create App
2. Enable **Content Posting API** and **Login Kit**
3. Add `http://localhost:8766/callback` as a redirect URI
4. Copy your **Client Key** and **Client Secret**

```bash
TIKTOK_CLIENT_KEY=your_client_key
TIKTOK_CLIENT_SECRET=your_client_secret
```

### YouTube

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → Enable **YouTube Data API v3**
3. Create OAuth 2.0 credentials (Desktop application type)
4. Copy **Client ID** and **Client Secret**

```bash
YOUTUBE_CLIENT_ID=your_client_id
YOUTUBE_CLIENT_SECRET=your_client_secret
```

---

## Authentication

Authenticate each platform once. Tokens are saved locally in `.tokens/` and auto-refreshed.

```bash
# Authenticate all platforms at once
python main.py auth --all

# Or authenticate individually
python main.py auth --platform facebook      # Also covers Instagram
python main.py auth --platform tiktok
python main.py auth --platform youtube

# Force re-authentication (clear existing tokens)
python main.py auth --platform youtube --force

# Check auth status
python main.py status
```

---

## Adding Content

Place your media files in the `content/` folder with companion caption files:

**`content/my_video.json`**
```json
{
  "caption": "Check out this amazing sunset I captured! 🌅",
  "title": "Miami Sunset 4K",
  "hashtags": ["sunset", "miami", "travel", "nature"],
  "metadata": {
    "category_id": "19"
  }
}
```

Or use a plain `.txt` file for a simple caption:
```
content/my_photo.jpg
content/my_photo.txt  ← just your caption text
```

For YouTube thumbnails, name them `<video_name>_thumb.jpg`:
```
content/my_video.mp4
content/my_video_thumb.jpg
```

> **Note for Instagram:** The Instagram Graph API requires publicly accessible media URLs. You'll need to host your files on a CDN (e.g., AWS S3, Cloudinary) and pass the public URL when using the Instagram poster directly.

---

## Schedule Configuration

Edit `config/schedule.yaml` to set when and where to post:

```yaml
global:
  timezone: "America/New_York"
  content_folder: "./content"
  max_retries: 3
  retry_delay_seconds: 30

schedules:
  - name: "Morning Post"
    enabled: true
    time: "09:00"
    repeat: daily
    platforms: [facebook, instagram, youtube, tiktok]
    content_strategy: sequential   # or "random"

  - name: "Weekly Highlights"
    enabled: true
    time: "12:00"
    repeat: weekly
    days_of_week: [tue, fri]
    platforms: [facebook, instagram]

  - name: "Launch Day"
    enabled: true
    time: "10:00"
    repeat: once
    date: "2026-05-01"
    platforms: [youtube, tiktok]
```

---

## Running the Scheduler

```bash
# Start the scheduler daemon (runs until stopped with Ctrl+C)
python main.py run
```

The scheduler will post content at your configured times. Logs are written to `logs/`.

---

## Post Immediately (CLI)

```bash
# Post a specific file to all platforms
python main.py post --file content/my_video.mp4

# Post to specific platforms only
python main.py post --file content/my_video.mp4 --platform youtube,tiktok
```

---

## Web UI

Launch the Gradio interface for a browser-based experience:

```bash
python main.py ui
# Open http://localhost:7860
```

Features:
- Upload media and post immediately
- Edit your schedule YAML in-browser
- View authentication status
- Browse recent logs

---

## Running Tests

```bash
pytest tests/ -v
```

---

## Environment Variables Reference

| Variable | Description |
|---|---|
| `META_APP_ID` | Meta App ID |
| `META_APP_SECRET` | Meta App Secret |
| `TIKTOK_CLIENT_KEY` | TikTok Client Key |
| `TIKTOK_CLIENT_SECRET` | TikTok Client Secret |
| `YOUTUBE_CLIENT_ID` | YouTube OAuth Client ID |
| `YOUTUBE_CLIENT_SECRET` | YouTube OAuth Client Secret |
| `CONFIG_DIR` | Path to config directory (default: `./config`) |
| `CONTENT_DIR` | Path to content directory (default: `./content`) |

---

## Troubleshooting

**"Meta tokens not found"** → Run `python main.py auth --platform facebook`

**"No Instagram Business Account linked"** → Go to Meta Business Suite and connect your Instagram account to your Facebook Page

**"TikTok publish failed"** → Ensure your TikTok app has Content Posting API access approved (requires TikTok review)

**"YouTube quota exceeded"** → YouTube Data API has a daily quota. Check [Google Cloud Console](https://console.cloud.google.com/) quotas.

**Logs showing retry warnings** → Normal for large file uploads. Check `logs/` for details.

---

## License

MIT License — see [LICENSE](LICENSE)
