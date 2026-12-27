#!/bin/bash
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

PORT=8868
URL="http://127.0.0.1:${PORT}"

echo "========================================================"
echo "🚀 正在启动 Quantitive Research 智能多因子量化终端..."
echo "📂 数据存储目录: ${DIR}/data"
echo "🌐 访问地址: ${URL}"
echo "👉 按 Ctrl + C 可随时停止服务"
echo "========================================================"

# 如果端口已有旧服务，先温和结束
if lsof -ti tcp:${PORT} >/dev/null 2>&1; then
  kill $(lsof -ti tcp:${PORT}) 2>/dev/null || true
  sleep 1
fi

# 2秒后自动用默认浏览器打开量化终端
(sleep 2 && open "${URL}") &

exec "${DIR}/.venv/bin/python" -m uvicorn src.app:app --host 127.0.0.1 --port ${PORT}
