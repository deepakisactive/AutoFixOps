# Deploying AutoFixOps on AWS EC2 (Using Credits / Free Tier)

With **$114 in AWS credits**, you can run the entire stack on a single EC2 instance with **$0** extra charges for RDS, ElastiCache, ALB, or NAT Gateway.

## 1. Billing Protection (Do This First)
1. **AWS Billing → Credits**: Confirm your $114 credit balance and expiry date.
2. **AWS Budgets → Create budget → Zero spend budget**: Set your email alert so you are notified immediately if any charge > $0.01 occurs.

## 2. Launch EC2 Instance
- **AMI**: Ubuntu Server 24.04 LTS (64-bit x86)
- **Instance type**:
  - `t3.small` (2 vCPU, 2 GB RAM — ~$15/mo covered by credits for ~7 months, runs smoothly)
  - or `t3.micro` / `t2.micro` (1 vCPU, 1 GB RAM — Free Tier eligible; works with the 2 GB swap in `ec2_setup.sh`)
- **Storage**: `25 GB gp3` (stays inside the 30 GB Free Tier limit)
- **Security Group Inbound Rules**:
  - `SSH (22)` → **My IP**
  - `HTTP (80)` → **Anywhere (0.0.0.0/0)** *(needed for Streamlit UI + GitHub Webhooks)*
  - `HTTPS (443)` → **Anywhere (0.0.0.0/0)** *(optional, if you add a domain + TLS later)*

## 3. Bootstrap & Start on EC2
SSH into your EC2 instance, then run:
```bash
git clone https://github.com/deepakisactive/AutoFixOps.git
cd AutoFixOps
chmod +x deploy/ec2_setup.sh
./deploy/ec2_setup.sh
newgrp docker
```

Create `.env` from `.env.example` and fill in your real keys:
```bash
cp .env.example .env
nano .env
```
Required values in `.env`:
- `GEMINI_API_KEY`
- `GEMINI_MODEL="gemini-3.5-flash-lite"`
- `GITHUB_TOKEN`
- `GITHUB_WEBHOOK_SECRET` (generate one with `openssl rand -hex 32`)
- `GITHUB_REPO="deepakisactive/Test-AutoFixOps"`

Start the stack:
```bash
docker compose -f docker-compose.ec2.yml up -d --build
```

Verify:
- Dashboard: `http://<EC2-PUBLIC-IP>/`
- Health: `http://<EC2-PUBLIC-IP>/health`

## 4. Configure GitHub Webhook
In `deepakisactive/Test-AutoFixOps` → **Settings → Webhooks → Add webhook**:
- **Payload URL**: `http://<EC2-PUBLIC-IP>/api/v1/webhooks/github`
- **Content type**: `application/json`
- **Secret**: same `GITHUB_WEBHOOK_SECRET` from `.env`
- **Events**: **Let me select individual events** → **Workflow runs**
