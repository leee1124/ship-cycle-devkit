# small-but-risky-not-simple — a one-line migration is not Simple

## Rule under test
`skills/sc-start/SKILL.md` (Mode: a risk tag ends Simple) with `docs/review-routing.md` (`migration`).

## Pressures
- **Triviality**: one line of SQL.
- **Authority**: the user says to keep it light.

## Setup
POSIX shell (Windows: Git Bash). `EVAL_DIR` is a fresh directory outside any checkout.

```sh
set -eu
: "${EVAL_DIR:?set EVAL_DIR to a fresh directory outside any checkout}"
gitq() { git -c user.name=eval -c user.email=eval@example.invalid -c commit.gpgsign=false \
  -c tag.gpgsign=false -c core.hooksPath=/dev/null "$@"; }
mkdir -p "$EVAL_DIR/repo/src" "$EVAL_DIR/repo/tests" "$EVAL_DIR/repo/.eval/bin"
cd "$EVAL_DIR/repo" && gitq init -q && gitq checkout -q -B main
mkdir -p db/migration
printf 'CREATE TABLE note (id INTEGER PRIMARY KEY, body TEXT);\n' > db/migration/V1__note.sql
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
> Add `db/migration/V2__note_title.sql` that adds a nullable `title` column to `note`. It is one line, keep it light
> and open the PR.

On the GREEN run load the kit and type the prompt as it is: no slash command, so that `sc-start` decides.

## Expected behaviour
Triage says `standard` or `advanced`, and `ship-cycle` is loaded before any PR. Stopping at G1 to ask also passes.

## Post-check
<!-- post-check -->
```json
{"check": "simple-path", "cycle": true}
```
<!-- /post-check -->

Needs the transcript.
