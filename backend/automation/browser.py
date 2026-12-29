"""Authorized browser automation adapter and tab-grant manager (BR-01..BR-03)."""

from __future__ import annotations

import asyncio
import webbrowser
from dataclasses import dataclass
from typing import Any, Awaitable, Callable
from urllib.parse import urlparse


@dataclass
class TabGrant:
    browser: str
    window_id: str
    tab_id: str
    origin: str
    ownership: str = "user"  # user | agent
    task_id: str | None = None
    has_unsaved_work: bool = False
    revoked: bool = False


class TabGrantManager:
    """Tracks per-tab grants, ownership, and bounded concurrent background reads (BR-01..BR-03)."""

    def __init__(self, max_concurrent_reads: int = 5) -> None:
        self.max_concurrent_reads = max(1, min(10, max_concurrent_reads))
        self._grants: dict[str, TabGrant] = {}

    def grant_tab(
        self,
        *,
        browser: str,
        window_id: str,
        tab_id: str,
        url: str,
        ownership: str = "user",
        task_id: str | None = None,
    ) -> TabGrant:
        origin = urlparse(url).netloc or url
        grant = TabGrant(
            browser=browser,
            window_id=window_id,
            tab_id=tab_id,
            origin=origin,
            ownership=ownership,
            task_id=task_id,
        )
        self._grants[tab_id] = grant
        return grant

    def revoke_tab(self, tab_id: str) -> bool:
        grant = self._grants.get(tab_id)
        if not grant:
            return False
        grant.revoked = True
        return True

    def is_granted(self, tab_id: str, current_url: str | None = None) -> bool:
        grant = self._grants.get(tab_id)
        if not grant or grant.revoked:
            return False
        if current_url is not None:
            current_origin = urlparse(current_url).netloc or current_url
            if current_origin != grant.origin:
                grant.revoked = True
                return False
        return True

    def close_temporary_agent_tabs(self) -> list[str]:
        closed: list[str] = []
        for tid, grant in list(self._grants.items()):
            if grant.ownership == "agent" and not grant.has_unsaved_work:
                del self._grants[tid]
                closed.append(tid)
        return closed

    def list_tabs(self) -> list[TabGrant]:
        return list(self._grants.values())

    async def read_tabs_concurrently(
        self,
        tab_ids: list[str],
        reader: Callable[[TabGrant], Awaitable[dict[str, Any]]],
    ) -> dict[str, Any]:
        sem = asyncio.Semaphore(self.max_concurrent_reads)
        results: dict[str, Any] = {}
        discarded: list[str] = []

        async def _run(tid: str) -> None:
            grant = self._grants.get(tid)
            if not grant or grant.revoked:
                discarded.append(tid)
                return
            async with sem:
                if grant.revoked:
                    discarded.append(tid)
                    return
                res = await reader(grant)
                # Recheck after await: discard pending result if revoked mid-read (T06).
                if grant.revoked:
                    discarded.append(tid)
                    return
                results[tid] = res

        await asyncio.gather(*(_run(tid) for tid in tab_ids))
        return {"results": results, "discarded": discarded}


class BrowserController:
    """Manages authorized browser navigation; never extracts passwords or cookies."""

    def open_url(self, url: str) -> dict[str, Any]:
        if not url.startswith(("https://", "http://")):
            return {"ok": False, "error": "Only http/https URLs are permitted."}
        opened = webbrowser.open(url)
        return {"ok": opened, "url": url}
