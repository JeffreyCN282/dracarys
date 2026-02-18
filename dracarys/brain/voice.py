"""Brand voice learning and enforcement.

Learns the user's writing style from:
1. Example posts provided during onboarding or via /voice
2. Posts the user approved and published (continuous learning)

The learned voice profile is injected into every content generation prompt.
"""

import json
import logging

from dracarys.brain.engine import LLMEngine
from dracarys.memory.brand import BrandManager

logger = logging.getLogger(__name__)

VOICE_ANALYSIS_PROMPT = """Analyze the following example posts and extract the brand voice attributes.

Return a JSON object with:
- "tone": one or two words describing the overall tone (e.g., "casual and proud")
- "keywords": list of 5-10 recurring themes or words
- "style": brief description of writing style (e.g., "short punchy sentences, lots of line breaks")
- "do": list of things this voice does (e.g., "uses slang", "includes emojis", "asks questions")
- "dont": list of things this voice avoids (e.g., "never uses corporate jargon", "no exclamation marks")

Example posts:
{examples}

Respond with ONLY the JSON object, no other text."""

VOICE_REFINE_PROMPT = """You previously analyzed a brand's voice and found these attributes:
{current_voice}

The brand has since published these new posts that the user approved:
{new_posts}

Update the voice profile based on ALL the data (original + new posts).
If the new posts show a shift in style, reflect that. If they're consistent, reinforce the existing profile.

Return an updated JSON object with the same keys:
- "tone", "keywords", "style", "do", "dont"

Respond with ONLY the JSON object, no other text."""

# Minimum approved posts before triggering a voice refinement
REFINE_THRESHOLD = 5


