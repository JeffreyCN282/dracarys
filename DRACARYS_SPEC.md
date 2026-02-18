# 🐉 DRACARYS — Architecture & Build Specification

**"Say the word. Watch it burn."**

Open-source, self-hosted social media agent. You text your dragon. It posts everywhere.

---

## 1. PROJECT OVERVIEW

### What It Is
Dracarys is an open-source, self-hosted AI agent that manages your entire social media presence through a conversation. No dashboards, no scheduling UIs, no content calendars. You text your dragon via Telegram, and it creates, adapts, and publishes content across Instagram, TikTok, X (Twitter), and LinkedIn.

### Who It's For
Solo business owners, freelancers, creators, local shops, fitness coaches, realtors — anyone who needs a social media presence but doesn't have time or money for a social media manager or $100+/month SaaS tools.

### Core Philosophy
- **Conversation-first**: The interface is a Telegram chat. Nothing else.
- **Self-hosted**: Your data, your machine, your dragon.
- **One-click deploy**: `docker-compose up` and it works.
- **Zero cost to start**: Ollama local LLM by default. No API keys needed for the brain.
- **The dragon onboards you**: Setup happens through conversation, not config files.
- **Open source**: MIT license. Free forever.

### Design Principles
1. If it requires a dashboard, redesign it as a conversation
2. If it requires a config file, make the dragon ask instead
3. If it takes more than 10 minutes to first magic, simplify
4. The user is the editor-in-chief. The dragon is the entire social media team.

---

## 2. USER EXPERIENCE FLOW

### First Run
User starts Docker container → opens Telegram → finds their Dracarys bot → conversation begins:

```
🐉 Dracarys: Hey, I'm Dracarys — your social media dragon. Let's get me set up 
   so I can start breathing fire across your platforms.

   First, what should I call you?

User: Mike

🐉 Dracarys: Good to meet you, Mike. What's your business or brand about? 
   Just tell me in your own words — I'll figure out the voice from there.

User: I run a small BBQ restaurant in Austin called Smokey Mike's

🐉 Dracarys: Love it. BBQ in Austin — I already have ideas. Let's connect 
   your social accounts. We'll start with X (Twitter).
   
   Tap this link to authorize: [OAuth link]
   
   Once you approve, I'll handle the rest.

User: [authorizes]

🐉 Dracarys: X is connected. Now let's do LinkedIn...
   [continues through each platform]

🐉 Dracarys: All four platforms connected. One last thing — send me 3-5 
   posts you've done before that you liked, or links to your existing 
   social profiles. I'll learn your voice from them.

User: [sends screenshots / links]

🐉 Dracarys: Got it. I can see your style — casual, proud of the craft, 
   heavy on food photos, Austin local pride. 
   
   I'm ready. Send me a photo, tell me what's happening, 
   or just say "post something" and I'll make it happen. 🔥
```

### Daily Usage

**Scenario 1: User sends a photo**
```
User: [sends photo of brisket]

🐉 Dracarys: That looks incredible. Here's what I've got:

   📸 Instagram: "14 hours of patience. Worth every minute. 
   #AustinBBQ #BrisketLife #SmokeyMikes"
   
   🐦 X: "This brisket didn't rush. Neither should you. 
   Come get some before it's gone."
   
   💼 LinkedIn: "There's a business lesson in slow-smoked brisket: 
   the best results come from patience and consistency. 
   14 hours at 225°F. No shortcuts."
   
   🎵 TikTok: [Will create 15s slideshow with trending audio]

   Say "go" to post all, or tell me what to change.

User: go

🐉 Dracarys: Done. All four platforms, posted. 🔥
   I'll let you know how they perform tomorrow morning.
```

**Scenario 2: User gives a directive**
```
User: I'm running 20% off this weekend for Valentine's Day

🐉 Dracarys: On it. I'll create a 3-post series:
   - Thursday teaser
   - Friday announcement  
   - Saturday reminder
   
   Want me to draft them now or just handle it?

User: handle it

🐉 Dracarys: Scheduled. Thursday 11am, Friday 10am, Saturday 9am. 
   I'll send you previews 1 hour before each one goes live.
```

