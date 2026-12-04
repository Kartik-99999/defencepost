# Security Policy

## Reporting a vulnerability

Do not open a public issue for a suspected vulnerability.

- Preferred: use **GitHub private vulnerability reporting** on this
  repository (Security tab → Report a vulnerability), if enabled.
- Otherwise: contact the repository owner through GitHub directly with a
  minimal, non-public description and steps to reproduce.

Please do not include real credentials, tokens, private data, or exploit
code against the production site in any report.

## Scope

- `backend/` API and session handling
- `frontend/public/` reader and admin pages
- `automation/` article, backup, social, and sitemap pipelines
- `.github/workflows/` CI/CD configuration

## Ground rules

- Test against a local checkout with synthetic data only.
- No production attacks, credential testing, brute force, or intrusive
  scanning of the live site.
- Never commit secrets. If you find one, report it privately and treat it
  as compromised (rotate; do not try it).
