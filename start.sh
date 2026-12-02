#!/usr/bin/env bash
# ==============================================================================
# AutoFixOps — One-Command Stack Launcher
# Starts Docker containers and automatically opens the Streamlit Web Dashboard.
# ==============================================================================
set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

echo "===================================================="
echo "🛡️  AutoFixOps: Autonomous DevOps Remediation Stack"
echo "===================================================="

# 1. Check for port 8501 conflicts (e.g. from previous background containers)
CONFLICTING_CONTAINER=$(docker ps -q --filter "publish=8501" --filter "name!=autofixops" || true)
if [ -n "$CONFLICTING_CONTAINER" ]; then
    echo "⚠️  Found non-AutoFixOps container occupying port 8501. Stopping it..."
    docker stop "$CONFLICTING_CONTAINER" >/dev/null 2>&1 || true
fi

# 2. Launch Docker Compose services
echo "📦 Starting AutoFixOps services (db, redis, api, worker, frontend)..."
docker compose up -d --remove-orphans

# 3. Wait for frontend and backend health
echo "⏳ Waiting for services to become ready..."
for i in {1..30}; do
    if curl -s -f http://localhost:8501 >/dev/null 2>&1 && curl -s -f http://localhost:8000/health >/dev/null 2>&1; then
        echo "✅ Services are live and healthy!"
        break
    fi
    sleep 1
done

# 4. Open web browser automatically
DASHBOARD_URL="http://localhost:8501"
echo "🚀 Opening AutoFixOps Dashboard at $DASHBOARD_URL..."
if command -v xdg-open >/dev/null 2>&1 && [ -n "$DISPLAY" ]; then
    xdg-open "$DASHBOARD_URL" >/dev/null 2>&1 &
elif python3 -m webbrowser "$DASHBOARD_URL" >/dev/null 2>&1; then
    :
else
    echo "👉 Please open your browser at: $DASHBOARD_URL"
fi

echo "===================================================="
echo "   AutoFixOps Dashboard : $DASHBOARD_URL"
echo "   FastAPI Documentation: http://localhost:8000/docs"
echo "===================================================="
echo "Attaching to container logs (Ctrl+C to detach, services will keep running)..."
docker compose logs -f

