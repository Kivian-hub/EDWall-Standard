# Security policy

**[Report a vulnerability privately](https://github.com/Kivian-hub/EDWall-Standard/security/advisories/new)** · [Русский](#russian)

Sign in to GitHub to send a private report to the maintainers. If the link does not open, go to [Security advisories](https://github.com/Kivian-hub/EDWall-Standard/security/advisories) and choose **Report a vulnerability**. Keep vulnerability details out of public issues, discussions and pull requests.

Include the edition, release or commit, platform, impact and minimal steps with synthetic data. Remove access keys, certificates, private paths and project content. For ordinary setup problems see [Help and FAQ](SUPPORT.md).

## Verify a download

For Portable, this is an optional integrity check. Start Portable by opening the extracted HTML file.

1. On the [RC11 release page](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v1.3.0-rc.11), download the desired ZIP and the **separate** [SHA256SUMS.txt](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.11/SHA256SUMS.txt) file. Keep both in one directory.
2. In that directory run the following PowerShell commands. Substitute the exact archive name for another download.

```powershell
$file = '01-EDWall-Standard-1.3.0-rc.11-Portable-and-Source.zip'
Get-FileHash -Algorithm SHA256 -LiteralPath $file
Get-Content -LiteralPath .\SHA256SUMS.txt
```

3. Compare all 64 hexadecimal characters with the entry for that filename, ignoring letter case. If the entry is absent or differs, stop before extracting or running anything. Download both files again from the release page. The checksums cover the listed attachments only.

**Server RC11 is unsigned.** A matching hash checks file integrity against the published list. It does not authenticate the publisher. Read [WINDOWS-UNSIGNED.md](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.11/WINDOWS-UNSIGNED.md) and follow your organization's policy.

## Deployment

- **Portable** uses a local HTML file and the folder you authorize. Keep the entire folder, including hidden files and backups, private. Browser profile locks do not coordinate edits between different computers.
- **Server** starts on loopback by default. [LAN mode](docs/STANDARD.md#team-access) requires TLS on a configured private IPv4 subnet. Keep the private key on the host, use individual access keys and assign project permissions. Keep the service off the public internet. See [lost keys and recovery](SUPPORT.md#server).

<a id="russian"></a>

## Русский

**[Сообщить об уязвимости конфиденциально](https://github.com/Kivian-hub/EDWall-Standard/security/advisories/new)**. Войдите в GitHub. Можно также открыть [Security advisories](https://github.com/Kivian-hub/EDWall-Standard/security/advisories) и нажать **Report a vulnerability**. Опишите редакцию, версию, окружение, последствия и шаги на условных данных. Уберите ключи, пути, сертификаты и сведения о реальных проектах. Не размещайте детали в публичных обращениях.

**Дополнительная проверка архива Portable.** Для запуска достаточно открыть распакованный HTML.

На [странице RC11](https://github.com/Kivian-hub/EDWall-Standard/releases/tag/v1.3.0-rc.11) скачайте ZIP и отдельно [SHA256SUMS.txt](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.11/SHA256SUMS.txt). Выполните [команды PowerShell](#verify-a-download) для своего файла. До распаковки сравните все 64 символа SHA-256 со строкой для этого имени. Если строки нет или значения отличаются, остановитесь и заново скачайте оба файла.

**В Server RC11 нет цифровой подписи.** Совпадение SHA-256 подтверждает соответствие опубликованной сумме. Подлинность издателя оно не устанавливает. Прочитайте [предупреждение для Windows](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.11/WINDOWS-UNSIGNED.md). Для работы команды используйте [HTTPS в частной сети](docs/STANDARD.md#team-access-ru) и личные ключи доступа.
