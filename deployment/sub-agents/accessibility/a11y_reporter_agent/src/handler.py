"""Accessibility reporter — formats the snapshot + findings into a rich report.

Ports every PwAria formatting helper that touches the rendered output:

  - ``expand_indentation``           (PwAria: expandIndentation)
  - ``wrap_long_line_fixed``         (PwAria: wrapLongLineFixed)
  - ``insert_root_spacing``          (PwAria: insertRootSpacing)
  - ``highlight_snapshot_line``      (PwAria: highlightSnapshotLine — plain-text mode)
  - ``normalize_analysis_report``    (PwAria: normalizeAnalysisReport — strips stray fences)
  - ``wrap_report_for_terminal``     (PwAria: wrapReportForTerminal)
  - ``format_readable_output``       (PwAria: formatReadableOutput — banner + tree + footer)
  - ``format_compact_snapshot``      (PwAria: formatCompactSnapshot — slim variant)
  - ``format_snapshot_before_report``(PwAria: formatSnapshotBeforeReport — tree above report)

The result is a single ``report_md`` Markdown document plus the constituent text
blocks so the BFF can serve them individually (header, snapshot tree, findings).
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Locate lib/agent_shared for the shared LLM helper. Works both in the live
# Replit tree (agents/<product>/sub-agents/<agent>/src/handler.py) and in the
# generated deployment bundle where shared/ sits next to src/.
_HERE = Path(__file__).resolve()
_lib_candidates: list[Path] = [
    _HERE.parents[1],  # deployment bundle: agent_dir/src/handler.py → agent_dir/shared/
]
try:
    # Dev tree only: agents/<product>/sub-agents/<agent>/src/handler.py
    # parents[5] == repo root; guarded because in branch-root layout depth is ≤ 3.
    _lib_candidates.insert(0, _HERE.parents[5] / "lib")
except IndexError:
    pass
for _p in _lib_candidates:
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
try:
    from agent_shared.llm import complete as _llm_complete
except Exception:  # noqa: BLE001
    try:
        from shared.llm import complete as _llm_complete  # type: ignore
    except Exception:  # noqa: BLE001
        _llm_complete = None  # type: ignore

DEFAULT_REPORT_WIDTH = 100


# ---- PwAria formatting helpers (Python ports) ------------------------------
def expand_indentation(line: str) -> str:
    m = re.match(r"^( *)(.*)$", line)
    if not m:
        return line
    sp, rest = m.group(1), m.group(2)
    if len(sp) % 2 != 0:
        return line
    levels = len(sp) // 2
    return ("    " * levels) + rest


def wrap_long_line_fixed(line: str, max_width: int) -> list[str]:
    if len(line) <= max_width:
        return [line]
    lead_m = re.match(r"^ *", line)
    lead = lead_m.group(0) if lead_m else ""
    rest = line[len(lead):]
    first_room = max_width - len(lead)
    if first_room < 24:
        return [line]

    out: list[str] = []
    prefix = lead
    remaining = rest
    room = first_room
    while len(remaining) > room:
        cut = remaining.rfind(" ", 0, room)
        if cut <= 0:
            cut = room
        out.append(prefix + remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
        hang = lead + "      "
        prefix = hang
        room = max_width - len(hang)
        if room < 24:
            out.append(prefix + remaining)
            return out
    out.append(prefix + remaining)
    return out


def insert_root_spacing(lines: list[str]) -> list[str]:
    out: list[str] = []
    n = len(lines)
    for i, line in enumerate(lines):
        out.append(line)
        nxt = lines[i + 1] if i + 1 < n else None
        if nxt is not None and re.match(r"^-\s", line) and re.match(r"^-\s", nxt):
            out.append("")
    return out


def highlight_snapshot_line(line: str, use_color: bool = False) -> str:
    # Plain text mode (HTTP transport — no ANSI to a browser).
    # Kept as a no-op pass so the call sites stay aligned with the source.
    return line


def normalize_analysis_report(raw: str) -> str:
    s = (raw or "").replace("\r\n", "\n").strip()
    s = re.sub(r"^```(?:markdown|md|text)?\s*\n", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\n```[ \t]*$", "", s, flags=re.IGNORECASE)
    return s.strip()


def wrap_report_for_terminal(text: str, max_width: int) -> str:
    out: list[str] = []
    for line in text.split("\n"):
        out.extend(wrap_long_line_fixed(line, max_width))
    return "\n".join(out)


def _format_duration(ms: float) -> str:
    if ms >= 1000:
        return f"{ms / 1000:.2f}s"
    return f"{int(round(ms))}ms"


def format_readable_output(url: str, snapshot_text: str, elapsed_ms: float, max_width: int = 100) -> str:
    """PwAria formatReadableOutput — banner / formatted tree / footer (no ANSI)."""
    raw_lines = snapshot_text.replace("\r\n", "\n").rstrip().split("\n")
    lines = [expand_indentation(ln) for ln in raw_lines]
    lines = insert_root_spacing(lines)
    wrapped: list[str] = []
    for ln in lines:
        if ln == "":
            wrapped.append("")
        else:
            wrapped.extend(wrap_long_line_fixed(ln, max_width))
    body = "\n".join(highlight_snapshot_line(l, False) for l in wrapped)
    count = len(raw_lines)
    rule = "─" * min(max_width, 72)
    header = f"{rule}\nARIA snapshot  {url}\n{rule}\n\n"
    footer = f"\n{rule}\n{count} tree row(s)\naria-snapshot took {_format_duration(elapsed_ms)}\n"
    return f"{header}{body}\n{footer}"


def format_compact_snapshot(url: str, snapshot_text: str, elapsed_ms: float, max_width: int = 100) -> str:
    """PwAria formatCompactSnapshot — slim URL + tree + one-line stats."""
    raw_lines = snapshot_text.replace("\r\n", "\n").rstrip().split("\n")
    lines = [expand_indentation(ln) for ln in raw_lines]
    lines = insert_root_spacing(lines)
    tree = "\n".join(lines)
    wrapped = wrap_report_for_terminal(tree, max_width)
    stat = f"# {len(raw_lines)} rows · {_format_duration(elapsed_ms)}"
    return f"{url}\n\n{wrapped}\n\n{stat}\n"


def format_snapshot_before_report(url: str, snapshot_text: str, max_width: int = 100) -> str:
    """PwAria formatSnapshotBeforeReport — tree block to place above LLM findings."""
    raw_lines = snapshot_text.replace("\r\n", "\n").rstrip().split("\n")
    lines = [expand_indentation(ln) for ln in raw_lines]
    tree = "\n".join(insert_root_spacing(lines))
    wrapped = wrap_report_for_terminal(tree, max_width)
    return f"{url}\n\n{wrapped}\n\n---\n\n"


# ---- Handler ---------------------------------------------------------------
def _findings_section(findings: list[dict[str, Any]]) -> str:
    if not findings:
        return "_No findings emitted._"
    out: list[str] = []
    for i, f in enumerate(findings, 1):
        sev = f.get("severity", "Info")
        where = f.get("where", "")
        problem = f.get("problem", "")
        fix = f.get("fix", "")
        out.append(f"{i}) [{sev}] {where} — {problem} — {fix}")
    return "\n".join(out)


async def _executive_summary(
    base_url: str, audit_pages: list[dict[str, Any]], overall: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    """Use the shared LLM client to write a 5-7 sentence exec summary in plain
    English. Returns ('', {}) if no LLM is configured or the call fails — the
    deterministic report still ships."""
    if _llm_complete is None:
        return "", {"ok": False, "reason": "llm helper not importable"}
    # Compact the data for the prompt: top 6 problem rules with counts.
    rule_counts: dict[str, int] = {}
    page_issue_counts: list[tuple[str, int]] = []
    for p in audit_pages:
        page_issue_counts.append((p.get("url", ""), len(p.get("findings", []))))
        for f in p.get("findings", []):
            key = f.get("problem", "(unknown)")[:80]
            rule_counts[key] = rule_counts.get(key, 0) + 1
    top_rules = sorted(rule_counts.items(), key=lambda kv: -kv[1])[:6]
    worst_pages = sorted(page_issue_counts, key=lambda kv: -kv[1])[:3]
    facts = {
        "site": base_url,
        "pages_audited": overall.get("pages_count", len(audit_pages)),
        "avg_score": overall.get("avg_score", 0),
        "wcag_conformance_pct": overall.get("wcag", {}),
        "findings_total": overall.get("findings_total", 0),
        "by_severity": overall.get("by_severity", {}),
        "top_rule_violations": [{"problem": p, "count": c} for p, c in top_rules],
        "worst_pages": [{"url": u, "findings": c} for u, c in worst_pages],
    }
    system = (
        "You are an accessibility consultant writing a brief executive summary "
        "for a non-technical product owner. Use plain English, 5-7 sentences, "
        "no markdown headings. Lead with the overall posture (good/poor/mixed), "
        "name the 2-3 most impactful recurring issues, call out the worst page, "
        "and finish with the single most valuable next action."
    )
    user = "Here is the audit data as JSON:\n\n" + json.dumps(facts, indent=2)
    resp = await _llm_complete(system=system, user=user, max_tokens=500)
    if not resp.get("ok"):
        return "", {"ok": False, "reason": resp.get("error", "unknown")}
    return resp.get("text", "").strip(), {
        "ok": True,
        "model": resp.get("model"),
        "usage": resp.get("usage"),
    }


def _multi_page_report(
    base_url: str,
    audit_pages: list[dict[str, Any]],
    overall: dict[str, Any],
    exec_summary: str = "",
) -> str:
    md: list[str] = []
    md.append("# Site Accessibility Report")
    md.append("")
    md.append(f"- **Site:** {base_url or '(not provided)'}")
    md.append(f"- **Pages audited:** {overall.get('pages_count', len(audit_pages))}")
    md.append(f"- **Average score:** {overall.get('avg_score', 0)}/100")
    md.append(f"- **Generated:** {datetime.now(timezone.utc).isoformat()}")
    md.append("")
    if exec_summary:
        md.append("## Executive Summary (AI)")
        md.append("")
        md.append(exec_summary)
        md.append("")
    md.append("## WCAG 2.2 Conformance (pass rate across all pages)")
    md.append("")
    wcag = overall.get("wcag", {})
    md.append(f"- **Level A:**   {wcag.get('A',  0)}%")
    md.append(f"- **Level AA:**  {wcag.get('AA', 0)}%")
    md.append(f"- **Level AAA:** {wcag.get('AAA', 0)}%")
    md.append("")
    md.append("## Findings by severity")
    md.append("")
    sev = overall.get("by_severity", {})
    for s in ("Critical", "High", "Medium", "Low", "Info"):
        md.append(f"- **{s}:** {sev.get(s, 0)}")
    md.append("")
    md.append("## Per-page results")
    md.append("")
    md.append("| Score | Page | Findings | Title |")
    md.append("|------:|------|---------:|-------|")
    for p in audit_pages:
        title = (p.get("title") or "").replace("|", "/")[:60]
        md.append(f"| {p.get('score', 0)} | {p.get('url', '')} | {len(p.get('findings', []))} | {title} |")
    md.append("")
    md.append("## Per-page findings")
    for p in audit_pages:
        md.append("")
        md.append(f"### {p.get('url', '')}")
        md.append(f"- score: **{p.get('score', 0)}/100**")
        fs_list = p.get("findings", [])
        if not fs_list:
            md.append("- _no failed checks_")
            continue
        # Group by WCAG level for the markdown report (mirrors UI A/AA/AAA tabs).
        by_level: dict[str, list[dict[str, Any]]] = {"A": [], "AA": [], "AAA": []}
        for f in fs_list:
            lv = f.get("wcag_level", "A")
            by_level.setdefault(lv, []).append(f)
        for lv in ("A", "AA", "AAA"):
            lv_findings = by_level.get(lv, [])
            if not lv_findings:
                continue
            md.append("")
            md.append(f"#### Level {lv} ({len(lv_findings)})")
            for i, f in enumerate(lv_findings, 1):
                sel = f.get("selector") or ""
                line = f.get("line") or 0
                loc = f" `{sel}`" + (f" (line {line})" if line else "")
                md.append(f"{i}. **[{f.get('severity','Info')}]** {f.get('problem','')}{loc}")
                fix = f.get("fix")
                # Accept both string (legacy) and structured dict {summary, how_to_fix, before, after}
                if isinstance(fix, dict):
                    before = (fix.get("before") or f.get("snippet") or "").strip()
                    after = (fix.get("after") or "").strip()
                    if before:
                        md.append("   ```html")
                        md.append("   <!-- before -->")
                        for ln in before.splitlines():
                            md.append(f"   {ln}")
                        if after:
                            md.append("   <!-- after -->")
                            for ln in after.splitlines():
                                md.append(f"   {ln}")
                        md.append("   ```")
                    summary = fix.get("summary") or ""
                    how = fix.get("how_to_fix") or ""
                    md.append(f"   - _Fix:_ **{summary}** — {how}")
                else:
                    snip = (f.get("snippet") or "").strip()
                    if snip:
                        md.append("   ```html")
                        for ln in snip.splitlines():
                            md.append(f"   {ln}")
                        md.append("   ```")
                    if fix:
                        md.append(f"   - _Fix:_ {fix}")
    return "\n".join(md) + "\n"


async def handle_a11y_reporter(
    method: str, params: dict[str, Any], manifest: dict[str, Any]
) -> dict[str, Any]:
    inp = params.get("input", params) if isinstance(params.get("input"), dict) else params

    # ----- Multi-page path: if upstream auditor produced audit_pages, render dashboard. -----
    audit_pages = inp.get("audit_pages") or params.get("audit_pages")
    overall = inp.get("overall") or params.get("overall")
    if isinstance(audit_pages, list) and audit_pages:
        base_url = inp.get("base_url") or params.get("base_url") or ""
        overall = overall if isinstance(overall, dict) else {}
        exec_summary, llm_usage = await _executive_summary(base_url, audit_pages, overall)
        report_md = _multi_page_report(base_url, audit_pages, overall, exec_summary)
        return {
            "ok": True,
            "multi_page": True,
            "base_url": base_url,
            "audit_pages": audit_pages,
            "overall": overall,
            "report_md": report_md,
            "executive_summary": exec_summary,
            "llm_usage": llm_usage,
        }

    url = inp.get("url") or params.get("url") or ""
    snapshot = inp.get("snapshot") or params.get("snapshot") or ""
    findings = inp.get("findings") or params.get("findings") or []
    score = inp.get("score") if "score" in inp else params.get("score")
    analysis_text = inp.get("analysis_text") or params.get("analysis_text") or ""
    elapsed_ms = float(inp.get("elapsed_ms", inp.get("snapshot_elapsed_ms", 0)))
    width = int(inp.get("width", DEFAULT_REPORT_WIDTH))
    style = inp.get("style", "readable")  # readable | compact | minimal

    # ---- Build the rendered blocks ----------------------------------------
    snapshot_block = ""
    if snapshot:
        if style == "compact":
            snapshot_block = format_compact_snapshot(url, snapshot, elapsed_ms, max_width=width)
        elif style == "minimal":
            snapshot_block = format_snapshot_before_report(url, snapshot, max_width=width)
        else:
            snapshot_block = format_readable_output(url, snapshot, elapsed_ms, max_width=width)

    findings_block = _findings_section(findings)
    llm_block = ""
    if analysis_text:
        llm_block = wrap_report_for_terminal(
            normalize_analysis_report(analysis_text), width
        )

    # ---- Compose the final Markdown report --------------------------------
    md_lines: list[str] = []
    md_lines.append("# Accessibility Report")
    md_lines.append("")
    md_lines.append(f"- **URL:** {url or '(not provided)'}")
    if score is not None:
        md_lines.append(f"- **Score:** {score}/100")
    md_lines.append(f"- **Generated:** {datetime.now(timezone.utc).isoformat()}")
    if elapsed_ms:
        md_lines.append(f"- **Capture time:** {_format_duration(elapsed_ms)}")
    md_lines.append("")
    md_lines.append("## Findings")
    md_lines.append("")
    md_lines.append("```text")
    md_lines.append(findings_block)
    md_lines.append("```")
    if llm_block:
        md_lines.append("")
        md_lines.append("## LLM Analysis (raw)")
        md_lines.append("")
        md_lines.append("```text")
        md_lines.append(llm_block)
        md_lines.append("```")
    if snapshot_block:
        md_lines.append("")
        md_lines.append("## ARIA Snapshot")
        md_lines.append("")
        md_lines.append("```text")
        md_lines.append(snapshot_block.rstrip())
        md_lines.append("```")

    report_md = "\n".join(md_lines) + "\n"

    return {
        "ok": True,
        "url": url,
        "score": score,
        "findings": findings,
        "report_md": report_md,
        "snapshot_formatted": snapshot_block,
        "findings_block": findings_block,
        "llm_block": llm_block,
        "style": style,
        "width": width,
    }
