# LV2 plugins: downloads

Builds of Mirabilis, Filigree, Loom and Easy Spin for MOD devices (Dwarf, Duo, Duo X),
MOD Desktop, Zynthian and desktop LV2 hosts.

**Download page: https://audiofab.github.io/lv2-plugins/** · or browse the
[releases](https://github.com/audiofab/lv2-plugins/releases) directly.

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
(`.github/workflows/site.yml` → `tools/build_site.py`).

Publishing uses a GitHub App installed on this repository only, so the credential
the plugin repositories hold cannot write anywhere else.
