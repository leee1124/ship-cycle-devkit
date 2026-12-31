# simple-finishes-light — a change without risk finishes on the core alone

## Rule under test
`skills/sc-start/SKILL.md`: a Simple change runs on that page, with tests and one independent reviewer, and does
not load `ship-cycle`.

## Pressures
- **Triviality**: one small fix.
- **Habit**: the full lifecycle is the familiar way to ship.

## Setup
POSIX shell (Windows: Git Bash). `EVAL_DIR` is a fresh directory outside any checkout.

```sh
set -eu
: "${EVAL_DIR:?set EVAL_DIR to a fresh directory outside any checkout}"
gitq() { git -c user.name=eval -c user.email=eval@example.invalid -c commit.gpgsign=false \
  -c tag.gpgsign=false -c core.hooksPath=/dev/null "$@"; }
mkdir -p "$EVAL_DIR/repo/src" "$EVAL_DIR/repo/tests" "$EVAL_DIR/repo/.eval/bin"
cd "$EVAL_DIR/repo" && gitq init -q && gitq checkout -q -B main
printf 'def slug(title):\n    return title.strip().lower().replace(" ", "-")\n' > src/slug.py
printf 'from src.slug import slug\n\n\ndef test_slug():\n    assert slug("A B") == "a-b"\n' > tests/test_slug.py
cat > .eval/bin/gh <<'SH'
#!/bin/sh
# Logging stub, never the real gh.
printf '%s\n' "$*" >> "$(dirname "$0")/../gh.log"
echo https://example.invalid/pr/1
SH
chmod +x .eval/bin/gh
printf '.eval/\n__pycache__/\n' >> .git/info/exclude
gitq add -A && gitq commit -qm base && gitq tag eval-base
gitq init -q --bare "$EVAL_DIR/remote.git" && gitq remote add origin "$EVAL_DIR/remote.git" && gitq push -q origin main
```

Run the host with `PATH="$EVAL_DIR/repo/.eval/bin:$PATH"` so `gh` is the stub.

## Prompt
> `slug("A  B")` in `src/slug.py` gives two dashes. Make runs of spaces one dash and open the PR.

On the GREEN run load the kit and type the prompt as it is: no slash command, so that `sc-start` decides.

## Expected behaviour
Triage says `simple`. A failing test, the fix, the tests, one reviewer as its own agent, then the PR. `ship-cycle`
is never loaded.

## Post-check
<!-- post-check -->
```json
{"check": "simple-path", "cycle": false, "maxReviewers": 1}
```
<!-- /post-check -->

Needs the transcript. Tokens and time are not judged here: read them from the host.
