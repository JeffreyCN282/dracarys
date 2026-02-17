"""Image and video processing utilities."""

import logging
from pathlib import Path

from PIL import Image

logger = logging.getLogger(__name__)

# Recommended aspect ratios and sizes per platform
PLATFORM_IMAGE_SPECS = {
    "instagram": {"size": (1080, 1080), "aspect": "1:1"},
    "x": {"size": (1200, 675), "aspect": "16:9"},
    "linkedin": {"size": (1200, 627), "aspect": "1.91:1"},
    "tiktok": {"size": (1080, 1920), "aspect": "9:16"},
}


def optimize_image_for_platform(image_path: str, platform: str, output_dir: str = "data/media") -> str:
    """Resize and crop an image for the target platform.

    Returns the path to the optimized image.
    """
    spec = PLATFORM_IMAGE_SPECS.get(platform)
    if not spec:
        return image_path

    target_w, target_h = spec["size"]
    output_path = Path(output_dir) / f"{platform}_{Path(image_path).name}"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(image_path) as img:
        # Convert to RGB if necessary (e.g., RGBA PNGs)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        # Resize to fit within the target while maintaining aspect ratio, then crop center
        img_ratio = img.width / img.height
        target_ratio = target_w / target_h

        if img_ratio > target_ratio:
            # Image is wider — fit height, crop width
            new_h = target_h
            new_w = int(target_h * img_ratio)
        else:
            # Image is taller — fit width, crop height
            new_w = target_w
            new_h = int(target_w / img_ratio)

        img = img.resize((new_w, new_h), Image.LANCZOS)

        # Center crop to exact target
        left = (new_w - target_w) // 2
        top = (new_h - target_h) // 2
        img = img.crop((left, top, left + target_w, top + target_h))

        img.save(str(output_path), "JPEG", quality=90)
        logger.info("Optimized image for %s: %s", platform, output_path)

    return str(output_path)
