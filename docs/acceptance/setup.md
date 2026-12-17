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

## Windows service candidate · 16 December 2026

The current installer supersedes the original loopback package. Source b8e1054347c926ae29504efe90e7fdc607ef93fd. Single offline file SomaSetup.exe, 102,538,240 bytes. SHA-256 c6e840a84e1c3618c5b501c24e8a597df2b5734665939679a96dc913d5107268. The private reference is unchanged. No publication or release tag.

| Component | Clean source | SHA-256 |
|---|---|---|
| Desktop rc.3 | ddc2b2ac71 | 31862af572947948eb9af7cea8b8cf7176eb7b11379c9ce06480327142031f9e |
| Training preview.21 | ddc2b2ac71 | 689201c3e6de96f2120712ec1ea7b80631cf115bfac911c4a133a13796d07da6 |
| Server preview.21 | 5941551615 | 196684071aeb81a71f6bbde87017a2684ef03a5138a1a67edda25470e352e883 |

From a clean checkout of the installer revision, use .local/desktop-env/Scripts/python.exe -B tools/build_setup.py. Keep the three pinned binary inputs and the previous installer under artifacts with their manifests. The builder verifies the original installer before reading its managed file hashes for upgrades. It never runs that installer during packaging. Use python -B -m tests.integration.setup with the absolute candidate path on a disposable Windows host with a private LAN adapter. Do not run two setup jobs at once.

### Local evidence

The final package passed tests.integration.setup in Setup-4lmguv9r. Synthetic Desktop data reopened, launch-463h8ywb passed the two browser sessions, and repair, busy and changed file rejection, rollback after a collision and data retention passed. Upgrade-iblvg3yk upgraded a disposable original PC installation to rc.3, preserved a test file and displayed the correct maintenance action. Get-FileHash, Python and the archive manifest matched the root installer. Reopening that copy confirmed both defaults and the Russian selector without installing into either default.

- Windows 11 Pro x64 build 26300, .NET Framework compiler, Python 3.14.7. All 134 automated checks passed. The Windows UI was reviewed at 125% scaling. The actual folder field, language selector and port controls were exercised. All development files remained inside the project, including the Cyrillic target with spaces. No physical second drive was used.
- The normal PC-only path installed Desktop without Server. Isolated Server and combined installations used --extract with the same signed-in user and disposable state. The service executable used --console to run its actual startup and shutdown logic without contacting the Service Control Manager. The worker created the account and machine-protected key copy. The test verified its recovery and removed it. The saved key and certificate survived removal and reinstallation. The client checked the certificate and IP address using the exported DER certificate as a trust anchor. The editor API accepted the administrator and denied invalid credentials, Host and Origin through both the LAN interface and loopback. Closing the panel left the worker active. Shutdown closed the port.
- The detached Windows firewall COM object accepted the application path, IPv4 address, port and subnet and returned the expected network mask. It was never added to policy. The unit checks rejected a peer outside the subnet and a request on the wrong interface.
- The user-facing install and administration steps are in [Setup](../SETUP.md). The installer ships the same instructions as Guide.txt.

### Outstanding environment checks

The development token was not elevated. No Windows service, firewall policy, trust store, installed Synapse or real project was changed. Registration with Windows, service account access, firewall enforcement, unattended restart after reboot and a separate workstation remain unverified. No acceptance of a Windows Server edition, roadmap stages 40–42 or a public release is implied.

For deployment verification on an authorized disposable host, choose a local NTFS folder, select Server and accept elevation. Verify the automatic start mode and LocalService account with Get-CimInstance Win32_Service -Filter "Name='SomaServer'". Inspect the application, address and port filters of the inbound rule named Soma Server HTTPS (SomaSetup). Close Soma, restart Windows and connect from a separate workstation after certificate verification. Check a personal key and a denied request. Confirm a client outside the configured subnet is refused. Stop and start the service, then uninstall on the disposable host. Confirm removal of both the service and the rule with retention of the test data.

## Audit revision trial · 17 December 2026

The pins in [the builder](../../tools/build_setup.py) and [the scenario](../../tests/integration/setup.py) were moved to the ISM parity audit revision `ddb1aff15e`. At the time the pin update was still uncommitted, so the package was built with `--trial`: its marker records `trial` instead of a revision, so this was a local trial, not a release candidate, and nothing was placed under `artifacts/setup`. The pin move was committed as `8f80650b98`; the clean-revision build follows below.

| Component | Clean source | SHA-256 |
|---|---|---|
| Desktop rc.3 | ddb1aff15e | 5c43bd94270b1030dbb8ae087fa66209dc23106a72b1b35a91b8269491a2039c |
| Training preview.21 | ddb1aff15e | 9b040aa4e16add1c0092dda62f0cd221486fae14345891f92e72045cad2bdef8 |
| Server preview.21 | ddb1aff15e | d54116447e717151de121e046372d3adf2abdfbad2232c0173947697fdcb1706 |

