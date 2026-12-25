# AWS AutoHeal — Zero-Trust Self-Healing Infrastructure & Uptime Monitor

**AutoHeal** is an event-driven, self-healing cloud infrastructure built on AWS. It continuously monitors an EC2 web server, logs latency and health metrics to Amazon S3, automatically remediates crashed services using **AWS Systems Manager (SSM)** with **zero open SSH ports**, sends real-time incident alerts via **SNS**, and deploys code updates automatically via **CodePipeline**.

---

## Architecture

```mermaid
flowchart LR
    User[User / Recruiter] -->|GET /health| APIGW[API Gateway<br/>HTTP API]
    EB[EventBridge<br/>Every 5 Mins] -->|Scheduled Trigger| Lambda[AWS Lambda<br/>AutoHeal-Monitor]
    APIGW --> Lambda

    Lambda -->|1. HTTP Health Check| EC2[EC2 Target Server<br/>Nginx - No SSH]
    Lambda -->|2. If Down: SSM Run Command| SSM[Systems Manager<br/>SSM]
    SSM -->|Restart Nginx| EC2

    Lambda -->|3. Log JSON Metrics| S3[(Amazon S3<br/>Incident Logs)]
    Lambda -->|4. Incident Alert| SNS[Amazon SNS<br/>Email Notification]

    GH[GitHub Repo] -->|Push to main| CP[AWS CodePipeline]
    CP -->|Auto-Deploy| Lambda
```

---

## Key Engineering Highlights

* **Zero-Trust Operations (No SSH / No Bastion Host):** Port 22 is completely closed on the EC2 Security Group. All remote troubleshooting and automated service restarts are executed securely via **AWS Systems Manager (SSM)** and least-privilege IAM roles.
* **Automated Incident Remediation:** Detects HTTP failures and remotely executes `systemctl restart nginx` on the target EC2 instance—reducing Mean Time to Recovery (MTTR) to **under 15 seconds**.
* **Observability & Real-Time Alerting:** Persists structured JSON health and latency logs to **Amazon S3** on every check and dispatches instant incident reports via **Amazon SNS**.
* **Live Health API & CI/CD:** Exposes an on-demand `/health` endpoint via **API Gateway (HTTP API)** and automates zero-touch Lambda deployments from GitHub using **AWS CodePipeline**.

---

## AWS Services Used

| Service | Purpose |
| :--- | :--- |
| **Amazon EC2** | Hosts the target Nginx web server (Amazon Linux 2023, Port 80 only, no key pair). |
| **AWS Systems Manager (SSM)** | Executes remote `AWS-RunShellScript` commands to restart crashed services without SSH. |
| **AWS Lambda** | Runs the Python health-check, logging, alerting, and auto-remediation logic. |
| **Amazon EventBridge** | Triggers automated health checks on a 5-minute schedule (`rate(5 minutes)`). |
| **Amazon API Gateway** | Exposes a public `GET /health` HTTP endpoint for live on-demand status checks. |
| **Amazon S3** | Stores timestamped JSON uptime and incident logs under `logs/`. |
| **Amazon SNS** | Sends real-time email alerts whenever an outage and auto-remediation occur. |
| **AWS IAM** | Enforces least-privilege execution roles for EC2 (`AmazonSSMManagedInstanceCore`), Lambda, and CodePipeline. |
| **AWS CodePipeline** | Connects to GitHub (`main` branch) to automatically deploy Lambda updates on `git push`. |

---

## Repository Structure

```text
aws-autoheal/
├── lambda_function.py   # Python health monitor, SSM remediation, S3 logging & SNS alerts
├── user_data.sh         # EC2 bootstrap script to install and start Nginx
├── iam_policy.json      # Least-privilege IAM inline policy template for Lambda
└── README.md            # Project documentation and architecture
```

---

## Sample Output (`/health` & S3 Log)

**Healthy Check:**
```json
{
  "timestamp": "2026-12-25T10:15:00.123456+00:00",
  "instance_id": "i-0abc123def4567890",
  "target_url": "http://<EC2-PUBLIC-IP>",
  "status": "HEALTHY",
  "detail": 200,
  "latency_ms": 42.18,
  "action_taken": "NONE"
}
```

**Outage & Auto-Remediation:**
```json
{
  "timestamp": "2026-12-25T10:20:00.456789+00:00",
  "instance_id": "i-0abc123def4567890",
  "target_url": "http://<EC2-PUBLIC-IP>",
  "status": "UNHEALTHY",
  "detail": "<urlopen error [Errno 111] Connection refused>",
  "latency_ms": 18.04,
  "action_taken": "SSM_RESTART_NGINX (8f2a1c4b-9e7d-4a12-b3c1-5d6e7f8a9b0c)"
}
```

---

## Deployment Summary

1. **EC2 & IAM:** Create an EC2 IAM role with `AmazonSSMManagedInstanceCore`. Launch an Amazon Linux 2023 `t2.micro`/`t3.micro` instance without a key pair, allow HTTP (Port 80) only, attach the IAM role, and pass `user_data.sh` in User Data.
2. **S3 & SNS:** Create a private S3 bucket for logs and a **Standard** SNS topic with a confirmed email subscription.
3. **Lambda:** Deploy `lambda_function.py` (Python 3.13+, 30s timeout) with an IAM role using `iam_policy.json` and configure environment variables: `TARGET_URL`, `INSTANCE_ID`, `SNS_TOPIC_ARN`, and `S3_BUCKET`.
4. **Automation & API:** Attach an EventBridge `rate(5 minutes)` trigger and an API Gateway HTTP API (`GET /health`) to the Lambda function.
5. **CI/CD:** Publish a Lambda version and `prod` alias, then connect this GitHub repo to AWS CodePipeline with a GitHub push trigger deploying directly to Lambda.

---

## Testing the Self-Healing Loop

1. Connect to the EC2 instance via **AWS Systems Manager → Session Manager** (no SSH required).
2. Simulate a service crash:
   ```bash
   sudo systemctl stop nginx
   ```
3. Hit the API Gateway `/health` endpoint (or wait for the next 5-minute EventBridge trigger).
4. Verify:
   * Lambda triggers an SSM command to restart Nginx.
   * An incident email arrives via SNS.
   * A JSON incident report is written to S3 (`logs/`).
   * Refreshing `http://<EC2-PUBLIC-IP>` confirms Nginx is automatically back online.

---

## Cost & Free Tier Notes

Designed to run within **AWS Free Tier** limits (`t2.micro`/`t3.micro` EC2 + serverless Lambda, API Gateway, SNS, S3, and 1 active CodePipeline). Stop the EC2 instance and disable the EventBridge rule when not actively demoing to conserve Free Tier usage.

## Proof of Execution

### 1. Zero-Trust EC2 Security Group (Port 80 Only, No SSH)
![Zero-Trust Security Group](screenshots/01-security-group.png)

### 2. Live API Gateway Health Check (Healthy vs. Outage Remediation)
![API Healthy](screenshots/02-api-healthy.png)
![API Unhealthy](screenshots/03-api-unhealthy.png)

### 3. Automated Remediation via Systems Manager & SNS Alert
![SSM Run Command](screenshots/04-ssm-history.png)
![SNS Email Alert](screenshots/05-sns-email.png)

### 4. Automated CI/CD Pipeline (GitHub → AWS Lambda)
![CodePipeline](screenshots/06-codepipeline.png)
