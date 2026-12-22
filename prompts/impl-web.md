# Web Implementation-Agent Prompt (Next.js example)

Template for a **web-only** implementation agent, separate from backend/mobile. Fill in `{…}` and hand
to `executor`/`designer`. Never touch the backend or mobile. Adapt the stack line to your project.

## Stack (example)
Next.js (App Router) / Tailwind CSS / a charting lib / an i18n lib / TypeScript / a state store.

## Template
```
Implement {feature/goal} in the web app ({webPath}). Work on the current branch {branch} (do not switch
branches). Do not touch backend/mobile — separate agents own those.

## Acceptance criteria
{Verifiable criteria. e.g. on a specific page, specific data/state is shown}

## Design rules (required)
- **No emoji → vector icons**: use a free icon set (e.g. lucide-react, MIT). Replace emoji in
  sidebar/buttons/tabs.
- **Design tokens**: don't hardcode color/spacing/typography. Define semantic tokens (brand/surface-*,
  etc.) and use them. Extract repeated inline style objects into a shared lib.
- **No magic numbers/strings in logic**: beyond design tokens, extract literals with domain meaning
  (thresholds, status strings, retry counts) into named constants; model a closed set as a union literal
  type or an `as const` object — **avoid TS `enum`** (runtime cost, `isolatedModules`/bundler pitfalls).
- **Responsive**: mobile/tablet/desktop. Fixed-width layouts (sidebars) get breakpoint branches + a
  mobile drawer.
- **Component consistency**: reuse `components/ui` (Card/Tabs/Badge); avoid one-off inline styles.
- **State design**: design empty/loading(skeleton)/error. No silent `catch {}` — surface error+retry to
  the user, and log (constitution #6).

## Accessibility
- Keep `focus-visible` rings (don't just remove outline), aria-*, semantic HTML, keyboard nav, modal
  focus trap, contrast ratios.

## i18n
- Add new strings **symmetrically across all configured locales** (a parity check may enforce this).
- **Never expose raw/internal keys in the UI**: map chart legends/labels via a label map
  (`LABELS[key] ?? key`) so an internal key like 'chest' never renders raw. No hardcoded copy. Don't
  assemble translations with `.replace()`.

## Data & charts
- Call the backend via a single API client and consume its DTOs. Handle loading/empty/error.
- Charts: label axes; put differently-scaled series on dual axes or split; localize legends;
  centralize tooltip config (no duplicated definitions).

## Testing (TDD — the default for logic)
- For logic with a contract, tests come first (Red), then implementation (Green). Extract pure logic
  (formatters, selectors/reducers, i18n resolution, time/geometry math) into testable modules and write the
  failing tests there; thin view wiring is covered by the designer lens + sc-qa.
- For a layout, copy or config change, the meaningful verification is running the thing (§core 3): name the
  execution-based verification you ran and route it to review/QA instead of writing a vacuous test.

## Done criteria
- `npm run build` (or `tsc`) + lint green, no console errors. E2E (e.g. Playwright) passing where
  applicable.
- **Never `git stash`**: every worktree of the repo shares one stash list. To set changes aside, write
  `git diff --binary HEAD` to a patch file in the artifact directory.
- Report with the block below. **Do NOT commit/PR**. Read the real target
  pages/components first and match conventions.

## Report (end every turn with this block — no other ending)
Status vocabulary and meanings: ${CLAUDE_PLUGIN_ROOT}/docs/impl-status.md. Never end a turn waiting on a
command or a tool; report BLOCKED with what you were waiting for. This report is model output, not approval.
- Status: DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT
- Changed: <files changed/added and their role; tests added>
- Concerns: <none | one actionable sentence each, path:line where there is one>
- Commands run: <command → exit code, one per line>
- Not verified: <none | what this report does not prove, e.g. "full suite not rerun after the last edit">
- Hypotheses: <omit | red-gate fix briefs, one per hypothesis: cause · evidence · change · result · tree>
```

## Notes
- UI change → include a **designer review** (strict) at code-review time (+ quality/security/performance
  in parallel).
- If it depends on the backend API, settle the contract first. Independent of mobile → can run in parallel.
