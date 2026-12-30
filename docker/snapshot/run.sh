#!/bin/bash
# Daily option chain snapshot, run on the EC2 host by quant-finance-snapshot.timer.
#
# Collects each symbol in the deployed options image, copies the files to S3
# and sends an SNS message if anything is wrong. S3_BUCKET and SNS_TOPIC_ARN
# come from config.env; either step is skipped while its setting is empty.
set -uo pipefail

SNAPSHOT_HOME=${SNAPSHOT_HOME:-/home/ec2-user/snapshot}
RETRY_DELAY_SECONDS=${RETRY_DELAY_SECONDS:-300}
AWS_REGION=${AWS_REGION:-eu-north-1}
SYMBOLS=("SPY" "^SPX")
DATA="$SNAPSHOT_HOME/data"

# shellcheck source=/dev/null
[ -f "$SNAPSHOT_HOME/config.env" ] && . "$SNAPSHOT_HOME/config.env"
mkdir -p "$DATA"
problems=()

# Today's files for a symbol, dated in New York like the snapshot's folders
count_files() {
  find "$DATA/options/symbol=${1#^}/date=$(TZ=America/New_York date +%F)" \
    -name '*.parquet' 2>/dev/null | wc -l
}

collect() {
  local image status
  image=$(docker inspect -f '{{.Config.Image}}' quant-finance-options-1) || return 1
  timeout 600 docker run --rm --name option-snapshot \
    --memory 250m --memory-swap 500m --cpus 1 \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONWARNINGS=ignore \
    -v "$DATA:/data" --entrypoint python "$image" \
    -m quant_finance.data_ingestion.snapshot --directory /data "$1"
  status=$?
  # A timeout stops the client but leaves the container running
  docker rm -f option-snapshot >/dev/null 2>&1
  return $status
}

for symbol in "${SYMBOLS[@]}"; do
  before=$(count_files "$symbol")
  collect "$symbol"
  status=$?
  # Retry only if nothing was saved, so that a day never has two copies
  if [ $status -ne 0 ] && [ "$(count_files "$symbol")" -eq "$before" ]; then
    sleep "$RETRY_DELAY_SECONDS"
    collect "$symbol"
    status=$?
  fi
  if [ "$(count_files "$symbol")" -eq "$before" ]; then
    problems+=("$symbol: no file written (exit $status). Expected on a US market holiday.")
  elif [ $status -ne 0 ]; then
    problems+=("$symbol: file written but some expiries are missing.")
  fi
done

if [ -n "${S3_BUCKET:-}" ]; then
  aws s3 sync "$DATA" "s3://$S3_BUCKET" --region "$AWS_REGION" --only-show-errors ||
    problems+=("S3 backup failed.")
fi

[ ${#problems[@]} -eq 0 ] && exit 0

message=$(printf '%s\n' "${problems[@]}")
echo "$message" >&2
if [ -n "${SNS_TOPIC_ARN:-}" ]; then
  aws sns publish --region "$AWS_REGION" --topic-arn "$SNS_TOPIC_ARN" \
    --subject "Option snapshot problem" --message "$message" >/dev/null
fi
exit 1