**Scenario 3: User asks for insight**
```
User: what's been working this month?

🐉 Dracarys: Your top performer was the brisket close-up from Feb 3 — 
   847 impressions on Instagram, 23 saves. Food close-ups are your 
   thing. Behind-the-scenes posts get 3x more engagement than 
   promotional ones. 
   
   My recommendation: more kitchen/process content, less 
   "come visit us" posts. Want me to adjust the strategy?
```

**Scenario 4: Auto-post mode**
```
User: I'm going heads down this week. Just handle everything.

🐉 Dracarys: Got it. I'll post daily across all platforms using your 
   recent photos and our established voice. I'll send you a summary 
   Friday evening. If anything needs your eye, I'll flag it. 
   Otherwise — fire at will. 🔥
```

---

## 3. ARCHITECTURE

### High-Level Components

```
┌─────────────────────────────────────────────────────────┐
│                    DRACARYS                               │
│                                                           │
│  ┌──────────┐   ┌──────────┐   ┌─────────────────────┐  │
│  │ Telegram  │──▶│  Brain   │──▶│  Platform Adapters  │  │
│  │ Gateway   │◀──│ (LLM +   │   │  ├─ X (Twitter)     │  │
│  │          │   │  Memory)  │   │  ├─ LinkedIn         │  │
│  └──────────┘   └──────────┘   │  ├─ Instagram        │  │
│                      │          │  └─ TikTok           │  │
│                      ▼          └─────────────────────┘  │
│               ┌──────────┐                                │
│               │  Skills  │                                │
│               │  Engine  │                                │
│               └──────────┘                                │
│                      │                                    │
│              ┌───────┴────────┐                           │
│              ▼                ▼                           │
│      ┌────────────┐  ┌────────────┐                      │
│      │  Content   │  │  Image     │                      │
│      │  Generator │  │  Generator │                      │
│      └────────────┘  └────────────┘                      │
└─────────────────────────────────────────────────────────┘
```

### Component Details

#### 3.1 Telegram Gateway (`gateway/`)
- **Purpose**: Single interface between user and dragon
- **Library**: `python-telegram-bot` (async)
- **Responsibilities**:
  - Receive text messages, photos, videos, links, voice notes
  - Send previews with inline keyboard buttons (Approve / Edit / Cancel)
  - Handle onboarding conversation flow
  - Rate limiting (prevent accidental spam)
- **Key files**:
  - `gateway/bot.py` — Main Telegram bot handler
  - `gateway/onboarding.py` — Guided setup conversation
  - `gateway/keyboards.py` — Inline button layouts

#### 3.2 Brain (`brain/`)
- **Purpose**: Central intelligence — understands intent, generates content, makes decisions
- **Default LLM**: Ollama (local, free) — `llama3.1:8b` or `mistral`
- **Optional LLMs**: Claude (Anthropic API), GPT-4 (OpenAI API), any OpenRouter model
- **Responsibilities**:
  - Parse user intent ("is this a photo to post, a directive, a question?")
  - Generate platform-specific content from input
  - Maintain brand voice consistency
  - Decide posting strategy (timing, frequency, platform selection)
  - Analyze performance data and recommend adjustments
- **Key files**:
  - `brain/engine.py` — LLM interaction layer (provider-agnostic)
  - `brain/prompts.py` — System prompts and prompt templates
  - `brain/intent.py` — User message classification
  - `brain/voice.py` — Brand voice learning and enforcement

##### LLM Provider Abstraction
```python
# brain/engine.py
class LLMEngine:
    """Provider-agnostic LLM interface"""
    
    def __init__(self, config):
        self.provider = config.get("llm_provider", "ollama")  # ollama | anthropic | openai | openrouter
        self.model = config.get("llm_model", "llama3.1:8b")
    
    async def generate(self, system_prompt: str, user_message: str, 
                       images: list = None) -> str:
        """Generate response from any supported LLM"""
        if self.provider == "ollama":
            return await self._ollama(system_prompt, user_message, images)
        elif self.provider == "anthropic":
            return await self._anthropic(system_prompt, user_message, images)
        elif self.provider == "openai":
            return await self._openai(system_prompt, user_message, images)
        elif self.provider == "openrouter":
            return await self._openrouter(system_prompt, user_message, images)
```

