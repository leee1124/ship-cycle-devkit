# Reusing servers, dependencies and installs in QA

Part of the `sc-qa` skill, kept here so that the skill stays short. Read it when overlay `env` sets `reuseDevServer`, `sharedNodeModules` or `reuseE2EInstall`.

<!-- part:begin (validate.py reads the text below in place of the marker in the skill) -->
In a continuous run, a fresh worktree → dep install → server boot → e2e install *every cycle* dominates
wall-clock. When overlay `env` opts in, reuse instead of re-spinning — but never at the cost of a real
check:
- **Reuse a running dev server** (`env.reuseDevServer` — a bare port, `{port, healthPath}`, or `true` to
  auto-detect): if a server is already healthy, drive QA against it instead of booting a fresh one. Boot
  clean only when the change needs isolation (schema/migration, a server-config or dependency change) or
  the health check fails.
- **Share the dep store across worktrees** (`env.sharedNodeModules`): a pnpm store or a linked
  `node_modules` so each per-stack worktree doesn't re-download the full tree (see PREFLIGHT). This is the
  one knob here that is **destructive on teardown**: a linked `node_modules` is a path by which a
  recursive delete of a worktree reaches into the shared store and wipes it for every other consumer. (A
  pnpm content-addressable store shares by *hardlink* and is not exposed to this — but you rarely know
  from the cycle which form the project used, so the rule applies either way.) Turning this on means
  **stopping to read sc-ship's Cleanup (G13) step 1 and running its link sweep before any worktree is
  deleted** — the rule without its commands is not a procedure.
- **Reuse one e2e install** (`env.reuseE2EInstall`): Playwright browser binaries are cached — reuse a
  single e2e package install rather than `npm ci`-ing it per worktree.

These are **speed knobs, not correctness ones**: if a reused server or its residual state could mask the
change under test, boot clean and say so. Absent the `env` section, always spin up fresh.
