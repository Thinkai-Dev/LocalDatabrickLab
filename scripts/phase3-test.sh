#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose -f docker/compose.yaml -f docker/compose.spark.yaml --env-file .env exec -T spark python -m pytest -q tests/test_transform.py
