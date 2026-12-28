# Deployment and freeze checklist

The Docker image contains the API and pinned Linux dependencies. It excludes the workbook, local settings, dashboard assets and reports. BuildKit mounts uv during installation. The runtime image uses Python 3.12 and an unprivileged account.

```powershell
docker build -t queryguard-ai:local .
docker run --rm -p 127.0.0.1:8080:8080 -e PORT=8080 -e GEMINI_API_KEY -e GEMINI_MODEL queryguard-ai:local
```

Serve HTTPS at the root. Use one always-on replica, one worker, a 60-second or longer upstream timeout and outbound PostgreSQL on 5432. Inject secrets through platform settings. Keep `APP_ENV=production`, `ALLOW_LOCAL_DATABASE=false` and `ENABLE_DEMO_DASHBOARD=false`. Avoid request-body logging, tracing and query capture. Permit only needed egress and enforce request size and rate limits at ingress. Configure health checks on `/health` and give the process time to drain requests on shutdown.

No source or session survives a restart. Multiple workers need shared routing or source affinity and a secure redesign of the in-memory registry. Reconnecting during scoring may be impossible. Disable autosleep, automatic releases and scale-to-zero.

## Round 1 on Unstop

- [ ] Review tracked files and commit history. Check that credentials, attachments and evaluation outputs stay untracked.
- [ ] Publish a public GitHub repository only with the participant's approval. Keep the README under 300 words.
- [ ] Deploy that exact revision before 28 December 2026 at 18:00 IST. Record the Git SHA and deployed image digest privately.
- [ ] From outside the host, test both POST routes with a permitted public read-only practice source. Confirm no prefix, no auth, no redirects, valid TLS and working egress. Recheck deadlines with Gemini.
- [ ] Submit the repository URL, HTTPS base URL and 2–3 minute practice video.
- [ ] Freeze repository and service code at 18:00 IST on 28 December. Keep that revision online through 18:00 IST on 30 December. Monitor liveness without capturing business data.
- [ ] After scoring, retire the deployment and any remaining ephemeral access as appropriate.
