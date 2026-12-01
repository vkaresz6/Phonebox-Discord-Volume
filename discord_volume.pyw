"""PhoneBox Discord Volume: per-participant volume of your current Discord voice channel, from the phone.

A small background program for Windows (started at login by install.py). It talks to the Discord desktop app over
Discord's local RPC pipe (\\\\.\\pipe\\discord-ipc-N), using the Discord developer application you already set up for
PhoneBox (its client id and secret are read from PhoneBox's settings while running; they are never copied). The first
time, Discord shows an "Authorize" request once; the login is then kept in discord-volume-token.json next to this file.

Every 2 s it reads the voice channel you are in (GET_SELECTED_VOICE_CHANNEL) and pushes it to PhoneBox as
"discord-volume":  {"status", "channel", "members": [{"slot", "id", "name", "volume", "muted"}], "at"}
which widget.html shows. The widget's buttons run the PhoneBox shortcuts dvol-<slot>-<down|up|mute>; each runs
dvol.pyw, which hands the press to this program (POST http://127.0.0.1:8772/dvol), and the volume is set with
SET_USER_VOICE_SETTINGS. Volumes are Discord's own: 0-200 %, 100 = normal. Log: discord-volume.log.
"""
import json
import logging
import os
import queue
import struct
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PB_CONFIG = Path(os.environ["APPDATA"]) / "PhoneBox" / "config.json"
TOKENS = HERE / "discord-volume-token.json"
PHONEBOX = "http://127.0.0.1:8765"
CONTROL_PORT = 8772
PUSH_KEY = "discord-volume"
REDIRECT = "http://127.0.0.1"          # the application's first registered redirect (as PhoneBox uses it)
SCOPES = ["rpc", "rpc.voice.read", "rpc.voice.write"]
SLOTS = 8                              # participants with buttons (each needs 3 PhoneBox shortcuts)
STEP = 10                              # percentage points per tap
OPS = ("down", "up", "mute")

