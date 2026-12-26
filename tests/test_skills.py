# SPDX-License-Identifier: MIT
"""Unit tests for skills.py dynamic skills layer."""
import json
import pytest

from plausible_mcp.skills import skills_list, skill_read


def test_skills_list():
    res = skills_list()
    data = json.loads(res)
    assert "skills" in data
    assert "plausible-overview" in data["skills"]
    assert "analytics-recipes" in data["skills"]


def test_skill_read_local_fallback():
    content = skill_read("plausible-overview")
    assert "Plausible Analytics Overview" in content
    assert "Privacy-First Architecture" in content

    recipes = skill_read("analytics-recipes")
    assert "Analytics Recipes" in recipes
    assert "Recipe 1" in recipes


def test_skill_read_unknown():
    res = skill_read("non-existent-skill")
    assert "[INPUT_FIXABLE]" in res
    assert "Unknown skill" in res


def test_skill_read_empty():
    res = skill_read("")
    assert "[INPUT_FIXABLE]" in res
    assert "Empty skill name" in res


def test_single_canonical_layout():
    """One canonical layout: skills/<name>/SKILL.md only, no duplicate legacy copies."""
    from plausible_mcp import skills

    skills_dir = skills._get_local_skills_dir()
    md_files = sorted(p.relative_to(skills_dir).as_posix() for p in skills_dir.rglob("*.md"))
    assert md_files == [
        "analytics-recipes/SKILL.md",
        "plausible-overview/SKILL.md",
        "setup/SKILL.md",
    ]


def test_fetch_skill_content_hits_canonical_github_path(monkeypatch):
    from plausible_mcp import skills

    requested = []

    class Resp:
        def read(self):
            return b"---\nname: plausible-overview\n---\n\n# Remote\n"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=None):
        requested.append(req.full_url)
        return Resp()

    monkeypatch.setattr(skills.urllib.request, "urlopen", fake_urlopen)
    content, source = skills.fetch_skill_content("plausible-overview")
    assert source == "github"
    assert "# Remote" in content
    assert requested == [f"{skills.SKILLS_URL}/plausible-overview/SKILL.md"]


def test_fetch_skill_content_local_fallback_uses_canonical_layout(monkeypatch):
    from plausible_mcp import skills

    requested = []

    def offline(req, timeout=None):
        requested.append(req.full_url)
        raise OSError("offline (test)")

    monkeypatch.setattr(skills.urllib.request, "urlopen", offline)
    content, source = skills.fetch_skill_content("plausible-overview")
    assert source == "local"
    assert requested == [f"{skills.SKILLS_URL}/plausible-overview/SKILL.md"]
    assert "Plausible Analytics Overview" in content


def test_server_has_one_loader_for_extension_and_tools():
    from plausible_mcp import server

    assert not hasattr(server, "_load_extension_skill")
    # The extension exposes the TTL cache that the legacy loader also feeds.
    assert server._SKILLS_EXTENSION.catalog_cache is not None


def test_instructions_prefer_native_extension():
    from plausible_mcp import server

    instructions = server.mcp.instructions
    assert "io.modelcontextprotocol/skills" in instructions
    assert "skills/list" in instructions
    assert "skill://<name>/SKILL.md" in instructions
    assert "fallback" in instructions


def test_legacy_tool_descriptions_point_to_extension():
    import asyncio
    from plausible_mcp import server

    tools = asyncio.run(server.mcp.list_tools())
    by_name = {t.name: t for t in tools}
    for name in ("skills_list", "skill_read"):
        desc = by_name[name].description.lower()
        assert "io.modelcontextprotocol/skills" in desc, desc
        assert "fallback" in desc, desc
        assert "skills/list" in desc or "skills/get" in desc, desc
