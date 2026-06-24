"""Tests for LLMRouter initialization and provider detection."""

from unittest.mock import patch

import pytest

from . import router_module

LLMRouter = router_module.LLMRouter


class TestLLMRouterInit:

    @patch.object(LLMRouter, "_initialize_providers")
    def test_init_sets_primary_model(self, mock_init):
        router = LLMRouter(primary_model="gpt-4o")
        assert router.primary_model == "gpt-4o"

    @patch.object(LLMRouter, "_initialize_providers")
    def test_init_empty_fallback(self, mock_init):
        router = LLMRouter(primary_model="gpt-4o")
        assert router.fallback_models == []

    @patch.object(LLMRouter, "_initialize_providers")
    def test_init_with_fallbacks(self, mock_init):
        router = LLMRouter(
            primary_model="gpt-4o",
            fallback_models=["gpt-4o-mini", "gpt-3.5-turbo"],
        )
        assert router.fallback_models == ["gpt-4o-mini", "gpt-3.5-turbo"]

    @patch.object(LLMRouter, "_initialize_providers")
    def test_detect_openai_provider(self, mock_init):
        router = LLMRouter(primary_model="gpt-4o")
        assert router.provider_name == "openai"

    @patch.object(LLMRouter, "_initialize_providers")
    def test_detect_anthropic_provider(self, mock_init):
        router = LLMRouter(primary_model="claude-3-opus")
        assert router.provider_name == "anthropic"

    @patch.object(LLMRouter, "_initialize_providers")
    def test_detect_google_provider(self, mock_init):
        router = LLMRouter(primary_model="gemini-pro")
        assert router.provider_name == "google"

    @patch.object(LLMRouter, "_initialize_providers")
    def test_explicit_provider_overrides_detection(self, mock_init):
        router = LLMRouter(primary_model="gpt-4o", provider="azure_openai")
        assert router.provider_name == "azure_openai"
