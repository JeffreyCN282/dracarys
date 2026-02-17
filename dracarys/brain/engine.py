"""Provider-agnostic LLM interface."""

import base64
import logging
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)


class LLMEngine:
    """Provider-agnostic LLM interface supporting Ollama, Anthropic, OpenAI, and OpenRouter."""

    def __init__(self, config: dict):
        self.provider = config.get("provider", "ollama")
        self.model = config.get("model", "llama3.1:8b")
        self.api_key = config.get("api_key", "")
        self.base_url = config.get("base_url", "http://ollama:11434")

    async def generate(
        self,
        system_prompt: str,
        user_message: str,
        images: list[str] | None = None,
    ) -> str:
        """Generate a response from the configured LLM provider."""
        if self.provider == "ollama":
            return await self._ollama(system_prompt, user_message, images)
        elif self.provider == "anthropic":
            return await self._anthropic(system_prompt, user_message, images)
        elif self.provider == "openai":
            return await self._openai(system_prompt, user_message, images)
        elif self.provider == "openrouter":
            return await self._openrouter(system_prompt, user_message, images)
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")

    async def _ollama(
        self, system_prompt: str, user_message: str, images: list[str] | None
    ) -> str:
        """Generate via Ollama local API."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        # Attach images as base64 if provided
        if images:
            encoded = []
            for img_path in images:
                data = Path(img_path).read_bytes()
                encoded.append(base64.b64encode(data).decode())
            messages[-1]["images"] = encoded

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            return resp.json()["message"]["content"]

    async def _anthropic(
        self, system_prompt: str, user_message: str, images: list[str] | None
    ) -> str:
        """Generate via Anthropic API."""
        import anthropic

        client = anthropic.AsyncAnthropic(api_key=self.api_key)

        content = []
        if images:
            for img_path in images:
                data = Path(img_path).read_bytes()
                media_type = "image/jpeg"
                if img_path.lower().endswith(".png"):
                    media_type = "image/png"
                content.append({
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": media_type,
                        "data": base64.b64encode(data).decode(),
                    },
                })
        content.append({"type": "text", "text": user_message})

        message = await client.messages.create(
            model=self.model or "claude-sonnet-4-20250514",
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": content}],
        )
        return message.content[0].text

    async def _openai(
        self, system_prompt: str, user_message: str, images: list[str] | None
    ) -> str:
        """Generate via OpenAI API."""
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=self.api_key)

        content = []
        if images:
            for img_path in images:
                data = Path(img_path).read_bytes()
                b64 = base64.b64encode(data).decode()
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                })
        content.append({"type": "text", "text": user_message})

        resp = await client.chat.completions.create(
            model=self.model or "gpt-4o",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
            max_tokens=1024,
        )
        return resp.choices[0].message.content

    async def _openrouter(
        self, system_prompt: str, user_message: str, images: list[str] | None
    ) -> str:
        """Generate via OpenRouter API (OpenAI-compatible)."""
        content = []
        if images:
            for img_path in images:
                data = Path(img_path).read_bytes()
                b64 = base64.b64encode(data).decode()
                content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                })
        content.append({"type": "text", "text": user_message})

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content},
            ],
            "max_tokens": 1024,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=120) as client:
            resp = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                json=payload,
                headers=headers,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
