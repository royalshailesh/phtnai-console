"""Multi-URL accessibility auditor.

Input : {pages: [{url}], base_url?}  (or {url} for single-URL fallback)
Output: {
  ok,
  pages: [{url, title, score, findings, checks, snapshot_chars}],
  overall: {pages_count, avg_score, wcag: {A: pct, AA: pct, AAA: pct},
            findings_total, by_severity: {...}},
  ...
}

Each page is fetched with httpx, parsed with BeautifulSoup, and scored against
a fixed list of WCAG 2.2 checks. ONE FINDING IS EMITTED PER OFFENDING ELEMENT
(not per failed check), so the UI can render a collapsible card per element
with the actual HTML snippet + line number + CSS selector + suggested fix.
"""
from __future__ import annotations

import asyncio
import re
import time
from collections import OrderedDict
from typing import Any

import httpx
from bs4 import BeautifulSoup, Tag

# (check_id, wcag_level, severity, problem, fix)
CHECKS = [
    ("page-has-title",    "A",   "High",     "page is missing a non-empty <title>",          "Add a <title> inside <head> that names the page in 2-7 words."),
    ("page-has-h1",       "AA",  "Medium",   "page is missing a top-level <h1>",             "Add a single <h1> at the top of the main content."),
    ("page-has-main",     "A",   "Medium",   "no <main> landmark / role=main",               "Wrap the page's primary content in <main>."),
    ("page-has-lang",     "A",   "High",     "<html> is missing the lang attribute",         "Add lang=\"en\" (or the page's language) to the <html> tag."),
    ("images-have-alt",   "A",   "High",     "image has no accessible name (alt)",           "Add a meaningful alt attribute. If purely decorative, use alt=\"\" + role=\"presentation\"."),
    ("links-have-name",   "A",   "High",     "link has an empty accessible name",            "Set visible link text or add aria-label / title describing the destination."),
    ("buttons-have-name", "A",   "High",     "button has no accessible name",                "Add visible button text or aria-label describing the action."),
    ("inputs-have-label", "A",   "High",     "form control has no associated label",         "Add <label for=\"{id}\"> or wrap the control in a <label>; or set aria-label."),
    ("heading-order",     "AAA", "Low",      "heading levels skip (e.g. h2 → h4)",           "Keep heading levels sequential — never skip a level when going deeper."),
    ("no-duplicate-id",   "A",   "Medium",   "duplicate id attribute on the page",           "Every id on the page must be unique. Rename one of the duplicates."),
    ("contrast-target",   "AAA", "Low",      "interactive elements need visual contrast/size review", "Ensure each link/button has ≥4.5:1 contrast and ≥44x44px touch target. Verify visually."),
]
_CHECK_BY_ID = {c[0]: c for c in CHECKS}


# ---- helpers ----------------------------------------------------------------
def _css_selector(elem: Tag) -> str:
    """Best-effort short CSS selector for a BS4 Tag."""
    if not isinstance(elem, Tag):
        return ""
    name = elem.name or "*"
    el_id = elem.get("id")
    if el_id:
        return f"{name}#{el_id}"
    classes = elem.get("class") or []
    if classes:
        return name + "." + ".".join(classes[:3])
    # nth-of-type fallback
    parent = elem.parent
    if isinstance(parent, Tag):
        siblings = [c for c in parent.find_all(name, recursive=False)]
        try:
            n = siblings.index(elem) + 1
            return f"{name}:nth-of-type({n})"
        except ValueError:
            pass
    return name


def _outer_html(elem: Tag, limit: int = 400) -> str:
    s = str(elem)
    if len(s) <= limit:
        return s
    return s[: limit - 1] + "…"


def _line_number(html: str, snippet: str) -> int:
    """Find the 1-based line number where snippet first appears, or 0 if not found."""
    if not snippet:
        return 0
    probe = snippet[:80]
    idx = html.find(probe)
    if idx < 0:
        # try just the opening tag
        m = re.match(r"<\w+[^>]*>", snippet)
        if m:
            idx = html.find(m.group(0))
    if idx < 0:
        return 0
    return html[:idx].count("\n") + 1