#### 3.3 Memory (`memory/`)
- **Purpose**: Persistent knowledge about the user, their brand, post history, and performance
- **Storage**: SQLite (single file, no external DB needed, works in Docker)
- **What it stores**:
  - Brand profile (name, description, voice attributes, tone keywords)
  - Post history (content, platform, timestamp, engagement metrics)
  - User preferences (posting times, approval mode, platforms enabled)
  - Conversation context (recent messages for multi-turn interactions)
  - Performance insights (what content types work, best posting times)
  - Media library (references to user-uploaded photos/videos)
- **Key files**:
  - `memory/store.py` — SQLite interface
  - `memory/brand.py` — Brand voice profile management
  - `memory/analytics.py` — Performance tracking and insights
  - `memory/schema.sql` — Database schema

##### Database Schema
```sql
-- Brand profile
CREATE TABLE brand (
    id INTEGER PRIMARY KEY DEFAULT 1,
    name TEXT,
    description TEXT,
    voice_attributes TEXT,  -- JSON: {"tone": "casual", "keywords": [...]}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Connected social platforms
CREATE TABLE platforms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,  -- x, linkedin, instagram, tiktok
    credentials TEXT NOT NULL,  -- encrypted JSON
    is_active BOOLEAN DEFAULT 1,
    connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Post history
CREATE TABLE posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    platform TEXT NOT NULL,
    content TEXT NOT NULL,
    media_path TEXT,
    status TEXT DEFAULT 'draft',  -- draft, scheduled, posted, failed
    scheduled_for TIMESTAMP,
    posted_at TIMESTAMP,
    engagement_data TEXT,  -- JSON: {"likes": 0, "shares": 0, ...}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- User preferences
CREATE TABLE preferences (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Media library
CREATE TABLE media (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path TEXT NOT NULL,
    file_type TEXT NOT NULL,  -- image, video
    description TEXT,
    tags TEXT,  -- JSON array
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Conversation context (rolling window)
CREATE TABLE conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role TEXT NOT NULL,  -- user, assistant
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### 3.4 Platform Adapters (`platforms/`)
- **Purpose**: Post content to each social platform
- **Each adapter implements the same interface**:

```python
# platforms/base.py
class PlatformAdapter:
    """Base class for all platform adapters"""
    
    async def authenticate(self, credentials: dict) -> bool:
        """Connect to platform with user credentials"""
        raise NotImplementedError
    
    async def post_text(self, text: str) -> dict:
        """Post text-only content"""
        raise NotImplementedError
    
    async def post_image(self, text: str, image_path: str) -> dict:
        """Post image with caption"""
        raise NotImplementedError
    
    async def post_video(self, text: str, video_path: str) -> dict:
        """Post video with caption"""
        raise NotImplementedError
    
    async def get_engagement(self, post_id: str) -> dict:
        """Fetch engagement metrics for a post"""
        raise NotImplementedError
    
    async def get_profile_analytics(self, days: int = 30) -> dict:
        """Fetch account-level analytics"""
        raise NotImplementedError
    
    def get_constraints(self) -> dict:
        """Return platform-specific limits"""
        # e.g., {"max_chars": 280, "max_images": 4, "video_max_seconds": 60}
        raise NotImplementedError
