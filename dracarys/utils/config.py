"""Configuration file management."""

import logging
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

DEFAULT_CONFIG = {
    "bot": {
        "name": "Dracarys",
        "telegram_token": "",
    },
    "llm": {
        "provider": "ollama",
        "model": "llama3.1:8b",
        "api_key": "",
        "base_url": "http://ollama:11434",
    },
    "oauth": {
        "callback_base_url": "http://localhost:8080",
    },
    "platforms": {
        "x": {"enabled": False, "client_id": "", "client_secret": ""},
        "linkedin": {"enabled": False, "client_id": "", "client_secret": ""},
        "instagram": {"enabled": False, "app_id": "", "app_secret": ""},
        "tiktok": {"enabled": False, "client_key": "", "client_secret": ""},
    },
    "image_generation": {
        "provider": "local",  # "local" (Stable Diffusion) or "dalle" (OpenAI DALL-E 3)
        "local_model": "stabilityai/stable-diffusion-2-1",
        "dalle_model": "dall-e-3",
    },
    "preferences": {
        "approval_mode": "always",
        "posting_times": ["10:00", "14:00", "18:00"],
        "timezone": "America/Chicago",
        "max_posts_per_day": 3,
    },
    "security": {
        "encrypt_credentials": True,
        "allowed_telegram_users": [],
    },
    "whatsapp": {
        "enabled": False,
        "access_token": "",
        "phone_number_id": "",
        "app_secret": "",
        "verify_token": "dracarys_verify",
    },
}


def load_config(config_path: str = "config.yaml") -> dict:
    """Load configuration from YAML file and environment variables.

    Environment variables override config file values:
    - TELEGRAM_BOT_TOKEN -> bot.telegram_token
    - LLM_PROVIDER -> llm.provider
    - LLM_MODEL -> llm.model
    - ANTHROPIC_API_KEY / OPENAI_API_KEY / OPENROUTER_API_KEY -> llm.api_key
    """
    load_dotenv()

    config = DEFAULT_CONFIG.copy()

    # Load from YAML if it exists
    path = Path(config_path)
    if path.exists():
        with open(path) as f:
            file_config = yaml.safe_load(f) or {}
        config = _deep_merge(config, file_config)
        logger.info("Loaded config from %s", config_path)
    else:
        logger.info("No config.yaml found, using defaults")

    # Environment variable overrides
    env_token = os.getenv("TELEGRAM_BOT_TOKEN")
    if env_token:
        config["bot"]["telegram_token"] = env_token

    env_provider = os.getenv("LLM_PROVIDER")
    if env_provider:
        config["llm"]["provider"] = env_provider

    env_model = os.getenv("LLM_MODEL")
    if env_model:
        config["llm"]["model"] = env_model

    # Set API key based on provider
    provider = config["llm"]["provider"]
    api_key_env_map = {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    if provider in api_key_env_map:
        env_key = os.getenv(api_key_env_map[provider])
        if env_key:
            config["llm"]["api_key"] = env_key

    env_encryption_key = os.getenv("ENCRYPTION_KEY")
    if env_encryption_key:
        config["security"]["encryption_key"] = env_encryption_key

    # Platform OAuth credentials from env vars
    _env_override = [
        ("x", "client_id", "X_CLIENT_ID"),
        ("x", "client_secret", "X_CLIENT_SECRET"),
        ("linkedin", "client_id", "LINKEDIN_CLIENT_ID"),
        ("linkedin", "client_secret", "LINKEDIN_CLIENT_SECRET"),
        ("instagram", "app_id", "FACEBOOK_APP_ID"),
        ("instagram", "app_secret", "FACEBOOK_APP_SECRET"),
        ("tiktok", "client_key", "TIKTOK_CLIENT_KEY"),
        ("tiktok", "client_secret", "TIKTOK_CLIENT_SECRET"),
    ]
    for platform, key, env_var in _env_override:
        val = os.getenv(env_var)
        if val:
            config["platforms"].setdefault(platform, {})[key] = val

    # WhatsApp credentials from env vars
    _wa_env_override = [
        ("access_token", "WHATSAPP_ACCESS_TOKEN"),
        ("phone_number_id", "WHATSAPP_PHONE_NUMBER_ID"),
        ("app_secret", "WHATSAPP_APP_SECRET"),
        ("verify_token", "WHATSAPP_VERIFY_TOKEN"),
    ]
    for key, env_var in _wa_env_override:
        val = os.getenv(env_var)
        if val:
            config.setdefault("whatsapp", {})[key] = val

    return config


def _deep_merge(base: dict, override: dict) -> dict:
    """Recursively merge override dict into base dict."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result
