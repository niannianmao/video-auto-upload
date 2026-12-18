#!/bin/bash
# Docker 容器启动入口（单容器同时跑 Web 后端 + MCP 服务）。
# 1) 首次启动自动建库（幂等，重复执行不会破坏已有数据）
# 2) 同时拉起 sau_backend.py(5409) 与 mcp_server.py(8000)
# 3) 任一进程退出则终止另一个并让容器退出，交由 restart 策略重启
#
# 注意：/app/db 会被宿主机目录挂载覆盖，镜像里的 db/createTable.py 可能不可见，
# 所以这里用内联 Python 直接建表，路径写死为 /app/db/database.db。
set -e

cd /app

echo "[entrypoint] 初始化数据库（幂等）..."
python - <<'PYEOF'
import sqlite3
from pathlib import Path

db_path = Path("/app/db/database.db")
db_path.parent.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(db_path)
cur = conn.cursor()

cur.execute('''
    CREATE TABLE IF NOT EXISTS user_info (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type INTEGER NOT NULL,
        filePath TEXT NOT NULL,
        userName TEXT NOT NULL,
        status INTEGER DEFAULT 0
    )
''')

cur.execute('''
    CREATE TABLE IF NOT EXISTS file_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        filesize REAL,
        upload_time DATETIME DEFAULT CURRENT_TIMESTAMP,
        file_path TEXT
    )
''')

conn.commit()
conn.close()
print("[entrypoint] 数据库就绪:", db_path)
PYEOF

# MCP 用回环地址访问同容器内的后端（不再是跨容器的服务名）
export SAU_BACKEND_URL="${SAU_BACKEND_URL:-http://127.0.0.1:5409}"

# 启动两个服务，日志都走容器 stdout
echo "[entrypoint] 启动 sau_backend.py（5409）与 mcp_server.py（8000）..."
python -u sau_backend.py &
BACKEND_PID=$!
python -u mcp_server.py &
MCP_PID=$!

# 任一进程退出 -> 停掉另一个 -> 容器退出（触发 restart: unless-stopped）
cleanup() {
    echo "[entrypoint] 检测到服务退出，正在停止其它进程..."
    kill "$BACKEND_PID" "$MCP_PID" 2>/dev/null || true
    wait "$BACKEND_PID" 2>/dev/null || true
    wait "$MCP_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# wait -n：任一子进程结束即返回。bash 4.3+ 支持（镜像内为 Debian bash 5.x）。
wait -n "$BACKEND_PID" "$MCP_PID"
