ARG BUILD_FROM=debian:trixie-slim
FROM ${BUILD_FROM}

ENV PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates openssl python3 python3-pip \
    && python3 -m pip install --break-system-packages --upgrade \
        acme \
        certbot \
        certbot-dns-azure \
        certbot-dns-multi \
        cryptography \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY run.py /run.py

ENTRYPOINT ["python3", "/run.py"]
