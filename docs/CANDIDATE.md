# Soma Desktop 1.0.0-rc.2 · local Windows x64 release candidate

Verify the SHA-256 in SHA256SUMS.txt and extract the entire Soma folder under a separate writable location inside D:/Soma. VERSION.txt identifies the build. Launch Soma.exe. Use Settings → Language to switch between English and Russian and reopen the application.

Restore a project copy from Project → Restore backup or create a new local project. Choose Project → Open full editor to work with the selected project in a private Chrome or Edge window. Check out, preview and check in changes. End the session from the Desktop dialog to refresh the project card. Use Project → Open read-only view to inspect the shared state. Server is required for managed review. Do not open a Server installation as a Desktop workspace.

In the full editor select a published revision and Synapse, then CSV or Excel. Exchange 1.0.0 uses 22 tables. Use 2.0.0 with 27 tables only on the separate Synapse laboratory copy. The receiver is not bundled. CFIHOS requires a local reference library. The package excludes CFIHOS, user projects and the recipient. The native browser reads .local/library/cfihos-2.0.0.sqlite beside Soma.exe. The full editor uses the reference at D:/Soma/.local/library/cfihos-2.0.0.sqlite.

The unsigned local candidate stores data in .local beside the executable. The first General class requires project schema 9. Before upgrading, back up the entire closed workspace including the standard-editor folder. For rollback use the previous program and its matching backup in a separate folder.
