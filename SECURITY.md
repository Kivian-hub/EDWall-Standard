# Security Policy

## Scope and threat model

Tectum Standard is designed to run offline on local project folders or on a private loopback/LAN Server.

- Portable HTML enforces a strict Content Security Policy (`connect-src 'none'`, no external scripts or styles) and writes only to the folder explicitly selected by the user.
- Local Server binds to loopback by default and verifies per-request tokens and project grants.
- Release archives include `SHA256SUMS.txt`. Verify hashes before extracting or running binaries.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\<archive>.zip'
```

## Reporting a vulnerability

Do not open a public issue for security bugs. Use GitHub's private vulnerability reporting on this repository (Security tab -> Report a vulnerability) and include the affected edition (Portable, Server, or Desktop), version, reproduction steps, and impact.
