---
name: Jira-connected external agents can't be iframed
description: Why the Hub's external testing/BA agents must open in a new tab, not an embedded iframe
---

The Hub (`artifacts/web/src/pages/hub.tsx`) lists external agents (Frontend
Testing, Backend Testing, BA Agent) via a `externalUrl` field. These apps all do
a Jira/Atlassian OAuth connect, which redirects to `api.atlassian.com`.

**Rule:** external agents that authenticate with Jira/Atlassian must be launched
in a NEW TAB (`window.open(url, "_blank", "noopener,noreferrer")`), never inside
an `<iframe>`.

**Why:** `api.atlassian.com` sends `X-Frame-Options` / CSP `frame-ancestors`
headers that forbid being rendered inside another site's iframe. Embedding the
agent works until the Jira connect step, then the browser blocks the Atlassian
page with "api.atlassian.com refused to connect." Opening the same URL standalone
(its own tab) works because there is no parent frame. This is a browser security
restriction on Atlassian's side — not fixable from our app or by changing the URL.

**How to apply:** keep the `externalUrl` tiles on `window.open(...)`. Do not
re-introduce the in-app iframe embed (`setEmbed`) for any Jira-backed agent.
