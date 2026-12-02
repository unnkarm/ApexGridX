# Security Policy

## Supported Versions

Only the latest release on `main` receives security updates.

## Vulnerability Scanning & Dependency Updates

- **Automated Dependency Updates**: Configured via [Dependabot](.github/dependabot.yml) for `pip`, `npm`, `docker`, and `github-actions` on a weekly cadence.
- **CI Security Checks**: [CI Workflow](.github/workflows/ci.yml) runs `pip-audit` and `npm audit` alongside full backend (`pytest`) and frontend (`npm test && npm run build`) verification on every push and pull request.

## Reporting a Vulnerability

Please do not open public issues for sensitive security vulnerabilities. Report issues privately to the repository maintainers with reproduction steps and impact details.

## Production Hardening Checklist

1. Set a high-entropy `JWT_SECRET_KEY` and `APP_ENV=production`.
2. Configure exact `CORS_ORIGINS` (never `*` with credentials).
3. Keep `ENABLE_DOCS=false` in production so `/docs`, `/redoc`, and `/openapi.json` are disabled.
4. Provide PostgreSQL `DATABASE_URL` and `REDIS_URL` for durable storage, rate limiting, and WebSocket Pub/Sub scaling.
