# Building a Dracarys Skill

Skills are modular capabilities that extend what the dragon can do. This guide walks you through building one.

## What Is a Skill?

A skill is a Python class that:
- Inherits from `dracarys.skills.base.Skill`
- Has a `name`, `description`, and `version`
- Implements an async `execute(context)` method
- Returns a result dict with `status` and `result` keys

## The Skill Interface

```python
from dracarys.skills.base import Skill


class MySkill(Skill):
    name = "my_skill"
    description = "What this skill does in one sentence"
    version = "0.1.0"

    async def execute(self, context: dict) -> dict:
        """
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
        # Your logic here
        return {
            "result": "the output",
            "status": "success",
            "message": "Done",
        }
```

## Built-in Skills (for reference)

| Skill | File | Description |
|---|---|---|
| `content_writer` | `skills/content_writer.py` | Multi-platform content generation |
| `image_generator` | `skills/image_generator.py` | AI image generation (SD / DALL-E) |
| `analytics_reporter` | `skills/analytics_reporter.py` | Performance summaries via LLM |
| `scheduler` | `skills/scheduler.py` | Post scheduling and auto-post |

## Example: Hashtag Researcher

Here's a complete example skill that suggests hashtags:

```python
"""Hashtag researcher skill — suggests relevant hashtags for a post."""

from dracarys.brain.engine import LLMEngine
from dracarys.skills.base import Skill

HASHTAG_PROMPT = """Given this social media post, suggest relevant hashtags.

Platform: {platform}
Post: {content}

Rules:
- X/Twitter: 2 hashtags max
- Instagram: up to 15 hashtags
- LinkedIn: 3-5 hashtags
- TikTok: 3-5 hashtags

Return ONLY the hashtags, one per line, including the # symbol."""


class HashtagResearcher(Skill):
    name = "hashtag_researcher"
    description = "Suggest relevant hashtags for social media posts"
    version = "0.1.0"

    def __init__(self, engine: LLMEngine):
        self.engine = engine

    async def execute(self, context: dict) -> dict:
        content = context.get("input", "")
        platform = context.get("platform", "instagram")

        prompt = HASHTAG_PROMPT.format(platform=platform, content=content)

        try:
            result = await self.engine.generate(
                system_prompt=prompt,
                user_message=content,
            )
            hashtags = [
                line.strip()
                for line in result.strip().split("\n")
                if line.strip().startswith("#")
            ]
            return {
                "result": hashtags,
                "status": "success",
                "message": f"Found {len(hashtags)} hashtags",
            }
        except Exception as e:
            return {"result": None, "status": "error", "message": str(e)}
```

## How to Use the LLM Engine

If your skill needs LLM capabilities, accept `LLMEngine` in the constructor:

```python
from dracarys.brain.engine import LLMEngine

class MySkill(Skill):
    def __init__(self, engine: LLMEngine):
        self.engine = engine

    async def execute(self, context: dict) -> dict:
        response = await self.engine.generate(
            system_prompt="You are a helpful assistant.",
            user_message=context["input"],
        )
        return {"result": response, "status": "success", "message": "Done"}
```

The engine supports Ollama, Anthropic, OpenAI, and OpenRouter — your skill works with all of them automatically.

## How to Access the Store

If your skill needs to read/write data, accept `MemoryStore`:

```python
from dracarys.memory.store import MemoryStore

class MySkill(Skill):
    def __init__(self, store: MemoryStore):
        self.store = store

    async def execute(self, context: dict) -> dict:
        posts = await self.store.get_recent_posts(limit=10)
        # Do something with posts
        return {"result": posts, "status": "success", "message": "Done"}
```

## Wiring Your Skill into the App

To make your skill available:

1. Add it to `dracarys/app.py`:

```python
from dracarys.skills.my_skill import MySkill

# In Dracarys.__init__:
self.my_skill = MySkill(self.engine)
```

2. If it responds to a user intent, add the intent to `dracarys/brain/intent.py` and handle it in `app.py`'s `handle_message()`.

3. If it needs a Telegram command, add it to `dracarys/gateway/bot.py`.

## Skill Ideas

Looking for something to build? Here are some ideas:

- **Meme maker** — generate memes from templates
- **Competitor watcher** — track competitor posting patterns
- **Carousel builder** — create multi-image carousel posts
- **Video clipper** — turn long videos into short clips
- **Trend watcher** — monitor trending topics for the brand
- **Caption translator** — translate posts to other languages
- **Thread writer** — break long content into Twitter/X threads
- **Story creator** — generate Instagram/TikTok story sequences

## Submitting Your Skill

1. Build and test your skill locally
2. Fork the repo and add your skill to `dracarys/skills/`
3. Submit a PR with a description of what it does
4. Include at least one usage example in the PR description
