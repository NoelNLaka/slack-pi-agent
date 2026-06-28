FROM node:20-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-pip git ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

# Pi coding agent CLI
RUN npm install -g @mariozechner/pi-coding-agent

# Python deps: Slack Bolt + HTTP
RUN pip3 install --no-cache-dir --break-system-packages "slack_bolt>=1.18.0" "httpx>=0.25.0"

WORKDIR /app
COPY slack_app.py models.json start.sh ./
RUN chmod +x start.sh

ENV WORKSPACE=/workspace
CMD ["./start.sh"]
