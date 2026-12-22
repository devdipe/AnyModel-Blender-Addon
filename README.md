# AnyModel Blender Add-on — DevBuild

GitHub repository for the **AnyModel Avatar Tools** Blender add-on. This repository contains the Blender add-on source, release notes, and automated GitHub Actions builds. The Minecraft mod JAR is distributed separately on CurseForge and is intentionally not included here.

Companion Unity exporter: [devdipe/AnyModel-Unity-Exporter](https://github.com/devdipe/AnyModel-Unity-Exporter)

## Current add-on

- Add-on: **AnyModel Avatar Tools 2.10.3**
- Blender build target: **4.5**; declared minimum: **4.2.0**
- Minecraft content format: `.mcavatar` for avatars and `.avanim` for animation actions
- Installable release package: get `AnyModel_Blender_Addon-2.10.3-Blender-4.5.zip` from [GitHub Releases](https://github.com/devdipe/AnyModel-Blender-Addon/releases/latest).
- Full Russian guide: [`docs/GUIDE_RU.md`](docs/GUIDE_RU.md)
- Changelog: [`docs/CHANGELOG.md`](docs/CHANGELOG.md)

## Install in Blender

1. Download the Blender 4.5 ZIP from [GitHub Releases](https://github.com/devdipe/AnyModel-Blender-Addon/releases/latest). For an in-progress build, use the latest `AnyModel-Blender-Addon-dev-Blender-4.5` artifact from GitHub Actions.
2. In Blender, open **Edit → Preferences → Add-ons → Install from Disk…**.
3. Select the ZIP. Enable **AnyModel Avatar Tools**.
4. In a 3D View, press **N** and open the **AnyModel** sidebar tab.

Do not unpack the installable ZIP before selecting it in Blender.

## Development builds

Every push to `main` and every manual run from the **Actions** tab packages `addon/avatar_action_bridge/` as an installable Blender 4.5 ZIP and uploads it as a GitHub Actions artifact. Pushing a version tag such as `v2.10.3` also creates a GitHub Release with a versioned, installable ZIP attached.

## Repository contents

- `addon/avatar_action_bridge/` — add-on Python source and bundled AVANIM templates/notices.
- `dist/` — retained initial release ZIP.
- `docs/` — Russian setup guide, format notes, and changelog.
- `.github/workflows/dev-build.yml` — automatic development artifact & release packaging.

## Credits and licensing

The add-on's `bl_info` currently identifies Codex as author. Some included material has its own notice, such as the CATS-derived MIT notice and the Quaternius UAL1 CC0 notice; keep those files with the package. No blanket reuse license is declared for the complete AnyModel add-on in this repository.

## Not included

Minecraft `.jar` files, Minecraft installations, user avatars, `.blend` source projects, caches, logs, account credentials and private development files are excluded. The Minecraft JAR is supplied separately through CurseForge.
