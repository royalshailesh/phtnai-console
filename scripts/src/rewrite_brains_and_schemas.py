"""Rewrite every sub-agent PHTN-AGENT.json brain and every per-product
PHTN-SCHEMA.json so that the descriptive fields truthfully describe what each
handler actually does — while preserving every other key already present in the
manifests (no key is dropped, per user preference).

What gets mutated:

* PHTN-AGENT.json (per sub-agent):
    name, description, category, tags, metadata, domain, content_types_config,
    model_config, prompt_config, skills, capabilities, voice_config (cleared
    because none of these are voice agents), a2a_protocol.agent_card,
    health_check.endpoint, lifecycle.maturity.

  Preserved verbatim: agent_id, network (port + endpoint), $schema, version,
  owner, tenant, status, execution_config, execution_profile, guardrails,
  memory_config, context_strategy, regulatory_profile, risk_classification,
  observability_config, deployment_metadata, security, evaluation,
  cost_governance, resilience_config, llm_providers, text_splitters,
  output_parsers, vector_stores, triggers, builtin_tools, rpa_config,
  governance_config, classification_config, entity_extraction_config,
  catalogAssociations, test_config, mcp, human_loop, tools.

* PHTN-SCHEMA.json (per product):
    orchestrationMetadata (description/tags/domainId), workflow.nodes,
    workflow.edges, and each subAgent's endpoint.url + inputSchema +
    outputSchema + dependencies + capabilities/skills + tags.

  Preserved verbatim: schemaVersion, workflowId, ioTypeRegistry, superAgent
  (top block), handoffStrategy, stateManagement, artifactStorage, costTracking,
  deployment, observability, security, voicePipeline (zeroed because none of
  our products are voice), latencyTargets, channelConfig, testScenarios,
  chatInterface, realTimeStatus, metadata.

Idempotent.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AGENTS_ROOT_REPO = REPO / "agents"


def _agent_manifest_path(product: str, slug: str) -> Path:
    base = AGENTS_ROOT_REPO / product / "sub-agents" / slug
    for cand in (
        base / "framework" / "phtnai" / "PHTN-AGENT.json",
        base / "phtnai" / "PHTN-AGENT.json",
        base / "PHTN-AGENT.json",
    ):
        if cand.exists():
            return cand
    return base / "phtnai" / "PHTN-AGENT.json"


def _product_schema_path(product: str) -> Path:
    return AGENTS_ROOT_REPO / product / "super-agent" / "phtnai" / "PHTN-SCHEMA.json"


# ----------------------------------------------------------------------------
# Curated per-agent truth table (mirrors what `src/handler.py` actually does)
# ----------------------------------------------------------------------------

PRODUCTS = {
    "accessibility": {
        "domain": "domain_accessibility",
        "category": "ACCESSIBILITY_AUDIT",
        "description": "WCAG 2.2 accessibility audit pipeline — captures ARIA snapshots, analyses violations with an LLM, and renders a human-readable report.",
    },
    "reqdsgn": {
        "domain": "domain_reqdsgn",
        "category": "DEV_SPEC_GEN",
        "description": "PHTN.AI Req→Design→Test LLM pipeline that turns a feature brief or repository into requirements.md, design.md, testcases.md and an automation JMX bundle.",
    },
    "prregression": {
        "domain": "domain_prregression",
        "category": "REGRESSION_RISK",
        "description": "Scores regression risk for a pull request by combining a code-graph and feature-graph and selecting the highest-impact test bank.",
    },
}

# Each agent: (slug, llm_model, name, description, skills [{id, input, output}], prompt, tags)
AGENTS_SPEC: dict[tuple[str, str], dict] = {
    # ---- accessibility ----
    ("accessibility", "aria_snapshot_agent"): {
        "name": "ARIA Snapshot Capture",
        "description": "Loads a URL in headless Chromium and exports the accessibility tree (ARIA snapshot). Falls back to a supplied snapshot or a cached archive when the browser can't launch.",
        "llm_model": None,
        "tags": ["accessibility", "wcag", "aria", "playwright", "chromium"],
        "skills": [{
            "skill_id": "aria.capture",
            "name": "Capture ARIA tree",
            "description": "Render the page and emit the canonical ARIA snapshot text.",
            "input_schema": {"type": "object", "properties": {
                "url": {"type": "string", "format": "uri"},
                "wait_until": {"type": "string", "enum": ["load", "domcontentloaded", "networkidle"], "default": "load"},
                "timeout_ms": {"type": "integer", "default": 60000},
                "headed": {"type": "boolean", "default": False},
                "depth": {"type": "integer", "minimum": 0},
                "mode": {"type": "string", "enum": ["default", "ai"]},
                "snapshot": {"type": "string", "description": "Pre-captured snapshot to use instead of launching the browser"},
                "analyze_from": {"type": "string", "description": "Path to a stored snapshot archive to reuse"},
                "save_snapshot": {"type": "string", "description": "If provided, write the captured snapshot to this path"},
            }, "required": ["url"]},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "url": {"type": "string"},
                "title": {"type": "string"},
                "snapshot": {"type": "string"},
                "snapshot_chars": {"type": "integer"},
                "snapshot_lines": {"type": "integer"},
                "elapsed_ms": {"type": "number"},
                "saved_at": {"type": "string"},
                "source": {"type": "string", "enum": ["browser", "supplied", "archive"]},
                "error": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "",
        "system_prompt": "",
        "purpose": "Capture an accessibility-tree snapshot of a target URL for downstream WCAG analysis.",
    },
    ("accessibility", "a11y_analyzer_agent"): {
        "name": "PHTN.AI ARIA Accessibility Analyzer",
        "description": "Verbatim port of PwAria's ACCESSIBILITY_ANALYSIS_PROMPT_TEMPLATE: takes a Playwright ARIA snapshot and asks gpt-4o-mini to emit at most 10 plain-text findings in `N) [SEV] where — problem — fix` format (Critical|High|Medium|Low|Info). Falls back to a heuristic scan when the LLM is unavailable.",
        "llm_model": "gpt-4o-mini",
        "tags": ["accessibility", "aria", "pwaria", "llm", "audit", "openai", "phtnai"],
        "skills": [{
            "skill_id": "a11y.analyze",
            "name": "Analyze ARIA snapshot for WCAG violations",
            "description": "LLM-driven analysis that emits violations, severity and a 0..100 score.",
            "input_schema": {"type": "object", "properties": {
                "snapshot": {"type": "string"},
                "url": {"type": "string", "format": "uri"},
                "snapshot_char_cap": {"type": "integer", "default": 80000},
                "max_output_tokens": {"type": "integer", "default": 4096},
                "use_llm": {"type": "boolean", "default": True},
            }, "required": ["snapshot"]},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "findings": {"type": "array"},
                "score": {"type": "number"},
                "analysis_text": {"type": "string"},
                "elapsed_ms": {"type": "number"},
                "model": {"type": "string"},
                "usage": {"type": "object"},
                "error": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "URL: {{URL}}\n\nOutput rules (strict) — plain text for a narrow terminal:\n- No Markdown tables, no # headings, no bullet lists, no triple-backtick code fences, no pipe characters.\n- Print at most 10 findings. Each finding is EXACTLY one line in this format (ASCII hyphen only):\n  N) [SEV] where — problem — fix\n  where N is 1, 2, 3, ... ; SEV is one of: Critical, High, Medium, Low, Info\n  Use ' — ' (space hyphen space) only to separate the three text parts after the bracket.\n  Keep each WHOLE line under 78 characters (shorten 'where', 'problem', 'fix' aggressively).\n- If there are no issues, print exactly one line:\n  1) [Info] snapshot — no clear issues from tree alone — verify with keyboard and screen reader\n{{TRUNCATED_NOTE}}\n--- SNAPSHOT ---\n{{SNAPSHOT}}\n--- END ---",
        "system_prompt": "You audit accessibility from a Playwright ARIA snapshot (roles/names/states for assistive tech; not full DOM). This is the verbatim ACCESSIBILITY_ANALYSIS_PROMPT_TEMPLATE from the upstream PwAria CLI, ported into the PHTN.AI Accessibility pipeline.",
        "purpose": "Run an LLM-backed accessibility audit against a captured ARIA snapshot — same prompt shape as PwAria so PHTN.AI output is interchangeable with the upstream tool.",
    },
    ("accessibility", "a11y_reporter_agent"): {
        "name": "Accessibility Report Renderer",
        "description": "Renders deterministic Markdown + HTML reports from the analyzer's findings, with configurable width and style.",
        "llm_model": None,
        "tags": ["accessibility", "report", "markdown", "html", "deterministic"],
        "skills": [{
            "skill_id": "a11y.report",
            "name": "Render WCAG report",
            "description": "Compose a Markdown and HTML report from analyzer output.",
            "input_schema": {"type": "object", "properties": {
                "url": {"type": "string"},
                "snapshot": {"type": "string"},
                "findings": {"type": "array"},
                "score": {"type": "number"},
                "analysis_text": {"type": "string"},
                "elapsed_ms": {"type": "number"},
                "width": {"type": "integer", "default": 96},
                "style": {"type": "string", "enum": ["readable", "compact", "minimal"], "default": "readable"},
            }, "required": ["url"]},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "report_md": {"type": "string"},
                "report_html": {"type": "string"},
                "summary": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "",
        "system_prompt": "",
        "purpose": "Render the final human-readable WCAG report for end users to download.",
    },

    # ---- reqdsgn ----
    ("reqdsgn", "requirements_generator_agent"): {
        "name": "PHTN.AI Requirements Generator",
        "description": "Stage 1 of the PHTN.AI Req→Design→Test pipeline. Reads a feature brief and/or repository signals and emits a fully-filled requirements.md following the PHTN.AI requirements template structure loaded from lib/agent_shared/specs/requirements.template.md at runtime.",
        "llm_model": "gpt-4o-mini",
        "tags": ["reqdsgn", "requirements", "spec", "llm", "openai", "phtnai"],
        "skills": [{
            "skill_id": "reqs.generate",
            "name": "Generate requirements.md",
            "input_schema": {"type": "object", "properties": {
                "feature_brief": {"type": "string"},
                "brief": {"type": "string"},
                "repo_url": {"type": "string", "format": "uri"},
                "feature_name": {"type": "string", "default": "new-feature"},
            }, "anyOf": [{"required": ["feature_brief"]}, {"required": ["brief"]}, {"required": ["repo_url"]}]},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "requirements_md": {"type": "string"},
                "repo": {"type": "object", "description": "Files discovered when a repo_url was given"},
                "repo_requirements_md": {"type": "string"},
                "repo_openapi_json": {"type": "object"},
                "repo_design_md": {"type": "string"},
                "feature_name": {"type": "string"},
                "model": {"type": "string"},
                "usage": {"type": "object"},
                "stage": {"type": "string", "const": "requirements"},
                "error": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "Feature name: {{feature_name}}\n\nFeature brief:\n{{feature_brief}}\n\n{{existing_repo_requirements_block}}\n\nProduce the final requirements.md now.",
        "system_prompt": "You are the Requirements sub-agent of the PHTN.AI Req→Design→Test pipeline. You write production-grade requirements.md documents following the exact PHTN.AI requirements template structure loaded from lib/agent_shared/specs/requirements.template.md at runtime.\n\nRules:\n- Output ONLY the final markdown file — no explanations, no preamble, no code fences around the whole doc.\n- Fill every bracketed placeholder with concrete, plausible content derived from the feature brief.\n- Include explicit, numbered acceptance criteria (REQ-001, REQ-002, …) and user stories (US-001, …).\n- Be specific. Prefer concrete examples over hand-waving.\n- Keep the markdown render-clean.",
        "purpose": "Stage 1 of the PHTN.AI Req→Design→Test pipeline.",
    },
    ("reqdsgn", "design_generator_agent"): {
        "name": "PHTN.AI Design Generator",
        "description": "Stage 2 of the PHTN.AI Req→Design→Test pipeline. Reads upstream requirements.md (plus any prior-art design.md / openapi.json fetched from the repo) and emits a design.md PLUS an OpenAPI 3.0 JSON spec, following the PHTN.AI design template and the relevant global engineering specs.",
        "llm_model": "gpt-4o-mini",
        "tags": ["reqdsgn", "design", "openapi", "llm", "openai", "phtnai"],
        "skills": [{
            "skill_id": "design.generate",
            "name": "Generate design.md",
            "input_schema": {"type": "object", "properties": {
                "requirements_md": {"type": "string"},
                "feature_name": {"type": "string"},
                "repo_design_md": {"type": "string"},
                "repo_openapi_json": {"type": "object"},
            }, "required": ["requirements_md"]},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "design_md": {"type": "string"},
                "feature_name": {"type": "string"},
                "stage": {"type": "string", "const": "design"},
                "error": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "Feature: {{feature_name}}\n\nApproved requirements.md:\n{{requirements_md}}\n\n{{prior_art_block}}\n\nProduce the design.md and OpenAPI JSON now, using the delimiters specified above.",
        "system_prompt": "You are the Design sub-agent of the PHTN.AI Req→Design→Test pipeline. You produce a complete design.md document AND an OpenAPI 3.0 JSON spec (when the feature has an HTTP API), strictly following the PHTN.AI design template + relevant global engineering specs (API-SPEC, PYTHON-SPEC, CODING-SPEC) loaded from lib/agent_shared/specs/ at runtime.\n\nRules:\n- Output a single response with TWO clearly delimited sections:\n  1. `===DESIGN.MD===` followed by the markdown design doc\n  2. `===OPENAPI.JSON===` followed by a fenced ```json``` block containing a valid OpenAPI 3.0 document\n- If the feature does not expose an HTTP API, still emit the OPENAPI.JSON section with `{\"openapi\": \"3.0.3\", \"paths\": {}}` and a note in the design doc.\n- Cite REQ-/US- ids from the requirements in your design.\n- Include sequence diagrams (as mermaid code blocks) for any non-trivial flow.\n- Be concrete with data shapes, error responses, idempotency, authn, observability hooks.",
        "purpose": "Stage 2 of the PHTN.AI Req→Design→Test pipeline.",
    },
    ("reqdsgn", "testcase_generator_agent"): {
        "name": "PHTN.AI Test Case Generator",
        "description": "Stage 3 of the PHTN.AI Req→Design→Test pipeline. Reads requirements.md + design.md + openapi.json and emits Test-<feature>.md with rigorous Gherkin (Given/When/Then) acceptance scenarios traced to REQ-/US-/operationId ids, following the qa-validation template from lib/agent_shared/specs/.",
        "llm_model": "gpt-4o-mini",
        "tags": ["reqdsgn", "qa", "testcases", "gherkin", "llm", "openai", "phtnai"],
        "skills": [{
            "skill_id": "tc.generate",
            "name": "Generate testcases.md",
            "input_schema": {"type": "object", "properties": {
                "requirements_md": {"type": "string"},
                "design_md": {"type": "string"},
                "openapi_json": {"type": "object"},
                "feature_name": {"type": "string"},
            }, "required": ["requirements_md", "design_md"]},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "testcases_md": {"type": "string"},
                "feature_name": {"type": "string"},
                "stage": {"type": "string", "const": "testcase"},
                "error": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "Feature: {{feature_name}}\n\nREQUIREMENTS.MD:\n{{requirements_md}}\n\nDESIGN.MD:\n{{design_md}}\n\nOPENAPI.JSON:\n```json\n{{openapi_json}}\n```\n\nProduce the final Test-{{feature_name}}.md now.",
        "system_prompt": "You are the Test-Case sub-agent (Stage 3) of the PHTN.AI Req→Design→Test pipeline. You produce a single Test-<feature>.md document with rigorous Gherkin acceptance criteria, following the qa-validation template loaded from lib/agent_shared/specs/qa-validation.template.md.\n\nRules:\n- Output ONLY the final markdown file. No preamble, no explanation.\n- Each test case (TC-001, TC-002, …) MUST include a Gherkin scenario (Given/When/Then) inside a ```gherkin``` fenced block.\n- Cover: happy path, negative cases, edge cases, NFRs (perf, security, observability), error responses from the OpenAPI.\n- Tag scenarios for traceability: @<feature-tag> @US-### or @REQ-### @smoke|@regression|@nfr.\n- Reference requirement IDs and OpenAPI operationIds explicitly.\n- Aim for 8-15 test cases covering all acceptance criteria.",
        "purpose": "Stage 3 of the PHTN.AI Req→Design→Test pipeline.",
    },
    ("reqdsgn", "automation_generator_agent"): {
        "name": "PHTN.AI Automation Generator",
        "description": "Stage 4 of the PHTN.AI Req→Design→Test pipeline. Converts Test-<feature>.md (Gherkin) + design.md + OpenAPI into three deliverables in one LLM call: a JMeter 5.x .jmx test plan (valid XML), CSV test-data fixtures, and a SoapUI MockService XML that stubs the external dependencies. Steered by qa-jmx-template, qa-csv-mapping, qa-soapui-mock and qa-test-generation specs loaded from lib/agent_shared/specs/.",
        "llm_model": "gpt-4o-mini",
        "tags": ["reqdsgn", "automation", "jmeter", "jmx", "soapui", "llm", "openai", "phtnai"],
        "skills": [{
            "skill_id": "automation.generate",
            "name": "Generate JMeter test plan",
            "input_schema": {"type": "object", "properties": {
                "testcases_md": {"type": "string"},
                "design_md": {"type": "string"},
                "openapi_json": {"type": "object"},
                "feature_name": {"type": "string"},
            }, "required": ["testcases_md"]},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "automation_jmx": {"type": "string"},
                "feature_name": {"type": "string"},
                "stage": {"type": "string", "const": "automation"},
                "error": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "Feature: {{feature_name}}\n\nTEST CASES (Gherkin):\n{{testcases_md}}\n\nDESIGN.MD (context):\n{{design_md}}\n\nOPENAPI.JSON (for endpoints + payloads + mock responses):\n```json\n{{openapi_json}}\n```\n\nProduce the three deliverables (JMX, TEST_DATA, MOCK_API) using the exact delimiters.",
        "system_prompt": "You are the Automation sub-agent (Stage 4) of the PHTN.AI Req→Design→Test pipeline. You convert a Test-<feature>.md (Gherkin test cases) into three concrete deliverables:\n\n1. A JMeter 5.x test plan as **valid XML** (.jmx). One ThreadGroup per logical test suite (smoke / functional / regression), one HTTPSamplerProxy per TC, response assertions matching the Gherkin Then clauses, CSVDataSet for fixtures.\n2. Test data fixtures (CSV, one row per scenario variation) for the happy-path + edge cases the JMX references.\n3. A SoapUI MockService XML that stubs every external dependency listed in the design/OpenAPI so the JMX can run offline.\n\nOutput format — exactly three sections, in this order:\n\n===JMX===\n```xml\n<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<jmeterTestPlan ...>...</jmeterTestPlan>\n```\n\n===TEST_DATA===\n```\n[filename: <name>.csv]\n<csv content>\n```\n\n===MOCK_API===\n```xml\n<soapui-project ...>...</soapui-project>\n```\n\nRules:\n- The JMX MUST be parseable XML. Use real JMeter element names (TestPlan, ThreadGroup, HTTPSamplerProxy, HeaderManager, ResponseAssertion, CSVDataSet, etc.).\n- HTTP base URL: pull from the OpenAPI servers[0].url, or use ${__P(base_url,http://localhost:8080)} as fallback.\n- For every TC with @negative, add a ResponseAssertion expecting the documented error status/body.\n- Keep CSV column names matching the JMX CSVDataSet variableNames.\n- The MockAPI must respond with status codes and body shapes that satisfy every happy-path assertion in the JMX.",
        "purpose": "Stage 4 of the PHTN.AI Req→Design→Test pipeline.",
    },
    ("reqdsgn", "code_scanner_agent"): {
        "name": "Repository Code Scanner (stub)",
        "description": "Reserved: will inventory a repo (modules, routes, schemas, tests). Currently returns a stub acknowledgement.",
        "llm_model": None,
        "tags": ["reqdsgn", "code-scan", "static-analysis", "stub"],
        "skills": [{
            "skill_id": "code.scan",
            "name": "Inventory a repository",
            "input_schema": {"type": "object", "properties": {
                "repo_url": {"type": "string", "format": "uri"},
                "repo_path": {"type": "string"},
            }},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "stub": {"type": "boolean"},
                "agent_id": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "",
        "system_prompt": "",
        "purpose": "Auxiliary repo inventory; not in the active 4-stage pipeline yet.",
    },
    ("reqdsgn", "gap_analyzer_agent"): {
        "name": "Spec Gap Analyzer (stub)",
        "description": "Reserved: will diff existing repo specs vs generated ones to surface gaps. Currently returns a stub acknowledgement.",
        "llm_model": None,
        "tags": ["reqdsgn", "gap-analysis", "spec-diff", "stub"],
        "skills": [{
            "skill_id": "gap.analyze",
            "name": "Identify spec gaps",
            "input_schema": {"type": "object", "properties": {
                "requirements_md": {"type": "string"},
                "repo_requirements_md": {"type": "string"},
            }},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"},
                "stub": {"type": "boolean"},
                "agent_id": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "",
        "system_prompt": "",
        "purpose": "Auxiliary gap analyzer; not in the active 4-stage pipeline yet.",
    },

    # ---- prregression (all stubs today) ----
    ("prregression", "pr_diff_analyzer_agent"): {
        "name": "PR Diff Analyzer (stub)",
        "description": "Parses a pull-request unified diff to identify changed files, hunks and symbols. Stub today; will emit a structured diff graph.",
        "llm_model": None,
        "tags": ["prregression", "pr", "diff", "ast", "stub"],
        "skills": [{
            "skill_id": "pr.diff.analyze",
            "name": "Analyze PR diff",
            "input_schema": {"type": "object", "properties": {
                "pr_url": {"type": "string", "format": "uri"},
                "diff": {"type": "string"},
            }},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"}, "stub": {"type": "boolean"}, "agent_id": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "", "system_prompt": "",
        "purpose": "Stage 1: extract the structural footprint of a PR.",
    },
    ("prregression", "code_graph_builder_agent"): {
        "name": "Code Graph Builder (stub)",
        "description": "Builds a code dependency graph (modules, functions, call edges) for the target repository. Stub today.",
        "llm_model": None,
        "tags": ["prregression", "code-graph", "call-graph", "ast", "stub"],
        "skills": [{
            "skill_id": "code.graph.build",
            "name": "Build code-graph",
            "input_schema": {"type": "object", "properties": {
                "repo_url": {"type": "string", "format": "uri"},
                "diff_graph": {"type": "object"},
            }},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"}, "stub": {"type": "boolean"}, "agent_id": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "", "system_prompt": "",
        "purpose": "Stage 2: structural model of the codebase.",
    },
    ("prregression", "feature_graph_builder_agent"): {
        "name": "Feature Graph Builder (stub)",
        "description": "Maps code symbols to features/capabilities, producing a feature-impact graph. Stub today.",
        "llm_model": None,
        "tags": ["prregression", "feature-graph", "mapping", "stub"],
        "skills": [{
            "skill_id": "feature.graph.build",
            "name": "Build feature-graph",
            "input_schema": {"type": "object", "properties": {
                "code_graph": {"type": "object"},
            }},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"}, "stub": {"type": "boolean"}, "agent_id": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "", "system_prompt": "",
        "purpose": "Stage 3: link code symbols to user-visible features.",
    },
    ("prregression", "test_bank_builder_agent"): {
        "name": "Test Bank Builder (stub)",
        "description": "Indexes the test suite and produces a bank of test cases keyed by feature/symbol. Stub today.",
        "llm_model": None,
        "tags": ["prregression", "test-bank", "indexing", "stub"],
        "skills": [{
            "skill_id": "test.bank.build",
            "name": "Build test bank",
            "input_schema": {"type": "object", "properties": {
                "repo_url": {"type": "string", "format": "uri"},
                "code_graph": {"type": "object"},
            }},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"}, "stub": {"type": "boolean"}, "agent_id": {"type": "string"},
            }, "required": ["ok"]},
        }],
        "prompt": "", "system_prompt": "",
        "purpose": "Stage 4: index existing tests for retrieval.",
    },
    ("prregression", "regression_selector_agent"): {
        "name": "Regression Selector (stub)",
        "description": "Combines diff, code-graph, feature-graph and test-bank to score and select the highest-impact regression tests. Stub today.",
        "llm_model": None,
        "tags": ["prregression", "selector", "risk-scoring", "stub"],
        "skills": [{
            "skill_id": "regression.select",
            "name": "Select regression tests",
            "input_schema": {"type": "object", "properties": {
                "diff_graph": {"type": "object"},
                "code_graph": {"type": "object"},
                "feature_graph": {"type": "object"},
                "test_bank": {"type": "object"},
            }},
            "output_schema": {"type": "object", "properties": {
                "ok": {"type": "boolean"}, "stub": {"type": "boolean"}, "agent_id": {"type": "string"},
                "selected_tests": {"type": "array"}, "risk_score": {"type": "number"},
            }, "required": ["ok"]},
        }],
        "prompt": "", "system_prompt": "",
        "purpose": "Stage 5: final regression-impact decision.",
    },
}

# Per-product workflow order matches the directory iteration / super-agent runtime.
PRODUCT_WORKFLOW: dict[str, list[str]] = {
    "accessibility": ["aria_snapshot_agent", "a11y_analyzer_agent", "a11y_reporter_agent"],
    "reqdsgn": [
        "requirements_generator_agent",
        "design_generator_agent",
        "testcase_generator_agent",
        "automation_generator_agent",
    ],
    "prregression": [
        "pr_diff_analyzer_agent",
        "code_graph_builder_agent",
        "feature_graph_builder_agent",
        "test_bank_builder_agent",
        "regression_selector_agent",
    ],
}


# ----------------------------------------------------------------------------
# Recursively scrub stale 3rd-party tokens inherited from the canonical
# sub-agent template (customer-support / s2s_ivr / voice). We only retag
# values: every key is preserved (per the "no fields dropped" preference).
# ----------------------------------------------------------------------------

_STALE_TOKEN_MAP = {
    "Standard customer support use case with appropriate guardrails":
        "Standard PHTN.AI pipeline use case with appropriate guardrails",
    "customer-support-memory": "phtnai-pipeline-memory",
    "customer-support-agent-001": "phtnai-agent-001",
    "customer-support-agent": "phtnai-agent",
    "customer_support": "phtnai_pipeline",
    "customer-support": "phtnai-pipeline",
    "Customer support": "PHTN.AI pipeline",
    "Customer Support": "PHTN.AI pipeline",
    "customer support": "PHTN.AI pipeline",
    "ai-agents/customer-support": "ai-agents/phtnai",
    "s2s_ivr_turn": "phtnai_pipeline_turn",
    "s2s_ivr": "phtnai_pipeline",
    "ivr_voice_agent": "phtnai_pipeline_agent",
    "${POSTGRES_DB:-s2s_ivr}": "${POSTGRES_DB:-phtnai}",
    # ownership / deployment metadata inherited from the canonical template
    "team_voice_agents": "team_phtnai",
    "s2s-intent-agent-001": "phtnai-sub-agent-001",
    "s2s-intent-agent": "phtnai-sub-agent",
    "s2s_intent_confidence": "phtnai_pipeline_confidence",
    "s2s_intent": "phtnai_pipeline",
    # template tool/namespace residue (inherited from the canonical Bitbucket template)
    "s2s-agents/intent": "phtnai-agents/pipeline",
    "s2s-agents": "phtnai-agents",
    "Initial deployment of S2S intent classification agent":
        "Initial deployment of PHTN.AI sub-agent",
    "S2S intent classification": "PHTN.AI orchestration",
    "S2S intent": "PHTN.AI orchestration",
    "voice-operator": "phtnai-operator",
    "voice operator": "PHTN.AI operator",
    "Voice Operator": "PHTN.AI Operator",
    # legacy template tool names (rebranded; tool-object pass rewrites names+descriptions)
    "search_knowledge_base": "phtnai_query_context",
    "create_support_ticket": "phtnai_emit_event",
    "lookup_customer": "phtnai_lookup_subject",
}


# Tool objects inherited from the canonical sub-agent template. We rename
# + rebrand them so the (preserved) tool array describes PHTN.AI-shaped helpers
# instead of customer-support helpers. Parameter schemas are kept verbatim
# (no fields dropped); only `name`, `description`, `category` are rewritten.
_TOOL_REBRAND = {
    "search_knowledge_base": {
        "name": "phtnai_query_context",
        "description": "Query the PHTN.AI shared context store for prior-art documents and orchestration state related to the current run.",
        "category": "phtnai_context",
    },
    "create_support_ticket": {
        "name": "phtnai_emit_event",
        "description": "Emit a structured event back to the PHTN.AI super-agent / BFF event stream for downstream consumers and audit history.",
        "category": "phtnai_event",
    },
    "lookup_customer": {
        "name": "phtnai_lookup_subject",
        "description": "Resolve a PHTN.AI subject (user, run, repository, artifact) by id and return its canonical metadata.",
        "category": "phtnai_directory",
    },
}


def rebrand_tools_inplace(obj):
    """Walk the tree and rebrand any tool object whose `name` matches a known
    legacy template tool. Operates in place on dict/list nodes; preserves every
    other key on each tool object."""
    if isinstance(obj, dict):
        nm = obj.get("name")
        if isinstance(nm, str) and nm in _TOOL_REBRAND:
            for k, v in _TOOL_REBRAND[nm].items():
                obj[k] = v
        for v in obj.values():
            rebrand_tools_inplace(v)
    elif isinstance(obj, list):
        for v in obj:
            rebrand_tools_inplace(v)


# product.title() yields "Reqdsgn" / "Prregression" which read poorly in
# user-facing description / readme strings. Use canonical labels instead.
_PRODUCT_LABELS = {
    "accessibility": "Accessibility",
    "reqdsgn": "Req→Design→Test",
    "prregression": "PR Regression",
}


# classification_config is an IVR intent-router config; none of our agents do
# intent routing — clear its content but preserve the key (no fields dropped).
_NEUTRAL_CLASSIFICATION_CONFIG = {
    "enabled": False,
    "purpose": "Reserved. None of the PHTN.AI sub-agents perform intent classification today; the prompt + intents inherited from the canonical template have been cleared so they cannot leak into runtime calls.",
    "llm_system_prompt": "",
    "intents": [],
    "model": "",
    "fallback_intent": "",
    "confidence_threshold": 0.0,
}


def scrub_stale_tokens(obj):
    """Walk a JSON-ish tree replacing stale template tokens in string leaves."""
    if isinstance(obj, dict):
        return {k: scrub_stale_tokens(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub_stale_tokens(v) for v in obj]
    if isinstance(obj, str):
        s = obj
        for needle, repl in _STALE_TOKEN_MAP.items():
            if needle in s:
                s = s.replace(needle, repl)
        return s
    return obj


# ----------------------------------------------------------------------------
# Mutate a single PHTN-AGENT.json in place (preserves every other key).
# ----------------------------------------------------------------------------

def rewrite_agent_brain(product: str, slug: str, manifest_path: Path) -> str:
    spec = AGENTS_SPEC[(product, slug)]
    m = json.loads(manifest_path.read_text())
    pinfo = PRODUCTS[product]

    network = m.get("network") or {}
    endpoint = network.get("endpoint") or ""
    port = network.get("port")

    # --- descriptive fields ---
    m["name"] = spec["name"]
    m["description"] = spec["description"]
    m["category"] = pinfo["category"]
    m["tags"] = list(spec["tags"])
    m["domain"] = pinfo["domain"]

    # owner: was customer-success-team boilerplate
    m["owner"] = f"phtnai-{product}-team"

    # metadata: keep existing keys, add/overwrite truthful ones, replace stale labels
    meta = dict(m.get("metadata") or {})
    meta["product"] = product
    meta["purpose"] = spec.get("purpose", spec["description"])
    meta["pipeline_stage"] = PRODUCT_WORKFLOW[product].index(slug) + 1 if slug in PRODUCT_WORKFLOW[product] else None
    meta["uses_llm"] = bool(spec.get("llm_model"))
    if spec.get("llm_model"):
        meta["llm_model"] = spec["llm_model"]
    meta["labels"] = {"team": f"phtnai-{product}", "cost-center": f"PHTNAI-{product.upper()}"}
    m["metadata"] = meta

    # content_types: text & markdown for everything; LLM agents also json
    m["content_types_config"] = {
        "input": ["application/json"],
        "output": ["application/json", "text/markdown" if "md" in json.dumps(spec["skills"]) else "application/json"],
    }

    # model_config + prompt_config — only LLM agents get a real model
    if spec.get("llm_model"):
        m["model_config"] = {
            "provider": "openai",
            "model": spec["llm_model"],
            "temperature": 0.2,
            "max_output_tokens": 4096,
            "credential_env": "OPENAI_API_KEY",
        }
        m["prompt_config"] = {
            "system_prompt": spec["system_prompt"],
            "user_prompt_template": spec["prompt"],
            "version": "1",
        }
    else:
        m["model_config"] = {"provider": "none", "deterministic": True}
        m["prompt_config"] = {"system_prompt": "", "user_prompt_template": "", "version": "1"}

    # skills: replace customer-service boilerplate with truthful skills
    m["skills"] = [{
        "skill_id": s["skill_id"],
        "name": s["name"],
        "description": s.get("description", s["name"]),
        "input_schema": s["input_schema"],
        "output_schema": s["output_schema"],
        "owner_agent_id": m.get("agent_id"),
    } for s in spec["skills"]]

    # capabilities: list of skill_ids each agent exposes
    m["capabilities"] = [s["skill_id"] for s in spec["skills"]]

    # voice_config: cleared (none of our agents are voice)
    m["voice_config"] = {"enabled": False}

    # a2a_protocol agent_card hygiene
    a2a = dict(m.get("a2a_protocol") or {})
    card = dict(a2a.get("agent_card") or {})
    card.update({
        "name": spec["name"],
        "description": spec["description"],
        "url": endpoint,
        "skills": [s["skill_id"] for s in spec["skills"]],
        "tags": list(spec["tags"]),
    })
    a2a["agent_card"] = card
    a2a.setdefault("protocol_version", "a2a/1.0")
    m["a2a_protocol"] = a2a

    # health_check endpoint
    hc = dict(m.get("health_check") or {})
    hc["endpoint"] = "/healthz"
    hc.setdefault("interval_seconds", 10)
    m["health_check"] = hc

    # lifecycle.maturity hint
    lc = dict(m.get("lifecycle") or {})
    lc["maturity"] = "alpha" if "stub" in spec["tags"] else "beta"
    m["lifecycle"] = lc

    # network preserved verbatim
    m["network"] = network

    # classification_config inherited from the canonical template is a full IVR
    # intent classifier prompt + intent list. None of our agents do intent
    # routing — replace its CONTENT with a neutral disabled block (key preserved).
    if "classification_config" in m:
        m["classification_config"] = dict(_NEUTRAL_CLASSIFICATION_CONFIG)

    # entity_extraction_config.intent_enrichment inherits an IVR intent map
    # (card_lock, refund_request, dispute_charge, ...). Clear its content but
    # preserve the parent key so downstream consumers can detect it's disabled.
    if "entity_extraction_config" in m and isinstance(m["entity_extraction_config"], dict):
        eec = dict(m["entity_extraction_config"])
        if "intent_enrichment" in eec:
            eec["intent_enrichment"] = {}
        if "text_capture_intents" in eec:
            eec["text_capture_intents"] = []
        m["entity_extraction_config"] = eec

    # test_config.scenarios inherits IVR voice-call test cases. Replace with a
    # single neutral smoke entry that names this agent (key preserved).
    if "test_config" in m and isinstance(m["test_config"], dict):
        tc = dict(m["test_config"])
        tc["scenarios"] = [{
            "id": f"{slug}-smoke-001",
            "name": f"{slug} smoke",
            "description": (
                f"Smoke test: invoke {slug} via JSON-RPC at its network.endpoint "
                f"and assert handler returns ok=true with the documented "
                f"output schema."
            ),
            "category": "smoke",
            "target_url": None,
            "steps": [{"action": "POST /rpc", "expected": "ok=true"}],
            "tags": ["smoke", product, slug],
            "priority": "P1",
        }]
        m["test_config"] = tc

    # Scrub inherited 3rd-party tokens (customer-support / s2s_ivr) from every
    # canonical section we preserve verbatim (memory_config, security,
    # deployment_metadata, evaluation, etc.). Keys are NOT dropped.
    rebrand_tools_inplace(m)
    m = scrub_stale_tokens(m)

    manifest_path.write_text(json.dumps(m, indent=2) + "\n")
    return f"{product}/{slug}  port={port}  llm={spec.get('llm_model') or '-'}"


# ----------------------------------------------------------------------------
# Mutate a per-product PHTN-SCHEMA.json (preserves every other key).
# ----------------------------------------------------------------------------

def _sub_agent_block(product: str, slug: str, seq: int, deps: list[str]) -> dict:
    spec = AGENTS_SPEC[(product, slug)]
    manifest = json.loads(_agent_manifest_path(product, slug).read_text())
    network = manifest.get("network") or {}
    port = network.get("port")
    endpoint = network.get("endpoint") or f"http://localhost:{port}"
    input_schema = spec["skills"][0]["input_schema"]
    output_schema = spec["skills"][0]["output_schema"]
    return {
        "id": f"agent-{slug.replace('_', '-')}-001",
        "instanceId": f"inst-{slug}-prod-001",
        "phtnAgentId": f"c1b|phtnai|{PRODUCTS[product]['domain']}|team_phtnai|proj_{product}|{slug}",
        "name": slug,
        "description": spec["description"],
        "type": "GENERATOR" if spec.get("llm_model") else "PROCESSOR",
        "role": spec["name"],
        "platform": "CUSTOM",
        "capabilities": [{
            "id": s["skill_id"].upper().replace(".", "_"),
            "name": s["name"],
            "description": s.get("description", s["name"]),
            "skills": [s["skill_id"]],
        } for s in spec["skills"]],
        "invokedCapability": {
            "capabilityId": spec["skills"][0]["skill_id"].upper().replace(".", "_"),
            "skillId": spec["skills"][0]["skill_id"],
        },
        "endpoint": {
            "type": "REST_API",
            "url": endpoint,
            "method": "POST",
            "path": "/rpc",
            "headers": {"Content-Type": "application/json"},
            "timeout": 300000,
        },
        "authentication": {"type": "NONE"},
        "inputSchema": {
            "contentType": "JSON_OBJECT",
            "mimeType": "application/json",
            "encoding": "utf-8",
            "schema": input_schema,
            "validation": {"enabled": True, "warnOnMismatch": True},
        },
        "outputSchema": {
            "contentType": "JSON_OBJECT",
            "mimeType": "application/json",
            "schema": output_schema,
            "validation": {"enabled": True, "warnOnMismatch": True},
        },
        "configuration": {
            "priority": "critical" if seq == 1 else "high",
            "degradationTier": 1,
            "sequenceOrder": seq,
            "aiEnablers": ["OpenAI"] if spec.get("llm_model") else ["Deterministic"],
        },
        "healthCheck": {"enabled": True, "endpoint": "/healthz", "intervalSeconds": 10},
        "dependencies": [f"agent-{d.replace('_', '-')}-001" for d in deps],
        "tags": {
            "phase": spec["tags"][0] if spec["tags"] else product,
            "type": "llm" if spec.get("llm_model") else "deterministic",
            "agent_number": str(seq),
        },
    }


def rewrite_schema(product: str, path: Path) -> str:
    d = json.loads(path.read_text())
    order = PRODUCT_WORKFLOW[product]

    # orchestrationMetadata
    om = dict(d.get("orchestrationMetadata") or {})
    om["name"] = f"PHTN.AI {_PRODUCT_LABELS.get(product, product.title())} Orchestrator"
    om["description"] = PRODUCTS[product]["description"]
    om["domainId"] = PRODUCTS[product]["domain"]
    om["tags"] = sorted({t for slug in order for t in AGENTS_SPEC[(product, slug)]["tags"]} | {product, "phtnai"})
    om.setdefault("tenantId", "phtnai")
    om.setdefault("teamId", "team_phtnai")
    d["orchestrationMetadata"] = om

    # subAgents
    d["subAgents"] = [
        _sub_agent_block(product, slug, idx + 1, order[:idx])
        for idx, slug in enumerate(order)
    ]

    # superAgent.subAgents count + description (preserve other keys)
    sa = dict(d.get("superAgent") or {})
    sa["name"] = f"{product}_orchestrator"
    sa["description"] = f"{PRODUCTS[product]['description']} Orchestrates {len(order)} sub-agents sequentially."
    cfg = dict(sa.get("configuration") or {})
    cfg["maxConcurrentSubAgents"] = len(order)
    sa["configuration"] = cfg
    d["superAgent"] = sa

    # workflow
    wf = dict(d.get("workflow") or {})
    wf["id"] = f"{product}-workflow-001"
    wf["name"] = om["name"]
    wf["description"] = om["description"]
    wf["entryPoint"] = order[0]
    wf["exitPoint"] = order[-1]
    wf["nodes"] = [{
        "id": slug,
        "agent_id": slug,
        "name": slug,
        "type": "AGENT_CALL",
        "agentRef": f"agent-{slug.replace('_', '-')}-001",
        "sequenceOrder": idx + 1,
    } for idx, slug in enumerate(order)]
    wf["edges"] = [{
        "from": order[i], "to": order[i + 1], "type": "SEQUENTIAL",
    } for i in range(len(order) - 1)]
    # globalState: clear the inherited s2s_ivr_turn workflow_type
    gs = dict(wf.get("globalState") or {})
    gs["workflow_start_time"] = "${timestamp}"
    gs["execution_id"] = "${uuid}"
    gs["tenant_id"] = "phtnai"
    gs["workflow_type"] = f"{product}_pipeline"
    gs["product"] = product
    wf["globalState"] = gs
    d["workflow"] = wf

    # voicePipeline: cleared (no product is voice)
    d["voicePipeline"] = {"enabled": False}

    # channelConfig.ivr inherited from the canonical template ships a full IVR
    # intent classifier prompt + greetings. Clear its content (key preserved).
    cc = dict(d.get("channelConfig") or {})
    if "ivr" in cc:
        cc["ivr"] = {
            "enabled": False,
            "purpose": "Reserved. PHTN.AI products do not operate as IVR/voice channels; inherited IVR prompts, intents, greetings and FSM content have been cleared.",
        }
    d["channelConfig"] = cc

    # chatInterface inherited from the canonical template ships an IVR
    # intent-classifier system prompt + help content + intent list. None of our
    # products are chat interfaces. Replace its CONTENT (key preserved).
    d["chatInterface"] = {
        "enabled": False,
        "purpose": f"Reserved. The PHTN.AI {_PRODUCT_LABELS.get(product, product.title())} product runs as a server-side pipeline (BFF + super-agent + sub-agents over JSON-RPC). The end-user surface lives in artifacts/web; this schema block is not used at runtime. Inherited IVR chat prompts and help content have been cleared.",
    }

    # testScenarios inherited from the canonical template are IVR voice test
    # cases (account_lookup / billing_inquiry / etc.). Replace with a single
    # PHTN.AI-relevant smoke entry that names the actual pipeline.
    d["testScenarios"] = [{
        "id": f"{product}-smoke-001",
        "name": f"{product} pipeline smoke",
        "description": f"Smoke test for the PHTN.AI {_PRODUCT_LABELS.get(product, product)} pipeline orchestrated by the super-agent over {len(order)} sub-agents.",
        "type": "SMOKE",
        "trigger": {"kind": "manual", "source": "scripts/src/rewrite_brains_and_schemas.py"},
        "expectedOutcome": "All sub-agents in the workflow.nodes list complete with ok=true and the super-agent emits run_completed.",
    }]

    # metadata.documentation.readme inherits the upstream S2S IVR README; reset
    # it (key preserved).
    if "metadata" in d and isinstance(d.get("metadata"), dict) and "documentation" in d["metadata"]:
        doc = dict(d["metadata"].get("documentation") or {})
        doc["readme"] = (
            f"# PHTN.AI {_PRODUCT_LABELS.get(product, product.title())} Orchestration\n\n"
            f"{PRODUCTS[product]['description']} The workflow.nodes block above "
            f"is the single source of truth for execution order; the super-agent "
            f"JSON-RPCs each sub-agent at its network.endpoint and streams events "
            f"to the BFF."
        )
        d["metadata"]["documentation"] = doc

    # metadata
    md = dict(d.get("metadata") or {})
    md["product"] = product
    md["agent_count"] = len(order)
    md["last_curated_by"] = "scripts/src/rewrite_brains_and_schemas.py"
    d["metadata"] = md

    # Scrub the same inherited 3rd-party tokens from canonical sections of the
    # schema (e.g. database name "s2s_ivr", domain "s2s_ivr"). Keys preserved.
    rebrand_tools_inplace(d)
    d = scrub_stale_tokens(d)

    path.write_text(json.dumps(d, indent=2) + "\n")
    return f"{product}: subAgents={len(order)} nodes={len(wf['nodes'])} edges={len(wf['edges'])}"


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------

def main() -> int:
    print("== rewriting sub-agent brains ==")
    for (product, slug), _ in AGENTS_SPEC.items():
        mp = _agent_manifest_path(product, slug)
        if not mp.exists():
            print(f"  SKIP missing manifest: {mp}")
            continue
        print(f"  {rewrite_agent_brain(product, slug, mp)}")

    print("\n== rewriting per-product PHTN-SCHEMA.json ==")
    for product in PRODUCT_WORKFLOW:
        sp = _product_schema_path(product)
        if not sp.exists():
            print(f"  SKIP missing schema: {sp}")
            continue
        print(f"  {rewrite_schema(product, sp)}")

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
