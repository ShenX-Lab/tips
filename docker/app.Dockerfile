# syntax=docker/dockerfile:1
# TIPS 单容器镜像：nginx(静态站 + 反代) + gunicorn(Django) + foldseek/mmseqs/blast+
# SQLite and external data live outside the image.

FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build-only

FROM ubuntu:24.04 AS base
ARG UBUNTU_MIRROR=mirrors.aliyun.com
ARG DEBIAN_FRONTEND=noninteractive
RUN sed -i -e "s|archive.ubuntu.com|${UBUNTU_MIRROR}|g" \
           -e "s|security.ubuntu.com|${UBUNTU_MIRROR}|g" /etc/apt/sources.list.d/ubuntu.sources \
    && apt-get -o Acquire::Retries=3 update \
    && apt-get install -y --no-install-recommends ca-certificates curl libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# ---------- 1. Python 3.12 虚拟环境 ----------
FROM base AS builder
# 国内构建可覆盖：--build-arg PIP_INDEX_URL=https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple
ARG PIP_INDEX_URL=https://pypi.org/simple
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_INDEX_URL=${PIP_INDEX_URL}

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3-venv \
    && python3 -m venv /opt/venv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build
COPY requirements.txt ./
RUN /opt/venv/bin/pip install -r requirements.txt \
    && /opt/venv/bin/pip check


# ---------- 2. 搜索工具链 ----------
FROM base AS tools
ARG FOLDSEEK_URL=https://mmseqs.com/foldseek/foldseek-linux-avx2.tar.gz
ARG MMSEQS_URL=https://mmseqs.com/latest/mmseqs-linux-avx2.tar.gz

RUN mkdir -p /opt/foldseek /opt/mmseqs \
    && curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 600 "$FOLDSEEK_URL" -o /tmp/foldseek.tgz \
    && tar -xzf /tmp/foldseek.tgz -C /opt/foldseek --strip-components=1 \
    && curl -fsSL --retry 3 --retry-delay 2 --connect-timeout 15 --max-time 600 "$MMSEQS_URL" -o /tmp/mmseqs.tgz \
    && tar -xzf /tmp/mmseqs.tgz -C /opt/mmseqs --strip-components=1 \
    && rm -f /tmp/*.tgz

# 构建期校验：二进制能跑才继续
RUN /opt/foldseek/bin/foldseek version && /opt/mmseqs/bin/mmseqs version


# ---------- 3. 运行时 ----------
FROM base AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH=/opt/venv/bin:/opt/foldseek/bin:/opt/mmseqs/bin:$PATH \
    GUNICORN_WORKERS=4

RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 \
        ncbi-blast+ \
        nginx \
        supervisor \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default \
    && mkdir -p /data /tips_db /var/log/nginx

COPY --from=tools /opt/foldseek /opt/foldseek
COPY --from=tools /opt/mmseqs /opt/mmseqs

COPY --from=builder /opt/venv /opt/venv
RUN python -c 'import sqlite3, django, gunicorn, ete3'

WORKDIR /app
COPY mysite/ /app/mysite/
COPY --from=frontend /build/dist/ /app/frontend/dist/
COPY deploy/ /app/deploy/
COPY scripts/backup.py /app/scripts/backup.py
COPY docker/nginx.conf /app/docker/nginx.conf
COPY docker/supervisord.conf /etc/supervisor/supervisord.conf
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod 755 /usr/local/bin/entrypoint.sh && chmod -R a+rX /app && chmod 644 /etc/supervisor/supervisord.conf
ENV TIPS_RUN_DIR=/tmp/tips-run
USER 1000:1000

WORKDIR /app/mysite
EXPOSE 8080

# 走 nginx 探活，等于同时验证 nginx 和 gunicorn
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8080/tips_api/get_server_load/ >/dev/null || exit 1

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
