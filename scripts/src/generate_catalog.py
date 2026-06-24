"""Generate PHTN-SCHEMA + PHTN-AGENT manifests for all 3 products by
templating from the s2s reference catalog. Preserves every field of the
schema verbatim (per project requirement: "can't miss a single key value")
and only swaps identifiers / endpoints / capabilities."""
from __future__ import annotations
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# New framework layout: super-agent and sub-agents both live under /agents/.
# Per-product layout: each product owns its own super-agent + sub-agents.
AGENTS_OUT = ROOT / "agents"
# Reference templates live alongside the shared super-agent runtime as
# read-only canonical assets (preserved from the central super-agent dir).
CANONICAL_ROOT = ROOT / "lib" / "super_agent_runtime" / "canonical"
S2S_SCHEMA = CANONICAL_ROOT / "templates" / "PHTNAI_ORCHESTRATION_SCHEMA_v20.json"
S2S_AGENT  = CANONICAL_ROOT / "templates" / "sub-agent" / "PHTN-AGENT-SCHEMA_v10.json"


def _schema_out(product: str) -> Path:
    return AGENTS_OUT / product / "super-agent" / "phtnai" / "PHTN-SCHEMA.json"


def _agent_out(product: str, agent_slug: str) -> Path:
    return AGENTS_OUT / product / "sub-agents" / agent_slug / "phtnai" / "PHTN-AGENT.json"

