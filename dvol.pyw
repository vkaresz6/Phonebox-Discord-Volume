"""Run by the PhoneBox shortcuts dvol-<slot>-<op>, e.g.  pythonw dvol.pyw 2 up
Hands the button press to discord_volume.pyw; starts it first if it is not running."""
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = f"http://127.0.0.1:8772/dvol?slot={int(sys.argv[1])}&op={sys.argv[2]}"


def send():
    urllib.request.urlopen(urllib.request.Request(URL, data=b"", method="POST"), timeout=5).read()


try:
    send()
except Exception:
    subprocess.Popen([str(Path(sys.executable).with_name("pythonw.exe")), str(HERE / "discord_volume.pyw")],
                     cwd=str(HERE), creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    for _ in range(30):
        time.sleep(1)
        try:
            send()
            break
        except Exception:
            pass
