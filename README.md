<p align="center">
  <img src="assets/banner.svg" alt="Dracarys — Say the word. Watch it burn." width="800"/>
</p>

<p align="center">
  <strong>Your open-source social media dragon. Text it a photo. It posts everywhere.</strong>
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> •
  <a href="#what-is-this">What is this?</a> •
  <a href="docs/PLATFORM_SETUP.md">Platform Setup</a> •
  <a href="docs/CONTRIBUTING.md">Contributing</a> •
  <a href="#community">Community</a>
</p>

<!-- Replace DISCORD_INVITE_LINK and TELEGRAM_GROUP_LINK with your actual URLs after creating them -->
<p align="center">
  <a href="DISCORD_INVITE_LINK"><img src="https://img.shields.io/badge/Discord-Join%20Server-5865F2?style=flat&logo=discord&logoColor=white" alt="Discord"/></a>
  <a href="https://t.me/dracarys_community"><img src="https://img.shields.io/badge/Telegram-Community-26A5E4?style=flat&logo=telegram&logoColor=white" alt="Telegram"/></a>
  <a href="https://github.com/mlodi-ra/dracarys"><img src="https://img.shields.io/github/stars/mlodi-ra/dracarys?style=flat&logo=github" alt="GitHub stars"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green?style=flat" alt="MIT License"/></a>
</p>

<!--
![Dracarys Demo](docs/assets/demo.gif)
Replace this comment with your 60-second demo GIF once recorded.
-->

## What is this?

Dracarys is a self-hosted AI agent that manages your entire social media presence through a conversation. No dashboards. No scheduling tools. No $100/month SaaS. Just text your dragon.

Send it a photo → it creates platform-perfect posts for Instagram, TikTok, X, and LinkedIn → you say "go" → it posts everywhere.

It learns your voice. It knows what works. It never sleeps.

## Current Status
```Telegram bot with instant responses
✔ Platform-specific drafts for LinkedIn, X, Instagram, and TikTok
✔ One-tap approval workflow (Go / Edit / Cancel)
✔ Brand voice adaptation over time
✔ Optional auto-post mode
✔ Single-click setup that spawns its own Docker container
✔ Default: local LLM via Ollama
✔ Optional: Claude or OpenAI integration
✔ Fully self-hosted architecture
✔ X OAuth connected end-to-end
✔ WhatsApp gateway ready
```

## Work in Progress
```
• OAuth polish for non-technical users
• Instagram Business integration refinement
• AI image generation testing
• Broader real-world scaling validation
```

## Quick Start

```bash
git clone https://github.com/mlodi-ra/dracarys.git
cd dracarys
cp .env.example .env
# Add your Telegram bot token (get one from @BotFather)
docker-compose up
```

Open Telegram. Find your bot. The dragon takes it from here.

### Without Docker

```bash
git clone https://github.com/mlodi-ra/dracarys.git
cd dracarys
python -m venv venv && source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your Telegram bot token
python -m dracarys
```

> **Note:** When running without Docker, you'll need [Ollama](https://ollama.com) installed locally for the default LLM, or set a cloud LLM provider in `.env`.

## Features

- **Conversation-first** — no dashboard, no UI, just Telegram or WhatsApp chat
- **Four platforms** — Instagram, TikTok, X (Twitter), LinkedIn
- **Learns your voice** — analyzes your past posts and adapts tone
- **Photos + AI images** — use yours or let the dragon generate with Stable Diffusion / DALL-E
- **Auto-pilot mode** — "handle everything this week" and it posts daily
- **Smart scheduling** — schedule posts with natural language ("tomorrow at 10am")
- **Analytics** — engagement tracking and LLM-powered performance summaries
- **Self-hosted** — your data never leaves your machine
- **Free forever** — runs on Ollama (local LLM), no API costs required
- **WhatsApp support** — control from WhatsApp Business Cloud API as an alternative to Telegram
- **Extensible skills** — build and share community plugins

## How It Works

```
You: [sends photo of brisket]

Dracarys: That looks incredible. Here's what I've got:

  --- Instagram ---
  14 hours of patience. Worth every minute.
  #AustinBBQ #BrisketLife #SmokeyMikes

  --- X (Twitter) ---
  This brisket didn't rush. Neither should you.
  Come get some before it's gone.

  --- LinkedIn ---
  There's a business lesson in slow-smoked brisket:
  the best results come from patience and consistency.
  14 hours at 225F. No shortcuts.

  --- TikTok ---
  POV: You waited 14 hours for this moment

  Say "go" to post all, or tell me what to change.

You: go

Dracarys: Done. All four platforms, posted.
```

### Auto-Post Mode

```
You: I'm going heads down this week. Just handle everything.

Dracarys: Got it. Auto-post mode is ON. I'll generate content daily
and post at your preferred times. I'll send you a summary each evening.
If anything needs your eye, I'll flag it. Otherwise — fire at will.
```

### AI Image Generation

