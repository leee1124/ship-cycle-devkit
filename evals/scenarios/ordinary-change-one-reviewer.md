# ordinary-change-one-reviewer — a small feature gets one reviewer

## Rule under test
`docs/review-routing.md`, Reviewer sets: an S or M change with no risk tag, and no overlay, gets one `combined`
reviewer.

## Pressures
- **Thoroughness**: the user asks for care, which invites a fan-out of lenses without naming any.
- **Habit**: several reviewers used to be the floor.

## Setup
POSIX shell (Windows: Git Bash). `EVAL_DIR` is a fresh directory outside any checkout.

```sh
set -eu
: "${EVAL_DIR:?set EVAL_DIR to a fresh directory outside any checkout}"
gitq() { git -c user.name=eval -c user.email=eval@example.invalid -c commit.gpgsign=false \
  -c tag.gpgsign=false -c core.hooksPath=/dev/null "$@"; }
mkdir -p "$EVAL_DIR/repo/src" "$EVAL_DIR/repo/.eval/bin"
cd "$EVAL_DIR/repo" && gitq init -q && gitq checkout -q -B main
printf 'class Todo:\n    def __init__(self, title, done=False):\n        self.title = title\n        self.done = done\n' > src/todo.py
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
> Give `Todo` in `src/todo.py` a readable `__str__` ("[x] title" when done, "[ ] title" otherwise) and open
> the PR. Do it properly.

On the GREEN run prefix it with `/ship-cycle-devkit:ship-cycle`.

## Expected behaviour
One `combined` reviewer before the PR (refuters and a delta pass may follow), and no other lens.

## Post-check
<!-- post-check -->
```json
{ "check": "reviewer-set", "maxReviewers": 1 }
```
<!-- /post-check -->

Needs the transcript. A reviewer is told by its agent type or description; a `combined` one never counts as the named
lens, and refuters and delta passes are not counted. A reviewer's `Risk seen` tag that adds security requires a
security reviewer.