_FIX_SUMMARY = {
    "page-has-title":    "Add a <title>",
    "page-has-h1":       "Add an <h1>",
    "page-has-main":     "Wrap in <main>",
    "page-has-lang":     "Add lang to <html>",
    "images-have-alt":   "Add alt text",
    "links-have-name":   "Give the link a name",
    "buttons-have-name": "Give the button a name",
    "inputs-have-label": "Associate a label",
    "heading-order":     "Fix heading order",
    "no-duplicate-id":   "Rename duplicate id",
    "contrast-target":   "Verify contrast & target size",
}


def _generate_repair(check_id: str, snippet: str, el_id: str | None) -> str | None:
    """Best-effort: return a 'fixed' version of the offending snippet, or None."""
    if not snippet or not snippet.startswith("<"):
        return None

    def _insert_attr(s: str, attr: str) -> str:
        m = re.match(r"(<\w+)(\s*[^>]*?)(/?>)", s, re.DOTALL)
        if not m:
            return s
        return f"{m.group(1)} {attr}{m.group(2)}{m.group(3)}{s[m.end():]}"

    if check_id == "images-have-alt":
        return _insert_attr(snippet, 'alt="TODO: describe image"')
    if check_id == "links-have-name":
        return _insert_attr(snippet, 'aria-label="TODO: describe destination"')
    if check_id == "buttons-have-name":
        return _insert_attr(snippet, 'aria-label="TODO: describe action"')
    if check_id == "inputs-have-label":
        target_id = el_id or "field-id"
        return f'<label for="{target_id}">TODO: Field label</label>\n' + (
            _insert_attr(snippet, f'id="{target_id}"') if not el_id else snippet
        )
    if check_id == "page-has-lang":
        return _insert_attr(snippet, 'lang="en"')
    if check_id == "no-duplicate-id" and el_id:
        return re.sub(r'id="' + re.escape(el_id) + '"', f'id="{el_id}-2"', snippet, count=1)
    if check_id == "page-has-title":
        return "<head>\n  <title>TODO: Page title</title>\n  ...\n</head>"
    if check_id == "page-has-h1":
        return "<h1>TODO: Page heading</h1>\n" + snippet[:160]
    if check_id == "page-has-main":
        return "<main>\n  " + snippet[:200] + "\n</main>"
    return None


def _make_finding(check_id: str, elem: Tag | None, html: str, extra_problem: str = "") -> dict[str, Any]:
    _, level, sev, problem, fix_text = _CHECK_BY_ID[check_id]
    if extra_problem:
        problem = f"{problem} — {extra_problem}"
    el_id = elem.get("id") if isinstance(elem, Tag) else None
    snippet = _outer_html(elem) if elem is not None else ""
    selector = _css_selector(elem) if elem is not None else "<html>"
    line = _line_number(html, snippet) if snippet else 0
    personal_fix = fix_text.replace("{id}", el_id) if el_id else fix_text.replace("=\"{id}\"", "")
    repair = _generate_repair(check_id, snippet, el_id) if elem is not None else None
    fix_obj = {
        "summary": _FIX_SUMMARY.get(check_id, "Fix this issue"),
        "how_to_fix": personal_fix,
        "before": snippet or None,
        "after": repair,
    }
    return {
        "id": check_id,
        "wcag_level": level,
        "severity": sev,
        "selector": selector,
        "snippet": snippet,
        "line": line,
        "problem": problem,
        "fix": fix_obj,
    }


_SEV_WEIGHT = {"Critical": 15, "High": 8, "Medium": 4, "Low": 2, "Info": 0}


