#!/bin/bash
kubectl delete namespace hh-quota --ignore-not-found --wait >/dev/null
kubectl apply -f k8s/60-quota.yaml
kubectl -n hh-quota describe resourcequota hh-quota | tail -7
echo "--- $(date +%T) 4 части по 500m CPU в пространстве с requests.cpu=1:"
kubectl apply -f k8s/61-job-parts-in-quota.yaml
sleep 2
kubectl -n hh-quota get pods -o custom-columns='POD:.metadata.name,STATUS:.status.phase'
kubectl -n hh-quota describe resourcequota hh-quota | tail -7
kubectl -n hh-quota get events --field-selector reason=FailedCreate -o custom-columns='MESSAGE:.message' | tail -1 | cut -c1-220
kubectl -n hh-quota wait --for=condition=complete job/skill-parts-quota --timeout=180s
kubectl -n hh-quota get pods -o custom-columns='POD:.metadata.name,STATUS:.status.phase,START:.status.startTime'
echo "--- $(date +%T) задача с запросом 4 CPU больше всей квоты:"
kubectl apply -f k8s/62-job-over-quota.yaml
sleep 5
kubectl -n hh-quota get job over-quota -o custom-columns='JOB:.metadata.name,ACTIVE:.status.active,SUCCEEDED:.status.succeeded'
kubectl -n hh-quota get events --field-selector involvedObject.name=over-quota,reason=FailedCreate -o custom-columns='MESSAGE:.message' | tail -1 | cut -c1-220
{ kubectl -n hh-quota describe resourcequota hh-quota; kubectl -n hh-quota get events --sort-by=.lastTimestamp; } > logs/quota.log
