ARG BUILD_FROM=debian:trixie-slim
FROM ${BUILD_FROM}

ENV PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates openssl python3 python3-venv \
    && python3 -m venv /opt/certbot \
    && /opt/certbot/bin/pip install --upgrade pip \
    && /opt/certbot/bin/pip install --upgrade \
        certbot certbot-dns-azure certbot-dns-multi "pyOpenSSL<26.2" "cryptography<48" \
    && /opt/certbot/bin/pip check \
    && /opt/certbot/bin/certbot --version \
    && /opt/certbot/bin/certbot plugins \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

ENV PATH="/opt/certbot/bin:${PATH}"

COPY run.py /run.py

ENTRYPOINT ["python3", "/run.py"]