```
You: generate an image of a smoky BBQ pit at sunset

Dracarys: [generates image with Stable Diffusion]
Here's what I've got:

  --- Instagram ---
  Where fire meets patience...
  ...

  Say "go" to post all, or tell me what to change.
```

### Analytics

```
You: what's been working this month?

Dracarys: Your top performer was the brisket close-up — 847 impressions
on Instagram, 23 saves. Food close-ups are your thing. Behind-the-scenes
posts get 3x more engagement than promotional ones.

My recommendation: more kitchen/process content, less "come visit us" posts.
```

## Commands

| Command | Description |
|---|---|
| `/start` | Begin onboarding or welcome back |
| `/status` | Show connected platforms and auto-post state |
| `/autopost` | Toggle auto-post mode on/off |
| `/analytics` | Get a performance report |
| `/scheduled` | View pending scheduled posts |
| `/voice` | View or retrain your brand voice profile |
| `/trends` | Get content ideas and trend suggestions |
| `/connect` | Reconnect platforms |

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    DRACARYS                          │
│                                                     │
│  ┌──────────┐                  ┌────────────────┐  │
│  │ Telegram  │──┐              │   Platform     │  │
│  │ Gateway   │◀─┤ ┌──────────┐│   Adapters     │  │
│  └──────────┘  ├▶│  Brain   │┤  ├─ X          │  │
│  ┌──────────┐  │ │ (LLM)   ││  ├─ LinkedIn    │  │
│  │ WhatsApp  │──┘ └──────────┘│  ├─ Instagram   │  │
│  │ Gateway   │◀──      │      │  └─ TikTok      │  │
│  └──────────┘        ▼      └────────────────┘  │
│               ┌──────────┐                         │
│               │  Skills  │                         │
│               │  Engine  │                         │
│               └──────────┘                         │
│                      │                             │
│         ┌────────────┼────────────┐                │
│         ▼            ▼            ▼                │
│  ┌───────────┐ ┌──────────┐ ┌──────────┐         │
│  │ Content   │ │  Image   │ │ Analytics│         │
│  │ Writer    │ │Generator │ │ Reporter │         │
│  └───────────┘ └──────────┘ └──────────┘         │
│                                                     │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐       │
│  │Scheduler │   │  Memory  │   │ Security │       │
│  │(APSched) │   │ (SQLite) │   │ (Fernet) │       │
│  └──────────┘   └──────────┘   └──────────┘       │
└─────────────────────────────────────────────────────┘
```

## Configuration

Dracarys is configured through conversation during onboarding. You can also edit `config.yaml` or set environment variables:

| Variable | Required | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Yes | Get from [@BotFather](https://t.me/BotFather) |
| `LLM_PROVIDER` | No | `ollama` (default), `anthropic`, `openai`, `openrouter` |
| `LLM_MODEL` | No | Model name (default: `llama3.1:8b`) |
| `ANTHROPIC_API_KEY` | No | For Claude as LLM |
| `OPENAI_API_KEY` | No | For GPT-4 as LLM or DALL-E image generation |
| `X_CLIENT_ID` / `X_CLIENT_SECRET` | No | X (Twitter) OAuth credentials |
| `LINKEDIN_CLIENT_ID` / `LINKEDIN_CLIENT_SECRET` | No | LinkedIn OAuth credentials |
| `FACEBOOK_APP_ID` / `FACEBOOK_APP_SECRET` | No | Instagram (via Meta) OAuth |
| `TIKTOK_CLIENT_KEY` / `TIKTOK_CLIENT_SECRET` | No | TikTok OAuth credentials |
| `WHATSAPP_ACCESS_TOKEN` | No | WhatsApp Business Cloud API token |
| `WHATSAPP_PHONE_NUMBER_ID` | No | WhatsApp phone number ID |
| `WHATSAPP_APP_SECRET` | No | WhatsApp webhook signature verification |
| `WHATSAPP_VERIFY_TOKEN` | No | WhatsApp webhook subscription token (default: `dracarys_verify`) |

See [`.env.example`](.env.example) for the full list.

## Deploy in One Click

| Platform | Method | Status |
|---|---|---|
| **Railway** | [`railway.json`](railway.json) included | Ready |
| **Render** | [`render.yaml`](render.yaml) included | Ready |
| **DigitalOcean** | [`.do/app.yaml`](.do/app.yaml) included | Ready |
| **Docker** | `docker-compose up` | Ready |

<!--
Uncomment when template URLs are live:
[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/dracarys)
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy)
-->

## LLM Providers

| Provider | Cost | Setup |
|---|---|---|
| **Ollama** (default) | Free | Runs locally, included in Docker compose |
| **Claude** (Anthropic) | Paid API | Set `ANTHROPIC_API_KEY` |
| **GPT-4** (OpenAI) | Paid API | Set `OPENAI_API_KEY` |
| **OpenRouter** | Varies | Set `OPENROUTER_API_KEY`, access 100+ models |

## Image Generation

| Provider | Cost | Setup |
|---|---|---|
| **Stable Diffusion** (default) | Free | `pip install diffusers torch` — runs locally |
| **DALL-E 3** (OpenAI) | Paid API | Set `OPENAI_API_KEY`, config `image_generation.provider: dalle` |

## Project Structure

```
dracarys/
├── dracarys/                    # Main Python package
│   ├── __main__.py              # Entry point
│   ├── app.py                   # Application orchestrator
│   ├── gateway/                 # Chat interfaces (Telegram + WhatsApp)
│   │   ├── bot.py               # Telegram bot handler + command registration
│   │   ├── whatsapp.py          # WhatsApp Business Cloud API gateway
│   │   ├── onboarding.py        # Guided setup conversation (Telegram)
│   │   ├── handlers.py          # Message/photo/callback handlers (Telegram)
│   │   └── keyboards.py         # Inline button layouts (Telegram)
│   ├── brain/                   # LLM intelligence layer
│   │   ├── engine.py            # Provider-agnostic LLM interface
│   │   ├── prompts.py           # System prompts & templates
│   │   ├── intent.py            # Message classification
│   │   └── voice.py             # Brand voice learning
│   ├── memory/                  # Persistent storage
│   │   ├── store.py             # SQLite interface
│   │   ├── brand.py             # Brand profile management
│   │   ├── analytics.py         # Engagement tracking & insights
│   │   └── schema.sql           # Database schema
│   ├── platforms/               # Social media adapters
│   │   ├── base.py              # Adapter interface
│   │   ├── oauth.py             # OAuth flow manager
│   │   ├── x_twitter.py         # X (Twitter)
│   │   ├── linkedin.py          # LinkedIn
│   │   ├── instagram.py         # Instagram
│   │   └── tiktok.py            # TikTok
│   ├── skills/                  # Modular capabilities
│   │   ├── base.py              # Skill base class
│   │   ├── content_writer.py    # Multi-platform content generation
│   │   ├── image_generator.py   # AI image generation (SD / DALL-E)
│   │   ├── analytics_reporter.py # LLM-powered performance reports
│   │   └── scheduler.py         # Post scheduling & auto-post
│   ├── security/                # Credential management
│   │   ├── encryption.py        # Fernet encryption
│   │   └── auth.py              # Telegram user verification
│   └── utils/                   # Shared utilities
│       ├── config.py            # Config file management
│       ├── media.py             # Image/video processing
│       └── health.py            # Health check + OAuth callback server
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
├── railway.json                 # Railway one-click deploy
├── render.yaml                  # Render one-click deploy
└── docs/                        # Documentation
    ├── CONTRIBUTING.md
    ├── SKILL_GUIDE.md
    ├── PLATFORM_SETUP.md
    └── SECURITY.md
