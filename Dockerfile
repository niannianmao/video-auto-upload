FROM node:22.21.1 AS builder

WORKDIR /app

RUN npm config set registry https://registry.npmmirror.com

COPY sau_frontend .

RUN npm install

ENV NODE_ENV=production
ENV PATH=/app/node_modules/.bin:$PATH

#   替换前端中的地址
RUN sed -i 's#\${baseUrl}##g' /app/src/views/AccountManagement.vue
RUN sed -i "s#\${import\.meta\.env\.VITE_API_BASE_URL || 'http:\/\/localhost:5409'}##g" /app/src/api/material.js
RUN sed -i 's#localhost:5409##g' /app/.env.production

RUN npm run build


FROM python:3.10.19

WORKDIR /app

ENV PLAYWRIGHT_BROWSERS_PATH=/opt/playwright

# Debian apt 源换国内镜像，加速 apt-get update/install。
# python:3.10.19 基于 Debian bookworm，源在 /etc/apt/sources.list.d/debian.sources（deb822 格式）；
# 用通配 *.sources + sources.list 同时覆盖新旧格式，避免只改 sources.list 却没生效。
RUN set -eux; \
    for f in /etc/apt/sources.list /etc/apt/sources.list.d/*.sources; do \
        if [ -f "$f" ]; then \
            sed -i 's#deb.debian.org#mirrors.tuna.tsinghua.edu.cn#g; s#security.debian.org#mirrors.tuna.tsinghua.edu.cn#g' "$f"; \
        fi; \
    done; \
    apt-get update && apt-get install -y --no-install-recommends libnss3 \
    libnspr4 \
    libdbus-1-3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libatspi2.0-0 \
    libcups2 \
    libdrm2 \
    libpango-1.0-0 \
    libcairo2 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libxkbcommon0 \
    libasound2 && rm -rf /var/lib/apt/lists/*

RUN pip config set global.index-url https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple

COPY requirements.txt requirements.txt
# MCP 包装层依赖（单独文件，避免改动 UTF-16 编码的 requirements.txt）
COPY requirements-mcp.txt requirements-mcp.txt

RUN pip install -r requirements.txt -r requirements-mcp.txt \
    patchright==1.58.2 \
    "opencv-python-headless>=4.13.0.92" \
    "segno>=1.6.6" \
    "tinycss2>=1.4.0,<2"

# Playwright / Patchright 浏览器二进制优先走国内镜像，镜像缺失时回退官方源
ENV PLAYWRIGHT_DOWNLOAD_HOST=https://registry.npmmirror.com/-/binary/playwright
RUN playwright install chromium-headless-shell || (unset PLAYWRIGHT_DOWNLOAD_HOST && playwright install chromium-headless-shell)
RUN patchright install chromium || (unset PLAYWRIGHT_DOWNLOAD_HOST && patchright install chromium)

COPY . .

COPY --from=builder /app/dist/index.html /app
COPY --from=builder /app/dist/assets /app/assets
COPY --from=builder /app/dist/vite.svg /app/assets

RUN cp conf.example.py conf.py

RUN mkdir -p /app/videoFile
RUN mkdir -p /app/cookiesFile

# 5409 = Web 后端；8000 = MCP 服务
EXPOSE 5409 8000

CMD ["bash", "/app/docker-entrypoint.sh"]
