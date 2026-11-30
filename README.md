# ClipForge AI — Vercel + AutoClip cloud processing

This repository contains the Vercel-hosted Next.js website and a separate FastAPI + Redis worker stack that runs the real AutoClip pipeline. The browser never runs FFmpeg or Whisper; Vercel submits jobs and polls their status while the persistent worker performs the long-running work.

## What is implemented

- Vercel Next.js frontend and server-side API proxy.
- YouTube URL validation and worker job submission.
- Protected worker API using a shared bearer secret.
- Redis + RQ background job queue.
- Isolated AutoClip home directory per job.
- AutoClip CLI invocation with clip count, caption style and 9:16 ratio.
- AutoClip's Whisper transcription, LLM highlight selection, speaker/face reframing, animated caption burn-in and MP4 export.
- SQLite job tracking, progress/status polling and per-IP daily job quota (10 jobs / 24h by default).
- Clip metadata (title, hook, score, reason and timestamps) read from AutoClip's own database.
- Cloudflare R2 upload and expiring signed download URLs; protected worker-download proxy for local-volume development.
- Persistent Docker volumes for queue, job records, media and ML model cache.
- Health endpoint and bounded processing time/video duration settings.

The AutoClip upstream project documents its pipeline and CLI flags, including `autoclip clip`, `--max-clips`, `--style`, and `--ratio`. It currently has four native caption presets: `bold_pop`, `karaoke_fill`, `clean_lower`, and `boxed`. The website's Neon and Podcast preview options map to the closest native presets rather than pretending AutoClip has additional render engines.

## Repository layout

- `vercel/` — import this directory as the Vercel project root.
- `worker/` — Docker image for the API and background worker; installs AutoClip from the upstream Git repository.
- `docker-compose.yml` — Redis, API, worker and optional Ollama service.
- `.env.worker.example` — worker secrets and storage/provider configuration.

## 1. Deploy the worker stack

Use a persistent Docker host that supports Docker Compose, persistent volumes, and long-running CPU/GPU workloads. Do not deploy the worker as a Vercel Function. A single worker process is intentionally used because Whisper inference and FFmpeg encoding are resource intensive; scale workers only after measuring available CPU/RAM/GPU and queue behavior.

1. Copy `.env.worker.example` to `.env`.
2. Generate a long random secret and set `CLIP_WORKER_SECRET` in `.env`.
3. Configure an AI provider (see below).
4. Create a private Cloudflare R2 bucket and API token. Fill in the R2 fields. R2 is strongly recommended for production because local container files are not suitable as public media storage.
5. Start the stack:

```bash
docker compose up -d --build
```

6. Check the API:

```bash
curl https://YOUR-WORKER-DOMAIN/health
```

Expose the API service through your host's HTTPS reverse proxy. Only expose the API port publicly; Redis and worker containers should remain private on the Docker network. Keep persistent volumes attached when redeploying.

### AI provider configuration

AutoClip needs a language model for highlight selection. Whisper transcription and FFmpeg rendering are local to the worker, but the LLM provider must be configured.

**Option A — self-hosted Ollama (no per-request API bill):**

- Set `AUTOCLIP_PROVIDER=ollama` in `.env`.
- The compose file includes an optional Ollama service profile. Start it with:

```bash
docker compose --profile local-ai up -d --build

docker compose exec ollama ollama pull llama3.1:8b
```

- `AUTOCLIP_OLLAMA_BASE_URL` defaults to `http://ollama:11434`.
- This is not zero-cost hosting: the machine still needs enough RAM/CPU or a GPU, and a cloud GPU may cost money.

**Option B — hosted LLM provider:**

Set `AUTOCLIP_PROVIDER=openai`, `anthropic`, or `gemini` and add the corresponding provider key in `.env`. Never put provider keys in the Vercel frontend. Example OpenAI settings are included in `.env.worker.example`.

Whisper model defaults to `small`; set `AUTOCLIP_WHISPER_MODEL` to another supported model if the worker has enough memory. The first job may download model weights and take longer.

## 2. Deploy the Vercel website

1. Push this repository to a private or public GitHub repository.
2. In Vercel, import the repository.
3. Set **Root Directory** to `vercel`.
4. Keep the Next.js framework preset and deploy.
5. In Vercel → Project → Settings → Environment Variables, add:

```env
CLIP_WORKER_URL=https://YOUR-WORKER-DOMAIN
CLIP_WORKER_SECRET=THE_SAME_RANDOM_SECRET_AS_WORKER
```

6. Redeploy after adding environment variables.

The Vercel API routes forward only validated YouTube URLs to the worker. They do not expose the worker secret to the browser.

## 3. Verify end-to-end

1. Open the deployed ClipForge website.
2. Paste a YouTube URL for a video you own or are authorized to process.
3. Choose a clip count and caption style.
4. Submit the job.
5. The website polls the worker for status and displays completed clips with MP4 download links.
6. In production, configure R2 so the worker returns expiring signed download URLs.

The worker checks video duration when yt-dlp metadata is available and enforces `MAX_VIDEO_SECONDS` (default 7,200 seconds). It also applies a default 10-job-per-IP-per-24-hour limit. Adjust these values only after considering your infrastructure costs.

## YouTube access limitations

AutoClip uses yt-dlp for ingestion. YouTube may block anonymous downloads or require sign-in/cookies, and some videos cannot be processed. This deployment does not bypass DRM, paywalls, access controls or platform restrictions. Use content you own or have permission to edit. If a video cannot be fetched by the worker, the job will fail with the upstream error; this version's UI is URL-first and does not yet provide direct browser file uploads.

## Operational requirements

- Python 3.11 is used in the worker image because the upstream project documents Python 3.11/3.12 support and MediaPipe compatibility constraints.
- FFmpeg must include libass and libx264 for caption burn-in and H.264 export; the Docker image installs the Debian FFmpeg package.
- The worker needs persistent storage for SQLite job records, downloaded source media, intermediate artifacts, exports, and model caches.
- Use a host with adequate RAM/CPU; GPU acceleration is optional but recommended for throughput.
- Configure R2 before public launch. Local media mode is intended for development/single-instance testing.
- Set up monitoring, backups and a retention/deletion policy before allowing public users.
- The starter has no user login yet; it uses unguessable UUID job IDs, a server-only worker secret, and a basic IP quota. Add Supabase Auth/ownership before treating it as a multi-user commercial SaaS.

## Tests

Python syntax validation:

```bash
python -m compileall worker/app
```

Worker health:

```bash
curl https://YOUR-WORKER-DOMAIN/health
```

## Upstream project and license

AutoClip is installed from [artbyjazi/autoclip](https://github.com/artbyjazi/autoclip) during the worker image build. It is MIT-licensed; retain the upstream license and notices when distributing derived deployments. AutoClip's own bundled fonts are under the SIL Open Font License.
