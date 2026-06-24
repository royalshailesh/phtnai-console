---
name: Accessibility per-page scoring
description: Why we use weighted pass-rate (not subtractive severity weights) for WCAG page scores.
---

Rule: per-page accessibility score = `round(100 * Σ(weight[lv] * pass[lv]) / Σ(weight[lv] * total[lv]))` with WCAG-level weights `A=3, AA=2, AAA=1`, then subtract a volume penalty `min(len(findings), pass_rate // 2)` and clamp to ≥0.

**Why:** A "100 minus sum of severity weights" formula (Critical=15, High=8, Medium=4, Low=2) saturates to 0 on any real homepage — pages routinely emit dozens of High/Medium findings (50 × 8 = -400). Every real site then shows "0/100", which is useless. Industry tools (Lighthouse, Pa11y) score by pass-rate of audited rules, not by accumulated penalty; the score remains interpretable and stays in (0, 100) for sites that pass *most* checks but trip a few rules many times.

**How to apply:** Whenever you add new heuristic checks to a scoring agent, weight them by WCAG conformance level rather than by issue count. If you ever need to *amplify* the visibility of repeat violations, add a bounded penalty term (capped at a fraction of the pass-rate) — never an unbounded subtractive term.
