# LV2 plugins: downloads

Builds of Mirabilis, Filigree, Loom and Easy Spin for MOD devices (Dwarf, Duo, Duo X),
MOD Desktop, Zynthian and desktop LV2 hosts.

**Download page: https://audiofab.github.io/lv2-plugins/** · or browse the
[releases](https://github.com/audiofab/lv2-plugins/releases) directly.

**Install on a MOD unit from the browser: https://audiofab.github.io/lv2-plugins/deploy/**
(Chrome or Edge 142+, unit connected over USB, no reboot needed).

Each archive holds one plugin folder (`Name.lv2`). Extract it and copy that folder:

| Where | Copy the folder into |
|---|---|
| MOD Dwarf / Duo / Duo X | `/root/.lv2/` on the unit, e.g. `scp -O -r Name.lv2 root@192.168.51.1:/root/.lv2/` (password `mod`), then reboot the unit |
| MOD Desktop | `Documents/MOD Desktop/lv2/` |
| Zynthian / Linux | `~/.lv2/` |
| Windows hosts | `%APPDATA%\LV2\` |

The `.tar.gz` archives (all but Windows) have the same layout; it is the format the
MOD units' own installer uses.

## How this repository is fed

It holds binaries only. Each plugin's private repository builds every platform in
GitHub Actions and, when a `v<version>` tag is pushed there, creates a release here
tagged `<plugin>-v<version>`. That release event rebuilds the page
(`.github/workflows/site.yml` → `tools/build_site.py`). A release event runs on its
tag, which the Pages environment won't deploy from, so it re-runs the workflow on
`main` rather than deploying itself.

## The browser installer (`site/deploy.html`)

The build copies each plugin's newest MOD archives into the site (release downloads
carry no CORS headers, so the page can't fetch them from GitHub) and takes each
face screenshot from its archive. The page sends the archive, base64-encoded, to the
unit's own installer, `POST http://192.168.51.1/sdk/install`.

- The page is https and the unit is plain http on the local network. Chrome and Edge
  allow that once the user grants "local network access" to the site; Firefox and
  Safari block it as mixed content. Serving the page over http instead would not
  help: Chrome denies local network access to insecure pages.
- The unit sends CORS headers only to plain-http pages and mod.audio, so the page
  can't read its reply. It knows the unit received and processed the package, not
  whether it accepted it, and says so.
- The unit refuses to replace a plugin that is on the loaded pedalboard.

Publishing uses a GitHub App installed on this repository only, so the credential
the plugin repositories hold cannot write anywhere else.
