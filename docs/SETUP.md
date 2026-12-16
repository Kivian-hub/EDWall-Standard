# Soma Setup · Windows x64 · private candidate

Run SomaSetup.exe on the target Windows machine. Select PC, Server or both, then Install. Use the language selector for Russian. The installation requires a writable D:/Soma folder, .NET Framework 4.8 and 1 GB of free space. It does not require a separate Python, Node.js, Microsoft Office or database installation. Use a Windows machine with an interactive desktop. Chrome or Edge is required for the full editor and training project.

The default location is D:/Soma/Installed. Select Open Soma at the end or open Soma.exe in that folder later. The installer does not create desktop shortcuts, edit the registry, configure a service or change firewall settings. Keep the installation folder private to authorized operators.

## PC

- Select Open Desktop for local projects. The native application is Desktop/Soma.exe. Projects, language, backups and full editor state stay in Desktop/.local. Use Project → Open full editor to open the same project in a private browser. Finish the browser session from Desktop.
- Select Open training project for the separate SomaStart exercise with synthetic roles. This uses D:/Soma/.local/SomaStart, including any previous training state on that machine. Keep real project data out of training.
- Desktop 1.0.0-rc.2 and the browser components include the local CFIHOS Extended 2.0.0 reference. Save published standards as Excel or CSV. Use exchange 2.0.0 only with the separate extended lab. No Synapse software, private projects or test credentials are installed.

## Server

1. Select Start server. The first run creates ServerData and an account named admin with Administrator rights. Select Show key and save it securely before closing Soma. Select the key and press Ctrl+C to copy it. Keep the key private.
2. Select Open editor. Enter the saved key. Manage accounts, roles and projects using the installation's Server/README.md and Server/SomaServer.exe. Additional keys and grants require stopping the listener first. Use the absolute ServerData path for the server root.
3. Stop server before backups and before closing Windows. Closing Soma stops its listener. The next session uses the same accounts and projects. The local address can change. Server 1.0.0-preview.20 listens on the server machine's loopback address. Use the browser on that machine. Remote workstations cannot connect directly.

An authorized local administrator can rotate a lost key while the server is stopped. From the installation folder in PowerShell run the following command. Save the new key. The previous key stops working.

    .\Server\SomaServer.exe "$PWD\ServerData" rotate admin

## Maintenance

Back up Desktop/.local and ServerData with all applications closed. Run the same setup again to replace missing files or add a second component. Uninstall removes tracked program files, including the packaged reference copies. Projects, login data, settings and training data remain. Existing modified program files block changes. Move such files to a safe backup first. A new installation in the same folder can reopen the retained workspaces. For rollback use a matching closed backup and its original executable.

Local unattended installation also accepts --install desktop, --install server or --install both, with optional --ru. Use --target followed by an empty local directory under D:/Soma to choose a different folder. Run the same setup with that target again for maintenance. --uninstall removes the selected installation's programs without a dialog. Zero means success. Close all Soma programs before maintenance.

This is an unsigned, private offline build. It includes the local reference library. Do not publish or distribute it. The standalone ZIP candidate and its release conditions are separate.
