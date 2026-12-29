# EvelK Repository

Kodi add-on repository for EvelK utilities. Current manager: 1.1.0 (anonymous public catalogue and package downloads). Both repositories may remain private during development; normal Kodi repository installation and updates require the public launch steps below.

## Maintainer: prepare the public distribution

1. Install/update EvelK Archive Utility 1.0.3 or later. With the existing CuMination-Custom-Sites checkout and subfolder `sites`, select **Refresh Kodi catalogue** to generate and push `catalog.json`. Every subsequent archive push refreshes it automatically.
2. Review the entire history and packages of both repositories for private information and distribution rights before changing visibility. Public repositories expose their Git history and archived source. No token is needed or embedded in the public manager.
3. Make both `EvelK1203/repository.evelk` and `EvelK1203/Cumination-Custom-Sites` public when ready. While private, anonymous requests will fail (expected). The old 1.0.0 developer manager supported a read-only local token; 1.1.0 no longer uses it and clears the legacy setting on launch. Revoke the old token in GitHub if it is no longer needed.

## Standard Kodi installation (Kodi 21)
1. Download [repository.evelk-1.0.0.zip](https://github.com/EvelK1203/repository.evelk/blob/main/zips/repository.evelk/repository.evelk-1.0.0.zip), using Download raw file. Transfer to Kodi.
2. Kodi > Add-ons > Install from ZIP file. Confirm Kodi's own warnings only if you trust the repository.
3. Install from repository > EvelK Repository > Program add-ons > EvelK Custom Site Manager > Install.
4. Enable automatic add-on updates in Kodi if desired. New manager versions are announced through the repository's addons.xml and checksum. Existing manual installations may need to be reinstalled from the repository to establish the update origin.
5. Open CuMination once to initialize its database. Open the manager from Program add-ons. The catalogue automatically lists new packages and versions newer than your installed version. No account or token is required.
6. Select an individual item or multi-select/bulk menu. Confirm the batch. Downloads are verified before installation, and only selected trusted packages are enabled. The manager does not execute package code. Reopen CuMination after installation.
7. Optionally select an existing custom list or create one. If a package's default entry point cannot be identified statically, it is installed but skipped for list insertion; the manager reports these.

## Compatibility and safety
Targets the upstream CuMination SQLite layout and local profile directory. Checks required table columns, verifies ZIP SHA-256, refuses downgrades and unsafe paths, and uses a per-package transaction with file rollback on ordinary errors. Preserves existing favorites and refreshes matching site-level custom-list entries. Back up CuMination's profile and local custom favorites database first; close CuMination before installing. An interruption can still break consistency. Package integrity is not a malware audit; trusted Python code will execute when CuMination imports it. The repository uses standard HTTPS raw GitHub delivery.

## Release development
Bump the add-on version in its addon.xml, run `python build.py`, test and commit source and zips to main. Historical ZIPs remain in versioned filenames. Run `python -m unittest discover -s tests -v` for offline tests. Public anonymous download, Kodi repository installation and auto-update on Windows and Fire TV require live verification after visibility changes.

Author: EvelK.
