# Security Policy

## Scope and threat model

Portable works offline in a local project folder. Server supports local access and team access over HTTPS within a private network.

- Portable HTML enforces a strict Content Security Policy (`connect-src 'none'`, no external scripts or styles) and writes only to the folder explicitly selected by the user.
- Server defaults to HTTP on loopback. [LAN mode](docs/STANDARD.md#team-access) uses HTTPS and filters connections by interface and subnet. Server checks access tokens and project grants.
- Release archives include `SHA256SUMS.txt`. Verify hashes before extracting or running binaries.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\<archive>.zip'
```

## Reporting a vulnerability

Do not open a public issue for security bugs. Use GitHub's private vulnerability reporting on this repository (Security tab -> Report a vulnerability) and include the affected edition (Portable, Server, or Desktop), version, reproduction steps, and impact.
