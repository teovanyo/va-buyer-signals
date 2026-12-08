FROM python:3.12-slim

RUN pip install --no-cache-dir "tools-registry[proxy]==0.28.0"

WORKDIR /app
COPY monitor.json scan.py loop.py /app/
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENV MONITOR_DATA_DIR=/data
VOLUME ["/data"]

CMD ["/entrypoint.sh"]
