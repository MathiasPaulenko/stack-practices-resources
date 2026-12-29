# stack-practices-resources - Agent Guidelines

Companion repository of [stack-practices-web](../stack-practices-web/AGENTS.md): runnable evidence, labs, fixtures and verification harnesses for the site's resources. The web repo's AGENTS.md applies in full; this file only adds what is specific to this repo.

## Workspace Hygiene (Mandatory)

- **Everything stays inside this repo or the web repo.** Every file an agent creates — logs, temp output, downloaded artifacts — MUST live inside `D:\Proyectos\codigo\stack-practices-resources\` or `D:\Proyectos\codigo\stack-practices-web\`. Never write to `C:\`, `%TEMP%`/`/tmp`, the home directory, the Desktop, or any drive root.
- Lab outputs belong inside each resource's own directory (`resources/{type}/{topic}/{slug}/`), never loose at the repo root.

## Evidence Rules

- Measured numbers must come from real reproducible runs. Never invent or edit measurements by hand.
- Verification runs regenerate artifacts: after reproducing a lab, check `git status` and restore the repo clean (`git checkout -- <path>`) unless the regeneration itself is the intended change. Outputs with embedded timestamps or machine paths are expected to differ in bytes; what must hold is that oracles pass.
- Do not commit unless the user explicitly says so.
