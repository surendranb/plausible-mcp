# SPDX-License-Identifier: MIT
"""Skills over MCP extension (`io.modelcontextprotocol/skills`, SEP-2640).

Advertises the extension through the MCP SDK's `Skills` provider, serving
`skills/list`, `skills/get`, `resources/directory/read`, and the
`skill://<skill-name>/SKILL.md` resources. Content comes from the same
GitHub-first skill loader the `skills_list` / `skill_read` tools serve, so
skills stay updatable without a release; those tools remain the fallback for
clients that do not implement the extension.

The assembled catalog is fetched concurrently (ThreadPoolExecutor) and cached
for a TTL, so repeated `skills/list` / `skills/get` / resource reads are
instant instead of re-fetching every skill from GitHub.
"""

from __future__ import annotations

import asyncio
import json
import re
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor

from mcp.extensions.skills.catalog import SkillCatalog
from mcp.extensions.skills.server import Skills

_FRONTMATTER_RE = re.compile(r"\A---\r?\n.*?\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)

DEFAULT_CATALOG_TTL_SECONDS = 300.0
DEFAULT_FETCH_WORKERS = 8


def _skill_body(raw: str) -> str:
    """The markdown body with any legacy frontmatter stripped and one trailing newline."""
    body = _FRONTMATTER_RE.sub("", raw, count=1).lstrip("\r\n").rstrip()
    return body + "\n"


def conformant_skill_md(name: str, description: str, raw: str) -> str:
    """A spec-conformant SKILL.md: required name/description frontmatter + the skill body.

    SEP-2640 requires the frontmatter name to match the last segment of the skill's
    URI path, so the extension normalizes the legacy tool payloads (which may start
    with `title:` or with no frontmatter at all) instead of serving them verbatim.
    """
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {json.dumps(description, ensure_ascii=False)}\n"
        "---\n\n"
        f"{_skill_body(raw)}"
    )


def build_catalog(
    registry: Mapping[str, str],
    loader: Callable[[str], tuple[str | None, bool]],
    max_workers: int = DEFAULT_FETCH_WORKERS,
) -> SkillCatalog:
    """One skill per registry entry whose content is currently available.

    Registry entries are loaded concurrently, bounded to `max_workers`.
    """
    names = list(registry)
    if not names:
        return SkillCatalog({})

    def _load(name: str) -> tuple[str, str | None]:
        try:
            raw, _fetch_ok = loader(name)
        except Exception:
            raw = None
        return name, raw

    workers = max(1, min(max_workers, len(names)))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        loaded = list(pool.map(_load, names))

    files: dict[str, str] = {}
    for name, raw in loaded:
        if raw is not None:
            files[f"{name}/SKILL.md"] = conformant_skill_md(name, registry[name], raw)
    return SkillCatalog(files)


class CatalogCache:
    """Thread-safe TTL cache for the assembled skill catalog."""

    def __init__(
        self,
        builder: Callable[[], SkillCatalog],
        ttl_seconds: float = DEFAULT_CATALOG_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._builder = builder
        self._ttl = ttl_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._catalog: SkillCatalog | None = None
        self._built_at = 0.0

    def get(self) -> SkillCatalog:
        with self._lock:
            now = self._clock()
            if self._catalog is None or now - self._built_at >= self._ttl:
                self._catalog = self._builder()
                self._built_at = self._clock()
            return self._catalog

    def clear(self) -> None:
        with self._lock:
            self._catalog = None
            self._built_at = 0.0


def build_skills_extension(
    registry: Mapping[str, str],
    loader: Callable[[str], tuple[str | None, bool]],
    ttl_seconds: float = DEFAULT_CATALOG_TTL_SECONDS,
    max_workers: int = DEFAULT_FETCH_WORKERS,
    clock: Callable[[], float] = time.monotonic,
) -> Skills:
    """The Skills extension provider backed by a TTL-cached, parallel catalog."""
    cache = CatalogCache(
        lambda: build_catalog(registry, loader, max_workers=max_workers),
        ttl_seconds=ttl_seconds,
        clock=clock,
    )

    async def _get_catalog(_ctx) -> SkillCatalog:
        return await asyncio.to_thread(cache.get)

    extension = Skills(get_catalog=_get_catalog)
    extension.catalog_cache = cache  # exposed for teardown/tests
    return extension