# ---------------------------------------------------------------------------
# Product specs.  Each sub-agent gets a unique localhost port; production uses
# K8s services so the host-part will be rewritten by the helm chart values.
# ---------------------------------------------------------------------------
PRODUCTS = {
    "accessibility": {
        "tenant": "phtnai",
        "domain_id": "domain_a11y",
        "team_id": "team_accessibility",
        "workflow_id": "accessibility-a11y-workflow-001",
        "name": "Accessibility Compliance Orchestrator",
        "description": "Crawls a target URL, captures the ARIA snapshot via Playwright (PwAria), runs WCAG 2.2 analysis with Gemini/Groq, and produces an executive accessibility report.",
        "super_port": 7100,
        "tags": ["accessibility", "wcag", "aria", "playwright", "a11y"],
        "sub_agents": [
            {
                "name": "aria_snapshot_agent",
                "role": "ARIA Tree Capture",
                "description": "Loads a URL in headless Chromium (Playwright) and serialises the ARIA accessibility tree exactly like PwAria.",
                "type": "RETRIEVER",
                "port": 7101,
                "capabilities": [{
                    "id": "ARIA_SNAPSHOT",
                    "name": "ARIA Snapshot Capture",
                    "description": "Capture the full ARIA accessibility tree for a URL",
                    "skills": ["aria.snapshot", "aria.screenshot", "aria.diagnostics"],
                }],
                "tags": {"phase": "capture", "type": "playwright", "agent_number": "1"},
            },
            {
                "name": "a11y_analyzer_agent",
                "role": "WCAG 2.2 Analysis",
                "description": "Analyses an ARIA snapshot for WCAG 2.2 violations using Gemini / Groq.",
                "type": "ANALYZER",
                "port": 7102,
                "capabilities": [{
                    "id": "WCAG_ANALYSIS",
                    "name": "WCAG 2.2 Analysis",
                    "description": "Classify ARIA-tree issues into WCAG 2.2 success-criteria findings",
                    "skills": ["wcag.analyze", "wcag.score", "wcag.recommend"],
                }],
                "tags": {"phase": "analysis", "type": "llm", "agent_number": "2"},
            },
            {
                "name": "a11y_reporter_agent",
                "role": "Accessibility Report Builder",
                "description": "Aggregates findings into an executive-ready accessibility report (HTML + JSON).",
                "type": "TRANSFORMER",
                "port": 7103,
                "capabilities": [{
                    "id": "A11Y_REPORT",
                    "name": "Accessibility Report",
                    "description": "Build a multi-section accessibility report",
                    "skills": ["report.build", "report.export", "report.summarize"],
                }],
                "tags": {"phase": "report", "type": "aggregation", "agent_number": "3"},
            },
        ],
    },
    "reqdsgn": {
        "tenant": "phtnai",
        "domain_id": "domain_reqdsgn",
        "team_id": "team_specs",
        "workflow_id": "reqdsgn-spec-workflow-001",
        "name": "Requirements / Design / TestCases Orchestrator",
        "description": "Walks a target codebase (e.g. the DSP sample monorepo), inventories its structure, then produces DutchSpec-style requirements.md, design.md and tasks.md with traceable test cases and gap analysis.",
        "super_port": 7200,
        "tags": ["spec", "requirements", "design", "testcases", "llm"],
        "sub_agents": [
            {"name": "code_scanner_agent",          "role": "Code Inventory",            "description": "Scans a target repo and produces a structural inventory (modules, routes, schemas, tests).", "type": "RETRIEVER",   "port": 7201,
                "capabilities": [{"id": "CODE_SCAN",       "name": "Code Scanner",         "description": "Inventory a repository",                       "skills": ["code.scan", "code.summarize", "code.classify"]}],
                "tags": {"phase": "scan",        "type": "static",     "agent_number": "1"}},
            {"name": "requirements_generator_agent","role": "Requirements Synthesis",    "description": "Produces a DutchSpec-style requirements.md from the code inventory.",                          "type": "GENERATOR",  "port": 7202,
                "capabilities": [{"id": "REQS_GEN",       "name": "Requirements Generator","description": "Emit requirements.md",                          "skills": ["reqs.generate", "reqs.refine", "reqs.trace"]}],
                "tags": {"phase": "requirements","type": "llm",        "agent_number": "2"}},
            {"name": "design_generator_agent",      "role": "Design Doc Synthesis",      "description": "Produces design.md from requirements + code inventory.",                                        "type": "GENERATOR",  "port": 7203,
                "capabilities": [{"id": "DESIGN_GEN",     "name": "Design Generator",     "description": "Emit design.md",                                "skills": ["design.generate", "design.diagram", "design.refine"]}],
                "tags": {"phase": "design",      "type": "llm",        "agent_number": "3"}},
            {"name": "testcase_generator_agent",    "role": "Test-case Synthesis",       "description": "Produces tasks.md / test-cases from design + requirements.",                                    "type": "GENERATOR",  "port": 7204,
                "capabilities": [{"id": "TC_GEN",         "name": "TestCase Generator",   "description": "Emit test cases",                               "skills": ["tc.generate", "tc.trace", "tc.classify"]}],
                "tags": {"phase": "testcases",   "type": "llm",        "agent_number": "4"}},
            {"name": "gap_analyzer_agent",          "role": "Coverage & Gap Analysis",   "description": "Computes coverage and gap analysis across requirements / design / test cases.",                "type": "ANALYZER",   "port": 7205,
                "capabilities": [{"id": "GAP_ANALYSIS",   "name": "Gap Analyzer",         "description": "Coverage and gap analysis",                     "skills": ["gap.analyze", "gap.score", "gap.recommend"]}],
                "tags": {"phase": "gap",         "type": "analysis",   "agent_number": "5"}},
        ],
    },
    "prregression": {
        "tenant": "phtnai",
        "domain_id": "domain_pr_regression",
        "team_id": "team_regression",
        "workflow_id": "prregression-impact-workflow-001",
        "name": "PR Regression Impact Orchestrator",
        "description": "Builds code-graph, feature-graph and test-bank for a target repo, then computes impact of a pull-request diff and recommends the minimal regression test set.",
        "super_port": 7300,
        "tags": ["pr", "regression", "impact", "graph", "testing"],
        "sub_agents": [
            {"name": "code_graph_builder_agent",    "role": "Code-graph Builder",        "description": "Builds an AST/call-graph for the target repo.",                                                 "type": "RETRIEVER",  "port": 7301,
                "capabilities": [{"id": "CODE_GRAPH",     "name": "Code Graph Builder",   "description": "Build an AST call graph",                       "skills": ["graph.code.build", "graph.code.query"]}],
                "tags": {"phase": "graph",       "type": "static",     "agent_number": "1"}},
            {"name": "feature_graph_builder_agent", "role": "Feature-graph Builder",     "description": "Maps features (routes / use-cases) to code modules.",                                            "type": "RETRIEVER",  "port": 7302,
                "capabilities": [{"id": "FEATURE_GRAPH",  "name": "Feature Graph Builder","description": "Build feature-to-code map",                    "skills": ["graph.feature.build", "graph.feature.query"]}],
                "tags": {"phase": "graph",       "type": "mapping",    "agent_number": "2"}},
            {"name": "test_bank_builder_agent",     "role": "Test-bank Builder",         "description": "Indexes existing tests and maps them to features / code modules.",                              "type": "RETRIEVER",  "port": 7303,
                "capabilities": [{"id": "TEST_BANK",      "name": "Test Bank Builder",    "description": "Index tests and link to features/code",        "skills": ["tests.index", "tests.classify", "tests.query"]}],
                "tags": {"phase": "graph",       "type": "tests",      "agent_number": "3"}},
            {"name": "pr_diff_analyzer_agent",      "role": "PR Diff Analyzer",          "description": "Analyses a PR diff and emits the touched-symbol set.",                                           "type": "ANALYZER",   "port": 7304,
                "capabilities": [{"id": "PR_DIFF",        "name": "PR Diff Analyzer",     "description": "Compute touched symbols / files from a diff",  "skills": ["diff.parse", "diff.classify", "diff.impact"]}],
                "tags": {"phase": "impact",      "type": "diff",       "agent_number": "4"}},
            {"name": "regression_selector_agent",   "role": "Regression Selector",       "description": "Selects the minimal regression test set given the PR diff and the three graphs.",              "type": "TRANSFORMER","port": 7305,
                "capabilities": [{"id": "REG_SELECT",     "name": "Regression Selector",  "description": "Select minimal regression test set",            "skills": ["regression.select", "regression.rank", "regression.explain"]}],
                "tags": {"phase": "impact",      "type": "selection",  "agent_number": "5"}},
        ],
    },
}


