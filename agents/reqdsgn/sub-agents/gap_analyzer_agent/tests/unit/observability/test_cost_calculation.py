"""Tests for _calculate_token_cost_usd and _normalize_pricing."""

import pytest

from src.observability.otel_logging import (
    _calculate_token_cost_usd,
    _normalize_pricing,
    DEFAULT_PRICING_PER_1K_TOKENS,
)


class TestNormalizePricing:

    def test_normalize_pricing_valid_dict(self):
        pricing = {"gpt-4o": {"input": 0.005, "output": 0.015}}
        result = _normalize_pricing(pricing)
        assert result == pricing

    def test_normalize_pricing_non_dict(self):
        assert _normalize_pricing(None) == {}
        assert _normalize_pricing("not-a-dict") == {}
        assert _normalize_pricing(42) == {}

    def test_normalize_pricing_skips_invalid_entries(self):
        pricing = {
            "good": {"input": 0.001, "output": 0.002},
            123: {"input": 0.1, "output": 0.2},
            "bad": "nope",
        }
        result = _normalize_pricing(pricing)
        assert "good" in result
        assert 123 not in result
        assert "bad" not in result


class TestCalculateTokenCostUsd:

    def test_calculate_token_cost_known_model(self):
        gpt4o_pricing = DEFAULT_PRICING_PER_1K_TOKENS["gpt-4o"]
        cost = _calculate_token_cost_usd(
            model="gpt-4o",
            prompt_tokens=1000,
            completion_tokens=1000,
        )
        expected = gpt4o_pricing["input"] + gpt4o_pricing["output"]
        assert abs(cost - expected) < 1e-9

    def test_calculate_token_cost_default_model(self):
        default_pricing = DEFAULT_PRICING_PER_1K_TOKENS["default"]
        cost = _calculate_token_cost_usd(
            model="some-unknown-model",
            prompt_tokens=1000,
            completion_tokens=1000,
        )
        expected = default_pricing["input"] + default_pricing["output"]
        assert abs(cost - expected) < 1e-9

    def test_calculate_token_cost_zero_tokens(self):
        cost = _calculate_token_cost_usd(
            model="gpt-4o",
            prompt_tokens=0,
            completion_tokens=0,
        )
        assert cost == 0.0

    def test_calculate_token_cost_empty_model(self):
        cost = _calculate_token_cost_usd(
            model="",
            prompt_tokens=100,
            completion_tokens=100,
        )
        assert cost == 0.0

    def test_calculate_token_cost_custom_pricing(self):
        custom = {"custom-model": {"input": 0.01, "output": 0.02}}
        cost = _calculate_token_cost_usd(
            model="custom-model",
            prompt_tokens=2000,
            completion_tokens=1000,
            pricing=custom,
        )
        expected = (2000 / 1000) * 0.01 + (1000 / 1000) * 0.02
        assert abs(cost - expected) < 1e-9
