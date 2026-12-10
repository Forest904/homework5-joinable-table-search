FROM python:3.12-slim
RUN pip install --no-cache-dir pyarrow==23.0.1
WORKDIR /app
COPY descriptions.py .
ENTRYPOINT ["python", "descriptions.py"]
