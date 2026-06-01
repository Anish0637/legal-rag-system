# Redis and Postgres Query Guide

This guide contains copy-paste commands to inspect and query Redis and Postgres in the Docker Compose deployment.

## Prerequisites

- Run commands from project root.
- Make sure services are running:

```bash
docker compose up -d
```

## 1) Quick Health and Service Checks

```bash
docker compose ps
curl -s http://localhost:8000/health | jq .
```

Expected:
- Redis and Postgres should be healthy.
- API health should include `"memory": "healthy"`.

## 2) Redis Query Commands

### Connectivity and key count

```bash
docker compose exec redis redis-cli ping
docker compose exec redis redis-cli DBSIZE
```

### List keys (sample)

```bash
docker compose exec redis redis-cli --scan | head -n 20
```

### Query by user and conversation

Replace values as needed:
- user_id: `user-final-2`
- conversation_id: `conv-final-2`

```bash
USER_ID="user-final-2"
CONVERSATION_ID="conv-final-2"
SUMMARY_KEY="memory:session:${USER_ID}:${CONVERSATION_ID}:summary"
MESSAGES_KEY="memory:session:${USER_ID}:${CONVERSATION_ID}:messages"

docker compose exec redis redis-cli TYPE "$SUMMARY_KEY"
docker compose exec redis redis-cli GET "$SUMMARY_KEY"

docker compose exec redis redis-cli TYPE "$MESSAGES_KEY"
docker compose exec redis redis-cli LRANGE "$MESSAGES_KEY" 0 -1
```

### Redis example output

```text
PONG
(integer) 4
string
"Recent conversation context:\n- User: Summarize key obligations\n- Assistant: ..."
list
1) "{\"role\": \"assistant\", ...}"
2) "{\"role\": \"user\", ...}"
```

## 3) Postgres Query Commands

### Connectivity and schema overview

```bash
docker compose exec postgres psql -U legalrag -d legalrag -c "SELECT current_database(), current_user;"
docker compose exec postgres psql -U legalrag -d legalrag -c "\\dt"
docker compose exec postgres psql -U legalrag -d legalrag -c "\\d conversations"
docker compose exec postgres psql -U legalrag -d legalrag -c "\\d conversation_messages"
```

### Query recent conversations

```bash
docker compose exec postgres psql -U legalrag -d legalrag -c "SELECT conversation_id, user_id, created_at, last_activity_at FROM conversations ORDER BY created_at DESC LIMIT 10;"
```

### Query one conversation's messages

```bash
docker compose exec postgres psql -U legalrag -d legalrag -c "SELECT role, LEFT(content, 200) AS content_preview, created_at FROM conversation_messages WHERE conversation_id='conv-final-2' AND user_id='user-final-2' ORDER BY created_at;"
```

### Postgres example output

```text
 conversation_id |   user_id    |          created_at           |       last_activity_at
-----------------+--------------+-------------------------------+-------------------------------
 conv-final-2    | user-final-2 | 2026-05-04 18:08:40.045049+00 | 2026-05-04 18:08:45.083228+00

   role    | content_preview                                   | created_at
-----------+---------------------------------------------------+-------------------------------
 user      | Summarize key obligations                         | 2026-05-04 18:08:45.040982+00
 assistant | I found limited relevant material but not enough | 2026-05-04 18:08:45.057666+00
```

## 4) One-command snapshot script

Use the helper script to print Redis + Postgres state in one run:

```bash
./scripts/db_debug_snapshot.sh user-final-2 conv-final-2
```

## 5) Troubleshooting

### No Redis keys found

- Confirm you used the same `X-User-ID` and `X-Conversation-ID` in API calls.
- Run a new query first, then check Redis again.

### Postgres returns zero rows

- Verify conversation id and user id values.
- Check recent conversations first, then query by exact id.

### Container not healthy

```bash
docker compose logs redis --tail=100
docker compose logs postgres --tail=100
docker compose logs legal-rag --tail=100
```