```

##### Platform-Specific Notes

**X (Twitter)** — `platforms/x_twitter.py`
- Auth: OAuth 2.0 with PKCE (user authorizes via browser link)
- API: X API v2 (Free tier: 1,500 tweets/month for posting)
- Constraints: 280 chars, 4 images, 2:20 video
- Library: `tweepy`

**LinkedIn** — `platforms/linkedin.py`
- Auth: OAuth 2.0 (3-legged)
- API: LinkedIn Marketing API / Share API
- Constraints: 3,000 chars, 9 images, 10 min video
- Library: `requests` (LinkedIn SDK is poorly maintained)

**Instagram** — `platforms/instagram.py`
- Auth: Facebook/Meta OAuth via Instagram Graph API
- API: Instagram Graph API (requires Facebook Business account)
- Constraints: 2,200 chars caption, single/carousel images, 90s Reels
- Library: `requests`
- Note: Instagram API requires a Facebook Page linked to Instagram Business/Creator account. The onboarding flow MUST guide the user through this — it's the most complex platform to connect.

**TikTok** — `platforms/tiktok.py`
- Auth: OAuth 2.0 (TikTok Login Kit)
- API: TikTok Content Posting API
- Constraints: Video only (images via photo mode), 300 chars description
- Library: `requests`
- Note: TikTok requires developer app approval which can take days. This should be the LAST platform in onboarding. Offer to skip.

#### 3.5 Skills Engine (`skills/`)
- **Purpose**: Modular, community-extensible capabilities
- **Format**: Each skill is a Python file with a standard interface
- **Built-in skills** (ship with MVP):
  - `content_writer` — Generate platform-specific text from input
  - `image_enhancer` — Optimize photos for each platform (crop, resize, filter)
  - `image_generator` — Generate images via Stable Diffusion (local) or DALL-E API
  - `scheduler` — Queue posts for future publication
  - `analytics_reporter` — Summarize performance data
  - `hashtag_researcher` — Suggest relevant hashtags
  - `trend_watcher` — Monitor trending topics relevant to the brand
- **Community skills** (added later by users):
  - `video_clipper` — Turn long videos into short clips
  - `meme_maker` — Generate memes from templates
  - `competitor_watcher` — Track competitor posting patterns
  - `carousel_builder` — Create multi-image carousel posts

##### Skill Interface
```python
# skills/base.py
class Skill:
    """Base class for all Dracarys skills"""
    
    name: str = ""
    description: str = ""
    version: str = "0.1.0"
    
    async def execute(self, context: dict) -> dict:
        """
        Execute the skill.
        
        Args:
            context: {
                "input": str | bytes,   # User's message or media
                "brand": dict,          # Brand profile from memory
                "platform": str,        # Target platform (if applicable)
                "history": list,        # Recent post history
                "preferences": dict     # User preferences
            }
        
        Returns:
            {"result": ..., "status": "success" | "error", "message": str}
        """
        raise NotImplementedError
```

#### 3.6 Content Generator (`skills/content_writer.py`)
This is the core skill — it transforms user input into platform-optimized content.

##### System Prompt Template
```
You are the social media voice for {brand_name}.

Brand description: {brand_description}
Voice attributes: {voice_attributes}
Platform: {platform}
Platform constraints: {constraints}

Examples of past posts the user liked:
{example_posts}

Your job:
1. Take the user's input (text, photo description, or directive)
2. Create a post optimized for {platform}
3. Match the brand voice exactly
4. Stay within platform constraints
5. Include relevant hashtags where appropriate
6. Be authentic — never sound like a bot or a template

Platform-specific rules:
- X: Punchy, conversational, under 280 chars. No hashtag spam (2 max).
- LinkedIn: Professional but human. Can be longer. Business insight angle.
- Instagram: Visual-first caption. Hashtags in a block at the end (up to 15).
- TikTok: Short description. Trend-aware. Hook in first line.
```

#### 3.7 Image Generator (`skills/image_generator.py`)
- **Local (default)**: Stable Diffusion via `diffusers` library or ComfyUI API
- **Cloud (optional)**: DALL-E 3 via OpenAI API, or Flux via Replicate
- **When used**: User says "create an image for..." or the dragon decides visual content would improve a post
- **Image processing**: All user-uploaded photos are auto-optimized per platform (resize, crop to aspect ratio)

---

## 4. CONFIGURATION

### Single Config File: `config.yaml`
```yaml
# Dracarys Configuration
# This file is auto-generated by the onboarding conversation.
# You can edit it manually, but the dragon can also update it via chat.

bot:
  name: "Dracarys"
  telegram_token: ""  # Set during onboarding

llm:
  provider: "ollama"          # ollama | anthropic | openai | openrouter
  model: "llama3.1:8b"        # Model name
  api_key: ""                 # Only needed for cloud providers
  base_url: "http://ollama:11434"  # Ollama default in Docker

platforms:
  x:
    enabled: false
    # OAuth tokens stored in encrypted SQLite, not here
  linkedin:
    enabled: false
  instagram:
    enabled: false
  tiktok:
    enabled: false

preferences:
  approval_mode: "always"     # always | auto | smart
  # always = always ask before posting
  # auto = post without asking
  # smart = ask for first week, then auto
  posting_times:              # Preferred posting hours (24h format, local time)
    - "10:00"
    - "14:00"
    - "18:00"
  timezone: "America/Chicago"
  max_posts_per_day: 3
  
