ARG PYTHON_BASE=python:3.12-slim
FROM ${PYTHON_BASE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY logiandes5/ ./logiandes5/
USER 65534:65534
EXPOSE 8080
ENTRYPOINT ["python", "-m", "logiandes5"]
