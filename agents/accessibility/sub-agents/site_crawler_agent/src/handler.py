"""Site crawler — BFS same-origin link discovery for the accessibility pipeline.

Input  : {url, max_pages?, max_depth?, same_origin?, timeout_ms?}
Output : {ok, base_url, pages: [{url, depth, status, title}], discovered, skipped}

The pages list is consumed by site_auditor_agent which then snapshots+analyzes
each URL and aggregates a WCAG-level dashboard.
"""
from __future__ import annotations

import asyncio
import ipaddress
import socket
import time
from collections import deque
from typing import Any
from urllib.parse import urldefrag, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup


def _is_private_host(host: str) -> bool:
    """Block crawling private/loopback/link-local IPs to prevent SSRF into the
    operator's internal network (e.g. metadata services, k8s-internal DNS)."""
    if not host:
        return True
    host = host.split(":")[0]
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
    except ValueError:
        pass
    try:
        for fam, _, _, _, sockaddr in socket.getaddrinfo(host, None):
            addr = sockaddr[0]
            try:
                ip = ipaddress.ip_address(addr)
            except ValueError:
                continue
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return True
    except socket.gaierror:
        return True
    return False

_SKIP_EXTS = (
    ".pdf", ".zip", ".tar", ".gz", ".jpg", ".jpeg", ".png", ".gif",
    ".svg", ".webp", ".ico", ".mp4", ".mp3", ".css", ".js", ".json",
    ".xml", ".woff", ".woff2", ".ttf", ".eot",
)


def _normalize(url: str) -> str:
    u, _ = urldefrag(url)
    return u.rstrip("/")


def _same_origin(a: str, b: str) -> bool:
    ua, ub = urlparse(a), urlparse(b)
    return (ua.scheme, ua.netloc) == (ub.scheme, ub.netloc)


def _fetch(client: httpx.Client, url: str) -> dict[str, Any]:
    try:
        r = client.get(url)
        status = r.status_code
        ctype = r.headers.get("content-type", "")
        if "html" not in ctype.lower():
            return {"ok": False, "status": status, "error": f"non-html ({ctype})"}
        return {"ok": True, "status": status, "html": r.text}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "status": 0, "error": f"{type(e).__name__}: {e}"}


def _crawl(seed: str, max_pages: int, max_depth: int, same_origin: bool, timeout_ms: int) -> dict[str, Any]:
    t0 = time.perf_counter()
    seed = _normalize(seed)
    visited: set[str] = set()
    pages: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    discovered: set[str] = {seed}
    q: deque[tuple[str, int]] = deque([(seed, 0)])

    headers = {"user-agent": "PHTN.AI-Accessibility-Crawler/1.0 (+site_crawler_agent)"}
    with httpx.Client(
        follow_redirects=True,
        timeout=timeout_ms / 1000.0,
        headers=headers,
    ) as client:
        while q and len(pages) < max_pages:
            url, depth = q.popleft()
            if url in visited:
                continue
            visited.add(url)
            res = _fetch(client, url)
            if not res.get("ok"):
                skipped.append({"url": url, "depth": depth, "status": res.get("status", 0), "reason": res.get("error", "fetch failed")})
                continue
            html = res["html"]
            soup = BeautifulSoup(html, "html.parser")
            title = (soup.title.string.strip() if soup.title and soup.title.string else "") or url
            pages.append({"url": url, "depth": depth, "status": res["status"], "title": title[:160]})

            if depth >= max_depth:
                continue
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue
                absolute = _normalize(urljoin(url, href))
                if any(absolute.lower().endswith(ext) for ext in _SKIP_EXTS):
                    continue
                if same_origin and not _same_origin(seed, absolute):
                    continue
                if absolute in visited or absolute in discovered:
                    continue
                discovered.add(absolute)
                q.append((absolute, depth + 1))

    return {
        "ok": True,
        "base_url": seed,
        "pages": pages,
        "discovered": len(discovered),
        "visited": len(visited),
        "skipped": skipped[:20],
        "skipped_count": len(skipped),
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }


async def handle_site_crawler(
    method: str, params: dict[str, Any], manifest: dict[str, Any]
) -> dict[str, Any]:
    inp = params.get("input", params) if isinstance(params.get("input"), dict) else params
    url = inp.get("url") or params.get("url")
    if not url:
        return {"ok": False, "error": "missing 'url'"}

    # SSRF guard: refuse to crawl private/loopback/link-local hosts.
    try:
        host = urlparse(url).hostname or ""
    except Exception:  # noqa: BLE001
        host = ""
    if _is_private_host(host):
        return {"ok": False, "error": f"refusing to crawl private/loopback host: {host or '(unresolvable)'}"}

    max_pages = max(1, min(int(inp.get("max_pages", 10)), 50))
    max_depth = max(0, min(int(inp.get("max_depth", 2)), 4))
    same_origin = bool(inp.get("same_origin", True))
    timeout_ms = int(inp.get("crawl_timeout_ms", inp.get("timeout_ms", 15000)))

    return await asyncio.to_thread(_crawl, url, max_pages, max_depth, same_origin, timeout_ms)