security:
  encrypt_credentials: true
  allowed_telegram_users: []  # Telegram user IDs that can control this instance
```

### Environment Variables (`.env`)
```bash
# Only required: Telegram bot token
TELEGRAM_BOT_TOKEN=your_telegram_bot_token

# Optional: Cloud LLM (if not using Ollama)
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
OPENROUTER_API_KEY=

# Optional: Cloud image generation
REPLICATE_API_TOKEN=

# Security
ENCRYPTION_KEY=  # Auto-generated on first run if empty
```

---

## 5. DOCKER DEPLOYMENT

### `docker-compose.yml`
```yaml
version: '3.8'

services:
  dracarys:
    build: .
    container_name: dracarys
    restart: unless-stopped
    env_file: .env
    volumes:
      - ./data:/app/data          # SQLite DB, media files
      - ./config.yaml:/app/config.yaml
      - ./skills:/app/skills      # Custom skills directory
    ports:
      - "8080:8080"               # Health check / simple status page
    depends_on:
      - ollama

  ollama:
    image: ollama/ollama:latest
    container_name: dracarys-ollama
    restart: unless-stopped
    volumes:
      - ollama_data:/root/.ollama
    # GPU passthrough (optional, remove if no GPU)
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [gpu]

volumes:
  ollama_data:
```

### `Dockerfile`
```dockerfile
FROM python:3.12-slim

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y \
    ffmpeg \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Application code
COPY . .

# Create data directory
RUN mkdir -p /app/data/media

# Health check
HEALTHCHECK --interval=30s --timeout=10s \
    CMD python -c "import requests; requests.get('http://localhost:8080/health')"

# Entrypoint: pull Ollama model if needed, then start
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh
ENTRYPOINT ["./entrypoint.sh"]
```

### `entrypoint.sh`
```bash
#!/bin/bash
set -e

echo "🐉 Dracarys is waking up..."

# Wait for Ollama to be ready (if using local LLM)
if [ "${LLM_PROVIDER:-ollama}" = "ollama" ]; then
    echo "Waiting for Ollama..."
    until curl -s http://ollama:11434/api/tags > /dev/null 2>&1; do
        sleep 2
    done
    
    # Pull default model if not present
    MODEL="${LLM_MODEL:-llama3.1:8b}"
    echo "Ensuring model $MODEL is available..."
    curl -s http://ollama:11434/api/pull -d "{\"name\": \"$MODEL\"}" > /dev/null
    echo "Model ready."
fi

