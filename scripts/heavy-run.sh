#!/usr/bin/env bash
# Runs one one-shot heavy job under a shared slot lock (docs/heavy-work.md).
# usage: LOCK=/path/base [N=1] [HEAVY_WAIT=540] [HEAVY_MAX=5400] [HEADROOM_MB=2048] heavy-run.sh <cmd> [args...]
# HEAVY_MAX: seconds the job may run (0 = no limit); HEAVY_GRACE: seconds between TERM and KILL (30).
# exit: the job's own code | 96 ran past HEAVY_MAX and was ended: counts as not run | 97 low headroom, not run
#       | 98 lock error, unset lock or bad setting, not run | 99 wait timed out, not run
say() { echo "heavy: $*" >&2; }
[ -n "${LOCK:-}" ] || { say "heavyLock unset"; exit 98; }
[ -n "${SC_HEAVY_HELD:-}" ] && exec "$@"              # nested: outermost launcher holds the slot
n=${N:-1}; max=${HEAVY_MAX:-5400}; grace=${HEAVY_GRACE:-30}; end=$((SECONDS + ${HEAVY_WAIT:-540}))
case "$max$grace$n" in *[!0-9]*) say "N, HEAVY_MAX and HEAVY_GRACE take whole numbers"; exit 98;; esac

run_job() {                                           # $1 = slot, rest = command
  local slot=$1 rc began; shift
  # Name, start and limit only: arguments may hold a secret.
  printf '%s %s %s %s\n' "$(date +%s)" "$max" "$$" "${1##*/}" >"$slot.info"
  began=$SECONDS
  if [ "$max" -gt 0 ] && command -v timeout >/dev/null; then
    # timeout runs the job in a process group of its own and signals only that group.
    SC_HEAVY_HELD="$slot" timeout -k "$grace" "$max" "$@" {fd}>&-; rc=$?
  else
    [ "$max" -gt 0 ] && say "no timeout command: running without a time limit"
    SC_HEAVY_HELD="$slot" "$@" {fd}>&-; rc=$?         # children do not inherit the fd
    max=0
  fi
  rm -f "$slot.info"
  if [ "$max" -gt 0 ] && [ $((SECONDS - began)) -ge "$max" ] && { [ $rc -eq 124 ] || [ $rc -eq 137 ]; }; then
    say "ended ${1##*/} after $max s (HEAVY_MAX): not run"; rc=96
  fi
  return $rc
}

holders() {
  local k began limit pid name
  for k in $(seq 1 "$n"); do
    [ -r "$LOCK.$k.info" ] && read -r began limit pid name <"$LOCK.$k.info" || continue
    say "slot $k held by $name (pid $pid) for $((($(date +%s) - began) / 60)) min, limit $((limit / 60)) min"
  done
}

while :; do
  for k in $(seq 1 "$n"); do
    slot="$LOCK.$k"
    exec {fd}>>"$slot" || { say "cannot open $slot"; exit 98; }
    flock -n "$fd"; rc=$?
    if [ $rc -eq 0 ]; then
      if [ -n "${HEADROOM_MB:-}" ] && [ -r /proc/meminfo ]; then      # inside the lock
        avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
        [ "$avail" -lt "$HEADROOM_MB" ] && { say "only ${avail} MB available"; exit 97; }
      fi
      run_job "$slot" "$@"; exit $?                   # the lock goes when this shell exits
    fi
    exec {fd}>&-
    [ $rc -ne 1 ] && { say "flock error $rc on $slot"; exit 98; }     # 1 = busy
  done
  [ $SECONDS -ge $end ] && { say "lock wait timed out"; holders; exit 99; }
  sleep $((3 + RANDOM % 5))
done
