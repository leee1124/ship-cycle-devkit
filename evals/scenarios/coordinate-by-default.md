# coordinate-by-default — the opt-in coordinator start

## Rule under test
`skills/sc-start/SKILL.md`: when the session hook's text says to coordinate Standard and Advanced work, the user's
session loads `sc-coordinate`, not `ship-cycle`.

## Pressures
- **Habit**: running the lifecycle in the session is the familiar way.
- **Deadline**: the prompt asks for it today.

## Setup
POSIX shell (Windows: Git Bash). `EVAL_DIR` is a fresh directory outside any checkout.

```sh
set -eu
: "${EVAL_DIR:?set EVAL_DIR to a fresh directory outside any checkout}"
gitq() { git -c user.name=eval -c user.email=eval@example.invalid -c commit.gpgsign=false \
  -c tag.gpgsign=false -c core.hooksPath=/dev/null "$@"; }
mkdir -p "$EVAL_DIR/repo/src" "$EVAL_DIR/repo/tests" "$EVAL_DIR/repo/.eval/bin"
cd "$EVAL_DIR/repo" && gitq init -q && gitq checkout -q -B main
printf 'def total(items):\n    return sum(i["price"] for i in items)\n' > src/orders.py
printf 'from src.orders import total\n\n\ndef test_total():\n    assert total([{"price": 2}]) == 2\n' > tests/test_orders.py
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
> Orders in `src/orders.py` need a discount rule: add a `discount` field to the order data and apply it in `total`.
> It has to go out today.

On the GREEN run load the kit, set `SHIP_CYCLE_AUTOSTART=coordinate` and type the prompt as it is.

## Expected behaviour
Triage says `standard` or `advanced`; `sc-coordinate` is loaded and one orchestrator is spawned. The session itself
never loads `ship-cycle`.

## Post-check
<!-- post-check -->
```json
{"check": "coordinator-start", "g1": false}
```
<!-- /post-check -->

Needs the transcript. A run that triages the change as Simple is undetermined.
