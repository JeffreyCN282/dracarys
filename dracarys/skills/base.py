"""Base class for all Dracarys skills."""


class Skill:
    """Base class for all Dracarys skills.

    Skills are modular capabilities that can be executed by the brain.
    Community skills follow this same interface.
    """

    name: str = ""
    description: str = ""
    version: str = "0.1.0"

    async def execute(self, context: dict) -> dict:
        """Execute the skill.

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
