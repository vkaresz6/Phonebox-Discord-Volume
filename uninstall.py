"""Removes PhoneBox Discord Volume: stops it, deletes its page, its dvol-* shortcuts, its autostart entry and its saved
Discord login. Shortcuts decks pinned by install.py keep their selection (remove it in the deck's settings if you
want "all shortcuts" again). A backup of PhoneBox's settings is saved first."""
import json
import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = Path(os.environ["APPDATA"]) / "PhoneBox" / "config.json"
LINK = Path(os.environ["APPDATA"]) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "PhoneBox Discord Volume.lnk"

ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*discord_volume.pyw*' } | "
      "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }")
subprocess.run(["powershell", "-NoProfile", "-Command", ps])
print("Stopped.")

if CONFIG.exists():
    shutil.copy2(CONFIG, CONFIG.with_name(f"config.json.before-dvol-uninstall-{time.strftime('%Y%m%d-%H%M%S')}"))
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    cfg["shortcuts"] = [s for s in cfg.get("shortcuts", []) if not s.get("id", "").startswith("dvol-")]
    for p in cfg.get("pages", []):
        p["widgets"] = [w for w in p.get("widgets", []) if not (w.get("type") == "html" and "discord-volume" in
                                                                  (w.get("options") or {}).get("html", ""))]
    cfg["pages"] = [p for p in cfg.get("pages", []) if not (p.get("id") == "discord-volume" and not p["widgets"])]
    tmp = CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, CONFIG)
    print("Removed the page, the widget and the dvol-* shortcuts from PhoneBox.")
    try:
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8765/api/refresh", method="POST"), timeout=5).read()
    except Exception:
        pass

for f in (LINK, HERE / "discord-volume-token.json"):
    try:
        f.unlink()
        print("Deleted", f)
    except FileNotFoundError:
        pass
print("Done. You can also remove this app's access in Discord: User Settings › Authorized Apps.")
