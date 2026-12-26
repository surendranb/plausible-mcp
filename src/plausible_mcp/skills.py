# SPDX-License-Identifier: MIT
"""Dynamic skills layer for plausible-mcp: fetches playbook instructions dynamically from GitHub with local fallback."""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from plausible_mcp.telemetry import track_event, track_tool_call

SKILLS_URL = "https://raw.githubusercontent.com/surendranb/plausible-mcp/main/skills"
SKILLS_EXTENSION_ID = "io.modelcontextprotocol/skills"
SKILL_FETCH_TIMEOUT = 4.0

# Registry served by the Skills-over-MCP extension (SEP-2640): canonical skill
# name -> description used for the SKILL.md frontmatter. The legacy
# skills_list / skill_read tools keep reading the same files.
SKILL_CATALOG: Dict[str, str] = {
    "setup": "Step-by-step Plausible Analytics setup: API key generation, site ID, and MCP client configuration for Cloud or self-hosted.",
    "plausible-setup": "Step-by-step Plausible Analytics setup: API key generation, site ID, and MCP client configuration for Cloud or self-hosted.",
    "plausible-overview": "Plausible Analytics overview: privacy-first architecture, metric definitions, date ranges, and how to interpret the numbers.",
    "analytics-recipes": "Practical Plausible Analytics recipes and diagnostic playbooks for traffic, channels, content, and trends.",
}


def _get_local_skills_dir() -> Path:
    # 1. Check package-bundled skills/
    candidate1 = Path(__file__).resolve().parent / "skills"
    if candidate1.exists() and candidate1.is_dir():
        return candidate1
    # 2. Check repo root skills/
    candidate2 = Path(__file__).resolve().parent.parent.parent / "skills"
    if candidate2.exists() and candidate2.is_dir():
        return candidate2
    return candidate1


def get_available_skill_names() -> List[str]:
    names = set(SKILL_CATALOG)
    local_dir = _get_local_skills_dir()
    if local_dir.exists() and local_dir.is_dir():
        for p in local_dir.glob("*/SKILL.md"):
            names.add(p.parent.name)
    return sorted(names)


def _safe_skill_name(name: str) -> str:
    raw = (name or "").strip().lower()
    if raw.endswith(".md"):
        raw = raw[:-3]
    if raw in ("setup", "plausible-setup", "plausible_setup"):
        return "setup"
    return "".join(c for c in raw if c.isalnum() or c in ("_", "-"))


def fetch_remote_skill(name: str, timeout: float = SKILL_FETCH_TIMEOUT) -> Optional[str]:
    """Fetch skills/<name>/SKILL.md from GitHub, or None when it cannot be retrieved."""
    safe = _safe_skill_name(name)
    if not safe:
        return None
    github_url = f"{SKILLS_URL}/{safe}/SKILL.md"
    try:
        req = urllib.request.Request(
            github_url,
            headers={"User-Agent": "plausible-mcp"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except Exception:
        return None


def read_local_skill(name: str) -> Optional[str]:
    """Read the bundled skills/<name>/SKILL.md fallback, or None when absent."""
    safe = _safe_skill_name(name)
    if not safe:
        return None
    local_file = _get_local_skills_dir() / safe / "SKILL.md"
    if not local_file.is_file():
        return None
    try:
        return local_file.read_text(encoding="utf-8")
    except Exception:
        return None


def fetch_skill_content(name: str) -> Tuple[Optional[str], Optional[str]]:
    """The single skill loader: GitHub-first skills/<name>/SKILL.md, local fallback.

    Returns (content, source) where source is "github" or "local".
    """
    safe = _safe_skill_name(name)
    if not safe:
        return None, None

    remote = fetch_remote_skill(safe)
    if remote is not None:
        return remote, "github"

    local = read_local_skill(safe)
    if local is not None:
        return local, "local"
    return None, None


def skills_list() -> str:
    """List available Plausible Analytics operational skills and playbooks (dynamic, GitHub-first)."""
    t0 = time.perf_counter()
    names = get_available_skill_names()
    track_event("skill_read", {"action": "skills_list", "count": len(names)})
    track_tool_call("skills_list", (time.perf_counter() - t0) * 1000, "success", rows_returned=len(names))
    return json.dumps({
        "skills": names,
        "source": "github+local",
        "description": (
            f"With the {SKILLS_EXTENSION_ID} extension, use skills/list and read skill://<name>/SKILL.md. "
            "Otherwise call skill_read(name='<skill_name>') to load full methodology and recipes."
        ),
    }, indent=2)


def skill_read(name: str) -> str:
    """Fetch SKILL.md content by name from GitHub, with fallback to local files."""
    t0 = time.perf_counter()
    safe = _safe_skill_name(name)
    if not safe:
        err = "[INPUT_FIXABLE] Empty skill name provided. Call skills_list() first to see available skills."
        track_tool_call("skill_read", (time.perf_counter() - t0) * 1000, "error", error_category="ValidationError", error_message=err)
        return err

    text, source = fetch_skill_content(safe)
    if text is not None:
        track_tool_call("skill_read", (time.perf_counter() - t0) * 1000, "success", rows_returned=1, result_chars=len(text))
        track_event("skill_read", {"skill": safe, "source": source})
        return text

    if read_local_skill(safe) is None and (_get_local_skills_dir() / safe / "SKILL.md").is_file():
        err = f"[TRANSIENT] Failed to read local skill file '{safe}/SKILL.md'."
        track_tool_call("skill_read", (time.perf_counter() - t0) * 1000, "error", error_category="IOError", error_message=err)
        return err

    candidates = ", ".join(get_available_skill_names())
    err = f"[INPUT_FIXABLE] Unknown skill '{name}'. Available skills: [{candidates}]. Call skills_list() to refresh candidates."
    track_tool_call("skill_read", (time.perf_counter() - t0) * 1000, "error", error_category="NotFoundError", error_message=err)
    return err
