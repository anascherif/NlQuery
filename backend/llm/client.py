"""
Unified LLM Client Module

Provides a single interface for all LLM providers. Supports structured
output via instructor, automatic retry with exponential backoff,
provider fallback chains, and comprehensive call logging.
"""

import logging
import threading
import time
from collections import deque
from typing import Any, Optional, Type, TypeVar

import instructor
import openai
from openai import OpenAI
from pydantic import BaseModel
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from llm.providers import ProviderConfig, get_fallback_chain, get_provider

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Keep only the most recent calls in memory.
MAX_CALL_LOGS = 500


class NoProviderConfigured(RuntimeError):
    """No LLM provider has an API key."""


def _is_retryable(exc: BaseException) -> bool:
    """Retry only transient failures; never auth, permission or bad-request errors."""
    return isinstance(exc, (
        openai.RateLimitError,
        openai.APITimeoutError,
        openai.APIConnectionError,
        openai.InternalServerError,
    ))


class LLMCallLog:
    """Log entry for a single LLM call."""

    def __init__(
        self,
        provider: str,
        model: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        latency_ms: float = 0,
        success: bool = True,
        error: Optional[str] = None,
    ):
        self.provider = provider
        self.model = model
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.total_tokens = total_tokens
        self.latency_ms = latency_ms
        self.success = success
        self.error = error

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "provider": self.provider,
            "model": self.model,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "latency_ms": round(self.latency_ms, 2),
            "success": self.success,
            "error": self.error,
        }


class LLMClient:
    """
    Unified multi-provider LLM client.

    Wraps OpenAI-compatible APIs and supports structured output via instructor.
    Features automatic retry, provider fallback, and call logging.
    """

    def __init__(self):
        """Initialize the LLM client with empty caches."""
        self._clients: dict[str, OpenAI] = {}
        self._instructor_clients: dict[str, instructor.Instructor] = {}
        self._call_logs: deque[LLMCallLog] = deque(maxlen=MAX_CALL_LOGS)
        self._lock = threading.Lock()

    def _get_raw_client(self, provider_config: ProviderConfig) -> OpenAI:
        """
        Get or create an OpenAI client for a provider.

        Args:
            provider_config: Provider configuration with base_url and api_key.

        Returns:
            Configured OpenAI client instance.
        """
        key = provider_config.name
        with self._lock:
            if key not in self._clients:
                self._clients[key] = OpenAI(
                    base_url=provider_config.base_url,
                    api_key=provider_config.api_key,
                    timeout=60.0,
                    max_retries=0,  # We handle retries ourselves
                )
            return self._clients[key]

    def _get_instructor_client(self, provider_config: ProviderConfig) -> instructor.Instructor:
        """
        Get or create an instructor-wrapped client for structured output.

        Args:
            provider_config: Provider configuration.

        Returns:
            Instructor-wrapped OpenAI client.
        """
        key = provider_config.name
        raw = self._get_raw_client(provider_config)
        with self._lock:
            if key not in self._instructor_clients:
                self._instructor_clients[key] = instructor.from_openai(raw)
            return self._instructor_clients[key]

    def complete(
        self,
        messages: list[dict[str, str]],
        response_model: Optional[Type[T]] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Any:
        """
        Send a completion request to an LLM provider.

        If response_model is provided, uses instructor for structured output.
        Implements automatic retry with exponential backoff and provider fallback.

        Args:
            messages: Chat messages in OpenAI format.
            response_model: Optional Pydantic model for structured output.
            provider: Provider name override.
            model: Model name override.
            temperature: Temperature override.
            max_tokens: Max tokens override.

        Returns:
            If response_model: instance of the Pydantic model.
            Otherwise: raw message content string.

        Raises:
            Exception: If all providers in the fallback chain fail.
        """
        chain = get_fallback_chain(provider)
        if not chain:
            raise NoProviderConfigured(
                "No LLM provider is configured. Set OPENROUTER_API_KEY, NVIDIA_API_KEY "
                "or DEEPSEEK_API_KEY in .env."
            )
        last_error = None

        for index, provider_name in enumerate(chain):
            try:
                result = self._complete_with_retry(
                    provider_name=provider_name,
                    messages=messages,
                    response_model=response_model,
                    # A model id only makes sense for the provider it was
                    # chosen for; fallback providers use their own default.
                    model=model if index == 0 else None,
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                return result
            except Exception as e:
                last_error = e
                logger.warning(
                    f"Provider {provider_name} failed: {e}. "
                    f"Trying next in fallback chain..."
                )

        assert last_error is not None
        raise last_error

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception(_is_retryable),
        reraise=True,
    )
    def _complete_with_retry(
        self,
        provider_name: str,
        messages: list[dict[str, str]],
        response_model: Optional[Type[T]] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Any:
        """
        Execute a completion with automatic retry logic.

        Args:
            provider_name: Name of the provider to use.
            messages: Chat messages.
            response_model: Optional Pydantic model for structured output.
            model: Model override.
            temperature: Temperature override.
            max_tokens: Max tokens override.

        Returns:
            Completion result (structured model or string).
        """
        provider_config = get_provider(provider_name)
        use_model = model or provider_config.default_model
        use_temp = temperature if temperature is not None else provider_config.temperature
        use_max_tokens = max_tokens or provider_config.max_tokens

        start_time = time.time()
        call_log = LLMCallLog(provider=provider_name, model=use_model)

        try:
            if response_model is not None:
                # Structured output via instructor
                client = self._get_instructor_client(provider_config)
                result = client.chat.completions.create(
                    model=use_model,
                    messages=messages,
                    response_model=response_model,
                    temperature=use_temp,
                    max_tokens=use_max_tokens,
                    max_retries=1,
                )
                call_log.success = True
            else:
                # Raw text completion
                client = self._get_raw_client(provider_config)
                response = client.chat.completions.create(
                    model=use_model,
                    messages=messages,
                    temperature=use_temp,
                    max_tokens=use_max_tokens,
                )

                # Extract token usage
                if response.usage:
                    call_log.prompt_tokens = response.usage.prompt_tokens or 0
                    call_log.completion_tokens = response.usage.completion_tokens or 0
                    call_log.total_tokens = response.usage.total_tokens or 0

                result = response.choices[0].message.content if response.choices else None
                call_log.success = True

        except Exception as e:
            call_log.success = False
            call_log.error = str(e)[:500]
            raise
        finally:
            call_log.latency_ms = (time.time() - start_time) * 1000
            self._call_logs.append(call_log)
            logger.info(
                f"LLM call: provider={call_log.provider}, model={call_log.model}, "
                f"tokens={call_log.total_tokens}, latency={call_log.latency_ms:.0f}ms, "
                f"success={call_log.success}"
            )

        return result

    def get_call_logs(self) -> list[dict]:
        """
        Get all logged LLM calls.

        Returns:
            List of call log dictionaries.
        """
        return [log.to_dict() for log in self._call_logs]

    def get_last_call_log(self) -> Optional[dict]:
        """
        Get the most recent call log entry.

        Returns:
            Most recent call log dictionary, or None.
        """
        if self._call_logs:
            return self._call_logs[-1].to_dict()
        return None

    def clear_logs(self) -> None:
        """Clear all call log entries."""
        self._call_logs.clear()
