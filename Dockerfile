FROM python:3.12-slim AS dependencies

ENV PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY backend/requirements.txt backend/requirements-postgres.txt ./backend/
RUN python -m venv /opt/brand-venv && \
    /opt/brand-venv/bin/python -m pip install --no-cache-dir --upgrade pip==26.3.1 && \
    /opt/brand-venv/bin/pip install --no-cache-dir -r backend/requirements-postgres.txt

FROM python:3.12-slim AS runtime

ENV PATH="/opt/brand-venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    BRAND_PLATFORM_DATA_DIR=/data
RUN python -m pip uninstall -y pip setuptools && \
    groupadd --gid 10001 brand && useradd --uid 10001 --gid 10001 --no-create-home brand && \
    mkdir -p /data && chown brand:brand /data
COPY --from=dependencies /opt/brand-venv /opt/brand-venv
COPY backend/brand_platform /app/backend/brand_platform
COPY skills /app/skills
COPY marketplace.json /app/marketplace.json
WORKDIR /app/backend
USER brand
EXPOSE 8001
CMD ["python", "-m", "brand_platform", "--port", "8001"]

FROM runtime AS worker
USER root
RUN apt-get update && apt-get install -y --no-install-recommends iptables util-linux && \
    rm -rf /var/lib/apt/lists/*
COPY docker/worker-entrypoint.sh /usr/local/bin/worker-entrypoint.sh
RUN chmod 0555 /usr/local/bin/worker-entrypoint.sh
ENTRYPOINT ["/usr/local/bin/worker-entrypoint.sh"]
CMD ["python", "-m", "brand_platform.durable_jobs", "worker"]

FROM runtime AS api
USER root
RUN apt-get update && apt-get install -y --no-install-recommends socat && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /run/brand && chown brand:brand /run/brand
COPY docker/api-supervisor.py /usr/local/bin/api-supervisor.py
USER brand
CMD ["python", "/usr/local/bin/api-supervisor.py"]
