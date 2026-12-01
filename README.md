# PhoneBox Discord Volume

A [PhoneBox](https://github.com/ersinkoc/phonebox) widget that shows **everyone in your current Discord voice
channel** on your phone and lets you change **how loud each of them is for you**: −10 %, +10 % or mute,
per person. It changes the same per-user volume as right-clicking someone in Discord.

```
┌──────────────────────────────────────────┐
│ 🎮 Hang                        3 others   │
├──────────────────────────────────────────┤
│ (A)  Anna                    [−][+][🔇]   │
│      ██████████│                          │
│      100%                                 │
│ (T)  Tom                     [−][+][🔇]   │
│      ███████████████│                     │
│      150%                                 │
│ (B)  Bence                   [−][+][🔈]   │
│      muted for you                        │
└──────────────────────────────────────────┘
```

- Volumes are Discord's own scale: **0–200 %, 100 % = normal**. The line in the middle of the bar marks 100 %.
- Muting someone here mutes them **only for you**, as in Discord's own menu.
- The list follows the channel you are in, and it updates within about 2 seconds when people join or leave.
- You are not in the list: Discord cannot change your own volume.

---

## How it works

```
 Phone (PhoneBox app)                          Windows PC
 ┌──────────────────────┐  tap "+"  ┌──────────────────────────────────────────────┐
 │ widget.html          │ ────────▶ │ PhoneBox agent runs shortcut dvol-1-up        │
 │ (Custom HTML widget) │           │   → dvol.pyw 1 up                             │
 │                      │           │   → discord_volume.pyw (127.0.0.1:8772)        │
 │                      │           │   → Discord app, local RPC pipe:              │
 │                      │           │     SET_USER_VOICE_SETTINGS {user, volume}    │
 │                      │  push     │                                              │
 │  list of people  ◀────────────── │ every 2 s: GET_SELECTED_VOICE_CHANNEL         │
 └──────────────────────┘           │ → PhoneBox push "discord-volume"              │
                                    └──────────────────────────────────────────────┘
```

- `discord_volume.pyw` is a small background program. It connects to the **Discord desktop app** through Discord's
  local RPC pipe (`\\.\pipe\discord-ipc-N`). It doesn't use a bot, and the Discord servers never see a separate login.
- It uses **the Discord developer application you already set up for PhoneBox**. It reads that application's
  client ID and secret from PhoneBox's settings while it runs, and never copies them.
- **Each button is its own PhoneBox shortcut** (`dvol-<person>-<down|up|mute>`, 24 in total for 8 people). Some PhoneBox
  phone-app versions drop the number a widget sends with a shortcut, so a slider would not work everywhere. Separate
  shortcuts always do.

---

## Requirements

| What | Notes |
|---|---|
| Windows 10 / 11 | The Discord pipe and the autostart are Windows-specific |
| [PhoneBox](https://github.com/ersinkoc/phonebox) | The agent on the PC and the app on the phone, paired |
| PhoneBox's **Discord integration** set up | See step 1 below; you need it working before installing this |
| Discord **desktop app**, running and signed in | Not the browser version |
| Python 3.10 or newer | From python.org or `winget install Python.Python.3.13` |

No extra Python packages are needed: it uses only the standard library.

---

## Installation

### 1. Set up PhoneBox's Discord connection (skip it if PhoneBox's Discord widget already works)

Follow PhoneBox's guide ([docs/DISCORD.md](https://github.com/ersinkoc/phonebox/blob/main/docs/DISCORD.md)). In short:

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) → **New Application** (e.g.
   "PhoneBox") → **Create**.
2. **OAuth2 → Redirects**: add `http://127.0.0.1` (it must be the **first** redirect) → **Save Changes**.
3. Copy the **Client ID**. Click **Reset Secret** and copy the **Client Secret**.
4. **App Testers**: add your own Discord account. Discord only lets an unverified application's owner and testers use it.
5. In PhoneBox's settings on the PC (`http://127.0.0.1:8765` → **Discord**): paste the client ID and secret, turn
   **Connect to the Discord app** on, and **Save**. Then approve PhoneBox in the Discord app when it asks.

### 2. Download this repository

```powershell
git clone https://github.com/vkaresz6/Phonebox-Discord-Volume.git
cd Phonebox-Discord-Volume
```

…or **Code → Download ZIP** and extract it. Put it somewhere permanent, e.g. `Documents\Phonebox-Discord-Volume`:
PhoneBox's shortcuts point at this folder.

### 3. Run the installer

```powershell
python install.py
```

It prints what it does:

```
Backup: C:\Users\you\AppData\Roaming\PhoneBox\config.json.before-dvol-20261201-203000
Added page 'Discord volume'.
Pinned the Shortcuts deck on page 'Shortcuts' to its 22 current shortcuts.
Shortcuts dvol-0-down … dvol-7-mute are in PhoneBox.
Starts at login: C:\Users\you\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\PhoneBox Discord Volume.lnk
```

What it changes:
- **PhoneBox settings:** a new page **"Discord volume"** 🎧 with the widget, and 24 shortcuts named `dvol-*`.
  A backup is saved first (`config.json.before-dvol-<time>`).
- **Your Shortcuts deck:** a deck set to show *all* shortcuts would suddenly get 24 new keys. So the installer pins
  it to the shortcuts it shows today, and it looks exactly as before. A shortcut you add later then has to be ticked
  in the deck's settings to appear.
- **Autostart:** a shortcut in your Windows Startup folder starts `discord_volume.pyw` at login, and the
  installer also starts it now.

### 4. Approve it in Discord (once)

Within a few seconds the **Discord app shows an "Authorize" request** for your PhoneBox application. It asks for:
`rpc`, `rpc.voice.read` (to see who is in your channel and how loud they are for you) and `rpc.voice.write` (to change
it). Click **Authorize**. The widget says *"Approve the request in the Discord app on your PC"* until you do.

The login is saved in `discord-volume-token.json` in this folder and renewed automatically, so you won't be asked
again.

### 5. Use it

Open the **Discord volume** page on the phone (the PhoneBox app may need a pull-to-refresh or a restart to show the new page).
Join a voice channel in Discord: the people in it appear in the widget, with these buttons:

| Button | Does |
|---|---|
| **−** | 10 % quieter (down to 0 %) |
| **+** | 10 % louder (up to 200 %) |
| **🔇 / 🔈** | Mute / unmute this person for you |

The widget shows the change at once, and the PC confirms it within about 2 seconds.

---

## What the widget says

| Message | Meaning / what to do |
|---|---|
| *Waiting for the PC…* | The program is not running. Start it: double-click `discord_volume.pyw`, or log out and back in |
| *Connecting to Discord…* | It's starting |
| *Approve the request in the Discord app on your PC* | Click **Authorize** in Discord (step 4) |
| *Discord is not running on the PC* | Start the Discord desktop app; it reconnects within 15 seconds |
| *You are not in a voice channel* | Join one |
| *Could not connect to Discord* + a reason | See Troubleshooting |

---

## Settings

At the top of `discord_volume.pyw`:

| Setting | Default | Meaning |
|---|---|---|
| `STEP` | `10` | Percentage points per **−**/**+** tap |
| `SLOTS` | `8` | How many people get buttons (each needs 3 shortcuts). Run `install.py` again after changing it |
| `CONTROL_PORT` | `8772` | Local port that `dvol.pyw` uses to hand over the button presses (also change it in `dvol.pyw`) |

After editing, restart it: run `python uninstall.py` and then `python install.py`, or end `pythonw.exe` (the one running
`discord_volume.pyw`) in Task Manager and double-click `discord_volume.pyw`.

---

## Troubleshooting

All runs and errors are logged to `discord-volume.log` in this folder.

| Problem | Fix |
|---|---|
| `install.py`: *PhoneBox's Discord connection is not set up* | Do step 1; PhoneBox's own Discord widget must work first |
| No "Authorize" request appears | Check the log. If Discord is minimized to the tray, open its window. If you clicked **Cancel**, the program asks again after 15 seconds |
| *Missing "redirect_uri"* in the log | Add `http://127.0.0.1` as the **first** redirect under OAuth2 → Redirects in the Developer Portal |
| *invalid_client* / login refused | The client secret in PhoneBox's settings is outdated (it changes on every **Reset Secret**). Paste the new one into PhoneBox |
| Discord refuses the login | Add your Discord account under **App Testers** in the Developer Portal |
| Buttons do nothing | Is `discord_volume.pyw` running? (`http://127.0.0.1:8772` in a browser on the PC shows its state.) Close and reopen the PhoneBox app so it learns the new shortcuts |
| Someone has no buttons | Only the first 8 people get buttons (`SLOTS`) |

---

## Uninstall

```powershell
python uninstall.py
```

It stops the program, removes the page, the widget and the `dvol-*` shortcuts from PhoneBox (a backup is saved
first), deletes the autostart entry and the saved Discord login. To revoke the access in Discord too: **User Settings →
Authorized Apps** → your PhoneBox application → **Deauthorize**.

---

## Files

| File | Purpose |
|---|---|
| `discord_volume.pyw` | The background program: Discord RPC, pushes the list, applies the button presses |
| `dvol.pyw` | Run by each `dvol-*` shortcut; hands the press over (and starts the program if needed) |
| `widget.html` | The PhoneBox Custom HTML widget (`install.py` copies it into PhoneBox's settings) |
| `install.py` / `uninstall.py` | Setup and removal |

## Privacy and security

- Everything stays on your PC and phone, apart from Discord's own login service (`discord.com/api/oauth2/token`), which
  is used once at approval and when the login is renewed.
- The client secret is only read from PhoneBox's settings; it's never copied or logged. The Discord login is kept in
  `discord-volume-token.json` (ignored by git).
- The control port (8772) listens on `127.0.0.1` only, and it can only change volume and mute for people in your
  current channel.
