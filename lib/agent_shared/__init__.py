"""Shared utilities used by every PHTN.AI sub-agent.

Not an agent itself — just a small Python lib holding:
  - llm.py         shared OpenAI wrapper + load_spec() for prompt templates
  - repo_fetch.py  GitHub raw-file fetcher
  - runtime.py     standalone per-agent FastAPI runner (used by each sub-agent's src/run_agent.py)
  - specs/         DSP + QA prompt template library
"""
