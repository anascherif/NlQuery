"""Tests for provider/model validation, fallback behaviour and confidence scoring."""

from unittest.mock import patch

import pytest

from config import settings
from llm import providers
from llm.client import LLMClient, NoProviderConfigured
from sql.validator import (
    ConfidenceBreakdown,
    MultiQueryResult,
    SanityResult,
    _canonical,
    _word_overlap,
    compute_confidence,
)


@pytest.fixture(autouse=True)
def fresh_providers():
    """Known provider setup for every test: only openrouter has a key."""
    providers._init_providers()
    providers.PROVIDERS["openrouter"].api_key = "test-key"
    providers.PROVIDERS["nvidia"].api_key = ""
    providers.PROVIDERS["deepseek"].api_key = ""
    yield
    providers._init_providers()


class TestModelAllowlist:
    def test_default_when_nothing_requested(self):
        assert providers.resolve_provider_and_model(None, None) == (None, None)

    def test_free_model_allowed(self):
        model = providers.PROVIDERS["openrouter"].free_models[1]
        assert providers.resolve_provider_and_model("openrouter", model) == ("openrouter", model)

    def test_paid_model_rejected(self):
        with pytest.raises(ValueError):
            providers.resolve_provider_and_model("openrouter", "some-vendor/expensive-model")

    def test_custom_models_opt_in(self):
        with patch.object(settings, "allow_custom_models", True):
            assert providers.resolve_provider_and_model("openrouter", "x/y")[1] == "x/y"

    def test_unknown_provider_rejected(self):
        with pytest.raises(ValueError):
            providers.resolve_provider_and_model("not-a-provider", None)

    def test_unconfigured_provider_rejected(self):
        providers.PROVIDERS["nvidia"].api_key = ""
        with pytest.raises(ValueError):
            providers.resolve_provider_and_model("nvidia", None)


class TestFallbackChain:
    def test_unconfigured_skipped(self):
        providers.PROVIDERS["nvidia"].api_key = ""
        providers.PROVIDERS["deepseek"].api_key = ""
        assert providers.get_fallback_chain("nvidia") == ["openrouter"]

    def test_no_provider(self):
        for p in providers.PROVIDERS.values():
            p.api_key = ""
        with pytest.raises(NoProviderConfigured):
            LLMClient().complete(messages=[{"role": "user", "content": "hi"}])

    def test_model_override_only_for_primary(self):
        providers.PROVIDERS["deepseek"].api_key = "k"
        providers.PROVIDERS["nvidia"].api_key = ""
        seen = []

        def fake(self, provider_name, messages, response_model=None, model=None, **kwargs):
            seen.append((provider_name, model))
            if provider_name == "openrouter":
                raise RuntimeError("primary down")
            return "ok"

        with patch.object(LLMClient, "_complete_with_retry", fake):
            assert LLMClient().complete(messages=[], provider="openrouter", model="m1") == "ok"
        assert seen == [("openrouter", "m1"), ("deepseek", None)]


class TestConfidence:
    def test_weights_sum_to_100(self):
        score = compute_confidence(True, 1.0, 1.0, SanityResult(score=1.0), MultiQueryResult(agreement_score=1.0))
        assert score.overall == 100.0
        assert score.flags == []

    def test_neutral_multi_query_when_disabled(self):
        score = compute_confidence(True, 1.0, 1.0, SanityResult(score=1.0), None)
        assert score.breakdown == ConfidenceBreakdown(
            syntax_validity=1.0, generation_confidence=1.0, back_translation_alignment=1.0,
            sanity_check_score=1.0, multi_query_agreement=0.5,
        )
        assert score.overall == pytest.approx(92.5)

    def test_flags(self):
        score = compute_confidence(False, 0.2, 0.3, SanityResult(score=0.4), MultiQueryResult(agreement_score=0.0))
        assert len(score.flags) == 5

    def test_result_comparison_ignores_row_order(self):
        a = [{"x": 1}, {"x": 2}]
        b = [{"y": 2}, {"y": 1}]
        assert _canonical(a) == _canonical(b)

    def test_word_overlap_fallback(self):
        assert _word_overlap("top customers by spend", "Top customers by total spend?") == 1.0
