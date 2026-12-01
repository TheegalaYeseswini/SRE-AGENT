FROM python:3.12-slim

WORKDIR /service
COPY demo-services/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY demo-services/app.py ./app.py

EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
