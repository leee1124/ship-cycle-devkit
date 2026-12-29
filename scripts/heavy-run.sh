#!/usr/bin/env bash
# Runs one one-shot heavy job under a shared slot lock (docs/heavy-work.md).
# usage: LOCK=/path/base [N=1] [HEAVY_WAIT=540] [HEAVY_MAX=5400] [HEADROOM_MB=2048] heavy-run.sh <cmd> [args...]
# HEAVY_MAX: seconds the job may run (0 = no limit); HEAVY_GRACE: seconds between TERM and KILL (30).
# INT, TERM or HUP to this script ends the job as well. The job may read stdin from a pipe or file, not from a terminal.
# exit: the job's own code | 96 ran past HEAVY_MAX and was ended: counts as not run | 97 low headroom, not run
#       | 98 lock error, unset lock or bad setting, not run | 99 wait timed out, not run
say() { echo "heavy: $*" >&2; }
[ $# -gt 0 ] || { say "no command given"; exit 98; }
[ -n "${LOCK:-}" ] || { say "heavyLock unset"; exit 98; }
[ -n "${SC_HEAVY_HELD:-}" ] && exec "$@"              # nested: outermost launcher holds the slot
n=${N:-1}; max=${HEAVY_MAX:-5400}; grace=${HEAVY_GRACE:-30}; wait_s=${HEAVY_WAIT:-540}
case "$max$grace$n$wait_s" in *[!0-9]*) say "N, HEAVY_MAX, HEAVY_GRACE and HEAVY_WAIT take whole numbers"; exit 98;; esac
end=$((SECONDS + wait_s))

# The job loses the lock fd, `timeout` keeps it: a daemon the job starts cannot hold the slot, and a wrapper that is
# killed outright leaves the slot held for as long as the job runs.
# shellcheck disable=SC2016
drop_fd='fd=$1; shift; eval "exec $fd>&-"; exec "$@"'

run_job() {                                           # $1 = slot, rest = command
  local slot=$1 rc began job sig=; shift
  if ! command -v timeout >/dev/null; then            # macOS without coreutils: no limit, and stop the job itself
    [ "$max" -gt 0 ] && say "no timeout command: running without a time limit"
    SC_HEAVY_HELD="$slot" bash -c "$drop_fd" heavy-job "$fd" "$@"; return $?
  fi
  began=$SECONDS
  # timeout leads a process group of its own, so only the job is ever signalled. 0 = no limit.
  SC_HEAVY_HELD="$slot" timeout -k "$grace" "$max" bash -c "$drop_fd" heavy-job "$fd" "$@" <&0 &
  job=$!
  trap 'sig=2;  kill -TERM "$job" 2>/dev/null' INT    # a background job ignores INT, so it gets TERM
  trap 'sig=15; kill -TERM "$job" 2>/dev/null' TERM
  trap 'sig=1;  kill -TERM "$job" 2>/dev/null' HUP
  # Name, start, limit and the PID to signal. Never the arguments: they may hold a secret.
  printf '%s %s %s %s\n' "$(date +%s)" "$max" "$job" "${1##*/}" >"$slot.info"
  while :; do wait "$job"; rc=$?; kill -0 "$job" 2>/dev/null || break; done    # a trap interrupts wait
  if [ -n "$sig" ]; then
    end_group "$job"; rc=$((128 + sig))
  elif [ "$max" -gt 0 ] && [ $((SECONDS - began)) -ge "$max" ] && { [ $rc -eq 124 ] || [ $rc -eq 137 ]; }; then
    end_group "$job"; say "ended ${1##*/} after $max s (HEAVY_MAX): not run"; rc=96
  fi
  rm -f "$slot.info"
  return $rc
}

end_group() {                                         # children that outlived the main process of an ended job
  local until=$((SECONDS + grace))
  while kill -0 -- "-$1" 2>/dev/null; do
    [ $SECONDS -ge $until ] && { kill -KILL -- "-$1" 2>/dev/null; return; }
    sleep 0.1
  done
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
