#!/bin/sh
# Runs every suite, three browsers each. Four at once if 8 GB of memory is free, otherwise two at a time.
cd "$(dirname "$0")/.." || exit 1
out=$(mktemp -d); bad=0
[ "$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)" -ge 8 ] && groups="today,week,projects,core new,ui" || groups="today,week projects,core new,ui"
for g in $groups; do
  l=$(echo "$g" | tr , ' ')
  for s in $l; do (python3 "tests/test_$s.py" >"$out/$s" 2>&1; echo $? >"$out/$s.code") & done; wait
  for s in $l; do echo "== $s"; grep -v '^PASS' "$out/$s"; [ "$(cat "$out/$s.code")" = 0 ] || bad=1; done
done
rm -r "$out"; exit $bad
