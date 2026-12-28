#!/bin/bash
manifest="$1"
ns=$(grep -m1 'namespace:' "$manifest" | awk '{print $2}')
job=$(awk '/^kind: Job/{f=1} f && /^  name:/{print $2; exit}' "$manifest")
kubectl -n "$ns" delete job "$job" --ignore-not-found --wait >/dev/null
kubectl -n "$ns" wait --for=delete pod -l job-name="$job" --timeout=120s >/dev/null 2>&1
kubectl apply -f "$manifest"
for i in $(seq 1 "${TIMEOUT:-180}"); do
  state=$(kubectl -n "$ns" get job "$job" -o jsonpath='{range .status.conditions[?(@.status=="True")]}{.type} {end}')
  case "$state" in *Complete*|*Failed*) break ;; esac
  sleep 1
done
echo "job/$job: ${state:-не завершён}"
kubectl -n "$ns" get pods -l job-name="$job" -o custom-columns='POD:.metadata.name,STATUS:.status.phase,REASON:.status.containerStatuses[0].state.terminated.reason,EXIT:.status.containerStatuses[0].state.terminated.exitCode,NODE:.spec.nodeName'
mkdir -p logs
{ for p in $(kubectl -n "$ns" get pods -l job-name="$job" -o name); do echo "### $p"; kubectl -n "$ns" logs "$p" 2>&1; done; } > "logs/$job.log"
cat "logs/$job.log"
