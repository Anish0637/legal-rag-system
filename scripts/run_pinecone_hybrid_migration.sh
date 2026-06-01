#!/usr/bin/env bash

set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <new_index_name> [--wipe-target]"
  echo "Example: $0 legal-documents-hybrid-dotproduct --wipe-target"
  exit 1
fi

NEW_INDEX_NAME="$1"
WIPE_FLAG=""
if [[ "${2:-}" == "--wipe-target" ]]; then
  WIPE_FLAG="--wipe-target"
fi

echo "Running Pinecone migration to index: ${NEW_INDEX_NAME}"
.venv/bin/python scripts/migrate_pinecone_to_native_hybrid.py --new-index "${NEW_INDEX_NAME}" ${WIPE_FLAG}
