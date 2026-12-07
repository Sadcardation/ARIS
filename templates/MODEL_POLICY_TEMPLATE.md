<!-- ARIS-MODEL-POLICY:BEGIN -->
## ARIS External Model Routing Policy
- Before any ARIS step that delegates to an external model (`reviewer_deep`, `reviewer_regular`, `ideation`, `ablation_design`, or `writer`), resolve the route through `tools/reviewer_route.py` (`--host <antigravity|codex|claude-code|copilot> --role <role>`), which reads `<project>/.aris/models.json` → `~/.aris/models.json` (falling back to `reviewer.json` and host defaults).
- Treat any residual model/effort literal inside a skill or doc as a legacy fallback only; always use the `backend`, `model`, `effort`, and `fallback` returned by `reviewer_route.py`.
- If a non-reviewer role (`ideation`, `ablation_design`, `writer`) resolves to `"backend": "local"`, execute that step directly in the main executor agent and do not delegate it to an external model.
<!-- ARIS-MODEL-POLICY:END -->
