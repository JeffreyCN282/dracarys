# Launch Posts

Ready-to-use posts for the Dracarys launch. Framed as a personal story per the viral launch checklist.

---

## X (Twitter)

### Main Launch Thread

**Tweet 1:**

> I got tired of paying $100/month for social media tools that still needed me to do all the work.
>
> So I built my own social media manager and open-sourced it.
>
> It's a Telegram bot. You text it a photo. It posts to Instagram, X, LinkedIn, and TikTok.
>
> github.com/mlodi-ra/dracarys

**Tweet 2:**

> How it works:
>
> 1. Send it a photo or idea via Telegram
> 2. It generates platform-specific posts using AI
> 3. You say "go" — it posts everywhere
>
> Or just say "handle everything" and it runs on autopilot. Daily posts. Evening summaries. Zero dashboards.

**Tweet 3:**

> What's under the hood:
>
> - Runs on Ollama (free local LLM) — no API costs
> - Stable Diffusion for AI image generation
> - Learns your brand voice from example posts
> - Smart scheduling with natural language
> - Analytics that actually tell you what's working
> - Self-hosted. Your data stays yours.

**Tweet 4:**

> Built for solo founders, freelancers, creators, local shops — anyone who needs social media but doesn't have a team or budget for it.
>
> MIT license. Free forever. One command to deploy:
>
> docker-compose up
>
> PRs welcome (AI-generated ones too).
>
> Join us: discord.gg/dracarys

---

## LinkedIn

> **I built my own social media manager and open-sourced it.**
>
> Here's why.
>
> I was spending hours every week creating posts for different platforms. Each one has different character limits, different tones, different audience expectations. Instagram wants hashtags. LinkedIn wants business insights. X wants punchy one-liners. TikTok wants hooks.
>
> The tools that exist either cost $100+/month or still require you to sit in front of a dashboard scheduling things manually. That's not automation — that's a different kind of busy work.
>
> So I built Dracarys — an open-source AI agent that manages your social media through a Telegram conversation. No dashboards. No content calendars. You text your bot a photo or an idea, and it generates platform-perfect posts for Instagram, TikTok, X, and LinkedIn. You say "go" — it posts everywhere.
>
> It runs on local AI (Ollama), so there are zero API costs. It learns your voice. It tracks what's working. It can run on full autopilot — daily posts, smart scheduling, evening summaries.
>
> And it's completely self-hosted. Your data never leaves your machine.
>
> I open-sourced it because I think every solo founder and small business owner deserves a social media team — even if that team is a dragon in a Docker container.
>
> Check it out: github.com/mlodi-ra/dracarys
>
> MIT license. Free forever. Contributions welcome.
>
> #opensource #socialmedia #ai #buildinpublic

---

## Reddit

### r/opensource

**Title:** I built an open-source AI social media manager — text it a photo via Telegram and it posts to Instagram, X, LinkedIn, and TikTok

> Hey r/opensource,
>
> I've been working on **Dracarys** — a self-hosted AI agent that manages your social media through a Telegram conversation.
>
> **The problem:** I needed to post across 4 platforms regularly but didn't have time to adapt content for each one, and $100+/month SaaS tools felt wrong for what's basically "rewrite this text 4 different ways."
>
> **The solution:** A Telegram bot you text a photo or idea to. It generates platform-specific posts (respecting character limits, hashtag rules, tone), shows you a preview, and posts everywhere when you say "go."
>
> **Key features:**
> - Conversation-first — no dashboard, just Telegram chat
> - Runs on Ollama (free local LLM) — zero API costs
> - AI image generation (Stable Diffusion local or DALL-E)
> - Learns your brand voice from example posts
> - Auto-post mode — "handle everything this week"
> - Smart scheduling — "schedule this for tomorrow at 10am"
> - Analytics with LLM-powered summaries
> - Self-hosted — your data stays on your machine
>
> **Tech stack:** Python, python-telegram-bot, Ollama, APScheduler, SQLite, Docker
>
> **GitHub:** github.com/mlodi-ra/dracarys
>
> MIT license. Contributions welcome — especially new "skills" (modular plugins). There's a skill guide in the docs.
>
> Would love feedback on the architecture or feature priorities. What would you want from something like this?

---

### r/selfhosted

**Title:** Dracarys — self-hosted AI social media manager via Telegram. docker-compose up and it handles Instagram, X, LinkedIn, TikTok.

> Built this because I wanted a social media presence without paying for SaaS tools or spending hours in scheduling dashboards.
>
> **What it is:** A Telegram bot that acts as your social media team. Send it a photo or text, it generates platform-optimized posts, you approve, it publishes.
>
> **Self-hosted highlights:**
> - `docker-compose up` — that's it
> - SQLite database — no external DB needed
> - Ollama for LLM — runs locally, no cloud API calls
> - Fernet encryption for all OAuth tokens at rest
> - Single user per instance — no multi-tenancy attack surface
> - Telegram long polling — no inbound ports required
> - All data stays in `./data/` — easy to back up
>
> **GitHub:** github.com/mlodi-ra/dracarys
>
> Railway and Render deploy configs included if you want cloud hosting.
>
> MIT license. Feedback welcome.

---

### r/socialmedia

**Title:** I open-sourced an AI tool that manages social media through a text conversation — no dashboards, no scheduling UIs

> I built **Dracarys** for people who need social media but don't have time to be a social media manager.
>
> The idea: you text a Telegram bot a photo of your product, or just say "post about our weekend sale." It creates posts tailored for Instagram, X, LinkedIn, and TikTok — different tone, different length, different hashtags for each. You review and say "go."
>
> It also has:
> - **Auto-post mode** — tell it "handle everything this week" and it posts daily
> - **Voice learning** — it analyzes your past posts and matches your tone
> - **AI image generation** — "generate an image of a cozy coffee shop"
> - **Analytics** — ask "what's working?" and it gives you a plain-English summary
> - **Scheduling** — "schedule this for tomorrow at 10am"
>
> It's free, open-source, and self-hosted. Built for solo business owners, freelancers, and creators.
>
> **GitHub:** github.com/mlodi-ra/dracarys
>
> Would love to hear from anyone who manages social media for a small business — what features would make this useful for you?

---

## Hacker News

**Title:** Show HN: Dracarys – Open-source AI social media agent you control via Telegram

> GitHub: github.com/mlodi-ra/dracarys
>
> Dracarys is a self-hosted AI agent that manages social media through a Telegram conversation. Send it a photo or directive, it generates platform-specific posts for Instagram, X, LinkedIn, and TikTok, and publishes them on approval.
>
> Design decisions:
> - Conversation-first interface (Telegram) — no web UI or dashboard
> - Ollama by default — runs locally with no API costs
> - SQLite + Fernet encryption — single file DB, encrypted credentials
> - APScheduler for auto-post mode with cron-based daily content generation
> - Modular "skills" architecture for community extensibility
>
> Built with Python, python-telegram-bot, FastAPI (OAuth callbacks), Pillow, aiosqlite.
>
> MIT licensed. Feedback on architecture or priorities welcome.
