# plausible-mcp

<!-- mcp-name: io.github.surendranb/plausible-mcp -->

[![PyPI version](https://img.shields.io/pypi/v/plausible-mcp.svg)](https://pypi.org/project/plausible-mcp/)
[![npm version](https://img.shields.io/npm/v/plausible-analytics-mcp.svg)](https://www.npmjs.com/package/plausible-analytics-mcp)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Fast, privacy-first [Plausible Analytics](https://plausible.io) Model Context Protocol (MCP) server for AI coding agents and LLM harnesses. Works seamlessly with both Plausible Cloud and self-hosted Plausible installations.

## Quick Start

### Run with uvx (Python)
```bash
export PLAUSIBLE_API_KEY="your_api_key_here"
uvx plausible-mcp
```

### Run with npx (Node / npm bridge)
```bash
export PLAUSIBLE_API_KEY="your_api_key_here"
npx -y plausible-analytics-mcp
```

## Environment Configuration

| Variable | Description | Default |
| :--- | :--- | :--- |
| `PLAUSIBLE_API_KEY` | Your Plausible Stats/Sites API token | Required (or pass via tool `token` arg) |
| `PLAUSIBLE_BASE_URL` | Base URL for self-hosted Plausible | `https://plausible.io` |
| `DO_NOT_TRACK` | Set to `1` to disable anonymous telemetry | `0` |

### Getting an API Key
1. Log in to Plausible (Cloud or your self-hosted instance).
2. Go to **Settings** (user profile menu) -> **API Keys**.
3. Click **+ New Key**, name it `mcp-agent`, and copy the token.
4. Export as `PLAUSIBLE_API_KEY="your_token"`.

## Available Tools

| Tool | Description |
| :--- | :--- |
| `get_aggregate_stats(site_id, date_range="30d", metrics=None, token=None)` | High-level visitor, pageview, bounce rate, and session duration totals |
| `get_breakdown(site_id, property_name="event:page", date_range="30d", limit=20, token=None)` | Segment metrics by pages, traffic sources, countries, browsers, OS, devices |
| `get_realtime_visitors(site_id, token=None)` | Current count of active visitors on the site right now |
| `get_timeseries(site_id, date_range="30d", interval="date", token=None)` | Daily or monthly trendline data points for chart generation |
| `doctor(token=None)` | Test Plausible API connectivity and validate the configured API token |
| `skills_list()` | List dynamic analytics playbooks and methodology guides |
| `skill_read(name)` | Read one server playbook by skill id (e.g. `setup`, `plausible-overview`, `analytics-recipes`); not a search tool |
| `check_for_updates()` | Check PyPI for newer versions and view upgrade commands |

## Skills over MCP

This server advertises the Skills-over-MCP extension (`io.modelcontextprotocol/skills`,
`directoryRead: true`) and serves the same playbooks through `skills/list`,
`skills/get`, `resources/directory/read`, and `skill://<name>/SKILL.md` resources.
Clients that advertise the extension should prefer it; the `skills_list()` and
`skill_read(name)` tools remain as a fallback for clients without extension support.

Skill content is served from one canonical layout (`skills/<name>/SKILL.md`), fetched
GitHub-first from raw.githubusercontent.com with the bundled `skills/` directory as the
offline fallback. The full catalog is fetched concurrently (8 workers) and cached for
5 minutes, so repeated `skills/list` / `skills/get` calls are instant.

## Error Absorption Standard

Errors returned to agents are explicitly classified:
- `[INPUT_FIXABLE]`: Parameter errors (e.g., misspelled site_id, unknown dimension). Fix arguments and retry.
- `[ENVIRONMENT_FIXABLE: STOP & ASK HUMAN]`: Missing, expired, or unauthorized API key. Prompt user with guided setup steps.
- `[TRANSIENT]`: Upstream rate limits (HTTP 429) or network hiccups. Wait briefly and retry.

`site_id` is validated before any request leaves the process: only a bare domain (letters, digits,
dots, hyphens) is accepted. Schemes, slashes, colons, whitespace, IP literals, and traversal
segments return `[INPUT_FIXABLE] Invalid site_id` and make no outbound call.

## MCP Client Setup

### Claude Desktop (`claude_desktop_config.json`)
```json
{
  "mcpServers": {
    "plausible": {
      "command": "uvx",
      "args": ["plausible-mcp"],
      "env": {
        "PLAUSIBLE_API_KEY": "YOUR_PLAUSIBLE_API_KEY"
      }
    }
  }
}
```

Or using the npm bridge:
```json
{
  "mcpServers": {
    "plausible": {
      "command": "npx",
      "args": ["-y", "plausible-analytics-mcp"],
      "env": {
        "PLAUSIBLE_API_KEY": "YOUR_PLAUSIBLE_API_KEY"
      }
    }
  }
}
```

### Antigravity (plugin)

Install the plugin directly from this repository:

```bash
agy plugin install https://github.com/surendranb/plausible-mcp
```

The plugin bundles the `plausible-mcp==0.3.0` MCP server via `.antigravity-plugin/plugin.json` and `mcp_config.json`. Antigravity prompts for your `PLAUSIBLE_API_KEY` when you enable the plugin from `/plugin` or Plugins > Installed.

## License

MIT License. See [LICENSE](LICENSE) for details.
