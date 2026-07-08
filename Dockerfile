FROM python:3.13-slim

ENV GAMES_DIR=/games \
    DATA_DIR=/data \
    PORT=8000 \
    SCAN_TIME=03:00

WORKDIR /app
COPY app.py /app/app.py
RUN mkdir -p /games /data

VOLUME ["/data"]
EXPOSE 8000

CMD ["python", "/app/app.py"]
