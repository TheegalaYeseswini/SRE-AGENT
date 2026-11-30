FROM python:3.12-slim

WORKDIR /app
COPY week1-sample-app/api/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY week1-sample-app/api/app.py .
COPY week1-sample-app/api/week2.py .
COPY week1-sample-app/api/week3.py .
COPY week1-sample-app/api/week4_5.py .
COPY week1-sample-app/api/week6_7.py .
COPY sre_agent ./sre_agent

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
