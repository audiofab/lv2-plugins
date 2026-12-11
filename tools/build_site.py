"""Build the download page from this repository's GitHub Releases.

    gh api repos/OWNER/REPO/releases --paginate > releases.json
    python3 tools/build_site.py releases.json _site

Each plugin's CI publishes a release tagged <slug>-v<version> whose assets are
<Name>-<version>-<platform>.zip (and .tar.gz). This page lists the newest
release of every plugin, one row per platform, and links older versions.
It also builds deploy/, a page that installs a plugin straight onto a MOD unit
from the browser. For that it copies the newest MOD archives into the site
(release downloads carry no CORS headers, so the page cannot fetch them from
GitHub) and pulls each plugin's face screenshot out of its archive.
No third-party imports.
"""
import html
import json
import os
import posixpath
import re
import shutil
import struct
import sys
import tarfile
import urllib.request

PLUGINS = [
    ("mirabilis", "Mirabilis", "Bloom reverb",
     "A reverb that swells into a slow bloom before it decays, after the Alesis Midiverb II's Bloom programs. "
     "Long sizes, damping, chorusing, low cut, stereo width and an infinite freeze."),
    ("filigree", "Filigree", "Resonant ambience",
     "Stereo ambience from struck and resonating bodies: springs and plates, bells, bowls, chimes and cymbals, "
     "and a shimmer that blooms the harder you play."),
    ("loom", "Loom", "Polyphonic guitar synth",
     "A polyphonic synth from an ordinary guitar pickup: every note gets its own oscillator, filter and envelope. "
     "Raw waveform outputs, and MIDI out (notes or MPE) to play other synths."),
    ("easyspin", "Easy Spin", "FV-1 effects",
     "Runs any Spin Semiconductor FV-1 program as a realtime effect, with the Easy Spin effect library as presets."),
]

PLATFORMS = [  # (asset platform, label, note)
    ("moddwarf", "MOD Dwarf", ""),
    ("modduox", "MOD Duo X", ""),
    ("modduo", "MOD Duo", ""),
    ("mod-desktop-windows-x86_64", "MOD Desktop, Windows", ""),
    ("mod-desktop-linux-x86_64", "MOD Desktop, Linux", ""),
    ("windows-x86_64", "Windows x86_64", "desktop hosts"),
    ("linux-x86_64", "Linux x86_64", "desktop hosts"),
    ("zynthian-linux-arm64", "Zynthian / Linux ARM64", ""),
]

MOD_UNITS = ["moddwarf", "modduox", "modduo"]  # also the order tried for the face screenshot

ASSET = re.compile(r"^(?P<name>.+?)-(?P<ver>\d+\.\d+\.\d+)-(?P<plat>.+?)\.(?P<ext>zip|tar\.gz)$")


def vkey(v):
    return tuple(int(x) for x in v.split("."))


def size(n):
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, round(n / 1024))} KB"


def main(src, out):
    releases = [r for r in json.load(open(src, encoding="utf-8")) if not r.get("draft")]
    by_slug = {}
    for r in releases:
        m = re.match(r"^([a-z0-9]+)-v(\d+\.\d+\.\d+)$", r["tag_name"])
        if m:
            by_slug.setdefault(m.group(1), []).append((m.group(2), r))

    latest = []  # (slug, name, kind, blurb, ver, release, files, older releases)
    for slug, name, kind, blurb in PLUGINS:
        rel = sorted(by_slug.get(slug, []), key=lambda x: vkey(x[0]), reverse=True)
        if not rel:
            continue
        ver, r = rel[0]
        files = {}
        for a in r["assets"]:
            m = ASSET.match(a["name"])
            if m:
                files.setdefault(m.group("plat"), {})[m.group("ext")] = a
        latest.append((slug, name, kind, blurb, ver, r, files, rel[1:8]))

    os.makedirs(out, exist_ok=True)
    faces = build_deploy(latest, out)

    windows_note = {"mirabilis", "filigree", "loom"}  # one Windows build serves desktop hosts and MOD Desktop
    cards = []
    for slug, name, kind, blurb, ver, r, files, older_rel in latest:
        rows = []
        for plat, label, note in PLATFORMS:
            if plat not in files:
                continue
            if plat == "windows-x86_64" and slug in windows_note:
                note = "desktop hosts and MOD Desktop"
            f = files[plat]
            links = " ".join(
                f'<a href="{html.escape(f[e]["browser_download_url"])}">.{e}</a> <span class="sz">{size(f[e]["size"])}</span>'
                for e in ("zip", "tar.gz") if e in f)
            note_html = f' <span class="note">{note}</span>' if note else ""
            rows.append(f"<tr><th scope=\"row\">{label}{note_html}</th><td>{links}</td></tr>")
        older = ", ".join(f'<a href="{html.escape(o["html_url"])}">{v}</a>' for v, o in older_rel)
        older_html = f'<p class="older">Earlier: {older}</p>' if older else ""
        date = r.get("published_at", "")[:10]
        face_html = ""
        if slug in faces:
            src_, w, h = faces[slug]
            face_html = (f'<a class="face" href="deploy/#p-{slug}" title="Install {name} on a MOD unit">'
                         f'<img src="{src_}" width="{w}" height="{h}" alt="{name} pedal face" loading="lazy"></a>')
        deploy_html = (f'<a class="go" href="deploy/#p-{slug}">Install on a MOD unit from the browser &rarr;</a>'
                       if slug in faces else "")
        cards.append(f"""<section class="card{' has-face' if face_html else ''}" id="{slug}">
  {face_html}
  <div class="body">
  <div class="head"><h2>{name}</h2><span class="ver">{ver}</span></div>
  <div class="kind">{kind}</div>
  <p class="blurb">{html.escape(blurb)}</p>
  <table>{''.join(rows)}</table>
  <p class="date">Released {date}. {deploy_html}</p>{older_html}
  </div>
</section>""")

    body = "\n".join(cards) or '<p class="blurb">Nothing published yet.</p>'
    page = TEMPLATE.replace("@CARDS@", body)
    open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(page)
    open(os.path.join(out, ".nojekyll"), "w").close()
    fonts = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "fonts")
    os.makedirs(os.path.join(out, "fonts"), exist_ok=True)
    for f in os.listdir(fonts):
        shutil.copy(os.path.join(fonts, f), os.path.join(out, "fonts", f))
    print(f"wrote {out}/index.html with {len(cards)} plugins")


