"""Tests for global LLM usage tracking."""

from . import router_module

get_global_usage = router_module.get_global_usage
reset_global_usage = router_module.reset_global_usage


class TestGlobalUsage:

    def test_initial_usage_is_zero(self):
        reset_global_usage()
        usage = get_global_usage()
        assert usage["tokens"]["prompt_tokens"] == 0
        assert usage["tokens"]["completion_tokens"] == 0
        assert usage["tokens"]["total_tokens"] == 0
        assert usage["tokens"]["calls"] == 0

    def test_reset_global_usage_clears(self):
        reset_global_usage()
        usage = get_global_usage()
        assert usage["cost_usd"]["total_usd"] == 0.0

    def test_get_global_usage_returns_structure(self):
        reset_global_usage()
        usage = get_global_usage()
        assert "tokens" in usage
        assert "cost_usd" in usage
        assert "prompt_tokens" in usage["tokens"]
        assert "input_usd" in usage["cost_usd"]
        assert "output_usd" in usage["cost_usd"]
        assert "total_usd" in usage["cost_usd"]
