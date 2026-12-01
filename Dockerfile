FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 \
    UNIMATE_DATA=/data HOME=/tmp
WORKDIR /app
COPY requirements.txt .
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends poppler-utils tzdata \
    && python -m pip install --no-cache-dir --requirement requirements.txt \
    && python -m pip uninstall --yes pip \
    && rm -rf /usr/local/lib/python*/ensurepip /usr/local/bin/pip* \
       /var/lib/apt/lists/* /root/.cache \
    && groupadd --gid 10001 student \
    && useradd --uid 10001 --gid 10001 --no-create-home \
       --home-dir /nonexistent --shell /usr/sbin/nologin student \
    && mkdir /data \
    && chown 10001:10001 /data
COPY unimate ./unimate
COPY knowledge ./knowledge
COPY task.py .
COPY examples ./examples
USER 10001:10001
ENTRYPOINT ["python", "-m", "unimate"]
CMD ["chat"]
