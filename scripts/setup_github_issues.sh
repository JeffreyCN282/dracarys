#!/usr/bin/env bash
# Setup GitHub labels and good first issues for Dracarys
# Prerequisites: gh CLI installed and authenticated (gh auth login)
#
# Usage: bash scripts/setup_github_issues.sh

set -e
REPO="mlodi-ra/dracarys"

echo "=== Creating labels ==="

# Project labels
gh label create "good first issue"    --description "Good for newcomers"                    --color 7057ff --repo "$REPO" 2>/dev/null || echo "  label 'good first issue' already exists"
gh label create "help wanted"         --description "Extra attention is needed"              --color 008672 --repo "$REPO" 2>/dev/null || echo "  label 'help wanted' already exists"
gh label create "skill"               --description "New skill / plugin"                     --color 1d76db --repo "$REPO" 2>/dev/null || echo "  label 'skill' already exists"
gh label create "platform"            --description "Platform adapter (X, LinkedIn, etc.)"   --color 0e8a16 --repo "$REPO" 2>/dev/null || echo "  label 'platform' already exists"
gh label create "brain"               --description "LLM / AI / content generation"          --color 5319e7 --repo "$REPO" 2>/dev/null || echo "  label 'brain' already exists"
gh label create "gateway"             --description "Telegram interface"                     --color fbca04 --repo "$REPO" 2>/dev/null || echo "  label 'gateway' already exists"
gh label create "analytics"           --description "Performance tracking and insights"      --color c5def5 --repo "$REPO" 2>/dev/null || echo "  label 'analytics' already exists"
gh label create "scheduler"           --description "Scheduling and auto-post"               --color d4c5f9 --repo "$REPO" 2>/dev/null || echo "  label 'scheduler' already exists"
gh label create "security"            --description "Security and credential management"     --color b60205 --repo "$REPO" 2>/dev/null || echo "  label 'security' already exists"
gh label create "docs"                --description "Documentation improvements"             --color 0075ca --repo "$REPO" 2>/dev/null || echo "  label 'docs' already exists"
gh label create "testing"             --description "Tests and test infrastructure"          --color bfd4f2 --repo "$REPO" 2>/dev/null || echo "  label 'testing' already exists"
gh label create "deployment"          --description "Docker, Railway, Render, hosting"       --color f9d0c4 --repo "$REPO" 2>/dev/null || echo "  label 'deployment' already exists"
gh label create "enhancement"         --description "New feature or improvement"             --color a2eeef --repo "$REPO" 2>/dev/null || echo "  label 'enhancement' already exists"
gh label create "bug"                 --description "Something isn't working"                --color d73a4a --repo "$REPO" 2>/dev/null || echo "  label 'bug' already exists"

echo ""
echo "=== Creating good first issues ==="

# --- Good First Issues ---

gh issue create --repo "$REPO" \
  --title "Add hashtag researcher skill" \
  --label "good first issue,skill" \
  --body "$(cat <<'BODY'
## Description

Build a `hashtag_researcher` skill that suggests relevant hashtags for a post based on the platform and content.

## What to build

Create `dracarys/skills/hashtag_researcher.py` that:
- Takes post content and target platform as input
- Uses the LLM to generate relevant hashtags
- Respects platform limits (X: 2 max, Instagram: up to 15, LinkedIn/TikTok: 3-5)
- Returns a list of hashtags

## Reference

- See `docs/SKILL_GUIDE.md` for the skill interface and a complete example of this exact skill
- Look at `dracarys/skills/content_writer.py` for how existing skills work
- The skill base class is in `dracarys/skills/base.py`

## Acceptance criteria