if sys.stdout is None or sys.stderr is None:  # pythonw has no console
    _sink = open(HERE / "discord-volume.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _sink
    sys.stderr = sys.stderr or _sink
logging.basicConfig(filename=HERE / "discord-volume.log", level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("discord-volume")

ACTIONS = queue.Queue()                # (slot, op) from dvol.pyw
STATE = {"status": "starting", "channel": None, "members": []}


# ------------------------------------------------------------------ PhoneBox shortcuts (one per button)
def shortcuts():
    pyw = str(Path(sys.executable).with_name("pythonw.exe"))
    icons = {"down": "🔉", "up": "🔊", "mute": "🔇"}
    return [{"id": f"dvol-{s}-{op}", "label": f"Discord #{s + 1} {op}", "icon": icons[op], "color": "#5865f2",
             "cmd": pyw, "args": f'"{HERE / "dvol.pyw"}" {s} {op}', "cwd": str(HERE), "toggle": False}
            for s in range(SLOTS) for op in OPS]


def sync_shortcuts():
    """Keeps PhoneBox's dvol-* shortcuts exactly as needed; writes its settings only when something differs."""
    keys = ("id", "label", "icon", "cmd", "args", "cwd")
    cfg = json.loads(PB_CONFIG.read_text(encoding="utf-8"))
    ours = [s for s in cfg.get("shortcuts", []) if s.get("id", "").startswith("dvol-")]
    wanted = shortcuts()
    if [{k: s.get(k) for k in keys} for s in ours] == [{k: s.get(k) for k in keys} for s in wanted]:
        return False
    cfg["shortcuts"] = [s for s in cfg.get("shortcuts", []) if not s.get("id", "").startswith("dvol-")] + wanted
    tmp = PB_CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, PB_CONFIG)
    try:  # the phone reloads its settings and learns the shortcut ids
        urllib.request.urlopen(urllib.request.Request(f"{PHONEBOX}/api/refresh", method="POST"), timeout=5).read()
    except Exception:
        pass
    return True


# ------------------------------------------------------------------ Discord RPC over the local pipe
class Rpc:
    def __init__(self):
        self.io = None
        for i in range(10):
            try:
                self.io = open(rf"\\.\pipe\discord-ipc-{i}", "r+b", buffering=0)
                break
            except OSError:
                continue
        if self.io is None:
            raise ConnectionError("Discord is not running")

    def close(self):
        try:
            self.io.close()
        except Exception:
            pass

    def _write(self, op, body):
        data = json.dumps(body).encode("utf-8")
        self.io.write(struct.pack("<ii", op, len(data)) + data)

    def _read(self):
        op, n = struct.unpack("<ii", self._exact(8))
        body = json.loads(self._exact(n) or b"null") if n else None
        if op == 2:
            raise ConnectionError(f"Discord closed the connection: {body}")
        return op, body

    def _exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.io.read(n - len(buf))
            if not chunk:
                raise ConnectionError("Discord closed the connection")
            buf += chunk
        return buf

    def handshake(self, client_id):
        self._write(0, {"v": 1, "client_id": client_id})
        _, body = self._read()
        if not body or body.get("evt") != "READY":
            raise ConnectionError(f"unexpected handshake answer: {body}")

    def call(self, cmd, args=None):
        """One request; the answer is the frame with our nonce. This connection subscribes to no events, and a
        synchronous pipe handle cannot read and write at the same time, so everything runs on one thread."""
        nonce = str(uuid.uuid4())
        self._write(1, {"cmd": cmd, "args": args or {}, "nonce": nonce})
        while True:
            _, body = self._read()
            if body and body.get("nonce") == nonce:
                if body.get("evt") == "ERROR":
                    raise RuntimeError(f"{cmd}: {body.get('data', {}).get('message')}")
                return body.get("data")


# ------------------------------------------------------------------ login (the same flow PhoneBox uses)
def discord_app():
    d = json.loads(PB_CONFIG.read_text(encoding="utf-8")).get("discord") or {}
    if not d.get("clientId") or not d.get("clientSecret"):
        raise RuntimeError("PhoneBox has no Discord application set up (PhoneBox settings › Discord)")
    return d["clientId"], d["clientSecret"]


def _exchange(client_id, secret, form):
    form.update({"client_id": client_id, "client_secret": secret})
    req = urllib.request.Request("https://discord.com/api/oauth2/token", method="POST",
                                 data=urllib.parse.urlencode(form).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded",
                                          "User-Agent": "phonebox-discord-volume"})
    with urllib.request.urlopen(req, timeout=15) as r:
        j = json.loads(r.read().decode())
    t = {"client_id": client_id, "access": j["access_token"], "refresh": j.get("refresh_token", ""),
         "expires": int(time.time()) + int(j.get("expires_in", 3600)), "scope": j.get("scope", "")}
    TOKENS.write_text(json.dumps(t))
    return t


def _login(rpc, client_id, secret):
    t = None
    try:
        t = json.loads(TOKENS.read_text())
        if t.get("client_id") != client_id or not set(SCOPES) <= set(t.get("scope", "").split()):
            t = None
    except (OSError, ValueError):
        pass
    if t and t["expires"] < time.time() + 300:
        try:
            t = _exchange(client_id, secret, {"grant_type": "refresh_token", "refresh_token": t["refresh"]})
        except Exception as e:
            log.info("refresh failed (%s), asking again", e)
            t = None
    if t:
        try:
            return rpc.call("AUTHENTICATE", {"access_token": t["access"]})
        except RuntimeError as e:
            log.info("saved login refused (%s)", e)
    _set(status="authorize", channel=None, members=[])
    log.info("asking for approval in Discord")
    code = rpc.call("AUTHORIZE", {"client_id": client_id, "response_type": "code", "scopes": SCOPES})["code"]
    t = _exchange(client_id, secret, {"grant_type": "authorization_code", "code": code, "redirect_uri": REDIRECT})
    return rpc.call("AUTHENTICATE", {"access_token": t["access"]})


