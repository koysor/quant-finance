# Daily option chain snapshot

A systemd timer on the EC2 host runs `run.sh` each weekday at 15:45 New York time. It saves the SPY and SPX chains with `quant_finance.data_ingestion.snapshot`, using the deployed options image, under `/home/ec2-user/snapshot/data/`.

Yahoo only shows a chain as it is now, so a missed day cannot be collected later. Yahoo's terms limit redistribution, so keep the data private.

## Install

The files are copied to the host by hand; a deploy does not update them.

```bash
HOST=ec2-user@<EC2 address>
ssh "$HOST" 'mkdir -p ~/snapshot'
scp docker/snapshot/{run.sh,*.service,*.timer} "$HOST":snapshot/
ssh "$HOST" 'sudo cp ~/snapshot/*.{service,timer} /etc/systemd/system/ &&
  sudo systemctl daemon-reload && sudo systemctl enable --now quant-finance-snapshot.timer'
```

## S3 backup and alerts

Both are off until `/home/ec2-user/snapshot/config.env` sets:

```bash
S3_BUCKET=<private bucket name>
SNS_TOPIC_ARN=<topic ARN>
```

The instance needs an IAM role allowing `s3:PutObject` on the bucket's objects, `s3:ListBucket` on the bucket (used by `aws s3 sync`) and `sns:Publish` on the topic. Do not commit the bucket name or ARN, which contains the account ID.

An alert is sent if a symbol has no new file, if expiries are missing or if the backup fails. On US market holidays no file is written, so expect an alert. A stopped instance sends nothing; `uptime.yml` covers that.

## Check

```bash
systemctl list-timers quant-finance-snapshot.timer
journalctl -u quant-finance-snapshot.service
find ~/snapshot/data -name '*.parquet'
```
