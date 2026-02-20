# Contributing to Dracarys

Thanks for wanting to help the dragon grow. Here's how.

## Getting Started

1. Fork the repo and clone it locally
2. Create a virtual environment and install dependencies:

```bash
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and add your Telegram bot token
4. Run the bot:

```bash
python -m dracarys
```

## Project Structure

```
dracarys/
├── gateway/      # Telegram interface (bot, handlers, onboarding)
├── brain/        # LLM layer (engine, prompts, intent, voice)
├── memory/       # Persistent storage (SQLite, brand, analytics)
├── platforms/    # Social media adapters (X, LinkedIn, Instagram, TikTok)
├── skills/       # Modular capabilities (content writer, scheduler, etc.)
├── security/     # Encryption and auth
└── utils/        # Config, media processing, health server
```

## How to Contribute

### Bug Fixes

1. Open an issue describing the bug
2. Fork, fix, and submit a PR
3. Reference the issue number in your PR

### New Features

1. Open an issue to discuss the feature first
2. Get a thumbs up from a maintainer
3. Implement and submit a PR

### New Skills

Skills are the easiest way to contribute. See [SKILL_GUIDE.md](SKILL_GUIDE.md) for the full guide.

### Platform Adapters

If you want to add a new platform (YouTube, Pinterest, Threads, Bluesky, etc.):

1. Create `dracarys/platforms/your_platform.py`
2. Implement the `PlatformAdapter` interface from `dracarys/platforms/base.py`
3. Add OAuth flow support in `dracarys/platforms/oauth.py`
4. Wire it into `dracarys/app.py` and the onboarding flow
5. Add config entries to `dracarys/utils/config.py`

### Documentation

Docs improvements are always welcome. Fix typos, clarify steps, add examples.

## Code Style

- Python 3.12+
- Use `async/await` for all I/O operations
- Type hints on function signatures
- Keep modules focused — one responsibility per file
- Error handling: log exceptions, don't crash the bot
- No unnecessary abstractions — keep it simple

## Pull Request Guidelines

- One feature or fix per PR
- Write a clear description of what changed and why
- Make sure all existing functionality still works
- Keep PRs small when possible — easier to review

## Commit Messages

Follow the existing style:

```
Short summary of the change

Optional longer description if needed.
```

## Questions?

- **Discord**: [Join the server](https://discord.gg/Tn3WDwYj) — best for real-time help and dev discussions
- **Telegram**: [Dracarys Community](https://t.me/dracarys_community) — quick chat
- **GitHub Issues**: For bugs and feature requests

We're friendly. Don't be shy.

## AI-Generated PRs

We welcome AI-generated contributions. If you used an AI tool to help write your PR, that's great — just make sure the code works and you understand what it does.