# ------------------------------------------------------------------ state for the widget
def _push():
    body = json.dumps({**STATE, "at": int(time.time() * 1000)}, ensure_ascii=False).encode("utf-8")
    try:
        urllib.request.urlopen(urllib.request.Request(f"{PHONEBOX}/api/push/{PUSH_KEY}", data=body, method="POST",
                                                      headers={"Content-Type": "application/json"}), timeout=5).read()
    except Exception as e:
        log.warning("push to PhoneBox failed: %s", e)


def _set(**kw):
    changed = any(STATE.get(k) != v for k, v in kw.items())
    STATE.update(kw)
    if changed:
        _push()


def _members(channel, me):
    """The others in the channel, in join order, with their volume as you hear them."""
    out = []
    for vs in (channel or {}).get("voice_states") or []:
        u = vs.get("user") or {}
        if u.get("id") == me:
            continue  # your own volume cannot be set
        out.append({"slot": len(out), "id": u.get("id"),
                    "name": vs.get("nick") or u.get("global_name") or u.get("username") or "?",
                    "volume": round(float(vs.get("volume", 100))), "muted": bool(vs.get("mute"))})
    return out


def _apply(rpc, slot, op):
    m = next((x for x in STATE["members"] if x["slot"] == slot), None)
    if not m:
        return
    if op == "mute":
        rpc.call("SET_USER_VOICE_SETTINGS", {"user_id": m["id"], "mute": not m["muted"]})
    else:
        vol = max(0, min(200, m["volume"] + (STEP if op == "up" else -STEP)))
        rpc.call("SET_USER_VOICE_SETTINGS", {"user_id": m["id"], "volume": vol})
    log.info("%s: %s", m["name"], op)


def discord_loop():
    try:
        if sync_shortcuts():
            log.info("PhoneBox shortcuts updated")
    except Exception as e:
        log.error("could not update PhoneBox shortcuts: %s", e)
    while True:
        rpc = None
        try:
            client_id, secret = discord_app()
            rpc = Rpc()
            rpc.handshake(client_id)
            me = ((_login(rpc, client_id, secret) or {}).get("user") or {}).get("id")
            log.info("connected to Discord")
            last_poll = 0.0
            while True:
                try:  # a button press is handled at once, then the list is read again
                    slot, op = ACTIONS.get(timeout=0.3)
                    _apply(rpc, slot, op)
                    last_poll = 0
                except queue.Empty:
                    pass
                if time.time() - last_poll >= 2:
                    last_poll = time.time()
                    ch = rpc.call("GET_SELECTED_VOICE_CHANNEL")
                    if ch:
                        _set(status="ok", channel=ch.get("name") or "Voice", members=_members(ch, me))
                    else:
                        _set(status="idle", channel=None, members=[])
        except Exception as e:
            msg = str(e)
            status = "no-discord" if "not running" in msg or "closed" in msg else "error"
            _set(status=status, error=msg[:160], channel=None, members=[])
            log.warning("%s", msg)
        finally:
            if rpc:
                rpc.close()
        time.sleep(15)


# ------------------------------------------------------------------ control port for dvol.pyw
class Control(BaseHTTPRequestHandler):
    def do_POST(self):
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
        if self.path.startswith("/dvol") and q.get("op") in OPS and q.get("slot", "").isdigit():
            ACTIONS.put((int(q["slot"]), q["op"]))
            self.send_response(202)
        else:
            self.send_response(400)
        self.end_headers()

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(STATE, ensure_ascii=False).encode("utf-8"))

    def log_message(self, *a):
        pass


def main():
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", CONTROL_PORT), Control)
    except OSError:
        log.info("already running")
        return
    log.info("started")
    threading.Thread(target=discord_loop, daemon=True).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
