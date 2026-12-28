# ДЗ 5: расчёт пар навыков в Kubernetes

Воронин Илья Андреевич, ИИИ-3-ИнжДан-1-5, вариант 11: DevOps-инженер.

Отчёт: [report/report.pdf](report/report.pdf).

## Что где

| Файл | Что делает |
|---|---|
| `Dockerfile`, `app/` | образ `skill-pairs:1.0` с расчётом навыков, пар и троек из ДЗ 3; режимы `full`, `part`, `merge`, `verify`, `seed`, `burn` |
| `k8s/kind.yaml` | кластер kind: управляющий узел и один рабочий |
| `k8s/10..13-job-full-*.yaml` | расчёт целиком с пределами памяти 128Mi (OOMKilled), 2Gi (замер пика), 256Mi (ниже пика), 336Mi (подобранный) |
| `k8s/20-rustfs.yaml` | RustFS внутри кластера: StatefulSet с четырьмя томами и Service `rustfs` |
| `k8s/21-job-seed.yaml` | переносит данные из RustFS на хосте в RustFS в кластере |
| `k8s/30-job-parts.yaml` | Indexed Job из 4 параллельных задач, каждая считает свою часть файла |
| `k8s/31-job-merge.yaml`, `k8s/32-job-verify.yaml` | сложение частей и сверка с ДЗ 3 |
| `k8s/40-job-cpu-hog.yaml` | задача на 11.5 CPU, из-за которой части ждут процессор |
| `k8s/50..52-*.yaml` | классы приоритета и вытеснение задачи с низким приоритетом |
| `k8s/60..62-*.yaml` | пространство имён с ResourceQuota |
| `run_job.sh`, `measure.sh`, `cpu_wait.sh`, `preempt.sh`, `quota.sh` | запуск сценариев, журналы пишутся в `logs/` |
| `logs/` | журналы всех запусков |

## Как запустить

```bash
kind create cluster --config k8s/kind.yaml
docker build -t skill-pairs:1.0 . && kind load docker-image skill-pairs:1.0 --name hh
kubectl apply -f k8s/00-namespace.yaml
./run_job.sh k8s/10-job-full-oom.yaml
./measure.sh k8s/11-job-full-measure.yaml
./measure.sh k8s/13-job-full-tuned.yaml
kubectl apply -f k8s/20-rustfs.yaml && ./run_job.sh k8s/21-job-seed.yaml
./run_job.sh k8s/30-job-parts.yaml && ./run_job.sh k8s/31-job-merge.yaml && ./run_job.sh k8s/32-job-verify.yaml
./cpu_wait.sh && ./preempt.sh && ./quota.sh
```

Для первых шагов и переноса данных нужен RustFS из ДЗ 3 на хосте (`host.docker.internal:9000`, бакет `hh-lake`).