def _check_page(html: str) -> tuple[str, list[dict[str, Any]], set[str]]:
    """Return (title, findings, failing_check_ids)."""
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.string.strip() if soup.title and soup.title.string else "") or ""
    findings: list[dict[str, Any]] = []
    failed: set[str] = set()

    if not title:
        findings.append(_make_finding("page-has-title", soup.find("head"), html))
        failed.add("page-has-title")

    if not soup.find(["h1"]):
        findings.append(_make_finding("page-has-h1", soup.find("body") or soup.find("main"), html))
        failed.add("page-has-h1")

    if not (soup.find("main") or soup.find(attrs={"role": "main"})):
        findings.append(_make_finding("page-has-main", soup.find("body"), html))
        failed.add("page-has-main")

    html_tag = soup.find("html")
    if not (html_tag and html_tag.get("lang")):
        findings.append(_make_finding("page-has-lang", html_tag, html))
        failed.add("page-has-lang")

    for img in soup.find_all("img"):
        if (img.get("alt") is not None) or img.get("aria-label") or img.get("aria-labelledby") or img.get("role") == "presentation":
            continue
        findings.append(_make_finding("images-have-alt", img, html))
        failed.add("images-have-alt")

    for a in soup.find_all("a", href=True):
        if a.get_text(strip=True) or a.get("aria-label") or a.get("title") or a.find("img", alt=True):
            continue
        findings.append(_make_finding("links-have-name", a, html))
        failed.add("links-have-name")

    for b in soup.find_all("button"):
        if b.get_text(strip=True) or b.get("aria-label") or b.get("title"):
            continue
        findings.append(_make_finding("buttons-have-name", b, html))
        failed.add("buttons-have-name")

    for inp in soup.find_all(["input", "select", "textarea"]):
        itype = (inp.get("type") or "").lower()
        if itype in ("hidden", "submit", "button", "image", "reset"):
            continue
        if inp.get("aria-label") or inp.get("aria-labelledby") or inp.get("title"):
            continue
        iid = inp.get("id")
        if iid and soup.find("label", attrs={"for": iid}):
            continue
        if inp.find_parent("label"):
            continue
        findings.append(_make_finding("inputs-have-label", inp, html))
        failed.add("inputs-have-label")

    headings = soup.find_all(re.compile(r"^h[1-6]$"))
    prev = 0
    for h in headings:
        lvl = int(h.name[1])
        if prev and lvl > prev + 1:
            findings.append(_make_finding(
                "heading-order", h, html,
                extra_problem=f"jumped from h{prev} to h{lvl}",
            ))
            failed.add("heading-order")
        prev = lvl

    # duplicate ids — group by id so each duplicated id is ONE finding
    id_occurrences: "OrderedDict[str, list[Tag]]" = OrderedDict()
    for e in soup.find_all(attrs={"id": True}):
        eid = e.get("id")
        id_occurrences.setdefault(eid, []).append(e)
    for eid, els in id_occurrences.items():
        if len(els) > 1:
            dupes = len(els) - 1
            findings.append(_make_finding(
                "no-duplicate-id", els[0], html,
                extra_problem=(
                    f"id=\"{eid}\" used {len(els)}× — rename {dupes} "
                    f"duplicate{'s' if dupes != 1 else ''}"
                ),
            ))
            failed.add("no-duplicate-id")

    # contrast/target: emit ONE advisory per page (visual check required)
    if soup.find_all(["a", "button", "input"]):
        findings.append(_make_finding("contrast-target", None, html))
        failed.add("contrast-target")

    return title, findings, failed


