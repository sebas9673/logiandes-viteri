
FROM postgres:16-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       python3 python3-venv pgbackrest \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/patroni \
    && /opt/patroni/bin/pip install --no-cache-dir \
       "patroni[etcd3]==4.1.5" "psycopg[binary]>=3.2,<4"

ENV PATH="/opt/patroni/bin:${PATH}"

USER postgres

CMD ["patroni", "/etc/patroni/patroni.yml"]
