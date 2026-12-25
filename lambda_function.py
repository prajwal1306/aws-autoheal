import os
import json
import time
import urllib.request
from datetime import datetime, timezone
import boto3

ssm = boto3.client("ssm")
sns = boto3.client("sns")
s3 = boto3.client("s3")

TARGET_URL = os.environ["TARGET_URL"]
INSTANCE_ID = os.environ["INSTANCE_ID"]
SNS_TOPIC_ARN = os.environ["SNS_TOPIC_ARN"]
S3_BUCKET = os.environ["S3_BUCKET"]


def check_health(url):
    start = time.time()
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            latency_ms = round((time.time() - start) * 1000, 2)
            return resp.status == 200, resp.status, latency_ms
    except Exception as e:
        latency_ms = round((time.time() - start) * 1000, 2)
        return False, str(e), latency_ms


def lambda_handler(event, context):
    timestamp = datetime.now(timezone.utc).isoformat()
    is_healthy, detail, latency_ms = check_health(TARGET_URL)

    log_entry = {
        "timestamp": timestamp,
        "instance_id": INSTANCE_ID,
        "target_url": TARGET_URL,
        "STATUS": "HEALTHY" if is_healthy else "UNHEALTHY",
        "detail": detail,
        "latency_ms": latency_ms,
        "action_taken": "NO_ACTION_NEEDED",
    }

    if not is_healthy:
        # Trigger remote self-healing via Systems Manager (no SSH needed)
        ssm_resp = ssm.send_command(
            InstanceIds=[INSTANCE_ID],
            DocumentName="AWS-RunShellScript",
            Parameters={"commands": ["sudo systemctl restart nginx"]},
        )
        command_id = ssm_resp["Command"]["CommandId"]
        log_entry["action_taken"] = f"SSM_RESTART_NGINX ({command_id})"

        # Send SNS incident alert
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject="🚨 AutoHeal Alert: Server Down — Auto-Remediation Triggered",
            Message=(
                f"Target {TARGET_URL} failed health check at {timestamp}.\n"
                f"Error: {detail}\n\n"
                f"AutoHeal triggered SSM Run Command ({command_id}) on {INSTANCE_ID} "
                f"to restart Nginx automatically."
            ),
        )

    # Save log to S3
    log_key = f"logs/{timestamp.replace(':', '-')}.json"
    s3.put_object(
        Bucket=S3_BUCKET,
        Key=log_key,
        Body=json.dumps(log_entry, indent=2),
        ContentType="application/json",
    )

    return {"statusCode": 200, "body": json.dumps(log_entry)}
