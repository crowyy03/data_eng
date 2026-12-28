#!/bin/bash
kubectl -n hh delete job cpu-hog skill-parts --ignore-not-found --wait >/dev/null
kubectl -n hh wait --for=delete pod -l 'job-name in (cpu-hog,skill-parts)' --timeout=120s >/dev/null 2>&1
kubectl apply -f k8s/40-job-cpu-hog.yaml
kubectl -n hh wait --for=condition=Ready pod -l job-name=cpu-hog --timeout=60s >/dev/null
kubectl apply -f k8s/30-job-parts.yaml
sleep 6
echo "--- $(date +%T) cpu-hog держит 11.5 CPU из 12, части ждут:"
kubectl -n hh get pods -l 'job-name in (cpu-hog,skill-parts)' -o custom-columns='POD:.metadata.name,STATUS:.status.phase,CPU_REQ:.spec.containers[0].resources.requests.cpu'
kubectl -n hh get events --field-selector reason=FailedScheduling,involvedObject.name=$(kubectl -n hh get pods -l job-name=skill-parts -o jsonpath='{.items[0].metadata.name}') -o custom-columns='REASON:.reason,MESSAGE:.message' | cut -c1-140
kubectl describe node hh-worker | grep -A3 'Allocated resources' | tail -1
kubectl -n hh wait --for=condition=complete job/skill-parts --timeout=180s
echo "--- $(date +%T) после завершения cpu-hog:"
kubectl -n hh get pods -l 'job-name in (cpu-hog,skill-parts)' -o custom-columns='POD:.metadata.name,STATUS:.status.phase,START:.status.startTime,END:.status.containerStatuses[0].state.terminated.finishedAt'
{ for p in $(kubectl -n hh get pods -l 'job-name in (cpu-hog,skill-parts)' -o name); do echo "### $p"; kubectl -n hh logs "$p"; done; } > logs/cpu-wait.log
