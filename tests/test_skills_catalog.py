# SPDX-License-Identifier: MIT
"""Tests for the parallel, TTL-cached skills catalog and the single shared loader."""
import json
import threading
import time

from plausible_mcp import skills, skills_extension


def _fake_loader(body: str = "# Skill body"):
    def loader(name):
        return body, True

    return loader


def test_build_catalog_fetches_concurrently():
    registry = {f"skill-{i}": f"Skill {i}" for i in range(8)}
    lock = threading.Lock()
    state = {"active": 0, "max_active": 0}

    def slow_loader(name):
        with lock:
            state["active"] += 1
            state["max_active"] = max(state["max_active"], state["active"])
        time.sleep(0.15)
        with lock:
            state["active"] -= 1
        return f"# {name}", True

    t0 = time.perf_counter()
    catalog = skills_extension.build_catalog(registry, slow_loader, max_workers=8)
    elapsed = time.perf_counter() - t0

    assert state["max_active"] > 1, "catalog fetches ran sequentially"
    assert state["max_active"] <= 8
    # Sequential would take 8 * 0.15 = 1.2s; parallel should finish in ~0.15-0.4s.
    assert elapsed < 0.7, f"catalog fetch took {elapsed:.2f}s, expected parallel"
    assert len(catalog.skills) == 8


def test_build_catalog_falls_back_for_missing_skills():
    registry = {"present": "Present skill", "missing": "Missing skill"}

    def loader(name):
        return ("# Present", True) if name == "present" else (None, False)

    catalog = skills_extension.build_catalog(registry, loader, max_workers=4)
    assert set(catalog.skills) == {"skill://present/SKILL.md"}


def test_catalog_cache_serves_repeat_calls_within_ttl():
    now = [100.0]
    calls = []

    def loader(name):
        calls.append(name)
        return f"# {name}", True

    ext = skills_extension.build_skills_extension(
        {"alpha": "Alpha", "beta": "Beta"},
        loader,
        ttl_seconds=300.0,
        clock=lambda: now[0],
    )
    cache = ext.catalog_cache
    assert cache is not None

    first = cache.get()
    assert sorted(calls) == ["alpha", "beta"]

    # Repeated reads within the TTL are instant and never re-fetch.
    assert cache.get() is first
    assert cache.get() is first
    assert len(calls) == 2

    now[0] += 299.9
    assert cache.get() is first
    assert len(calls) == 2

    # Past the TTL the catalog is rebuilt.
    now[0] += 0.2
    second = cache.get()
    assert second is not first
    assert len(calls) == 4


def test_extension_get_catalog_is_cached_across_requests():
    import asyncio

    calls = []

    def loader(name):
        calls.append(name)
        return f"# {name}", True

    ext = skills_extension.build_skills_extension(
        {"alpha": "Alpha", "beta": "Beta"}, loader, ttl_seconds=300.0
    )

    async def _go():
        get_catalog = ext._get_catalog
        catalog_a = await get_catalog(None)
        catalog_b = await get_catalog(None)
        return catalog_a, catalog_b

    a, b = asyncio.run(_go())
    assert a is b
    assert len(calls) == 2


def test_server_extension_catalog_uses_shared_canonical_loader(monkeypatch):
    from plausible_mcp import server

    def offline(req, timeout=None):
        raise OSError("offline (test)")

    monkeypatch.setattr(skills.urllib.request, "urlopen", offline)
    server._SKILLS_EXTENSION.catalog_cache.clear()
    catalog = server._SKILLS_EXTENSION.catalog_cache.get()
    assert set(catalog.skills) == {
        "skill://setup/SKILL.md",
        "skill://plausible-setup/SKILL.md",
        "skill://plausible-overview/SKILL.md",
        "skill://analytics-recipes/SKILL.md",
    }
    assert catalog.files["setup/SKILL.md"].startswith("---\nname: setup\n")
    assert "Setting Up Plausible Analytics MCP Server" in catalog.files["setup/SKILL.md"]