- [ ] Skill class follows the `Skill` base interface
- [ ] Works with the LLM engine (provider-agnostic)
- [ ] Returns platform-appropriate number of hashtags
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add unit tests for intent classifier" \
  --label "good first issue,testing,brain" \
  --body "$(cat <<'BODY'
## Description

The intent classifier in `dracarys/brain/intent.py` has no tests. Add unit tests for the `classify_simple()` heuristic method.

## What to test

The `classify_simple()` method classifies user messages into intents: POST, SCHEDULE, QUESTION, SETTINGS, CHAT, AUTO, IMAGE_GENERATE.

Test cases to cover:
- Post signals: "post this photo", "share this", "publish my update"
- Schedule signals: "schedule this for tomorrow", "post this later"
- Question signals: "how are my posts doing?", "what's my engagement?"
- Auto signals: "handle everything", "autopilot", "fire at will"
- Image generate signals: "generate an image of...", "create a picture of..."
- Chat fallback: "hello", "thanks"
- Long messages (>30 chars) default to POST

## Reference

- `dracarys/brain/intent.py` — the module to test
- No test framework is set up yet — use `pytest` and create `tests/test_intent.py`

## Acceptance criteria

- [ ] Tests cover all intent types
- [ ] Tests cover edge cases (empty string, mixed signals)
- [ ] All tests pass with `pytest tests/test_intent.py`
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add unit tests for content writer platform parser" \
  --label "good first issue,testing,skill" \
  --body "$(cat <<'BODY'
## Description

The content writer's `_parse_multi_platform()` method in `dracarys/skills/content_writer.py` parses LLM output into per-platform drafts. Add unit tests.

## What to test

The method splits raw LLM text on `INSTAGRAM:`, `X:`, `LINKEDIN:`, `TIKTOK:` headers.

Test cases:
- Standard formatted response with all 4 platforms
- Response with only some platforms
- Response with "Twitter:" instead of "X:"
- Completely unstructured response (should return `{"raw": ...}`)
- Empty input
- Extra whitespace and newlines

## Reference

- `dracarys/skills/content_writer.py` — the `_parse_multi_platform()` method
- Create `tests/test_content_writer.py`

## Acceptance criteria

- [ ] Tests cover happy path and edge cases
- [ ] All tests pass with `pytest tests/test_content_writer.py`
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add schedule time parser tests" \
  --label "good first issue,testing,gateway" \
  --body "$(cat <<'BODY'
## Description

The `_parse_schedule_time()` function in `dracarys/gateway/handlers.py` parses natural language scheduling times. Add unit tests.

## What to test

The function handles:
- "tomorrow at 10am" / "tomorrow at 2pm" / "tomorrow 10:00"
- "in 3 hours"
- "at 10am" / "at 14:00" (today or tomorrow if past)
- "next week"
- Unparseable text (should return None)

## Reference

- `dracarys/gateway/handlers.py` — the `_parse_schedule_time()` function
- Create `tests/test_schedule_parser.py`

## Acceptance criteria

- [ ] Tests cover all time formats
- [ ] Tests handle edge cases (midnight, noon, past times)
- [ ] All tests pass with `pytest tests/test_schedule_parser.py`
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add YouTube platform adapter" \
  --label "help wanted,platform,enhancement" \
  --body "$(cat <<'BODY'
## Description

Add a YouTube platform adapter so Dracarys can post to YouTube (Community posts, Shorts).

## What to build

Create `dracarys/platforms/youtube.py` implementing the `PlatformAdapter` interface from `dracarys/platforms/base.py`:
- `authenticate()` — Google OAuth 2.0
- `post_text()` — YouTube Community post
- `post_video()` — YouTube Shorts upload
- `get_engagement()` — Fetch video/post metrics
- `get_constraints()` — Character limits, video length limits

## Reference

- `dracarys/platforms/base.py` — the interface to implement
- `dracarys/platforms/x_twitter.py` — example adapter implementation
- YouTube Data API v3 docs

## Steps

1. Create the adapter file
2. Add OAuth flow support in `dracarys/platforms/oauth.py`
3. Wire into `dracarys/app.py`
4. Add to onboarding flow
5. Add config entries to `dracarys/utils/config.py`
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add Bluesky platform adapter" \
  --label "help wanted,platform,enhancement" \
  --body "$(cat <<'BODY'
## Description

Add a Bluesky platform adapter using the AT Protocol.

## What to build

Create `dracarys/platforms/bluesky.py` implementing the `PlatformAdapter` interface:
- `authenticate()` — Bluesky app password authentication
- `post_text()` — Create a post
- `post_image()` — Create a post with image
- `get_engagement()` — Fetch likes/reposts/replies
- `get_constraints()` — 300 char limit for posts

## Reference

- `dracarys/platforms/base.py` — the interface
- AT Protocol / Bluesky API docs
- `atproto` Python library
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add meme maker skill" \
  --label "help wanted,skill,enhancement" \
  --body "$(cat <<'BODY'
## Description

Build a skill that generates memes from popular templates with custom text.

## What to build

Create `dracarys/skills/meme_maker.py` that:
- Accepts a meme concept or template name + text
- Uses the LLM to pick the right template and generate text
- Uses Pillow to overlay text on meme template images
- Returns the generated meme image path

## Reference

- `docs/SKILL_GUIDE.md` — how to build a skill
- `dracarys/skills/base.py` — skill interface
- Could bundle a few popular meme templates in `data/meme_templates/`
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add thread writer skill for X/Twitter" \
  --label "help wanted,skill,enhancement" \
  --body "$(cat <<'BODY'
## Description

Build a skill that takes long-form content and breaks it into a Twitter/X thread.

## What to build

Create `dracarys/skills/thread_writer.py` that:
- Takes a long piece of content (blog post, article, rant)
- Uses the LLM to break it into a thread of tweets (each under 280 chars)
- Numbers the tweets (1/N format)
- Makes the first tweet a hook that drives engagement
- Returns the thread as a list of strings

## Reference

- `docs/SKILL_GUIDE.md` — skill interface
- `dracarys/skills/content_writer.py` — example of LLM-based skill
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add config.yaml.example with full documentation" \
  --label "good first issue,docs" \
  --body "$(cat <<'BODY'
## Description

The existing `config.yaml.example` needs to be updated to document all current configuration options including the new Week 3 features.

## What to update

Add commented documentation for:
- `image_generation` section (provider, local_model, dalle_model)
- All `preferences` options (approval_mode, posting_times, timezone, max_posts_per_day)
- `oauth.callback_base_url` explanation
- Brief comments explaining each section

## Reference

- `dracarys/utils/config.py` — the `DEFAULT_CONFIG` dict has all current options
- Current `config.yaml.example` — needs updating

## Acceptance criteria

- [ ] All config options are documented with comments
- [ ] Example values are sensible defaults
- [ ] File is valid YAML
BODY
)"

gh issue create --repo "$REPO" \
  --title "Add Docker health check improvements" \
  --label "good first issue,deployment" \
  --body "$(cat <<'BODY'
## Description

Improve the health check endpoint to report more useful status information.

## What to improve

The current `/health` endpoint at `dracarys/utils/health.py` returns a basic `{"status": "alive"}`. Enhance it to include:
- Connected platforms count
- Auto-post mode status
- Scheduler status (running/stopped, pending jobs count)
- Database status (connected/disconnected)
- Uptime

## Reference

- `dracarys/utils/health.py` — the FastAPI health endpoint
- `dracarys/app.py` — the Dracarys app instance has all the status info

## Acceptance criteria

- [ ] `/health` returns enriched status JSON
- [ ] Endpoint still returns 200 when the bot is healthy
- [ ] No sensitive data exposed (no tokens, no credentials)
BODY
)"

echo ""
echo "=== Done! ==="
echo "Created labels and issues for mlodi-ra/dracarys"
