# NewsNerd Deployment Runbook

This setup deploys:
- Frontend on Vercel
- Backend on Render

It matches the current NewsNerd architecture (long-running background work + SSE/polling).

## 1. Deploy Backend (Render)

Use `render.yaml` from repo root.

1. Push this repo to GitHub.
2. In Render: `New` -> `Blueprint` -> connect this repo.
3. Confirm service settings:
   - Service name: `newsnerd-backend` (or any unique name)
   - Root directory: `customnerd-backend`
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/health`
4. Add environment variables in Render:
   - `OPENAI_API_KEY` (required unless you switch to Gemini-only)
   - `LLM` (example: `OpenAI`)
   - `GNEWS_API_KEY` (recommended)
   - `NEWS_API_KEY` (recommended)
   - `GEMINI_API_KEY` (optional, if using Gemini)
   - `ENTREZ_EMAIL` (optional warning suppression)
5. For CORS, set:
   - `CORS_ALLOWED_ORIGINS=https://newsnerd.vercel.app`
   - `CORS_ALLOW_ORIGIN_REGEX=https://.*\\.vercel\\.app`

After deploy, note backend URL, e.g.:
`https://newsnerd-backend.onrender.com`

## 2. Set Frontend Backend URL

Frontend API base is resolved in this order:
1. `window.NEWSNERD_API_URL`
2. `localStorage.NEWSNERD_API_URL`
3. `user_env.js` / `env.js`

Default production value is in `customnerd-website/env.js`:
- `productionDefaultApi = "https://newsnerd-backend.onrender.com"`

If your Render URL differs, update that one line before deploying frontend.

## 3. Deploy Frontend (Vercel)

Deploy `customnerd-website` as the Vercel project root.

### Vercel UI
1. `New Project`
2. Import this repo
3. Set **Root Directory** to: `customnerd-website`
4. Project name: `newsnerd` (for `newsnerd.vercel.app`, if available)
5. Deploy

### Vercel CLI (optional)
From `customnerd-website` directory:
```bash
npx vercel --prod --name newsnerd
```

## 4. Post-Deploy Validation

Run these checks:

1. Backend health:
```bash
curl -i https://<your-render-backend>/health
```

2. Frontend loads:
- Open `https://<your-vercel-domain>`

3. End-to-end query:
- Submit one English query and one Spanish/French query
- Confirm references render
- Confirm final synthesis renders
- Confirm headline top-words line renders

4. Factuality strictness spot-check:
- Choose a tier with no sources for a language and verify no leakage.

## 5. Optional Runtime Override (No Redeploy)

In browser console:
```js
localStorage.setItem("NEWSNERD_API_URL", "https://<your-render-backend>");
location.reload();
```

This overrides API target without editing files.
