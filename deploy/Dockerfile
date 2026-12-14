FROM python:3.12-slim
WORKDIR /studio
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-studio.txt .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements-studio.txt
COPY scripts/ scripts/
COPY field-guide/ field-guide/
USER 20191:20191
ENTRYPOINT ["python", "scripts/hosted_server.py", "--config", "/etc/studio.json", "--data", "/data", "--sockets", "/run/shadow-cauldron"]
