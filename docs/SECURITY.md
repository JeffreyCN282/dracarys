# Security Model

Dracarys is designed as a single-user, self-hosted application. This document describes how it handles credentials, authentication, and data security.

## Threat Model

- **Single user per instance** — no multi-tenancy concerns
- **Self-hosted** — your data stays on your machine
- **No inbound ports required** — Telegram uses long polling (outbound only)
- **Docker isolation** — runs in a container with limited filesystem access

## Telegram Authentication

### First User Auto-Authorization

When the first user sends a message to the bot, their Telegram user ID is automatically saved as the authorized user. All subsequent messages from other users are rejected.

### Adding Users

Additional users can be:
- Pre-configured in `config.yaml` under `security.allowed_telegram_users`
- Added programmatically through the `AuthManager`

### How It Works

The `AuthManager` in `dracarys/security/auth.py`:
1. On first message, records the sender's Telegram user ID
2. Stores the authorized user list in the `preferences` table
3. Checks every incoming message against the authorized list
4. Unauthorized messages get a rejection response

## Credential Encryption

All OAuth tokens and platform credentials are encrypted at rest using **Fernet symmetric encryption** (from the `cryptography` library).

### How It Works

1. On first run, if no `ENCRYPTION_KEY` is set, one is auto-generated
2. The key is used to create a Fernet cipher
3. All platform credentials are encrypted before being stored in SQLite
4. Credentials are decrypted only when needed for API calls

### Key Management

- Set `ENCRYPTION_KEY` in `.env` for persistence across container restarts
- If the key is lost, stored credentials become unrecoverable — you'll need to re-authorize platforms
- The key is a Fernet key (base64-encoded 32-byte value)

### Generating a Key

```python
from cryptography.fernet import Fernet
print(Fernet.generate_key().decode())
```

Or let Dracarys generate one automatically on first run (it will log the generated key).

## Data Storage

### SQLite Database

All data is stored in a single SQLite file at `data/dracarys.db`:

| Table | Contents | Sensitive? |
|---|---|---|
| `brand` | Brand name, description, voice attributes | No |
| `platforms` | Encrypted OAuth tokens | Yes (encrypted) |
| `posts` | Post content, status, engagement data | No |
| `preferences` | User settings, authorized users | Low |
| `media` | File paths and metadata | No |
| `conversations` | Chat history | Low |

### Media Files

User-uploaded photos and AI-generated images are stored in `data/media/`. These are local files — they're never uploaded to external services unless you post them to a platform.

## Network Security

### Outbound Only (Default)

By default, Dracarys uses Telegram's **long polling** mode, which only makes outbound connections. No inbound ports need to be open.

### Port 8080 (OAuth Callbacks)

The FastAPI server on port 8080 is used for:
- OAuth callbacks from social platforms during authorization
- Health check endpoint (`/health`)

In production, this should be behind HTTPS. Most cloud platforms (Railway, Render) provide this automatically.

### API Communications

All API calls to external services use HTTPS:
- Telegram Bot API
- Ollama (local, HTTP — within Docker network)
- Anthropic / OpenAI / OpenRouter APIs
- X, LinkedIn, Instagram, TikTok APIs

## Environment Variables

Sensitive values should be set as environment variables, not in `config.yaml`:

| Variable | Purpose |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Telegram bot authentication |
| `ENCRYPTION_KEY` | Credential encryption key |
| `ANTHROPIC_API_KEY` | LLM provider key |
| `OPENAI_API_KEY` | LLM / image generation key |
| `X_CLIENT_SECRET` | X OAuth secret |
| `LINKEDIN_CLIENT_SECRET` | LinkedIn OAuth secret |
| `FACEBOOK_APP_SECRET` | Instagram/Meta OAuth secret |
| `TIKTOK_CLIENT_SECRET` | TikTok OAuth secret |

## Best Practices

1. **Always set `ENCRYPTION_KEY`** in production — don't rely on auto-generation
2. **Keep `.env` out of version control** — it's in `.gitignore` by default
3. **Use Docker** — it provides isolation from the host system
4. **Restrict port 8080** — only expose it if you need OAuth callbacks from external networks
5. **Back up your database** — `data/dracarys.db` contains all your data
6. **Rotate tokens** — if you suspect a credential leak, re-authorize platforms via `/start`

## Reporting Security Issues

If you find a security vulnerability, please open an issue on GitHub or contact the maintainer directly. Do not post exploit details publicly before a fix is available.
