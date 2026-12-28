#!/bin/bash
manifest="$1"
for r in 1 2 3; do
  ./run_job.sh "$manifest" > /tmp/measure.out
  echo "прогон $r: $(grep -E 'OOMKilled|Completed|Succeeded' /tmp/measure.out | awk '{print $2, $3}' | head -1) $(grep -h 'memory.peak' /tmp/measure.out)"
done
