FROM python:3.12-slim

WORKDIR /app
COPY executor/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY executor ./executor
COPY sre_agent ./sre_agent

CMD ["python", "-m", "executor.worker"]
