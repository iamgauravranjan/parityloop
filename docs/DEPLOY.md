# Deploying ParityLoop to Cloud Run

One container serves the frontend and the API on the same origin. The Gemini API key
comes from Secret Manager; it is never baked into the image or committed.

> The Dockerfile has not been built on the development laptop (no Docker there). The first
> `gcloud run deploy --source .` is its first real build: check the build log.

## One-time setup

```powershell
gcloud config set project YOUR_PROJECT_ID
gcloud services enable run.googleapis.com cloudbuild.googleapis.com secretmanager.googleapis.com artifactregistry.googleapis.com
```

Store the key (paste it when prompted, then press Ctrl+Z and Enter):

```powershell
gcloud secrets create gemini-api-key --replication-policy=automatic --data-file=-
```

Let Cloud Run read it (the default compute service account):

```powershell
gcloud secrets add-iam-policy-binding gemini-api-key --member="serviceAccount:PROJECT_NUMBER-compute@developer.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"
```

## Deploy

From the repository root:

```powershell
gcloud run deploy parityloop --source . --region asia-south1 --allow-unauthenticated --set-secrets GEMINI_API_KEY=gemini-api-key:latest --set-env-vars GEMINI_MODEL=gemini-3.5-flash-lite --memory 2Gi --cpu 2 --max-instances 1 --no-cpu-throttling --timeout 300
```

Why these flags:

- `--max-instances 1`: jobs live in the instance (an SQLite database in `/tmp`). With more than
  one instance, polling for a job could reach an instance that does not have it.
- `--no-cpu-throttling`: jobs run in a background thread after the upload returns.
  With CPU throttled outside requests, a run would crawl.
- `--memory 2Gi --cpu 2`: a run compiles several COBOL variants and starts a JVM for the Java port.
  This is an estimate; it has not been measured on Cloud Run.
- `/tmp` on Cloud Run is memory: jobs and the cached ports used when Gemini fails are lost when the
  instance stops. That is fine for a demo; uploads are small.

## Check it

```powershell
curl https://YOUR-SERVICE-URL/api/v1/health
```

Expect `{"ok":true,"cobc":true,"ai":"gemini-3.5-flash-lite","ai_mode":"gemini"}`. `ai_mode` reads
`offline_fake` when the secret is missing.

## Compare page numbers

The Compare page reads the latest evaluation. A fresh container has none of its own, so
it serves `backend/results/evaluation.json` from the repository. Produce it locally with a
real key (results from the offline fake are refused):

```powershell
cd backend
.venv\Scripts\python -m app.evaluation --publish
```

Commit `backend/results/evaluation.json` and deploy again.
