# EvelK Repository

Development repository for EvelK Kodi utilities. Both this repository and the separate package archive are private during development.

## Install for development (Kodi 21)
1. Download `zips/plugin.program.evelk.manager/plugin.program.evelk.manager-1.0.0.zip` from the authenticated GitHub website. Transfer the ZIP to your Kodi device.
2. In Kodi choose Add-ons > Install from ZIP file; approve Kodi's own unknown-source warning only if you trust this code.
3. Open the manager from Program add-ons. CuMination must already be installed and opened once to initialize its database.
4. Go to Settings. In your GitHub account create a fine-grained personal access token limited to **EvelK1203/Cumination-Custom-Sites** with repository Contents: Read-only (Metadata access is automatic). Set an expiration and revoke old tokens when no longer needed. Enter it locally on the device, not in a chat or repository. Kodi hides the input but stores the token in its local add-on settings; protect device backups and filesystem access.
5. Select Available sites & updates. First scan reads a coherent Git tree, builds a catalogue from the archived per-project manifests and SHA-256 metadata, then caches it by tree SHA. New archive commits are detected without a manager release. Only new packages and newer versions appear.
6. Select an individual item or the multi-select/bulk menu. Confirm the batch. Downloads are verified before installation, and only the selected trusted packages are enabled. The manager does not run package code itself. Reopen CuMination after installation.
7. Optionally select an existing custom list or create one. Sites whose default entry point cannot be identified statically are installed but skipped for list insertion; the manager reports these.

## Automatic updates
The repository bootstrap ZIP is `zips/repository.evelk/repository.evelk-1.0.0.zip`. Kodi's standard update feed is generated, but **cannot be accessed anonymously while this distribution repository is private**. During development install manager ZIPs manually. Once the distribution repository is made public, install the repository ZIP and install the manager from it (or associate/reinstall from this repository if already installed manually). Enable Kodi automatic add-on updates. The separate custom-site archive can remain private permanently; no token is included in the feed or packages.

## Compatibility and safety
The manager targets the documented upstream CuMination SQLite layout and its local profile folder. It checks required table columns, refuses unsupported layouts, verifies the ZIP and Git blob, refuses downgrades and unsafe paths, and uses a per-package SQL transaction with file rollback on ordinary errors. It preserves existing favorites; matching site-level custom-list entries are refreshed. A crash or simultaneous CuMination activity can still interrupt installation: close CuMination, and back up its profile and custom favorites database first. Only a local SQLite favorites database is supported. The existing custom-site setting is changed only with explicit permission. Packages are trusted executable code when CuMination subsequently imports them; a checksum is integrity verification, not a malware audit.

## Release development
Update the add-on version in its addon.xml, run `python build.py`, test and commit both source and zips to main. Historical ZIPs remain in versioned filenames. Run `python -m unittest discover -s tests -v` for offline tests. Live Windows and Fire TV installation and GitHub token authentication remain to be verified.

Author: EvelK.
