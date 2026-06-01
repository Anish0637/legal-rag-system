#!/usr/bin/env bash

set -euo pipefail

if [[ $# -lt 2 ]]; then
  echo "Usage: $0 <user_id> <conversation_id>"
  echo "Example: $0 user-final-2 conv-final-2"
  exit 1
fi

USER_ID="$1"
CONVERSATION_ID="$2"

echo "== Docker Services =="
docker compose ps

echo
echo "== API Health =="
curl -s http://localhost:8000/health | jq .

echo
echo "== Redis Snapshot =="
echo "DBSIZE:"
docker compose exec redis redis-cli DBSIZE

echo
echo "Summary key:"
SUMMARY_KEY="memory:session:${USER_ID}:${CONVERSATION_ID}:summary"
docker compose exec redis redis-cli TYPE "$SUMMARY_KEY"
docker compose exec redis redis-cli GET "$SUMMARY_KEY"

echo
echo "Messages key:"
MESSAGES_KEY="memory:session:${USER_ID}:${CONVERSATION_ID}:messages"
docker compose exec redis redis-cli TYPE "$MESSAGES_KEY"
docker compose exec redis redis-cli LRANGE "$MESSAGES_KEY" 0 -1

echo
echo "== Postgres Snapshot =="
docker compose exec postgres psql -U legalrag -d legalrag -c "SELECT conversation_id, user_id, created_at, last_activity_at FROM conversations WHERE conversation_id='${CONVERSATION_ID}';"
docker compose exec postgres psql -U legalrag -d legalrag -c "SELECT role, LEFT(content, 200) AS content_preview, created_at FROM conversation_messages WHERE conversation_id='${CONVERSATION_ID}' AND user_id='${USER_ID}' ORDER BY created_at;"
