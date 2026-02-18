"""Brand voice profile management."""

import json
import logging

from dracarys.memory.store import MemoryStore

logger = logging.getLogger(__name__)


class BrandManager:
    """Manages brand profile and voice attributes."""

    def __init__(self, store: MemoryStore):
        self.store = store

    async def get_profile(self) -> dict | None:
        """Get the current brand profile."""
        return await self.store.get_brand()

    async def setup_brand(self, name: str, description: str):
        """Initial brand setup from onboarding."""
        await self.store.save_brand(name, description)
        logger.info("Brand profile created: %s", name)

    async def update_voice(self, voice_attributes: dict):
        """Update brand voice attributes after learning from examples."""
        brand = await self.store.get_brand()
        if brand:
            await self.store.save_brand(
                name=brand["name"],
                description=brand["description"],
                voice_attributes=voice_attributes,
            )
            logger.info("Brand voice updated")

    async def get_voice_context(self) -> str:
        """Get a rich formatted string of voice context for LLM prompts.

        Includes tone, style, do/dont rules, and key themes so the LLM
        can match the brand voice accurately.
        """
        brand = await self.store.get_brand()
        if not brand:
            return "No brand profile set up yet."

        parts = [f"Brand: {brand['name']}", f"Description: {brand['description']}"]
        attrs = brand.get("voice_attributes")
        if attrs:
            if attrs.get("tone"):
                parts.append(f"Tone: {attrs['tone']}")
            if attrs.get("style"):
                parts.append(f"Style: {attrs['style']}")
            if attrs.get("keywords"):
                parts.append(f"Key themes: {', '.join(attrs['keywords'])}")
            if attrs.get("do"):
                parts.append(f"Voice DOES: {', '.join(attrs['do'])}")
            if attrs.get("dont"):
                parts.append(f"Voice AVOIDS: {', '.join(attrs['dont'])}")
        return "\n".join(parts)

    # --- Example Posts ---

    async def save_example_posts(self, examples: list[str]):
        """Persist example posts for future prompt injection.

        Appends to any existing examples (doesn't overwrite).
        """
        existing = await self.get_example_posts()
        # Deduplicate while preserving order
        seen = set(existing)
        merged = list(existing)
        for ex in examples:
            if ex not in seen:
                merged.append(ex)
                seen.add(ex)
        await self.store.set_preference("voice_example_posts", json.dumps(merged))
        logger.info("Saved %d example posts (%d new)", len(merged), len(merged) - len(existing))

    async def get_example_posts(self) -> list[str]:
        """Retrieve stored example posts."""
        raw = await self.store.get_preference("voice_example_posts")
        if not raw:
            return []
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return []
