# Changelog

All notable changes to `plausible-mcp` are documented here. This project follows
[Semantic Versioning](https://semver.org/).

## [0.3.1] - 2026-12-27

### Fixed

- **Skills catalog performance**: `skills/list`, `skills/get` and `skill://` resource
  reads now fetch the GitHub skill catalog concurrently (`ThreadPoolExecutor`, 8 workers)
  instead of N sequential requests, and cache the assembled catalog for 5 minutes, so
  repeated catalog calls are served from memory.
- **Single canonical skill layout**: skills live only at `skills/<name>/SKILL.md`
  (`setup`, `plausible-overview`, `analytics-recipes`). Removed the duplicate
  `skills/<name>.md` copies and the second loader; the skills extension, `skill://`
  resources, `skills_list` and `skill_read` all share one GitHub-first loader with the
  bundled `skills/` directory as fallback.
- **Skill discovery instructions**: server instructions and legacy tool descriptions now
  point clients that advertise the `io.modelcontextprotocol/skills` extension at the
  native `skills/list` / `skills/get` flow, with `skills_list` / `skill_read` positioned
  as the fallback for clients without the extension. Error hints for missing/invalid
  `PLAUSIBLE_API_KEY` point at the setup skill via the extension first.

## [0.3.0] - 2026-12-25

### Added

- Skills-over-MCP extension (`io.modelcontextprotocol/skills`, SEP-2640) serving
  `setup`, `plausible-setup`, `plausible-overview` and `analytics-recipes`, with
  `skills_ext_supported` / `skills_ext_called` telemetry.
- MCP registry publishing, npm OIDC trusted publishing.