echo "🔥 Dracarys is ready. Say the word."
exec python -m dracarys
```

### One-Click Deploy Options
Include these buttons in the README:

- **Railway**: `railway.json` config for one-click deploy
- **Render**: `render.yaml` for one-click deploy  
- **DigitalOcean**: App Platform spec
- **Docker local**: Just `docker-compose up`

---

## 6. PROJECT STRUCTURE

```
dracarys/
├── README.md                    # The readme that makes people star it
├── LICENSE                      # MIT
├── docker-compose.yml           # One-click deployment
├── Dockerfile
├── entrypoint.sh
├── requirements.txt
├── config.yaml.example
├── .env.example
│
├── dracarys/                    # Main Python package
│   ├── __init__.py
│   ├── __main__.py              # Entry point
│   ├── app.py                   # Application orchestrator
│   │
│   ├── gateway/                 # Telegram interface
│   │   ├── __init__.py
│   │   ├── bot.py               # Main bot handler
│   │   ├── onboarding.py        # Guided setup conversation
│   │   ├── keyboards.py         # Inline button layouts
│   │   └── handlers.py          # Message type handlers
│   │
│   ├── brain/                   # LLM intelligence layer
│   │   ├── __init__.py
│   │   ├── engine.py            # Provider-agnostic LLM interface
│   │   ├── prompts.py           # System prompts & templates
│   │   ├── intent.py            # Message classification
│   │   └── voice.py             # Brand voice management
│   │
│   ├── memory/                  # Persistent storage
│   │   ├── __init__.py
│   │   ├── store.py             # SQLite interface
│   │   ├── brand.py             # Brand profile management
│   │   ├── analytics.py         # Performance tracking
│   │   └── schema.sql           # Database schema
│   │
│   ├── platforms/               # Social media adapters
│   │   ├── __init__.py
│   │   ├── base.py              # Base adapter interface
│   │   ├── x_twitter.py         # X (Twitter) adapter
│   │   ├── linkedin.py          # LinkedIn adapter
│   │   ├── instagram.py         # Instagram adapter
│   │   └── tiktok.py            # TikTok adapter
│   │
│   ├── skills/                  # Modular capabilities
│   │   ├── __init__.py
│   │   ├── base.py              # Skill base class
│   │   ├── content_writer.py    # Core content generation
│   │   ├── image_enhancer.py    # Photo optimization
│   │   ├── image_generator.py   # AI image generation
│   │   ├── scheduler.py         # Post scheduling
│   │   ├── analytics_reporter.py # Performance summaries
│   │   └── hashtag_researcher.py # Hashtag suggestions
│   │
│   ├── security/                # Credential management
│   │   ├── __init__.py
│   │   ├── encryption.py        # Credential encryption
│   │   └── auth.py              # Telegram user verification
│   │
│   └── utils/                   # Shared utilities
│       ├── __init__.py
│       ├── media.py             # Image/video processing
│       ├── config.py            # Config file management
│       └── health.py            # Health check endpoint
│
├── skills/                      # Community skills directory (mounted volume)
│   └── README.md                # How to create a skill
│
├── tests/                       # Test suite
│   ├── test_brain.py
│   ├── test_platforms.py
│   ├── test_skills.py
│   └── test_onboarding.py
│
├── docs/                        # Documentation
│   ├── CONTRIBUTING.md
│   ├── SKILL_GUIDE.md           # How to build skills
│   ├── PLATFORM_SETUP.md        # Platform connection guides
│   └── SECURITY.md
│
└── scripts/                     # Utility scripts
    ├── setup_ollama.sh          # Ollama model setup
    └── generate_encryption_key.py
```

---

## 7. REQUIREMENTS

### `requirements.txt`
```
# Core
python-telegram-bot[webhooks]>=21.0
pyyaml>=6.0
sqlalchemy>=2.0
aiosqlite>=0.19
cryptography>=42.0

# LLM Providers
ollama>=0.3
anthropic>=0.40
openai>=1.50
httpx>=0.27

# Social Media APIs
tweepy>=4.14          # X (Twitter)
requests-oauthlib>=2.0  # OAuth flows

# Media Processing
Pillow>=10.0
python-magic>=0.4
ffmpeg-python>=0.2

# Image Generation (optional)
diffusers>=0.30       # Local Stable Diffusion
torch>=2.0            # Required for diffusers

# Scheduling
apscheduler>=3.10

# Utilities
python-dotenv>=1.0
aiofiles>=23.0
uvicorn>=0.30         # Health check server
fastapi>=0.115       # Health check API
```

---

## 8. ONBOARDING FLOW (DETAILED)

The onboarding is a Telegram conversation, NOT a CLI wizard. This is a key differentiator.

### State Machine
```
START → GREETING → BRAND_SETUP → PLATFORM_CONNECTIONS → VOICE_LEARNING → READY

States:
- GREETING: Ask user's name
- BRAND_SETUP: Ask about their business/brand (2-3 questions max)
- PLATFORM_X: Guide through X OAuth
- PLATFORM_LINKEDIN: Guide through LinkedIn OAuth  
- PLATFORM_INSTAGRAM: Guide through Instagram setup (most complex)
- PLATFORM_TIKTOK: Guide through TikTok setup (offer to skip)
- VOICE_LEARNING: Ask for example posts or existing profiles
- PREFERENCES: Ask about approval mode and posting frequency
- READY: Confirm setup, prompt for first post
```

### OAuth Flow for Each Platform
For each platform, the dragon:
1. Generates an OAuth authorization URL
2. Sends it as a clickable link in Telegram
3. User taps, authorizes in browser, gets redirected back
4. Dracarys captures the callback and stores encrypted tokens
5. Confirms connection in chat

**This requires a lightweight callback server** — included in the FastAPI health check server on port 8080. The OAuth callback URLs point to `http://localhost:8080/auth/{platform}/callback` (or the user's public URL if deployed on a VPS).

