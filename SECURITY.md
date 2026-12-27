# Security policy

**[Report a vulnerability privately](https://github.com/Kivian-hub/EDWall-Standard/security/advisories/new)** · [Русский](#russian)

Sign in to GitHub to send a private report to the maintainers. If the link does not open, go to [Security advisories](https://github.com/Kivian-hub/EDWall-Standard/security/advisories) and choose **Report a vulnerability**. Keep vulnerability details out of public issues, discussions and pull requests.

Include the edition, release or commit, platform, impact and minimal steps with synthetic data. Remove access keys, certificates, private paths and project content. For ordinary setup problems see [Help and FAQ](SUPPORT.md).

## Verify a download

For Portable, this is an optional integrity check. Start Portable by opening the extracted HTML file.

1. On the [alpha download page](https://github.com/Kivian-hub/EDWall-Standard/releases/latest), download the desired ZIP and the **separate** [SHA256SUMS.txt](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/SHA256SUMS.txt) file. Keep both in one directory.
2. In that directory run the following PowerShell commands. Substitute the exact archive name for another download.

```powershell
$file = Read-Host 'Downloaded ZIP file name'
Get-FileHash -Algorithm SHA256 -LiteralPath $file
Get-Content -LiteralPath .\SHA256SUMS.txt
```

3. Compare all 64 hexadecimal characters with the entry for that filename, ignoring letter case. If the entry is absent or differs, stop before extracting or running anything. Download both files again from the release page. The checksums cover the listed attachments only.

**Server is unsigned.** A matching hash checks file integrity against the published list. It does not authenticate the publisher. Read [WINDOWS-UNSIGNED.md](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/WINDOWS-UNSIGNED.md) and follow your organization's policy.

## Deployment

- **Portable** uses a local HTML file and the folder you authorize. Keep the entire folder, including hidden files and backups, private. Browser profile locks do not coordinate edits between different computers.
- **Server** starts on loopback by default. [LAN mode](docs/STANDARD.md#team-access) requires TLS on a configured private IPv4 subnet. Keep the private key on the host, use individual access keys and assign project permissions. Keep the service off the public internet. See [lost keys and recovery](SUPPORT.md#server).

<a id="russian"></a>

## Русский

**[Сообщить об уязвимости конфиденциально](https://github.com/Kivian-hub/EDWall-Standard/security/advisories/new)**. Войдите в GitHub. Можно также открыть [Security advisories](https://github.com/Kivian-hub/EDWall-Standard/security/advisories) и нажать **Report a vulnerability**. Опишите редакцию, версию, окружение, последствия и шаги на условных данных. Уберите ключи, пути, сертификаты и сведения о реальных проектах. Не размещайте детали в публичных обращениях.

**Дополнительная проверка архива Portable.** Для запуска достаточно открыть распакованный HTML.

На [странице загрузки](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) скачайте ZIP и отдельно [SHA256SUMS.txt](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/SHA256SUMS.txt). Выполните [команды PowerShell](#verify-a-download) для своего файла. До распаковки сравните все 64 символа SHA-256 со строкой для этого имени. Если строки нет или значения отличаются, остановитесь и заново скачайте оба файла.

**В Server нет цифровой подписи.** Совпадение SHA-256 подтверждает соответствие опубликованной сумме. Подлинность издателя оно не устанавливает. Прочитайте [предупреждение для Windows](https://github.com/Kivian-hub/EDWall-Standard/releases/download/v1.3.0-rc.16/WINDOWS-UNSIGNED.md). Для работы команды используйте [HTTPS в частной сети](docs/STANDARD.md#team-access-ru) и личные ключи доступа.

## Workstation evaluation

Use an IT-approved local folder, individual test accounts and synthetic records. Keep monitoring and endpoint protection enabled. When blocked, preserve the rejection time and redacted message for IT. Never request broad exclusions. Compare the exact file and SHA-256 with an independently approved release record before use. Windows application builds are unsigned.

The server prints a personal key during issue and rotation. Before issuance, agree on a protected session with IT. Never post console captures. Preserve the Data directory and confirm project permissions after restore. Folder write access in Portable is limited by the folder the operator chooses.

For recovery, keep an untouched backup. Restore a separate copy, verify the original version, a known record and access rights, then obtain approval before switching. Review downloaded reports, browser storage and remaining files with the data owner. Follow retention rules even after uninstall.

## Проверка на рабочем месте

Используйте согласованную с ИТ локальную папку и учебные данные. Проверьте имя файла, версию и SHA-256 по одобренному перечню. Программы EDWall для Windows без подписи. При блокировке сообщите в ИТ время и обезличенный текст ошибки. Не отключайте защиту или мониторинг. Храните резервную копию отдельно. Перед заменой проверьте восстановление на копии, контрольную запись и права. Согласуйте сроки хранения выгрузок, журналов и данных браузера с владельцем данных.