def _parse_llm_json(raw: str) -> dict:
    """Parse a JSON response from the LLM, stripping markdown fences."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
        cleaned = cleaned.rsplit("```", 1)[0]
    return json.loads(cleaned)


class VoiceManager:
    """Learn and maintain brand voice from example content."""

    def __init__(self, engine: LLMEngine, brand_manager: BrandManager):
        self.engine = engine
        self.brand_manager = brand_manager
        self._store = brand_manager.store

    # ------------------------------------------------------------------
    # Core learning
    # ------------------------------------------------------------------

    async def learn_from_examples(self, examples: list[str]) -> dict:
        """Analyze example posts to extract voice attributes.

        Called during onboarding or when the user provides new examples via /voice.
        Also persists the examples for future prompt injection.
        """
        # Persist the examples so they can be re-used in prompts
        await self.brand_manager.save_example_posts(examples)

        examples_text = "\n---\n".join(examples)

        try:
            result = await self.engine.generate(
                system_prompt=VOICE_ANALYSIS_PROMPT.format(examples=examples_text),
                user_message="Analyze these posts and extract the brand voice.",
            )
            voice_attrs = _parse_llm_json(result)

            await self.brand_manager.update_voice(voice_attrs)
            logger.info("Voice learned from %d examples", len(examples))
            return voice_attrs
        except Exception:
            logger.exception("Failed to analyze voice from examples")
            default = {
                "tone": "friendly and professional",
                "keywords": [],
                "style": "conversational",
                "do": ["be authentic"],
                "dont": ["sound robotic"],
            }
            await self.brand_manager.update_voice(default)
            return default

    async def refine_from_approved_posts(self, approved_posts: list[str]) -> dict | None:
        """Refine the voice profile using posts the user approved.

        This enables continuous learning — the more the user approves,
        the better the dragon matches their voice.
        Returns the updated voice attrs, or None if refinement was skipped.
        """
        if len(approved_posts) < REFINE_THRESHOLD:
            return None

        brand = await self.brand_manager.get_profile()
        current_voice = brand.get("voice_attributes", {}) if brand else {}

        if not current_voice:
            # No baseline yet — treat approved posts as examples
            return await self.learn_from_examples(approved_posts)

        try:
            result = await self.engine.generate(
                system_prompt=VOICE_REFINE_PROMPT.format(
                    current_voice=json.dumps(current_voice, indent=2),
                    new_posts="\n---\n".join(approved_posts),
                ),
                user_message="Update the voice profile based on these approved posts.",
            )
            voice_attrs = _parse_llm_json(result)

            await self.brand_manager.update_voice(voice_attrs)
            # Reset the refinement counter
            await self._store.set_preference("voice_posts_since_refine", "0")
            logger.info("Voice refined from %d approved posts", len(approved_posts))
            return voice_attrs
        except Exception:
            logger.exception("Failed to refine voice from approved posts")
            return None

    async def maybe_refine(self):
        """Check if enough posts have been approved to trigger a voice refinement.

        Called after each successful publish. Tracks a counter in preferences
        and triggers refinement when REFINE_THRESHOLD is reached.
        """
        count_str = await self._store.get_preference("voice_posts_since_refine") or "0"
        count = int(count_str) + 1
        await self._store.set_preference("voice_posts_since_refine", str(count))

        if count < REFINE_THRESHOLD:
            return

        # Fetch recent approved posts for refinement
        posts = await self._store.get_recent_posts(limit=20)
        approved = [p["content"] for p in posts if p["status"] == "posted"]

        if len(approved) >= REFINE_THRESHOLD:
            await self.refine_from_approved_posts(approved)

    async def refresh(self) -> dict:
        """Full voice refresh — re-analyze stored examples + recent approved posts.

        Useful when the user wants to reset or update their voice profile.
        """
        examples = await self.brand_manager.get_example_posts()
        posts = await self._store.get_recent_posts(limit=20)
        approved = [p["content"] for p in posts if p["status"] == "posted"]

        all_samples = examples + approved
        if not all_samples:
            return {"tone": "friendly and professional", "keywords": [],
                    "style": "conversational", "do": ["be authentic"], "dont": ["sound robotic"]}

        return await self.learn_from_examples(all_samples)

    # ------------------------------------------------------------------
    # Voice context for prompts
    # ------------------------------------------------------------------

    async def get_voice_context(self) -> str:
        """Build a rich voice context string for injection into content prompts."""
        return await self.brand_manager.get_voice_context()

    async def get_example_posts_text(self, limit: int = 5) -> str:
        """Get formatted example posts for prompt injection."""
        examples = await self.brand_manager.get_example_posts()
        if not examples:
            # Fall back to recent approved posts
            posts = await self._store.get_recent_posts(limit=limit)
            examples = [p["content"] for p in posts if p["status"] == "posted"]

        if not examples:
            return "None yet — this is the first post."

        # Limit to most recent examples
        samples = examples[-limit:]
        return "\n---\n".join(samples)

    async def get_voice_summary(self) -> str:
        """Human-readable summary of the current voice profile."""
        brand = await self.brand_manager.get_profile()
        if not brand or not brand.get("voice_attributes"):
            return "No voice profile learned yet. Send me example posts with /voice to teach me your style."

        attrs = brand["voice_attributes"]
        lines = [f"Voice profile for {brand['name']}:\n"]

        if attrs.get("tone"):
            lines.append(f"Tone: {attrs['tone']}")
        if attrs.get("style"):
            lines.append(f"Style: {attrs['style']}")
        if attrs.get("keywords"):
            lines.append(f"Key themes: {', '.join(attrs['keywords'][:8])}")
        if attrs.get("do"):
            lines.append(f"Does: {', '.join(attrs['do'][:5])}")
        if attrs.get("dont"):
            lines.append(f"Avoids: {', '.join(attrs['dont'][:5])}")

        examples = await self.brand_manager.get_example_posts()
        lines.append(f"\nLearned from: {len(examples)} example posts")

        count_str = await self._store.get_preference("voice_posts_since_refine") or "0"
        lines.append(f"Posts since last refinement: {count_str}")

        return "\n".join(lines)
