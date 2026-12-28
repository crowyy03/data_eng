# Только для сборки PDF: docker build -t hh-report report && docker run --rm -v "$PWD":/work hh-report
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-liberation fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir weasyprint==66.0
WORKDIR /work
CMD ["python", "report/build_report.py"]
