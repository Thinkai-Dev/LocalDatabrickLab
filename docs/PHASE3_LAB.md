# Phase 3 — Local Spark + Delta Lake + LocalStack S3

## Architecture
LocalStack raw bucket -> download using boto3 -> Spark CSV -> local Delta Bronze (upsert by order_id) -> Silver cleaned Delta + rejected Delta -> Gold daily sales Delta -> exported Parquet to the processed/analytics LocalStack buckets.

Local Delta tables are kept under `./lakehouse` (mounted into `/workspace/lakehouse`). This deliberately avoids treating LocalStack S3 as a safe multi-writer Delta transaction-log store. Publishing Parquet into S3 does not make those exports Delta tables.

## Requirements
Completed Phase 2; LocalStack running; sample file in `s3://retail-lab-raw/orders/orders.csv`; `.env` exists with LocalStack authentication token; internet for Docker packages and Maven Delta jars.

## Install alongside the existing project
Extract the ZIP to a staging directory; copy only `docker/compose.spark.yaml`, `docker/spark.Dockerfile`, the `etl/` and `tests/` directories, and Phase 3 scripts/docs into the EXISTING repository. Do NOT replace `docker/compose.yaml`, `.env`, Terraform files/state, or LocalStack volumes.

## Commands (WSL2 Ubuntu, from repository root)
```bash
cd ~/projects/LocalDatabrickLab
mkdir -p lakehouse
chmod +x scripts/phase3-*.sh
docker compose -f docker/compose.yaml -f docker/compose.spark.yaml --env-file .env config --quiet
docker compose -f docker/compose.yaml -f docker/compose.spark.yaml --env-file .env up -d --build
./scripts/phase3-test.sh
./scripts/phase3-run.sh
./scripts/phase3-verify.sh
./scripts/phase3-run.sh
./scripts/phase3-verify.sh
aws --endpoint-url=http://localhost:4566 s3 ls s3://retail-lab-processed/silver/orders/
aws --endpoint-url=http://localhost:4566 s3 ls s3://retail-lab-analytics/gold/daily_sales/
```
The first Spark run resolves the Delta jar from Maven; if resolution fails, verify laptop internet connectivity and inspect Docker logs. If Docker cannot access LocalStack, verify the service health and Compose project network.

Expected first-run output: `SUCCESS bronze=3 silver=3 rejected=0 gold_days=2` plus a daily revenue table with 2026-11-01 = 89.48 and 2026-11-02 = 148.50. The second run should give the same counts and revenue (idempotent result for identical input).

## Incremental exercise
Upload a revised CSV at the SAME S3 key with order 1002 quantity=2 and a new 1004 order. Rerun the pipeline. Bronze's merge updates 1002 and inserts 1004; Silver and Gold rebuild from the current Bronze snapshot. Restore the initial CSV if you want to re-run exact verification.

## Safety and scope
This is a single-writer training lab, not a production distributed Delta deployment. No real Databricks workspace is provisioned; no real AWS credentials are required. Published Parquet snapshots have no Delta transaction log. Full Airflow orchestration and production-grade incremental ingestion/checkpointing follow in subsequent phases.

## Archived assessment prompts
1. Why are Bronze source rows keyed on `order_id`?
2. Why is storing Delta logs on a local volume safer for this emulator?
3. Why does rerunning identical data not increase order counts?
4. Why is Gold recomputed from Silver rather than raw CSV?

## Reset after the incremental exercise (optional)
The Bronze MERGE intentionally retains previously ingested order IDs even if they disappear from a later source CSV. Restoring the original CSV alone therefore does not remove order 1004. To return to the original three-order test, first restore the CSV:
```bash
aws --endpoint-url=http://localhost:4566 s3 cp /tmp/phase3-original-orders.csv s3://retail-lab-raw/orders/orders.csv
```
Stop Spark, then *only after confirming the current directory* move the local Delta lakehouse aside instead of deleting it:
```bash
cd ~/projects/LocalDatabrickLab
docker compose -f docker/compose.yaml -f docker/compose.spark.yaml --env-file .env stop spark
mv lakehouse "lakehouse-before-reset-$(date +%Y%m%d%H%M%S)"
mkdir lakehouse
docker compose -f docker/compose.yaml -f docker/compose.spark.yaml --env-file .env up -d spark
./scripts/phase3-run.sh
./scripts/phase3-verify.sh
```
Keep the renamed directory until you have checked the regenerated outputs. Do not run `terraform destroy` to reset ETL data.
