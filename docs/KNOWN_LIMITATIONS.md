# Known Limitations & Future Roadmap

## Current Limitations

1. **No Cross-Language Neural Translation:** Text matching supports Unicode-normalized Tamil and English within the same script, not cross-lingual Tamil↔English semantic translation (no external paid LLM/embedding API or heavyweight transformer bundled).
2. **Perceptual Hash Scope:** `pHash` / `dHash` + HSV histograms detect visually similar or near-duplicate photos and colour palettes; objects photographed from radically different angles or lighting rely primarily on text, brand, category, zone, and time signals.
3. **Single-Node Rate Limiter:** The sliding-window rate limiter uses process-local memory; multi-worker production deployments should swap in Redis.
4. **Local E2E Browser Execution:** Playwright test scripts are authored in `e2e/`, while local execution awaits Playwright Chromium browser download on a network-enabled runner.
5. **Email Delivery:** Password reset emails send via SMTP when `SMTP_HOST` is configured; otherwise tokens write to a local dev outbox directory and honestly report `email_sent: false`.

## Future Roadmap

- Optional local CLIP (`open_clip`) / multilingual `sentence-transformers` worker for semantic cross-angle visual & Tamil-English embeddings.
- Native S3 / Cloudflare R2 presigned object storage adapter.
- Redis-backed distributed rate limiting and WebSocket push notifications.
- Campus SSO (SAML / OIDC) integration for student verification.
