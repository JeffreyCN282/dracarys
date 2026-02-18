# Community Setup Guide

Instructions for creating the Dracarys Discord server and Telegram group.

---

## Discord Server

### Step 1: Create the Server

1. Open Discord → click **+** (Add a Server) → **Create My Own** → **For a community**
2. Server name: **Dracarys**
3. Upload `assets/icon.svg` as the server icon (convert to PNG first if needed)

### Step 2: Create Channels

Delete the default channels and create these:

**INFO**
| Channel | Purpose |
|---------|---------|
| `#welcome` | Read-only. Welcome message + rules (see below) |
| `#announcements` | Read-only. Releases, major updates |
| `#faq` | Read-only. Common questions |

**GENERAL**
| Channel | Purpose |
|---------|---------|
| `#general` | Main chat |
| `#show-your-setup` | Share screenshots of your Dracarys setup |
| `#ideas` | Feature requests and brainstorming |

**DEVELOPMENT**
| Channel | Purpose |
|---------|---------|
| `#contributing` | Discussion about PRs and development |
| `#skills-dev` | Building new skills/plugins |
| `#platform-adapters` | New platform adapter work |
| `#bugs` | Bug reports and debugging help |

**SUPPORT**
| Channel | Purpose |
|---------|---------|
| `#setup-help` | Installation and configuration help |
| `#platform-setup` | OAuth and platform connection help |

### Step 3: Create Roles

| Role | Color | Permissions |
|------|-------|-------------|
| `@Maintainer` | #FF6B35 (fire orange) | Admin |
| `@Contributor` | #7057ff (purple) | Standard + manage threads |
| `@Dragon Rider` | #1d76db (blue) | Standard (active community members) |

### Step 4: Welcome Message

Paste this in `#welcome` (or use Discord's Welcome Screen feature):

```
🐉 **Welcome to Dracarys**

Dracarys is an open-source AI social media manager you control through Telegram. Send it a photo, it posts everywhere.

**Quick Links**
• GitHub: https://github.com/mlodi-ra/dracarys
• Docs: https://github.com/mlodi-ra/dracarys/tree/main/docs
• Quick Start: https://github.com/mlodi-ra/dracarys#quick-start

**Community Rules**
1. Be respectful — we're all here to build cool things
2. Search before asking — check #faq and GitHub issues first
3. Share what you build — we love seeing Dracarys in the wild
4. No self-promotion spam — one intro post is fine
5. Help others when you can — the dragon rewards kindness

**Want to contribute?**
• Check out issues labeled "good first issue" on GitHub
• Read the Skill Guide to build a new skill
• Join #contributing to discuss development

Say hi in #general — the dragon doesn't bite (unless you ask it to).
```

### Step 5: Server Settings

- **Verification Level**: Medium (must be registered for 5+ minutes)
- **Content Filter**: Scan messages from all members
- **Default Notification Settings**: Only @mentions
- **Community**: Enable Community if you want Server Discovery

### Step 6: Get the Invite Link

1. Server Settings → Invites → Create a permanent invite link
2. Set it to never expire, unlimited uses
3. Copy the link (e.g., `https://discord.gg/dracarys`)

---

## Telegram Group

### Step 1: Create the Group

1. Open Telegram → New Group
2. Group name: **Dracarys Community**
3. Set the group photo to the dragon icon from `assets/icon.svg`

### Step 2: Convert to Supergroup

1. Group Settings → Edit → Group Type → **Public Group**
2. Set link: `t.me/dracarys_community` (or whatever is available)

### Step 3: Set Description

```
🐉 Dracarys — Open-source AI social media manager

Send a photo to your Telegram bot → it posts to Instagram, X, LinkedIn, and TikTok.

Self-hosted. Free forever. MIT licensed.

GitHub: github.com/mlodi-ra/dracarys

Rules: Be cool. Help each other. Share what you build.
```

### Step 4: Group Settings

- **Slow Mode**: Off (or 30s if it gets spammy)
- **Who can send messages**: All members
- **Who can add members**: All members

### Step 5: Pinned Welcome Message

Send and pin this message:

```
Welcome to the Dracarys community! 🐉🔥

This group is for:
• Getting help with setup and configuration
• Sharing your Dracarys setup and results
• Discussing features and ideas
• Coordinating contributions

Quick links:
• GitHub: github.com/mlodi-ra/dracarys
• Docs: github.com/mlodi-ra/dracarys/tree/main/docs
• Discord (for deeper dev discussions): [your Discord invite link]

Say hi and tell us what you're using Dracarys for!
```

---

## After Creating Both

1. Update the invite links in `README.md` (search for `DISCORD_INVITE_LINK` and `TELEGRAM_GROUP_LINK`)
2. Update the links in `docs/CONTRIBUTING.md`
3. Add the Discord badge to the README badges section
4. Post the invite links in your launch posts

The placeholder links in the README and CONTRIBUTING.md are ready — just replace them with your actual URLs.
