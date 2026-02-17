# Dracarys

**Say the word. Watch it burn.**

Your open-source social media dragon. Text it a photo. It posts everywhere.

<!--
[60-second demo GIF here]
Replace this comment with: ![Dracarys Demo](docs/assets/demo.gif)
-->

## What is this?

Dracarys is a self-hosted AI agent that manages your social media.
No dashboards. No scheduling tools. Just text your dragon.

Send it a photo &rarr; it creates platform-perfect posts for Instagram,
TikTok, X, and LinkedIn &rarr; you say "go" &rarr; it posts everywhere.

It learns your voice. It knows what works. It never sleeps.

## Quick Start

```bash
git clone https://github.com/yourusername/dracarys.git
cd dracarys
cp .env.example .env
# Add your Telegram bot token (get one from @BotFather)
docker-compose up
```

Open Telegram. Find your bot. The dragon takes it from here.

## Features

- **Conversation-first** — no dashboard, no UI, just chat
- **Four platforms** — Instagram, TikTok, X, LinkedIn
- **Learns your voice** — gets better the more you use it
- **Photos + AI images** — use yours or let the dragon create
- **Auto-pilot mode** — "handle everything this week"
- **Self-hosted** — your data never leaves your machine
- **Free forever** — runs on local AI, no API costs required
- **Extensible skills** — community-built plugins

## How It Works

```
You: [sends photo of brisket]

Dracarys: That looks incredible. Here's what I've got:

  Instagram: "14 hours of patience. Worth every minute.
  #AustinBBQ #BrisketLife #SmokeyMikes"

  X: "This brisket didn't rush. Neither should you.
  Come get some before it's gone."

  LinkedIn: "There's a business lesson in slow-smoked brisket:
  the best results come from patience and consistency.
  14 hours at 225F. No shortcuts."

  TikTok: [Will create 15s slideshow with trending audio]

  Say "go" to post all, or tell me what to change.

You: go

Dracarys: Done. All four platforms, posted.
```

## Deploy in One Click

<!--
[![Deploy on Railway](https://railway.app/button.svg)](https://railway.app/template/dracarys)
[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy)
[![Deploy to DO](https://www.deploytodo.com/do-btn-blue.svg)](https://cloud.digitalocean.com/apps/new?repo=https://github.com/yourusername/dracarys)
-->

| Platform | | |
|---|---|---|
| **Railway** | One-click cloud deploy | _Coming soon_ |
| **Render** | One-click cloud deploy | _Coming soon_ |
| **DigitalOcean** | App Platform deploy | _Coming soon_ |
| **Docker** | `docker-compose up` | **Available now** |

## Built With

- **Python** + python-telegram-bot
- **Ollama** — local LLM, zero cost
- **Docker** — one-command setup
- **SQLite** — no external database
- **MIT License** — do whatever you want

## Contributing

We welcome PRs — especially new skills! See [SKILL_GUIDE.md](docs/SKILL_GUIDE.md).

AI-generated PRs welcome.

## License

[MIT](LICENSE)