Single offline file `SomaSetup.exe`, 105,009,664 bytes, SHA-256 `1ee60a46218510017e75505bd4ae346013746696ee48e781ea6b12fa7183213b`. The embedded payload holds 311 entries with digest `0a689737628f3ce94e9e68795ac68d522276039c65062a9f2893150206a5bce7`. `Desktop/Soma.exe`, `Server/SomaServer.exe` and `SomaStart.exe` are byte-identical to the pinned artifacts, the bundled reference is `32bc1e20d6396429f79ca0f1ff25795d0a15bf8bda468aaae54f42c3893c8318`, and no runtime state folder is present in the payload.

`tests.integration.setup` passed in `Setup-stjpjlxr`: the interactive wizard with a typed Cyrillic path and a custom port, the service worker over HTTPS on the LAN IP and loopback with certificate and authorization checks, Synapse R1, R2 and the R1 repeat at 22 tables and 252 rows with 48 regex checks, the transferred Desktop project reopened, two launcher browser sessions, and the Desktop, Server, combined, EN/RU, busy and changed file, collision rollback, repair, reinstall and data retention paths. `python -B tools/check.py` passed 147 unit checks after the pin move.

## Clean-revision installer · 17 December 2026 · 8f80650b98

Built with `python -B tools/build_setup.py` on a clean working tree at `8f80650b98ddd0dec98e7b8ee3877dcdb12bda73`, so the marker records that revision rather than `trial`. The same three pinned inputs from the trial above were consumed after their digests and `SHA256SUMS.txt` were checked, and the managed-file hashes of the previous installer `artifacts/setup/9de3ea0382/SomaSetup.exe` were read for the upgrade path without running it.

`artifacts/setup/8f80650b98/SomaSetup.exe`, 105,009,664 bytes, SHA-256 `a4eb95589a40bee341293cf41239ba5d2cbb3c329d01b890898f5c3db2a3bbe3`, with `SHA256SUMS.txt` beside it. Independent payload inspection: 311 entries, digest `b806e5d5738dae8aad0e72ee18e1154e836611044bf003408039c6fc5ad2bcfe`, no `.local` entry, `Desktop/Soma.exe`, `Server/SomaServer.exe` and `SomaStart.exe` byte-identical to the pinned artifacts, bundled reference `32bc1e20d6396429f79ca0f1ff25795d0a15bf8bda468aaae54f42c3893c8318`, and the full revision string present in the executable as UTF-16.

`tests.integration.setup` passed on this file in `Setup-f85nn4l8`: interactive wizard, service worker over HTTPS on the LAN IP and loopback with certificate and authorization checks, Synapse R1, R2 and the R1 repeat at 22 tables and 252 rows with 48 regex checks, the transferred Desktop project reopened, two launcher browser sessions, then Desktop, Server, combined, EN/RU, busy and changed files, collision rollback, repair, reinstall and data retention.

Still unverified: elevated service registration, firewall policy enforcement, restart after reboot and access from a separate workstation, on this or any earlier revision. This is a local acceptance of an offline installer, not a release: nothing was tagged, pushed or published. See the [audit protocol](audit-2026-12-17.md) for the rest of the recheck.

## Upgrade guard repair · 17 December 2026

A real installation at `C:\Users\Ilya\AppData\Local\Soma`, made by the earlier installer `b8e1054347`, could neither be upgraded nor uninstalled by `artifacts/setup/8f80650b98/SomaSetup.exe`: the wizard reported "A managed file has changed" for `Soma.exe`. The installed file hashes to `8F6838F3B3DDF031766C0F610B5CA4EF3435641ED9E89EEEB9A48F2899ED69F3`, exactly the controller inside `artifacts/setup/b8e1054347/SomaSetup.exe`, and its marker names `b8e1054347`. The guard in `tools/build_setup.py` built the list of acceptable older hashes from `9de3ea0382` alone, so the controller of every other earlier installer looked like an edited file. The scenario never caught it because every installation it created was fresh or extracted by the same build.

`previous_files` now collects the hashes of every installer under `artifacts/setup`, after checking each `SHA256SUMS.txt`, and `Strings.Previous` maps each entry to a list of digests; `tools/setup/Setup.cs` accepts a file whose hash is in that list. A genuinely edited managed file is still blocked. Evidence on a trial build (SHA-256 `c718792b468eafc219da5d42590cd088a451708e28d55eafb73450cbcf3b7452`, built from the working tree without a revision marker): in `Upgrade-w30t2uzz`, `b8e1054347` installed Desktop with `--ru`, a hand-edited `Guide.txt` was refused for upgrade and uninstall, the restored file upgraded to the new package with `preserve.txt` and the `ru` preference kept, and `--uninstall` removed the programs; the earlier installer installed and uninstalled its own copy. The full `tests.integration.setup` then passed in `Setup-lzvf3fwk`, including a new permanent block that installs with `artifacts/setup/b8e1054347/SomaSetup.exe`, checks that an edited managed file still blocks, upgrades, preserves data and uninstalls. The clean-revision build `8f80650b98` above stays as delivered and still carries the old guard; the repaired builder produces a new package once the fix is committed and rebuilt.

