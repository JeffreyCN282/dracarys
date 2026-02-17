"""AI image generation skill — Stable Diffusion (local) or DALL-E 3 (cloud).

Local generation uses the diffusers library with Stable Diffusion.
Cloud generation uses OpenAI's DALL-E 3 API.
Provider is selected based on config: image_generation.provider = "local" | "dalle"
"""

import logging
import os
from pathlib import Path

from dracarys.skills.base import Skill

logger = logging.getLogger(__name__)

MEDIA_DIR = "data/media/generated"


class ImageGenerator(Skill):
    """Generate images from text prompts using AI."""

    name = "image_generator"
    description = "Generate images via Stable Diffusion (local) or DALL-E 3 (cloud)"
    version = "0.1.0"

    def __init__(self, config: dict):
        img_config = config.get("image_generation", {})
        self.provider = img_config.get("provider", "local")
        self.dalle_model = img_config.get("dalle_model", "dall-e-3")
        self.local_model = img_config.get("local_model", "stabilityai/stable-diffusion-2-1")
        self.openai_api_key = (
            img_config.get("openai_api_key")
            or config.get("llm", {}).get("api_key", "")
            if config.get("llm", {}).get("provider") == "openai"
            else os.getenv("OPENAI_API_KEY", "")
        )
        self._pipe = None  # Lazy-loaded diffusers pipeline

    async def execute(self, context: dict) -> dict:
        """Generate an image from a text prompt.

        context keys:
            prompt (str): Description of the image to generate
            size (str): Image size — "1024x1024", "1024x1792", "1792x1024" (DALL-E)
            steps (int): Inference steps for local generation (default 30)
        """
        prompt = context.get("prompt", "")
        if not prompt:
            return {"result": None, "status": "error", "message": "No prompt provided"}

        Path(MEDIA_DIR).mkdir(parents=True, exist_ok=True)

        if self.provider == "dalle":
            return await self._generate_dalle(prompt, context)
        else:
            return await self._generate_local(prompt, context)

    async def _generate_dalle(self, prompt: str, context: dict) -> dict:
        """Generate an image using OpenAI's DALL-E 3 API."""
        api_key = self.openai_api_key
        if not api_key:
            return {
                "result": None,
                "status": "error",
                "message": "DALL-E requires OPENAI_API_KEY. Set it in .env or config.",
            }

        size = context.get("size", "1024x1024")

        try:
            import openai

            client = openai.AsyncOpenAI(api_key=api_key)
            response = await client.images.generate(
                model=self.dalle_model,
                prompt=prompt,
                n=1,
                size=size,
                quality="standard",
            )

            image_url = response.data[0].url
            revised_prompt = response.data[0].revised_prompt

            # Download the image
            import httpx

            async with httpx.AsyncClient() as http:
                img_response = await http.get(image_url)
                img_response.raise_for_status()

            # Save to disk
            import hashlib

            filename = hashlib.md5(prompt.encode()).hexdigest()[:12] + ".png"
            filepath = os.path.join(MEDIA_DIR, filename)
            with open(filepath, "wb") as f:
                f.write(img_response.content)

            logger.info("DALL-E generated image: %s", filepath)
            return {
                "result": filepath,
                "revised_prompt": revised_prompt,
                "status": "success",
                "message": "Image generated with DALL-E 3",
            }

        except ImportError:
            return {
                "result": None,
                "status": "error",
                "message": "openai package not installed. Run: pip install openai",
            }
        except Exception as e:
            logger.exception("DALL-E image generation failed")
            return {"result": None, "status": "error", "message": str(e)}

    async def _generate_local(self, prompt: str, context: dict) -> dict:
        """Generate an image using Stable Diffusion via diffusers (runs locally)."""
        steps = context.get("steps", 30)

        try:
            import torch
            from diffusers import StableDiffusionPipeline
        except ImportError:
            return {
                "result": None,
                "status": "error",
                "message": (
                    "Local image generation requires diffusers and torch. "
                    "Install with: pip install diffusers torch\n"
                    "Or switch to DALL-E: set image_generation.provider = 'dalle' in config."
                ),
            }

        try:
            # Lazy-load the pipeline (first call downloads the model)
            if self._pipe is None:
                logger.info("Loading Stable Diffusion model: %s (this may take a while first time)", self.local_model)
                device = "cuda" if torch.cuda.is_available() else "cpu"
                dtype = torch.float16 if device == "cuda" else torch.float32

                self._pipe = StableDiffusionPipeline.from_pretrained(
                    self.local_model,
                    torch_dtype=dtype,
                )
                self._pipe = self._pipe.to(device)

                # Enable memory optimizations
                if device == "cuda":
                    self._pipe.enable_attention_slicing()

                logger.info("Stable Diffusion model loaded on %s", device)

            # Generate the image
            import asyncio

            loop = asyncio.get_event_loop()
            image = await loop.run_in_executor(
                None,
                lambda: self._pipe(prompt, num_inference_steps=steps).images[0],
            )

            # Save to disk
            import hashlib

            filename = hashlib.md5(prompt.encode()).hexdigest()[:12] + ".png"
            filepath = os.path.join(MEDIA_DIR, filename)
            image.save(filepath)

            logger.info("Local SD generated image: %s", filepath)
            return {
                "result": filepath,
                "status": "success",
                "message": "Image generated with Stable Diffusion",
            }

        except Exception as e:
            logger.exception("Local image generation failed")
            return {"result": None, "status": "error", "message": str(e)}

    def is_available(self) -> bool:
        """Check if image generation is available with current config."""
        if self.provider == "dalle":
            return bool(self.openai_api_key)
        # Check if diffusers is installed
        try:
            import diffusers  # noqa: F401
            return True
        except ImportError:
            return False
