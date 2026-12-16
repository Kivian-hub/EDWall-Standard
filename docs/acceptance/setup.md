# Soma Setup · local Windows installation

16 December 2026 · [Instructions](../SETUP.md) · [Desktop](41.md) · [Server and training](preview-20.md)

## Original loopback installer · historical inputs

Windows 11 Pro x64 build 26300, .NET Framework x64 compiler, Python 3.14.7 and the local Desktop environment for packaging. The installer and its control panel use WinForms. The build pins the following inputs by SHA-256 and checks the executable or ZIP name against each adjacent manifest.

| Component | Source | SHA-256 |
|---|---|---|
| Desktop 1.0.0-rc.2 | 373f3bbfd0 | f9602e73656f7b4b1bd7cd00ccdfe0cec5574b9bdf9169c5351fe3ba6866738b |
| Server 1.0.0-preview.20 | b30c2a73dc | 91dfe97fb512bf2cc9d30529cb2505545542436a8d8719af064bb288a4b428a8 |
| Training 1.0.0-preview.20 | b30c2a73dc | d1d9b1c967b16ba39f01d7e6de202b66978adf34b3533698dcf2c4286b91fa48 |
| Local CFIHOS Extended 2.0.0 | Library database | 32bc1e20d6396429f79ca0f1ff25795d0a15bf8bda468aaae54f42c3893c8318 |

On a clean checkout run .local/desktop-env/Scripts/python.exe -B tools/build_setup.py. Inspect the output under artifacts/setup and compare the SHA-256 with SHA256SUMS.txt. Run python -B -m tests.integration.setup with the absolute installer path. Only generated test stations and fresh application folders under .local/tmp are used. The installation includes the private local reference. Keep all binaries and data local.

## Development checks

- Interactive trial Setup-vnmf9dea installed both components through the actual buttons to a Cyrillic path containing spaces. Server first start created a local administrator. An invalid key was denied. The valid login returned the expected role and reference library. The listener stopped with the server command. A second installation reused the key without displaying it.
- The packaged Desktop opened a synthetic two-edition station. The packaged training launcher ran both English and Russian browser tests. The same setup restored a missing guide, removed tracked binaries, retained an unrelated file and project, installed Server alone and then added Desktop. A separate PC installation omitted Server.
- Window review at 125% scaling exposed excess whitespace and an overlapping server label. Explicit control scaling and separate label bounds fixed both. Follow-up run Setup-pok5ucu9 passed language switching, busy file rejection, changed program files and rollback after a simulated file collision.

## Original installer limits

The installation stays under D:/Soma. It does not register Windows services, install a runtime system-wide, enable remote access or create user profile shortcuts. No firewall or system network change, installed Synapse change, external transfer or release action. Local checks do not certify a clean independent Windows host, a Windows Server installation or release stages 40–42.

## Original package · 16 December 2026

Clean application and installer revision 9de3ea038298a6b2e54ac95e935a8fdfdb1b1f96. The private executable under artifacts/setup/9de3ea0382 and the former root SomaSetup.exe were identical. Size 102,476,288 bytes. SHA-256 8f5e822eab9a7fffb5debdf055534e88ec7567548a4d44ea738dbc51b6c7a2f1 in Python, Get-FileHash and SHA256SUMS.txt.

- Windows 11 Pro x64 local checks passed in .local/tmp/Setup-omrnts5b. Real installer button presses selected both components in a fresh folder. A separate PC-only target omitted the server. Server-only reinstall retained the account. Adding Desktop recovered the test project. Both windows switched languages. Desktop reopened the station and the two training browser sessions passed under launch-bvekj5z_.
- Server start returned a loopback URL. The initial key authorized admin with Administrator capacity and reference access. Invalid authentication was rejected. The key was absent as plain text in access.sqlite. Stop closed the port. The previous key still worked on restart without reappearing in the panel.
- Maintenance restored a missing guide and preserved project and unrelated data. An open application, an occupied target and an altered managed file blocked replacement. A simulated collision during component addition restored the earlier installation marker without leftover staged DLLs. Changing one byte inside a separate executable's payload in SetupIntegrity-m_drq_e6 caused rejection before installation.
- The root executable opened with D:/Soma/Installed selected. It was closed without installing over the host. Local screenshots setup-ru.png and hub-ru.png are beside the build. Only the EXE is needed for installation. Retain SHA256SUMS.txt separately for verification.

## Drive-independent runtime preparation

Desktop rc.3, training and Server preview.21 resolve their own installation paths.
Unit tests cover the local destination, peer subnet and rejected configurations.
The service, deployment and client checks are recorded separately.

## Service implementation

The first disposable installation accepted a typed Unicode path and a custom port.
The binary test caught an ambiguous CLI abbreviation. The parser now distinguishes
the LAN option from the language selector. The Windows service host and managed
firewall rule require elevated acceptance. Diagnostic extraction leaves both untouched.

## HTTPS trial

The initial TLS trial exposed an interrupted denial response on Windows.
After the fix, 30 consecutive requests with an invalid origin returned complete 403 responses.
The packaged worker passed certificate verification against loopback and its LAN IP
in Setup-d3h21inx. The control panel closed without stopping it. Opening a prior
installation also exposed an incorrect repair button label on first paint.

The server ZIP from 5941551615 passed tests.integration.server in Сервер-rui1btga.
Both CSV and XLSX were checked on a separate local Synapse lab copy.
The installed Synapse was outside the test scope.

The first clean service package fd44fb8652 passed the Windows installation tests
in Setup-t4zsda3a and the original Desktop upgrade in Upgrade-9g41gul5.
A separate startup check then found that an isolated Windows profile without
the standard shell directories could leave the initial folder relative.
The wizard now falls back to absolute Windows environment paths. The real
EXE test covers both defaults before exercising manual path selection.