def download(url, dest):
    req = urllib.request.Request(url, headers={"User-Agent": "lv2-plugins-site-build"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as fh:
        shutil.copyfileobj(r, fh)


def face_from_tar(path):
    """The bundle's modgui screenshot, read by member name (nothing is extracted)."""
    with tarfile.open(path, "r:gz") as t:
        names = t.getnames()
        shot = None
        for n in names:
            if n.endswith(".ttl"):
                text = t.extractfile(n).read().decode("utf-8", "replace")
                m = re.search(r"modgui:screenshot\s*<([^>]+)>", text)
                if m:
                    shot = posixpath.normpath(posixpath.join(posixpath.dirname(n), m.group(1)))
                    break
        if shot not in names:
            shot = next((n for n in names if re.search(r"/modgui/screenshot[^/]*\.png$", n)), None)
        return t.extractfile(shot).read() if shot else None


def png_size(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    return 340, 600


def build_deploy(latest, out):
    """Copy the MOD archives in, write img/<slug>.png faces and deploy/index.html.
    Returns {slug: (site-relative image path, width, height)} for the main page."""
    root = os.path.join(out, "deploy")
    os.makedirs(os.path.join(root, "pkg"), exist_ok=True)
    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    plugins, faces = [], {}
    for slug, name, kind, _blurb, ver, _r, files, _older in latest:
        pkgs = {}
        for unit in MOD_UNITS:
            a = files.get(unit, {}).get("tar.gz")
            if a:
                download(a["browser_download_url"], os.path.join(root, "pkg", a["name"]))
                pkgs[unit] = {"file": a["name"], "size": a["size"]}
        if not pkgs:
            continue
        entry = {"slug": slug, "name": name, "kind": kind, "ver": ver, "pkgs": pkgs}
        for unit in MOD_UNITS:
            face = unit in pkgs and face_from_tar(os.path.join(root, "pkg", pkgs[unit]["file"]))
            if face:
                open(os.path.join(out, "img", f"{slug}.png"), "wb").write(face)
                w, h = png_size(face)
                faces[slug] = (f"img/{slug}.png", w, h)
                entry.update(img=f"../img/{slug}.png", w=w, h=h)
                break
        plugins.append(entry)
    tpl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "site", "deploy.html")
    manifest = json.dumps({"plugins": plugins}, separators=(",", ":")).replace("</", "<\\/")
    page = open(tpl, encoding="utf-8").read().replace("@MANIFEST@", manifest)
    open(os.path.join(root, "index.html"), "w", encoding="utf-8").write(page)
    print(f"wrote {root}/index.html with {len(plugins)} plugins")
    return faces


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LV2 plugins: downloads</title>
<style>
@font-face { font-family: Fraunces; src: url(fonts/Fraunces-Wordmark.ttf); font-weight: 500; }
@font-face { font-family: "IBM Plex Sans Condensed"; src: url(fonts/IBMPlexSansCondensed-Medium.ttf); font-weight: 400 500; }
@font-face { font-family: "IBM Plex Sans Condensed"; src: url(fonts/IBMPlexSansCondensed-SemiBold.ttf); font-weight: 600; }
:root { --ink:#1f1b16; --muted:#4b443a; --line:#c9bea6; --face:#f3ede1; --ground:#e7dfcf; }
* { box-sizing: border-box; }
body { margin:0; background:var(--ground); color:var(--ink); font:15px/1.55 "IBM Plex Sans Condensed","Arial Narrow",system-ui,sans-serif; }
main { max-width: 980px; margin: 0 auto; padding: 48px 20px 64px; }
h1 { font: 500 40px/1.1 Fraunces, Georgia, serif; margin: 0 0 8px; }
.lede { color: var(--muted); max-width: 640px; margin: 0 0 32px; }
.grid { display:grid; grid-template-columns: 1fr; gap: 22px; }
.card { background: var(--face); border:1px solid var(--line); border-radius: 8px; padding: 22px 26px; }
.card.has-face { display:grid; grid-template-columns: 196px 1fr; gap: 30px; align-items: start; }
.face { display:block; padding: 4px 0 8px; }
.face img { display:block; width:100%; height:auto; filter: drop-shadow(0 10px 10px rgba(40,30,15,.28)); transition: transform .18s ease; }
.face:hover img { transform: translateY(-3px); }
a.go { font-size: 13px; margin-left: 6px; }
.head { display:flex; align-items:baseline; justify-content:space-between; gap:12px; }
h2 { font: 500 28px/1.1 Fraunces, Georgia, serif; margin:0; }
.ver { font-weight:600; color:var(--muted); }
.kind { font-weight:600; font-size:12px; letter-spacing:2px; text-transform:uppercase; color:#6e3d8f; margin-top:2px; }
#filigree .kind { color:#1e6b66; } #loom .kind { color:#a33c17; } #easyspin .kind { color:#4b443a; }
.blurb { color: var(--muted); margin: 10px 0 14px; }
table { width:100%; border-collapse: collapse; }
th, td { text-align:left; padding: 6px 0; border-top: 1px solid var(--line); vertical-align: baseline; }
th { font-weight:600; padding-right: 12px; }
td { white-space: nowrap; text-align: right; }
.note, .sz, .date, .older { color: var(--muted); font-size: 13px; font-weight: 400; }
a { color: #1e5c8a; font-weight: 600; } a:hover { color: #123d5e; }
td a { margin-left: 10px; }
.date { margin: 12px 0 0; } .older { margin: 2px 0 0; }
.install { margin-top: 40px; background: var(--face); border:1px solid var(--line); border-radius: 8px; padding: 20px 22px; }
.install h2 { font-size: 24px; margin-bottom: 8px; }
.install dt { font-weight: 600; margin-top: 12px; }
.install dd { margin: 2px 0 0; color: var(--muted); }
code { font: 13px/1.4 ui-monospace, Consolas, monospace; background: #faf6ee; border: 1px solid var(--line); border-radius: 4px; padding: 1px 5px; }
@media (max-width: 640px) { .card.has-face { grid-template-columns: 1fr; } .face { width: 180px; margin: 0 auto; } td { white-space: normal; } }
</style>
</head>
<body>
<main>
<h1>LV2 plugins</h1>
<p class="lede">Builds for MOD devices, MOD Desktop, Zynthian and desktop LV2 hosts.
Every archive holds one plugin folder (<code>Name.lv2</code>): extract it, then copy that folder.</p>
<p class="lede"><a href="deploy/">Install on a MOD unit straight from the browser</a>: connect it over USB, pick a plugin, and it is ready to use, no reboot.</p>
<div class="grid">
@CARDS@
</div>
<section class="install" id="install">
<h2>Installing</h2>
<dl>
<dt>MOD Dwarf, Duo, Duo X</dt>
<dd>The quickest way is the <a href="deploy/">browser installer</a> (Chrome or Edge). To do it by hand instead,
download the archive for your unit and extract it. With the unit connected over USB, copy the folder
(password <code>mod</code>), then reboot the unit:<br>
<code>scp -O -r Name.lv2 root@192.168.51.1:/root/.lv2/</code><br>
Remove an older copy first (<code>ssh root@192.168.51.1 rm -rf /root/.lv2/Name.lv2</code>) so no stale files remain.
The <code>-O</code> matters: the unit's SSH server does not speak the SFTP protocol newer scp uses by default.</dd>
<dt>MOD Desktop</dt>
<dd>Copy the folder into <code>Documents/MOD Desktop/lv2/</code> and restart MOD Desktop.</dd>
<dt>Zynthian / Linux ARM64</dt>
<dd>Copy the folder into <code>~/.lv2/</code> on the device.</dd>
<dt>Linux and Windows desktop hosts</dt>
<dd>Copy the folder into <code>~/.lv2/</code> (Linux) or <code>%APPDATA%\\LV2\\</code> (Windows), then rescan plugins in your host.</dd>
</dl>
</section>
</main>
</body>
</html>
"""

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