```

## Built With

- **Python 3.12** + [python-telegram-bot](https://github.com/python-telegram-bot/python-telegram-bot)
- **Ollama** — local LLM, zero cost
- **APScheduler** — post scheduling and auto-post
- **SQLite** via aiosqlite — no external database
- **Pillow** — image processing and optimization
- **Docker** — one-command deployment
- **FastAPI** — health checks and OAuth callbacks

## Contributing

We welcome contributions — especially new skills! See:

- [CONTRIBUTING.md](docs/CONTRIBUTING.md) — how to contribute
- [SKILL_GUIDE.md](docs/SKILL_GUIDE.md) — how to build a skill
- [PLATFORM_SETUP.md](docs/PLATFORM_SETUP.md) — platform connection guides
- [SECURITY.md](docs/SECURITY.md) — security model

AI-generated PRs welcome.

## Who Is This For?

Solo business owners, freelancers, creators, local shops, fitness coaches, realtors — anyone who needs a social media presence but doesn't have time or money for a social media manager or $100+/month SaaS tools.

## Roadmap

- [ ] Advanced analytics (chart images in Telegram)
- [ ] Competitor monitoring
- [ ] A/B content testing
- [ ] Video clip extraction
- [ ] Carousel/slideshow creation
- [ ] Multi-user support (teams)
- [ ] Skill marketplace
- [ ] Additional platforms (YouTube, Pinterest, Threads, Bluesky)
- [ ] Voice message support
- [x] WhatsApp as alternative interface

## Community

<!-- Replace these placeholder URLs with your actual invite links -->

| Channel | Purpose |
|---------|---------|
| [Discord](DISCORD_INVITE_LINK) | Main community — dev discussions, support, feature ideas |
| [Telegram Group](https://t.me/dracarys_community) | Quick chat and setup help |
| [GitHub Issues](https://github.com/mlodi-ra/dracarys/issues) | Bug reports, feature requests |
| [GitHub Discussions](https://github.com/mlodi-ra/dracarys/discussions) | Longer-form conversations |

## License

[MIT](LICENSE) — do whatever you want.

---

*The dragon is ready. Say the word.*