### Security During Onboarding
- On first message, Dracarys records the Telegram user ID
- Only this user ID can control the instance going forward
- Additional users can be added via chat command: "add user @username"
- All platform credentials are encrypted at rest using Fernet (from `cryptography` library)

---

## 9. CONTENT GENERATION PIPELINE

When a user sends input, this is the processing flow:

```
User Input (text/photo/video/link)
    │
    ▼
┌─────────────┐
│ Intent       │ → What does the user want?
│ Classifier   │   - "post this" / "schedule" / "ask question" / "change settings"
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ Content      │ → Generate platform-specific content
│ Writer       │   Uses: brand voice, platform constraints, post history
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ Media        │ → Process images/video for each platform
│ Processor    │   Resize, crop, format conversion
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ Preview      │ → Show user what will be posted
│ & Approval   │   Inline buttons: ✅ Go | ✏️ Edit | ❌ Cancel
└──────┬──────┘
       │ (if approved)
       ▼
┌─────────────┐
│ Publisher    │ → Post to all enabled platforms
│              │   Parallel execution, per-platform error handling
└──────┬──────┘
       │
       ▼
┌─────────────┐
│ Memory       │ → Store post data, schedule engagement check
│ Update       │   Check engagement after 24h and 7d
└─────────────┘
```

---

## 10. AUTO-POST MODE

When user enables auto-post, Dracarys runs a daily content loop:

1. **Morning check** (configurable time): Review media library for unused photos
2. **Content generation**: Create posts using available media + brand context
3. **Smart scheduling**: Post at optimal times based on past engagement data
4. **Evening summary** (if configured): Send user a daily recap via Telegram
5. **Weekly report**: Engagement summary, top posts, recommendations

The scheduler uses APScheduler with SQLite job store (persists across restarts).

---

## 11. SECURITY MODEL

### Threat Model
- **Single user per instance** — no multi-tenancy concerns
- **Telegram user ID verification** — only authorized users can issue commands
- **Encrypted credential storage** — Fernet symmetric encryption for all OAuth tokens
- **Docker isolation** — runs in container, limited filesystem access
- **No inbound ports required** — Telegram uses long polling (outbound only)
- **Optional webhook mode** — if user wants faster response, requires HTTPS

### Credential Handling
```python
# security/encryption.py
from cryptography.fernet import Fernet

class CredentialManager:
    def __init__(self, key: str = None):
        if key is None:
            key = Fernet.generate_key()
            # Save to .env on first run
        self.cipher = Fernet(key)
    
    def encrypt(self, data: str) -> str:
        return self.cipher.encrypt(data.encode()).decode()
    
    def decrypt(self, token: str) -> str:
        return self.cipher.decrypt(token.encode()).decode()
```

---

## 12. README STRUCTURE

The README is a marketing document, not just documentation. It should make people star the repo within 30 seconds.

```markdown
# 🐉 Dracarys

**Say the word. Watch it burn.**

Your open-source social media dragon. Text it a photo. It posts everywhere.

[60-second demo GIF here]

## What is this?

Dracarys is a self-hosted AI agent that manages your social media.
No dashboards. No scheduling tools. Just text your dragon.

Send it a photo → it creates platform-perfect posts for Instagram, 
TikTok, X, and LinkedIn → you say "go" → it posts everywhere.

It learns your voice. It knows what works. It never sleeps.

## Quick Start

\```bash
git clone https://github.com/yourusername/dracarys.git
cd dracarys
cp .env.example .env
# Add your Telegram bot token (get one from @BotFather)
docker-compose up
\```

Open Telegram. Find your bot. The dragon takes it from here.

## Features

🔥 **Conversation-first** — no dashboard, no UI, just chat
🐉 **Four platforms** — Instagram, TikTok, X, LinkedIn
🧠 **Learns your voice** — gets better the more you use it
📸 **Photos + AI images** — use yours or let the dragon create
⏰ **Auto-pilot mode** — "handle everything this week"
🔒 **Self-hosted** — your data never leaves your machine
💸 **Free forever** — runs on local AI, no API costs required
🧩 **Extensible skills** — community-built plugins

## Deploy in One Click

[Railway button] [Render button] [DigitalOcean button]

## Built With

- Python + python-telegram-bot
- Ollama (local LLM, zero cost)
- Docker (one-command setup)
- SQLite (no external database)
- MIT License (do whatever you want)

## Contributing

We welcome PRs — especially new skills! See SKILL_GUIDE.md.
AI-generated PRs welcome. 🤖

## Star History

[star history chart]
```

