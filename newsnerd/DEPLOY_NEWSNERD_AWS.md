# NewsNerd AWS Deployment (Local Version)

This deploy path uses the exact local NewsNerd code you finalized:
- Backend: AWS App Runner (container from ECR)
- Frontend: S3 + CloudFront (static hosting)

It avoids changing core app logic and keeps your local workflow intact.

## 0) Prerequisites

Install and configure:
- AWS CLI (`aws --version`)
- Docker Desktop (`docker --version`)
- Logged in AWS profile (`aws sts get-caller-identity`)

From project root:
```bash
cd /Users/vedantpradhan/Projects/Custom-Nerd
```

## 1) Deploy Backend to ECR

Use helper script:
```bash
chmod +x deployment/aws/deploy_backend_ecr.sh
./deployment/aws/deploy_backend_ecr.sh <AWS_REGION> <AWS_ACCOUNT_ID> newsnerd-backend latest
```

Example:
```bash
./deployment/aws/deploy_backend_ecr.sh us-east-1 123456789012 newsnerd-backend v1
```

Copy the printed `Image URI`.

## 2) Create App Runner Service

In AWS Console:
1. Open **App Runner**
2. `Create service`
3. Source: **Container registry**
4. Provider: **Amazon ECR**
5. Select image URI pushed in step 1
6. Port: `8000`
7. Start command: leave default (Docker CMD handles it)

### Environment variables (required/recommended)

Add these in App Runner service config:
- `OPENAI_API_KEY` = your key
- `LLM` = `OpenAI`
- `GNEWS_API_KEY` = your key
- `NEWS_API_KEY` = your key
- `ENTREZ_EMAIL` = your email
- `CORS_ALLOWED_ORIGINS` = your frontend domain(s), comma-separated
- `CORS_ALLOW_ORIGIN_REGEX` = `https://.*\.cloudfront\.net`

Optional:
- `GEMINI_API_KEY` (only if you plan to use Gemini mode)

Deploy service and copy the App Runner URL, e.g.:
`https://xxxxxx.us-east-1.awsapprunner.com`

## 3) Deploy Frontend to S3

Use helper script (injects App Runner URL into frontend `env.js` in a temp copy):
```bash
chmod +x deployment/aws/deploy_frontend_s3.sh
./deployment/aws/deploy_frontend_s3.sh <S3_BUCKET_NAME> <APP_RUNNER_URL> <AWS_REGION>
```

Example:
```bash
./deployment/aws/deploy_frontend_s3.sh newsnerd-frontend-prod https://xxxxxx.us-east-1.awsapprunner.com us-east-1
```

## 4) Put CloudFront in Front of S3

1. Open **CloudFront**
2. `Create distribution`
3. Origin domain: your S3 bucket endpoint
4. Viewer protocol policy: Redirect HTTP to HTTPS
5. Default root object: `index.html`

### Custom error responses (required for SPA-like routing safety)
- `403` -> `/index.html` (HTTP 200)
- `404` -> `/index.html` (HTTP 200)

After deploy, copy CloudFront domain:
`https://dxxxxxxxxxxxx.cloudfront.net`

## 5) Final CORS Update in App Runner

Update App Runner env var:
- `CORS_ALLOWED_ORIGINS=https://dxxxxxxxxxxxx.cloudfront.net`

Redeploy App Runner after env update.

## 6) Smoke Tests

1. Backend health:
```bash
curl -sS https://<app-runner-url>/health
```

2. Missing modules check:
```bash
curl -sS https://<app-runner-url>/check_missing_modules
```

3. Frontend:
- Open CloudFront URL
- Ask one English query and one non-English query
- Verify references render
- Verify synthesis returns
- Verify top-5 headline words line appears

## 7) Notes

- Local files are untouched by this deployment flow.
- Secrets stay in AWS App Runner env vars; do not commit keys to Git.
- If you change backend URL later, rerun `deploy_frontend_s3.sh` with new URL and invalidate CloudFront cache.