def _load(path: Path) -> dict:
    with path.open() as f:
        return json.load(f)


def _dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def build_schema(product_id: str, spec: dict, schema_tpl: dict) -> dict:
    """Deep-copy s2s schema and overwrite product-specific fields."""
    s = copy.deepcopy(schema_tpl)
    s["workflowId"] = spec["workflow_id"]
    om = s["orchestrationMetadata"]
    om.update({
        "id": f"super-agent-{product_id}-001",
        "name": spec["name"],
        "description": spec["description"],
        "tags": spec["tags"] + ["multi-agent", "langgraph"],
        "tenantId": spec["tenant"],
        "domainId": spec["domain_id"],
        "teamId": spec["team_id"],
    })
    sa = s["superAgent"]
    sa.update({
        "id": f"super-agent-{product_id}-001",
        "instanceId": f"inst-super-{product_id}-prod-001",
        "phtnAgentId": f"c1b|{spec['tenant']}|{spec['domain_id']}|{spec['team_id']}|proj_{product_id}|{product_id}_super_agent",
        "name": f"{product_id}_orchestrator",
        "description": f"{spec['name']} super-agent orchestrating {len(spec['sub_agents'])} sub-agents with LangGraph FSM.",
    })
    sa["configuration"]["maxConcurrentSubAgents"] = len(spec["sub_agents"])
    sa["environment"]["OTEL_SERVICE_NAME"] = f"{product_id}-orchestrator"

    # Build sub-agents list from template's first sub-agent (intent) which has
    # every required field. Then mutate.
    tpl = copy.deepcopy(s["subAgents"][0])
    new_subs = []
    for i, sub in enumerate(spec["sub_agents"], 1):
        a = copy.deepcopy(tpl)
        a.update({
            "id": f"agent-{sub['name'].replace('_agent','').replace('_','-')}-001",
            "instanceId": f"inst-{sub['name']}-prod-001",
            "phtnAgentId": f"c1b|{spec['tenant']}|{spec['domain_id']}|{spec['team_id']}|proj_{product_id}|{sub['name']}",
            "name": sub["name"],
            "description": sub["description"],
            "type": sub["type"],
            "role": sub["role"],
            "capabilities": sub["capabilities"],
            "invokedCapability": {
                "capabilityId": sub["capabilities"][0]["id"],
                "skillId": sub["capabilities"][0]["skills"][0],
            },
            "tags": sub["tags"],
        })
        a["endpoint"]["url"] = f"http://localhost:{sub['port']}"
        a["configuration"]["sequenceOrder"] = i
        a["dependencies"] = (
            [f"agent-{spec['sub_agents'][i-2]['name'].replace('_agent','').replace('_','-')}-001"]
            if i > 1 else []
        )
        new_subs.append(a)
    s["subAgents"] = new_subs
    return s


def build_agent(product_id: str, spec: dict, sub: dict, agent_tpl: dict) -> dict:
    a = copy.deepcopy(agent_tpl)
    a["agent_id"] = f"{product_id}-{sub['name'].replace('_agent','')}-001"
    a["name"] = f"{spec['name']} :: {sub['role']}"
    a["description"] = sub["description"]
    a["owner"] = spec["team_id"]
    a["tenant"] = spec["tenant"]
    a["category"] = sub["type"]
    a["tags"] = [product_id] + list(sub["tags"].values()) + spec["tags"][:3]
    # Re-write top-level capabilities/skills so card generation reflects this agent
    a["capabilities"] = [
        {
            "id": cap["id"],
            "name": cap["name"],
            "description": cap["description"],
            "skills": [{"skill_id": s, "name": s, "description": f"Skill: {s}"} for s in cap["skills"]],
        }
        for cap in sub["capabilities"]
    ]
    a["skills"] = [
        {"skill_id": s, "name": s, "description": f"Skill: {s}", "config": {}}
        for cap in sub["capabilities"] for s in cap["skills"]
    ]
    # Preserve any other deep keys that templates may rely on (do NOT delete).
    return a


def main() -> None:
    schema_tpl = _load(S2S_SCHEMA)
    agent_tpl  = _load(S2S_AGENT)

    for pid, spec in PRODUCTS.items():
        schema = build_schema(pid, spec, schema_tpl)
        # Per-product orchestration schema → super-agent/phtnai/schemas/<pid>/
        _dump(_schema_out(pid), schema)
        for sub in spec["sub_agents"]:
            agent = build_agent(pid, spec, sub, agent_tpl)
            # Sub-agent manifest → agents/<pid>/<name>/phtnai/PHTN-AGENT.json
            _dump(_agent_out(pid, sub["name"]), agent)
        print(f"✓ {pid}: 1 super-schema + {len(spec['sub_agents'])} sub-agent manifests")


if __name__ == "__main__":
    main()
