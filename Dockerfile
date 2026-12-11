FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home campus
COPY app.py cloud_start.py intelligence.py ./
COPY templates ./templates
COPY static ./static
USER campus
ENV PYTHONUNBUFFERED=1
CMD ["python", "cloud_start.py"]
