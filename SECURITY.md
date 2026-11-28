# Security Policy

## Supported versions

| Component | Supported |
|---|---|
| App | 2.16.x |
| Engine | 2.4.x |
| Repository tooling | current main |

## Reporting a vulnerability

Please use GitHub Private Vulnerability Reporting:

    Repository -> Security -> Report a vulnerability

Do not open a public Issue with exploit details, credentials, or user data.

## Never post

- API keys, access tokens, passwords
- `.env` or local configuration
- TLS private keys or certificates
- `dgtf_memory/`, session logs, user conversations
- Local model weights or private training data

## Local checks

```bash
python scripts/secret_scan.py
python scripts/dev.py check
```

CI runs the same secret scan on every push and pull request.

## Scope

In scope:

- App and Engine source in this repository
- GitHub Actions workflows
- Repository configuration and release tooling
- Public site content (when enabled)

Out of scope:

- Local model weights downloaded separately
- Third-party model providers
- Vulnerabilities requiring physical access

## Response

- We aim to acknowledge reports within 7 days.
- We will validate, fix, and coordinate disclosure.
- Please do not publicly disclose before a fix is available.

## Safe harbor

Good-faith security research that respects privacy and avoids data destruction is welcome.
