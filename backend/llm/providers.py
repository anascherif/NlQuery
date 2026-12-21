"""
LLM Provider Configuration Module

Defines all supported LLM providers with their OpenAI-compatible API
configurations. All providers use the same OpenAI client interface.
"""

from dataclasses import dataclass, field
from typing import Optional

from config import settings


@dataclass
class ProviderConfig:
    """Configuration for a single LLM provider."""
    name: str
    base_url: str
    api_key: str
    default_model: str
    free_models: list[str] = field(default_factory=list)
    max_tokens: int = 4096
    temperature: float = 0.1
    description: str = ""

    def is_configured(self) -> bool:
        """Check if this provider has an API key set."""
        return bool(self.api_key and self.api_key.strip())


def get_openrouter_config() -> ProviderConfig:
    """
    Get OpenRouter provider configuration.
    OpenRouter aggregates many models behind a single OpenAI-compatible API.
    """
    return ProviderConfig(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        api_key=settings.openrouter_api_key,
        default_model=(
            settings.default_model
            if settings.default_provider == "openrouter" and settings.default_model
            else "deepseek/deepseek-chat-v3-0324:free"
        ),
        free_models=[
            "deepseek/deepseek-chat-v3-0324:free",
            "meta-llama/llama-3.3-70b-instruct:free",
            "google/gemma-3-27b-it:free",
            "mistralai/mistral-7b-instruct:free",
            "qwen/qwen3-coder:free",
            "deepseek/deepseek-r1:free",
            "google/gemma-4-31b-it:free",
            "openai/gpt-oss-120b:free",
            "meta-llama/llama-3.2-3b-instruct:free",
            "nousresearch/hermes-3-llama-3.1-405b:free",
        ],
        max_tokens=4096,
        temperature=0.1,
        description="Multi-model aggregator with free tier models",
    )


def get_nvidia_config() -> ProviderConfig:
    """
    Get NVIDIA NIM provider configuration.
    Uses free API credits from build.nvidia.com.
    """
    return ProviderConfig(
        name="nvidia",
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=settings.nvidia_api_key,
        default_model="meta/llama-3.3-70b-instruct",
        free_models=[
            "meta/llama-3.3-70b-instruct",
            "mistralai/mistral-7b-instruct-v0.3",
            "google/gemma-2-27b-it",
            "microsoft/phi-3-medium-128k-instruct",
            "nvidia/nemotron-3-nano-30b-a3b",
        ],
        max_tokens=4096,
        temperature=0.1,
        description="NVIDIA NIM with free API credits",
    )


def get_deepseek_config() -> ProviderConfig:
    """
    Get DeepSeek provider configuration.
    Near-free pricing with excellent SQL generation capabilities.
    """
    return ProviderConfig(
        name="deepseek",
        base_url="https://api.deepseek.com",
        api_key=settings.deepseek_api_key,
        default_model="deepseek-chat",
        free_models=[
            "deepseek-chat",
        ],
        max_tokens=4096,
        temperature=0.1,
        description="DeepSeek API with near-free pricing",
    )


# Provider registry
PROVIDERS: dict[str, ProviderConfig] = {}


def _init_providers() -> None:
    """Initialize the provider registry from config."""
    global PROVIDERS
    PROVIDERS = {
        "openrouter": get_openrouter_config(),
        "nvidia": get_nvidia_config(),
        "deepseek": get_deepseek_config(),
    }


def get_provider(name: Optional[str] = None) -> ProviderConfig:
    """
    Get a provider configuration by name.

    Args:
        name: Provider name. If None, uses the default provider from settings.

    Returns:
        ProviderConfig for the requested provider.

    Raises:
        ValueError: If the provider name is not recognized.
    """
    if not PROVIDERS:
        _init_providers()

    provider_name = name or settings.default_provider
    if provider_name not in PROVIDERS:
        raise ValueError(
            f"Unknown provider: {provider_name}. "
            f"Available: {list(PROVIDERS.keys())}"
        )
    return PROVIDERS[provider_name]


def get_available_providers() -> list[dict]:
    """
    Get a list of all configured (have API keys) providers with their models.

    Returns:
        List of provider info dictionaries.
    """
    if not PROVIDERS:
        _init_providers()

    result = []
    for name, config in PROVIDERS.items():
        result.append({
            "name": name,
            "configured": config.is_configured(),
            "default_model": config.default_model,
            "free_models": config.free_models,
            "description": config.description,
        })
    return result


def get_fallback_chain(primary: Optional[str] = None) -> list[str]:
    """
    Get the provider fallback chain. If the primary fails, try the next.

    Args:
        primary: Primary provider name. Defaults to settings.

    Returns:
        Ordered list of provider names to try.
    """
    if not PROVIDERS:
        _init_providers()

    primary = primary or settings.default_provider
    all_names = list(PROVIDERS.keys())

    # Primary first, then the others; only providers with an API key, so a
    # missing key does not cost three failed retries per call.
    chain = [primary] if primary in all_names and PROVIDERS[primary].is_configured() else []
    for name in all_names:
        if name != primary and PROVIDERS[name].is_configured():
            chain.append(name)

    return chain


def resolve_provider_and_model(
    provider: Optional[str], model: Optional[str]
) -> tuple[Optional[str], Optional[str]]:
    """
    Validate a client-requested provider/model pair.

    Clients may only pick models from the provider's allowlist (free_models
    plus the default), unless ALLOW_CUSTOM_MODELS is enabled. Without this,
    anyone could make the server's API key pay for any paid model.

    Returns:
        The (provider, model) pair to use; None means "server default".

    Raises:
        ValueError: with a user-facing message when the pair is not allowed.
    """
    if not PROVIDERS:
        _init_providers()

    provider = (provider or "").strip() or None
    model = (model or "").strip() or None

    if provider is None:
        if model is None:
            return None, None
        provider = settings.default_provider

    if provider not in PROVIDERS:
        raise ValueError(f"Unknown provider '{provider}'. Available: {', '.join(PROVIDERS)}")
    config = PROVIDERS[provider]
    if not config.is_configured():
        raise ValueError(f"The {provider} provider is not configured on this server.")

    if model is None:
        return provider, None
    if len(model) > 200:
        raise ValueError("Model name is too long.")
    allowed = set(config.free_models) | {config.default_model}
    if provider == settings.default_provider and settings.default_model:
        allowed.add(settings.default_model)
    if model not in allowed and not settings.allow_custom_models:
        raise ValueError(f"Model '{model}' is not enabled for {provider}.")
    return provider, model
