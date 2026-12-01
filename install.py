"""Installs PhoneBox Discord Volume. Safe to run again (it updates in place).

  1. checks that PhoneBox and its Discord application are set up
  2. adds the page "Discord volume" with the widget (or updates the widget wherever you moved it)
  3. creates the 24 dvol-* shortcuts the widget's buttons use
  4. pins Shortcuts decks that show "all" shortcuts to what they show now, so the dvol-* keys do not crowd them
  5. starts discord_volume.pyw at login (Startup folder) and starts it now
A backup of PhoneBox's settings is saved first as config.json.before-dvol-<time>.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = Path(os.environ["APPDATA"]) / "PhoneBox" / "config.json"
PYW = Path(sys.executable).with_name("pythonw.exe")
STARTUP = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"
LINK = STARTUP / "PhoneBox Discord Volume.lnk"


def fail(msg):
    print("ERROR:", msg)
    sys.exit(1)


if sys.platform != "win32":
    fail("this works on Windows only (Discord's local pipe and the Startup folder)")
if not CONFIG.exists():
    fail(f"PhoneBox settings not found at {CONFIG}. Install the PhoneBox agent first.")
if not PYW.exists():
    fail(f"pythonw.exe not found next to {sys.executable}")

cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
d = cfg.get("discord") or {}
if not (d.get("enabled") and d.get("clientId") and d.get("clientSecret")):
    fail("PhoneBox's Discord connection is not set up. Follow PhoneBox's docs/DISCORD.md first "
         "(Discord application, client id + secret, redirect http://127.0.0.1, App Testers).")

backup = CONFIG.with_name(f"config.json.before-dvol-{time.strftime('%Y%m%d-%H%M%S')}")
shutil.copy2(CONFIG, backup)
print("Backup:", backup)

# 2. page + widget
html = (HERE / "widget.html").read_text(encoding="utf-8")
pages = cfg.setdefault("pages", [])
existing = [w for p in pages for w in p.get("widgets", [])
            if w.get("type") == "html" and "discord-volume" in (w.get("options") or {}).get("html", "")]
if existing:
    for w in existing:
        w["options"]["html"] = html
    print(f"Updated {len(existing)} existing widget(s) in place.")
else:
    pages.append({"id": "discord-volume", "title": "Discord volume", "icon": "🎧", "enabled": True, "idleSec": 0,
                  "widgets": [{"id": "discord-volume-html", "type": "html", "x": 0, "y": 0, "w": 12, "h": 6,
                               "options": {"html": html, "transparent": False}}]})
    print("Added page 'Discord volume'.")

# 4. keep "all shortcuts" decks as they are now
keep = [s["id"] for s in cfg.get("shortcuts", []) if not s.get("id", "").startswith("dvol-")]
for p in pages:
    for w in p.get("widgets", []):
        if w.get("type") == "shortcuts" and not (w.get("options") or {}).get("ids"):
            w.setdefault("options", {})["ids"] = keep
            print(f"Pinned the Shortcuts deck on page '{p.get('title')}' to its {len(keep)} current shortcuts.")

tmp = CONFIG.with_suffix(".json.tmp")
tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
os.replace(tmp, CONFIG)

# 3. shortcuts (the same code the program runs at every start)
sys.path.insert(0, str(HERE))
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("discord_volume", HERE / "discord_volume.pyw")
dv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dv)
dv.sync_shortcuts()
print("Shortcuts dvol-0-down … dvol-7-mute are in PhoneBox.")

# 5. autostart + start now
ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{LINK}');"
      f"$s.TargetPath='{PYW}';$s.Arguments='\"{HERE / 'discord_volume.pyw'}\"';$s.WorkingDirectory='{HERE}';"
      f"$s.Description='PhoneBox Discord Volume';$s.Save()")
subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
print("Starts at login:", LINK)
subprocess.Popen(["explorer.exe", str(LINK)])  # started by Explorer, so it keeps running after this window closes
try:
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8765/api/refresh", method="POST"), timeout=5).read()
except Exception:
    pass
print("\nDone. Open the 'Discord volume' page on the phone. The first time, click 'Authorize' in the Discord app.")
