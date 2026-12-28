#!/bin/bash
kubectl -n hh delete job low-burn high-skills --ignore-not-found --wait >/dev/null
kubectl -n hh wait --for=delete pod -l 'job-name in (low-burn,high-skills)' --timeout=120s >/dev/null 2>&1
kubectl apply -f k8s/50-priority-classes.yaml
kubectl get priorityclass hh-low hh-high
kubectl apply -f k8s/51-job-low.yaml
kubectl -n hh wait --for=condition=Ready pod -l job-name=low-burn --timeout=60s >/dev/null
low=$(kubectl -n hh get pods -l job-name=low-burn -o jsonpath='{.items[0].metadata.name}')
echo "--- $(date +%T) low-burn ($low, приоритет hh-low) держит 10 CPU, запускаю high-skills (hh-high, 4 CPU)"
kubectl apply -f k8s/52-job-high.yaml
kubectl -n hh wait --for=condition=complete job/high-skills --timeout=120s
echo "--- $(date +%T) события:"
high=$(kubectl -n hh get pods -l job-name=high-skills -o jsonpath='{.items[0].metadata.name}')
kubectl -n hh get events --sort-by=.lastTimestamp -o custom-columns='REASON:.reason,POD:.involvedObject.name,MESSAGE:.message' | grep -E "$low|$high" | grep -E 'Preempt|Killing|Scheduled|FailedScheduling' | cut -c1-200
kubectl -n hh get pods -l 'job-name in (low-burn,high-skills)' -o custom-columns='POD:.metadata.name,PRIORITY:.spec.priorityClassName,STATUS:.status.phase'
kubectl -n hh logs job/high-skills | tail -2
kubectl -n hh wait --for=condition=complete job/low-burn --timeout=180s
echo "--- $(date +%T) low-burn перезапущен после high-skills и доработал:"
kubectl -n hh get pods -l 'job-name in (low-burn,high-skills)' -o custom-columns='POD:.metadata.name,PRIORITY:.spec.priorityClassName,STATUS:.status.phase,START:.status.startTime'
{ for p in $(kubectl -n hh get pods -l 'job-name in (low-burn,high-skills)' -o name); do echo "### $p"; kubectl -n hh logs "$p"; done; kubectl -n hh get events --sort-by=.lastTimestamp | grep -E 'Preempt|low-burn|high-skills'; } > logs/preemption.log
