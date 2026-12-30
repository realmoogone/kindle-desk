FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends chromium openssh-client fonts-noto-cjk tzdata && rm -rf /var/lib/apt/lists/* && pip install --no-cache-dir pillow
ENV KINDLE_DESK_HOME=/data CHROME_BIN=/usr/bin/chromium PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY scripts scripts
COPY kindle kindle
COPY assets assets
CMD ["python", "scripts/desk.py", "run"]
