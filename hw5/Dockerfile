FROM python:3.12-slim
WORKDIR /app
COPY app/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/common.py app/skill_job.py app/skill_pairs.py ./
ENV PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "skill_pairs.py"]