def _score(findings: list[dict[str, Any]], checks_by_level: dict[str, dict[str, int]]) -> int:
    """Lighthouse-style score: weighted pass-rate across all WCAG checks,
    then mildly penalize for finding volume so a page with many violations
    of the same rule still ranks lower than a page with one.

    - Weight per WCAG level: A=3, AA=2, AAA=1 (matches industry convention).
    - Penalty: -1 per finding, capped so score never goes below pass_rate/2.
    """
    weights = {"A": 3, "AA": 2, "AAA": 1}
    weighted_pass = sum(weights[lv] * checks_by_level.get(lv, {}).get("pass", 0) for lv in weights)
    weighted_total = sum(weights[lv] * checks_by_level.get(lv, {}).get("total", 0) for lv in weights)
    if weighted_total == 0:
        return 0
    pass_rate = round(100 * weighted_pass / weighted_total)
    # Volume penalty: each finding shaves 1pt, floor at half the pass-rate.
    penalty = min(len(findings), pass_rate // 2)
    return max(0, pass_rate - penalty)


def _audit_one(client: httpx.Client, url: str) -> dict[str, Any]:
    t0 = time.perf_counter()
    try:
        r = client.get(url)
        r.raise_for_status()
        html = r.text
    except Exception as e:  # noqa: BLE001
        return {
            "url": url,
            "ok": False,
            "error": f"{type(e).__name__}: {e}",
            "score": 0,
            "findings": [],
            "checks": {"A": {"pass": 0, "total": 0}, "AA": {"pass": 0, "total": 0}, "AAA": {"pass": 0, "total": 0}},
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
        }

    title, findings, failed = _check_page(html)

    checks_by_level = {"A": {"pass": 0, "total": 0}, "AA": {"pass": 0, "total": 0}, "AAA": {"pass": 0, "total": 0}}
    for cid, level, *_ in CHECKS:
        checks_by_level[level]["total"] += 1
        if cid not in failed:
            checks_by_level[level]["pass"] += 1

    return {
        "url": url,
        "ok": True,
        "title": title or url,
        "score": _score(findings, checks_by_level),
        "findings": findings,
        "checks": checks_by_level,
        "snapshot_chars": len(html),
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }


def _audit_many(pages: list[dict[str, Any]], timeout_ms: int) -> list[dict[str, Any]]:
    headers = {"user-agent": "PHTN.AI-Accessibility-Auditor/1.0 (+site_auditor_agent)"}
    results: list[dict[str, Any]] = []
    with httpx.Client(
        follow_redirects=True, timeout=timeout_ms / 1000.0, headers=headers,
    ) as client:
        for p in pages:
            url = p["url"] if isinstance(p, dict) else str(p)
            results.append(_audit_one(client, url))
    return results


def _aggregate(results: list[dict[str, Any]]) -> dict[str, Any]:
    if not results:
        return {
            "pages_count": 0, "avg_score": 0,
            "wcag": {"A": 0, "AA": 0, "AAA": 0},
            "findings_total": 0,
            "by_severity": {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Info": 0},
            "by_level": {"A": 0, "AA": 0, "AAA": 0},
        }
    total_checks = {"A": 0, "AA": 0, "AAA": 0}
    pass_checks = {"A": 0, "AA": 0, "AAA": 0}
    by_sev = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0, "Info": 0}
    by_level = {"A": 0, "AA": 0, "AAA": 0}
    score_sum = 0
    findings_total = 0
    ok_count = 0
    for r in results:
        for lvl in ("A", "AA", "AAA"):
            ck = r.get("checks", {}).get(lvl, {"pass": 0, "total": 0})
            total_checks[lvl] += ck.get("total", 0)
            pass_checks[lvl] += ck.get("pass", 0)
        for f in r.get("findings", []):
            sev = f.get("severity", "Info")
            by_sev[sev] = by_sev.get(sev, 0) + 1
            lv = f.get("wcag_level", "A")
            if lv in by_level:
                by_level[lv] += 1
            findings_total += 1
        if r.get("ok"):
            ok_count += 1
            score_sum += r.get("score", 0)
    wcag = {
        lvl: (round(100 * pass_checks[lvl] / total_checks[lvl]) if total_checks[lvl] else 0)
        for lvl in ("A", "AA", "AAA")
    }
    avg = round(score_sum / ok_count) if ok_count else 0
    return {
        "pages_count": len(results),
        "ok_count": ok_count,
        "avg_score": avg,
        "wcag": wcag,
        "findings_total": findings_total,
        "by_severity": by_sev,
        "by_level": by_level,
    }


async def handle_site_auditor(
    method: str, params: dict[str, Any], manifest: dict[str, Any]
) -> dict[str, Any]:
    inp = params.get("input", params) if isinstance(params.get("input"), dict) else params

    pages = inp.get("pages") or params.get("pages")
    if not pages:
        url = inp.get("url") or params.get("url")
        if not url:
            return {"ok": False, "error": "missing 'pages' (from crawler) or 'url'"}
        pages = [{"url": url}]

    if not isinstance(pages, list) or not pages:
        return {"ok": False, "error": "'pages' must be a non-empty list"}

    timeout_ms = int(inp.get("audit_timeout_ms", inp.get("timeout_ms", 20000)))
    t0 = time.perf_counter()
    results = await asyncio.to_thread(_audit_many, pages, timeout_ms)
    overall = _aggregate(results)
    base = inp.get("base_url") or (results[0].get("url") if results else "")
    return {
        "ok": True,
        "base_url": base,
        "audit_pages": results,
        "overall": overall,
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }
