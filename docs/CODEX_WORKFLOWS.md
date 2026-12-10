# Caveman and Superpowers in Codex

The VEBAY repository keeps Superpowers in `.codex-plugin/skills/` and the Caveman skill in `.agents/skills/caveman/`. Caveman was copied from [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) at commit `41d4d9afb04a62a4ced3285326998b44895493b1`. The local sparse clone is `tools/vendor/caveman/`; it is ignored by the outer Git repository. The vendored skill and license remain in the repository.

Run `powershell -ExecutionPolicy Bypass -File scripts/install_codex_workflows.ps1` from this repository to copy missing skills into the current Windows user's Codex home and add an idempotent global `AGENTS.md` block. Existing skills and other global instructions are preserved. Repeat this step under another Windows user or on another machine after copying the repository. Switching Codex accounts inside the same Windows profile uses the same Codex home.

The Caveman Codex installer also installs a `SessionStart` hook under `~/.codex/caveman/` and registers it in `~/.codex/hooks.json`. Codex may require trusting that hook once through `/hooks`; the global and repository `AGENTS.md` instructions provide the workflow even before hook trust. The hook changes response style, not VEBAY's renderer, model routing, or media pipeline.

Superpowers guides task execution. Caveman keeps replies concise without dropping facts or video QA evidence. The user can turn off Caveman style in any chat by saying `stop caveman`.
