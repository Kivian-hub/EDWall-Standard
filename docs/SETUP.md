# Existing Soma Setup installations

This page applies only to the earlier Windows installer. The current [EDWall Standard release](https://github.com/Kivian-hub/EDWall-Standard/releases/latest) provides Portable and Server separately. For a first launch, extract the Portable ZIP and open EDWall-Standard Portable.html in Edge or Chrome.

Keep the original installation media and a separate backup of the installation and its data. Check the version before following these maintenance instructions. The old installer and its optional library are not included in the current release.

## Install

1. Select English or Russian and choose PC, Server or both. Choose Browse or type an absolute path to a dedicated folder on a local fixed drive. The default follows the Windows user profile for PC and ProgramData for Server. Pick an empty folder or a previous Soma installation. Avoid junctions, shared or synchronized folders and directories writable by untrusted users. For Server use NTFS and an administrator-controlled parent folder.
2. For Server, choose the private IPv4 address and network prefix that belong to your LAN. Use a stable IP address or a DHCP reservation. Choose an available HTTPS port from 1024 through 65535. The default is 8743. The inbound Windows Firewall rule applies to Domain and Private profiles. Allow Public only if Windows assigned that profile to your trusted LAN. The selected address, application, TCP port and subnet restrictions still apply. Do not forward the port to the internet.
3. Select Install. Accept the Windows administrator prompt for Server or a protected destination. Choose Open Soma or launch Soma.exe in the chosen folder. Use the same installer and select the same folder for maintenance.

## PC

Open Desktop uses Desktop/.local for projects, backups and settings. Project → Open full editor opens the same project locally. End this session in Desktop. Open training project uses .local/SomaStart and synthetic roles. Desktop and training remain local. Save a published standard in Excel or CSV. Use exchange 2.0.0 only with a compatible receiver.

## Server and other PCs

- Setup registers Soma Server (SomaServer) for automatic startup under LocalService. It starts the service and adds a scoped inbound rule. Closing the control panel or signing out leaves the service running. Start and Stop require administrator rights. There is one managed server per machine.
- In Soma.exe on the server, choose Administrator key and Show key. Store the initial admin key privately in a password manager. Select I saved the key to erase its encrypted recovery copy. Closing the dialog without confirming keeps it available to administrators. Existing accounts are preserved. Never share the administrator key with other users.
- Give each user a personal key and permissions. To manage accounts, stop the service in Soma.exe. In an elevated PowerShell in the installation folder run the commands below with your actual user name and project identifier. Record the key printed by issue privately. Restart the service afterwards. See Server/README.md for other commands.

      .\Server\SomaServer.exe "$PWD\ServerData" issue engineer
      .\Server\SomaServer.exe "$PWD\ServerData" grant PROJECT_ID engineer editor

- Send the HTTPS address shown in Soma.exe to authorized users on this LAN. Example for a fictional network, https://192.168.50.20:8743. They only need a browser. Setup generates a private server certificate. Transfer only ServicePublic\SomaServer.cer through a trusted channel. Compare the SHA-256 value in Soma.exe with the output of the following command on the client.

      Get-FileHash .\SomaServer.cer -Algorithm SHA256

- After verification, have the administrator approve the certificate on the client under the organization's trust policy. For a dedicated Windows test account, open the verified certificate, choose Install Certificate, Current User, and Trusted Root Certification Authorities. Reopen the browser and require a trusted HTTPS connection before entering a key. Do not bypass certificate errors. Never send ServiceState or a private key. When replacing a certificate, remove the previous trust entry from clients. The service regenerates its certificate on a host name or IP change or on startup within 14 days of expiry. Restart before the one-year validity period ends and verify the new fingerprint.
- If a client cannot connect, check service state, adapter address and prefix, port and firewall profile. Test from a second PC with Test-NetConnection using the server IP and -Port 8743 or your selected port. On the server, inspect ServiceState\startup-error.txt as administrator after a startup failure. If the LAN address changes, run Repair or add and select it again. No routing between subnets is enabled by Soma.

## Maintenance

Close applications and stop the service before copying Desktop/.local, .local/SomaStart, ServerData and ServiceState. Protect the backup like the original data. Use a matching backup and executable for rollback. For a lost administrator key, stop the service, run the following command from an elevated PowerShell in the installation folder, store the replacement securely and restart the service.

    .\Server\SomaServer.exe "$PWD\ServerData" rotate admin

Repair or add restores missing programs, updates the selected LAN settings and can add another component. Changed managed files block maintenance. Save custom files separately. Uninstall removes managed programs, service registration and the Soma firewall rule. It retains data, accounts, certificates and preferences in the installation folder. Retain the folder's access restrictions. Reinstall there to reuse the data.

For unattended installation use an elevated terminal for Server. Supply --target with the installation folder for every maintenance action. Replace the fictional network and folder in these examples. Add --ru for Russian and --public only for a trusted Public-profile LAN.

    .\SomaSetup.exe --install desktop --target "$env:LOCALAPPDATA\Soma"
    .\SomaSetup.exe --install both --target "$env:ProgramData\Soma" --lan 192.168.50.20/24 --port 8743
    .\SomaSetup.exe --uninstall --target "$env:ProgramData\Soma"

The diagnostic --extract switch is for isolated packaging tests only. It skips elevation, Windows registration, access rules and firewall changes. Never use it for deployment.
