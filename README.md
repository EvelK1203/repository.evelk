<p align="center">
  <img src="zips/plugin.program.evelk.manager/icon.png" alt="EvelK Custom Site Manager logo" width="200" />
</p>

The official repository for **EvelK Custom Site Manager**, a companion add-on for the [CuMination Kodi add-on](https://github.com/dobbelina/repository.dobbelina).

The Site Manager makes it easy to discover, install and update custom sites from the [EvelK Custom Sites archive](https://github.com/EvelK1203/Cumination-Custom-Sites) directly in Kodi.

## Features

- Discover new custom sites and updates to sites already installed.
- View site health, known issues and last checked dates, including installed sites.
- Broken, offline and discontinued sites are excluded from installation and updates; partially working sites and sites needing optimization display a warning.
- Install individual sites or select multiple sites at once.
- Enable selected sites in CuMination as part of installation.
- Optionally add installed sites to an existing or new CuMination custom list.
- Verify package integrity before installation.
- Receive automatic updates to the Site Manager through the standard Kodi repository system.
- No GitHub account or access token required.

## Adding the EvelK repository to Kodi

You must have Kodi 21 (Omega) and CuMination installed to use the Site Manager.

**Repository address:** [https://evelk1203.github.io/](https://evelk1203.github.io/)

### Install the repository

1. In Kodi, go to **Settings > System > Add-ons** and enable **Unknown sources** if you trust the repository.
2. Go to **Settings > File manager > Add source**.
3. Select `<None>` and enter `https://evelk1203.github.io/`.
4. Name the media source **EvelK Repository** and select **OK**.
5. Go to **Add-ons > Install from ZIP file**.
6. Select **EvelK Repository**, then `repository.evelk-1.0.0.zip`.
7. Wait for the repository installation notification.

Alternatively, download the repository ZIP from the repository address above and install it using **Install from ZIP file**.

### Install EvelK Custom Site Manager

1. Go to **Add-ons > Install from repository**.
2. Select **EvelK Repository > Program add-ons**.
3. Select **EvelK Custom Site Manager** and choose **Install**.

Kodi will automatically install future Site Manager updates if automatic updates are enabled.

## Using the Site Manager

1. Open CuMination at least once to initialize its database, then exit the add-on.
2. Open **EvelK Custom Site Manager** from **Program add-ons**.
3. Browse the available new sites and updates. Sites already installed at the current version are not listed.
4. Select the packages you want and confirm installation.
5. Optionally add the installed sites to a new or existing custom list.
6. Reopen CuMination to access your sites.

The manager preserves existing favourites and verifies package integrity before installation. Back up your CuMination profile before making changes. Install only custom-site packages you trust.

## Site status

Open **Site status (all sites)** or **Unavailable sites** to check the maintainer’s latest assessment. Select a site to read the reason and last checked date. Untested sites remain available; partially working sites and sites marked Needs optimization require confirmation. Needs optimization means the site works but needs performance or usability improvements. Blocked sites remain archived and are not automatically removed or disabled on your device.

Maintainers can change a status in EvelK Archive Utility 1.1.2 or later without releasing a new site ZIP. Existing status is retained until explicitly changed.

## Links

- [EvelK Repository installation source](https://evelk1203.github.io/)
- [EvelK Custom Sites archive](https://github.com/EvelK1203/Cumination-Custom-Sites)
- [CuMination — official GitHub repository](https://github.com/dobbelina/repository.dobbelina)
- [CuMination installation source](https://dobbelina.github.io/)

## Acknowledgements

A special thank you to **[Dobbelina](https://github.com/dobbelina)** for developing and maintaining CuMination, and for the tremendous amount of work that has gone into making the add-on available to the Kodi community.

Thanks also to CuMination's original authors, Whitecream and holisticdioxide, and to all the contributors who have helped maintain and improve the project.

EvelK Custom Site Manager is an independent companion project and is not affiliated with the official CuMination development team.

---

**Author:** EvelK