---

## 13. MVP BUILD SEQUENCE

### Week 1: Core Loop
**Goal: Text the dragon, get content back**

1. Project scaffolding (directory structure, Docker, config)
2. Telegram gateway — receive messages, send responses
3. Brain engine — Ollama integration, basic content generation
4. Content writer skill — generate text for all 4 platforms
5. Preview & approval flow — inline buttons in Telegram
6. Memory — SQLite store for brand profile and conversation

**Milestone: Send a text message, get back 4 platform-specific drafts**

### Week 2: Platform Connections & Posting
**Goal: Actually post to real platforms**

7. X (Twitter) adapter — OAuth + posting
8. LinkedIn adapter — OAuth + posting
9. Instagram adapter — OAuth + posting (most complex)
10. TikTok adapter — OAuth + posting
11. Onboarding conversation flow — guided setup via Telegram
12. Image processing — resize/crop for each platform
13. Scheduler — basic post scheduling with APScheduler

**Milestone: Full loop — text a photo, approve, it posts to all 4 platforms**

### Week 3: Polish & Launch
**Goal: Ready for the demo video and GitHub launch**

14. Auto-post mode
15. Basic analytics (fetch engagement data, summarize in chat)
16. Brand voice learning (analyze example posts, adapt tone)
17. AI image generation (Stable Diffusion local or DALL-E)
18. One-click deploy configs (Railway, Render)
19. README, docs, contributing guide
20. Record demo video
21. Launch on GitHub, post on X/LinkedIn/Reddit

---

## 14. VIRAL LAUNCH CHECKLIST

- [ ] 60-second demo video: real usage, not a scripted demo
- [x] README with GIF at the top (banner + nav links, GIF placeholder ready for demo video)
- [x] One-click deploy working on at least 2 platforms (Railway + Render configs)
- [ ] Post to: X, LinkedIn, Reddit (r/opensource, r/socialmedia, r/selfhosted), Hacker News (drafts ready in docs/LAUNCH_POSTS.md)
- [x] Frame as personal story: "I built my own social media manager and open-sourced it"
- [x] Dragon mascot / logo (assets/banner.svg, assets/logo.svg, assets/icon.svg)
- [x] GitHub repo with clear labels, good first issues for contributors (14 labels, 10 issues)
- [ ] Discord or Telegram community group (setup guide ready in docs/COMMUNITY_SETUP.md)
- [ ] Product Hunt submission (listing copy + checklist ready in docs/PRODUCT_HUNT.md)

---

## 15. FUTURE ROADMAP (POST-MVP)

### Phase 2: Intelligence
- Advanced analytics dashboard (still in Telegram, chart images)
- Competitor monitoring
- Trend detection and newsjacking
- A/B content testing
- Optimal posting time learning

### Phase 3: Media
- Video clip extraction from long videos
- Carousel/slideshow creation
- Meme generation
- Story/Reel templates

### Phase 4: Growth
- Multi-user support (teams)
- Skill marketplace
- Additional platforms (YouTube, Pinterest, Threads, Bluesky)
- Voice message support (speak to your dragon)
- WhatsApp as alternative interface
- Web dashboard (optional, for people who want one)

---

## 16. NAMING & BRANDING NOTES

- **Name**: Dracarys (High Valyrian for "dragonfire")
- **Tagline**: "Say the word. Watch it burn."
- **Mascot**: A dragon (stylized, not GoT IP — original design)
- **Emoji**: 🐉🔥
- **Tone**: Powerful but approachable. The dragon is loyal, competent, and has a dry sense of humor.
- **Personality in chat**: Direct, confident, occasionally witty. Never sycophantic. Speaks like a trusted teammate, not a corporate bot.

---

*This document is the complete specification for Dracarys v0.1.0 (MVP).*
*Hand this to Claude Code and say: "Build this."*
*The dragon is ready to hatch.* 🐉🔥
