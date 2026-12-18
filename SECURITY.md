# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |
| < 0.1.0 | No |

## Reporting a vulnerability

Do not open a public issue for credentials, authentication bypasses, prompt
injection vulnerabilities or provider-data exposure. Report the issue privately
through GitHub's "Report a vulnerability" button on the repository's Security tab
(private security advisory). If that is unavailable, open an issue that only asks for a
private channel and contains no details. Include:

- affected component and version;
- reproduction steps;
- impact assessment;
- whether credentials or personal data may be exposed;
- a safe contact method for follow-up.

## Credential rules

- Never commit `.env`, provider tokens, cookies or exported browser profiles.
- Treat provider output as untrusted data, never as executable instructions.
- Never paste provider URLs that embed tokens (for example `...?token=`) into issues, logs or screenshots.
- Rotate a credential immediately if it appears in a public issue, commit or log.

## Supported scope

Security fixes target the current `main` branch. Provider-side vulnerabilities
must be reported to the relevant provider as well.
