"""regression_selector_agent — real impl.

Combines the upstream pr_diff (changed files), code_graph (reverse deps),
feature_graph (file → features), and test_bank (file → covering tests) to
select the minimal regression test set, then asks an LLM to produce a
human-readable rationale.
"""
from __future__ import annotations

from typing import Any

from llm import complete


async def handle_regression_select(method: str, params: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    changed = params.get("changed_files") or []
    code_graph = params.get("code_graph") or {}
    feature_graph = params.get("feature_graph") or {}
    test_bank = params.get("test_bank") or {}

    dependents: dict[str, list[str]] = code_graph.get("dependents", {})
    file_to_features: dict[str, list[str]] = feature_graph.get("file_to_features", {})
    covers_index: dict[str, list[str]] = test_bank.get("covers_index", {})

    # 1. Compute transitive impact set (changed files + their dependents, depth 2)
    impact: set[str] = set(changed)
    frontier = set(changed)
    for _ in range(2):
        next_frontier: set[str] = set()
        for f in frontier:
            for dep in dependents.get(f, []):
                if dep not in impact:
                    next_frontier.add(dep)
                    impact.add(dep)
        frontier = next_frontier
        if not frontier:
            break

    # 2. Map impact → affected features
    affected_features: dict[str, list[str]] = {}
    for f in impact:
        for fid in file_to_features.get(f, []):
            affected_features.setdefault(fid, []).append(f)

    # 3. Greedy set-cover: pick the minimum tests that cover all impacted files.
    test_to_covers: dict[str, set[str]] = {}
    for f in impact:
        for t in covers_index.get(f, []):
            test_to_covers.setdefault(t, set()).add(f)

    remaining: set[str] = {f for f in impact if covers_index.get(f)}
    selected_list: list[dict[str, Any]] = []
    while remaining:
        # Pick test that covers most still-uncovered impacted files
        best_t = max(test_to_covers, key=lambda t: len(test_to_covers[t] & remaining), default=None)
        if best_t is None or not (test_to_covers[best_t] & remaining):
            break
        newly = sorted(test_to_covers[best_t] & remaining)
        selected_list.append({
            "path": best_t,
            "covers": newly,
            "reasons": [f"covers {f}" for f in newly],
        })
        remaining -= test_to_covers[best_t]
        del test_to_covers[best_t]

    # 4. LLM rationale / report
    report_input = (
        f"Changed files ({len(changed)}): {changed[:20]}\n"
        f"Impact set ({len(impact)} files, BFS depth 2): {sorted(impact)[:30]}\n"
        f"Affected features ({len(affected_features)}): {list(affected_features.keys())}\n"
        f"Selected tests ({len(selected_list)}): {[t['path'] for t in selected_list[:25]]}\n"
    )
    summary = await complete(
        system=(
            "You are a release-engineering expert. Given a PR's impact set, affected features, "
            "and selected regression tests, produce a markdown report with: (1) Executive summary "
            "(2-3 sentences), (2) Risk rating (LOW/MEDIUM/HIGH) with justification, (3) Selected "
            "tests with one-line rationale each, (4) Coverage gaps (impacted files with no "
            "covering test). Be terse and useful for a reviewer."
        ),
        user=report_input,
        max_tokens=1500,
    )

    # Coverage gaps
    uncovered = [f for f in impact if not covers_index.get(f)]

    return {
        "ok": True,
        "agent": "regression_selector_agent",
        "impact": {
            "changed": sorted(changed),
            "transitive": sorted(impact),
            "transitive_count": len(impact),
        },
        "affected_features": affected_features,
        "selected_tests": selected_list,
        "uncovered_impact": uncovered,
        "report_md": summary.get("text", ""),
        "llm_ok": bool(summary.get("ok")),
        "llm_error": summary.get("error"),
        "model": summary.get("model"),
        "usage": summary.get("usage"),
    }
