"""Brand voice profile management."""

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
        """Get a formatted string of brand context for LLM prompts."""
        brand = await self.store.get_brand()
        if not brand:
            return "No brand profile set up yet."

        parts = [f"Brand: {brand['name']}", f"Description: {brand['description']}"]
        if brand.get("voice_attributes"):
            attrs = brand["voice_attributes"]
            if "tone" in attrs:
                parts.append(f"Tone: {attrs['tone']}")
            if "keywords" in attrs:
                parts.append(f"Keywords: {', '.join(attrs['keywords'])}")
        return "\n".join(parts)
