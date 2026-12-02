# PhiSiFi

<p align="center">
<a href="https://github.com/p3tr0s/PhiSiFi/"><img title="Tool" src="https://img.shields.io/badge/Tool-PhiSiFi-green"></a>
<img title="Version" alt="Version" src="https://img.shields.io/badge/Version-1.1.1-green">
<img title="Support" alt="Support" src="https://img.shields.io/badge/Support-No-red">
<img title="Licence" alt="MIT" src="https://img.shields.io/badge/Licence-MIT-blue">
</p>
<p align="center">
<sub>Firmware <code>1.1.1</code> &middot; see <a href="CHANGELOG.md">CHANGELOG.md</a> for the full list of changes</sub>
</p>

## A franken baby of [M1z23R/ESP8266-EvilTwin](https://github.com/M1z23R/ESP8266-EvilTwin) and [adamff1/ESP8266-Captive-Portal](https://github.com/adamff1/ESP8266-Captive-Portal).

<img src="https://user-images.githubusercontent.com/32341044/202444452-3e7c9ab0-1643-4996-8319-18b8c25544fa.jpg"></img><br>

It uses an ESP8266 to attack a WiFi network using Deauther && || Evil-Twin AP method.

## Features

* Deauthentication of a target WiFi access point
* Evil-Twin AP to capture passwords with password verification against the original access point
* Both attacks can be enabled at the same time, subject to the single-radio limitations below
* Digest-authenticated admin interface with per-boot CSRF tokens, login throttling, and
  `no-store` security headers
* Automatic recovery from every verification outcome, so the device cannot get stuck on a
  result page nobody opens
* **Capture log:** every password the portal receives is kept (uptime, SSID, password, result), not
  just the last successful one, and the admin panel shows the whole list
* A screen-by-screen before/after reference in [`docs/ui-preview.html`](docs/ui-preview.html)

## Disclaimer

The source code given in this public repo is for educational use only and should only be used against your own networks and devices!<br>
Please check the legal regulations in your country before using it. You are responsible for obtaining explicit authorization before testing any network you do not own.

## Requirements

* An ESP8266 board with 4 MB of flash: a NodeMCU (ESP-12E), a Wemos D1 mini or a DSTIKE deauther all
  work. CI compiles the firmware for `esp8266:esp8266:nodemcuv2` and `esp8266:esp8266:generic`.
* ESP8266 core **3.0 or newer** (CI builds **3.1.2**). Core 2.x cannot compile this firmware: it has
  no Digest authentication, no `WL_WRONG_PASSWORD` status and no `ESP.random()`.
* A 2.4 GHz WiFi network **you own** to test with (the ESP8266 has no 5 GHz radio).
* Arduino IDE, and a serial monitor at **115200 baud** for the status output.

## Install using Arduino IDE

### NodeMCU / Wemos D1 mini (recommended)

1. Install the Arduino IDE.
2. `File` -> `Preferences` -> `Additional Boards Manager URLs`, add:
   `https://arduino.esp8266.com/stable/package_esp8266com_index.json`
3. `Tools` -> `Board` -> `Boards Manager`, install **esp8266** version **3.1.2**.
4. Download this repository and open `ESP8266_PhiSiFi.ino`.
5. Set these entries under `Tools`:

   | Menu | Value |
   | --- | --- |
   | Board | `NodeMCU 1.0 (ESP-12E Module)` |
   | CPU Frequency | `80 MHz` |
   | Flash Size | `4 MB (FS:none)` |
   | Upload Speed | `921600` (`115200` if the upload fails) |

6. Select the port under `Tools` -> `Port` and click **Upload**.
7. Open the serial monitor at **115200 baud**. After the reset you should see exactly one banner
   line, `PhiSiFi 1.1.1 - access point rescue firmware`, and nothing else while the device idles —
   the network list lives in the web UI, not on the serial port. Build with `PHISIFI_DEBUG=1` if you
   want the per-2-second link state and deauth summaries while testing.

For the record, the build CI produces puts **295 KB of code in flash** (`IROM 294896`, about 28% of
the 1 MB application slot) and uses **36 KB of the 80 KB RAM (45%)**, attempt log included. IRAM sits
at 91%, which is normal for this core — the Wi-Fi stack reserves most of it. Every build reprints
these figures as CI annotations, so you can check the headroom after changing `PHISIFI_MAX_NETWORKS`
or `PHISIFI_MAX_ATTEMPTS`.

### Using the Spacehuhn deauther board package

It is **not required**, and whether it works depends on how recent your copy is. The package is
versioned after ESP8266 core 2.7.5, and only builds that already carry the 3.x APIs (Digest
authentication, `ESP.random()`) can compile this firmware at all — and none of them have the
`WL_WRONG_PASSWORD` status. For such a build, put this line at the very top of
`ESP8266_PhiSiFi.ino`:

```cpp
#define PHISIFI_NO_WRONG_PASSWORD_STATUS 1
```

A wrong password is then classified when `PHISIFI_VERIFY_TIMEOUT_MS` expires (15 s) instead of
immediately. CI compiles this combination as a best-effort job.

If the build stops with any of these, your deauther copy predates the 3.x APIs:

```
'WL_WRONG_PASSWORD' was not declared in this scope
'class ESP8266WebServer' has no member named 'authenticate'
'class ESP8266WebServer' has no member named 'requestAuthentication'
'DIGEST_AUTH' was not declared in this scope
'class ESP8266WiFiClass' has no member named 'setAutoConnect'
'class EspClass' has no member named 'random'
```

Install the **official esp8266 package (3.1.2)**, select `NodeMCU 1.0 (ESP-12E Module)` from *that*
package and upload. Nothing is lost by dropping the deauther package: deauth injection goes through
`wifi_send_pkt_freedom()`, which the official core provides.

### First boot checklist

1. **Serial:** the single `PhiSiFi 1.1.1 - access point rescue firmware` line, then silence.
2. **Portal:** join `WiPhi_34732` (password `d347h320`) and open `http://192.168.4.1/`; the captive
   portal page appears.
3. **Admin:** open `http://192.168.4.1/admin` and log in as `admin` / `d347h320` (the browser shows a
   Digest dialog).
4. **Scan:** click **Refresh scan** and check that your own network is listed.
5. **Correct password:** select that network, submit its real password, and follow `/result`; the
   admin panel shows the attempt as `correct` and serial prints
   `Successfully got password for: SSID Password: ...`.
6. **Wrong password:** repeat with a wrong password; the attempt is logged as `wrong` (`unreachable`
   if the target is out of range or on 5 GHz).
7. **Clear:** **Clear captured passwords** empties the table without a reboot.

### If the upload or the first boot fails

| Symptom | Cause and fix |
| --- | --- |
| No port under `Tools` -> `Port` | Missing USB-serial driver. Most NodeMCUs use a **CH340** chip (some use CP2102); install that driver, then replug. On Linux add yourself to `dialout` and log in again. |
| `Failed to connect to ESP8266` / `espcomm_open failed` | Hold **FLASH** (GPIO0) while clicking Upload, or drop **Upload Speed** to `115200`. Some boards need a tap on **RST** instead. |
| Upload works, monitor shows garbage | Wrong baud rate — it must be `115200`. |
| No `WiPhi_34732` network appears | The board is browning out: use another USB port/cable without a hub, or power it from a proper 5 V supply. Also check the serial banner appeared at all. |
| Portal does not pop up automatically | Open `http://192.168.4.1/` manually. Captive-portal detection depends on the DNS server the firmware starts, and some phones need `http://` typed explicitly. |
| Admin login keeps re-prompting | Clear the saved credentials for `192.168.4.1` in the browser; the Digest realm is `PhiSiFi Admin`. |
| Compile errors about `WL_WRONG_PASSWORD`, `authenticate`, `requestAuthentication`, `DIGEST_AUTH`, `setAutoConnect` or `ESP.random` | Your core is an old 2.x, usually because a **deauther** board is selected in `Tools` -> `Board`. Install the official esp8266 3.1.2 package and select `NodeMCU 1.0 (ESP-12E Module)` from that package — see [Using the Spacehuhn deauther board package](#using-the-spacehuhn-deauther-board-package). |

Point 5 and 6 are the whole capture path, and they can be run against a phone hotspot you create —
no need to touch anyone else's network.

### Compile-time configuration

The defaults match the original firmware. Override them at the top of `ESP8266_PhiSiFi.ino` if needed:

| Macro | Default | Purpose |
| --- | --- | --- |
| `PHISIFI_VERSION` | `1.1.1` | Version shown on serial and in the admin panel |
| `PHISIFI_AP_SSID` | `WiPhi_34732` | Operator access-point name |
| `PHISIFI_AP_PASSWORD` | `d347h320` | Operator access-point password (minimum 8 characters) |
| `PHISIFI_ADMIN_USER` | `admin` | Admin web-interface username |
| `PHISIFI_ADMIN_PASSWORD` | `PHISIFI_AP_PASSWORD` | Admin web-interface password |
| `PHISIFI_AUTH_REALM` | `PhiSiFi Admin` | Digest-auth realm shown by the browser login dialog |
| `PHISIFI_MAX_NETWORKS` | `16` | Number of scan results kept in memory |
| `PHISIFI_MAX_ATTEMPTS` | `32` | Password attempts kept in the capture log (~104 bytes of RAM each) |
| `PHISIFI_SCAN_INTERVAL_MS` | `15000` | Delay between background network scans (idle only) |
| `PHISIFI_VERIFY_TIMEOUT_MS` | `15000` | Maximum time to wait for a password verification |
| `PHISIFI_VERIFY_SETTLE_MS` | `500` | Grace period before reading connection state, so stale pre-verification state is ignored |
| `PHISIFI_SCAN_WAIT_TIMEOUT_MS` | `10000` | How long a submitted password may wait for an in-flight scan |
| `PHISIFI_VERIFY_RESULT_WAIT_MS` | `60000` | How long an unread result stays available before the device recovers |
| `PHISIFI_VERIFY_MIN_INTERVAL_MS` | `3000` | Minimum delay between password submissions |
| `PHISIFI_AUTH_MAX_FAILURES` | `5` | Failed admin logins before a temporary lockout |
| `PHISIFI_AUTH_LOCKOUT_MS` | `60000` | Admin lockout duration |
| `PHISIFI_ENABLE_PROMISCUOUS` | `0` | Enables promiscuous mode; not needed for packet injection |
| `PHISIFI_DEBUG` | `0` | Verbose serial output (deauth packet summaries, per-2-second link state) |
| `PHISIFI_NO_WRONG_PASSWORD_STATUS` | `0` | Only for a 3.x-derived fork that dropped `WL_WRONG_PASSWORD`; a wrong password is then classified by the timeout instead of immediately |

Change the default AP/admin credentials before using the device outside an isolated lab.

## How to use

1. Connect to the AP named `WiPhi_34732` with password `d347h320` from your phone/PC.
2. Open `http://192.168.4.1/` and log in with username `admin` and password `d347h320`. The browser
   shows an HTTP **Digest** login dialog, so the password itself is never sent over the air.
3. Select the target AP you want to attack. The list is populated by a scan at boot and refreshed
   on demand with **Refresh scan**; it is not refreshed in the background while an attack runs.
4. Click **Start Deauthing** to start kicking devices off the selected network.
5. Click **Start Evil-Twin** and reconnect to the newly created open AP named after your target.
6. You can stop either attack from `http://192.168.4.1/admin` while connected to the Evil-Twin AP
   (the admin login is still required), or by resetting the ESP8266.
7. When a correct password is found, the result page confirms it and the AP is restarted with the
   default SSID `WiPhi_34732` / password `d347h320`. The success line is printed to serial:
   `Successfully got password for: TARGET_SSID Password: PASSWORD`
8. **Every attempt is kept**, not just the last successful one. The admin panel shows a
   *Captured attempts* table with the uptime, SSID, password and result of each submission
   (`correct`, `wrong`, `unreachable`, `invalid`, `skipped` or `pending`), newest first, plus a
   total and a count of correct passwords. The table holds `PHISIFI_MAX_ATTEMPTS` entries (32 by
   default); when it is full the oldest attempt is dropped, and submitting the same password again
   refreshes that row instead of consuming a second slot.
9. The log lives in RAM only. Powering down or hard-resetting clears it, and **Clear captured
   passwords** in the admin panel wipes it without a reboot. Wi-Fi credential persistence is
   explicitly disabled, so no submitted password is written to SDK flash.
10. Each resolved attempt is also printed to serial as
   `[attempt] TARGET_SSID / PASSWORD -> correct|wrong|unreachable`, which is the only unbounded
   record (the serial log, not the device).

### Verification states

Every attempt ends in a state that recovers by itself, so the device can never sit on a result page
forever:

| State | Meaning | Recovery |
| --- | --- | --- |
| `preparing` | A password arrived while a scan still owns the radio | starts as soon as the scan ends, or fails after `PHISIFI_SCAN_WAIT_TIMEOUT_MS` |
| `in-progress` | The station interface is associating with the target | resolves on success, failure, or `PHISIFI_VERIFY_TIMEOUT_MS` |
| `success` | Correct password captured | reading `/result` or `PHISIFI_VERIFY_RESULT_WAIT_MS` restores the default AP |
| `failed` | Wrong password or unreachable target | reading `/result` or `PHISIFI_VERIFY_RESULT_WAIT_MS` returns to idle |

Deauthing is an operator choice stored separately from the verification state: an attempt pauses
transmissions but never rewrites the setting, so a failed password resumes deauthing while a
successful one stops the attack.

## Limitations and safety notes

* The ESP8266 has one 2.4 GHz radio. Deauthentication changes the radio channel, so running deauth
  and the Evil-Twin AP at the same time works reliably only when the target and the Evil-Twin
  clients can share that channel.
* WPA3-only, enterprise, and management-frame-protected (802.11w/PMF) networks may not be vulnerable
  to deauthentication or may not accept the verification attempt.
* The Evil-Twin AP is open by design so victims can connect, and the admin interface is reachable
  from it. Digest authentication and CSRF tokens protect the login, but HTTP is still plaintext: a
  client on the same open AP can observe and potentially replay traffic, and it can learn the
  existence of the admin panel. Treat the device as lab equipment and change the default
  credentials.
* Failed admin logins are throttled globally (`PHISIFI_AUTH_MAX_FAILURES` failures lock the login
  for `PHISIFI_AUTH_LOCKOUT_MS`). An attacker on the open AP can therefore also lock the operator
  out for a minute at a time; wait for the lockout to expire instead of rebooting.
* The CSRF token is generated per boot. After a reboot, an admin tab that was already open posts a
  stale token and receives `403 Invalid or missing CSRF token`; reload the page to continue.
* Password verification pauses background scanning and deauthing until the result is known. A wrong
  password returns the victim to the captive portal and resumes the previous deauth state.
* Passwords are submitted at most once every `PHISIFI_VERIFY_MIN_INTERVAL_MS`; a victim that retries
  too quickly receives `429 Too many attempts`.
* The capture log is RAM-only and bounded by `PHISIFI_MAX_ATTEMPTS`. A reboot loses it, and attempts
  beyond the capacity drop the oldest row. It is never written to flash, so a captured password
  cannot be recovered from the device after a power cycle — copy it from the admin panel or the
  serial log.
* If the selected AP disappears from the latest scan, deauthing stops automatically and the admin
  panel asks you to refresh and reselect. The Evil-Twin AP is left untouched.
* Only test networks you own or have explicit written permission to assess.

## UI reference

[`docs/ui-preview.html`](docs/ui-preview.html) renders every screen of the firmware — the captive
portal, the verification pages, every admin-panel state, the auth prompt, the lockout and the new
confirmation pages — side by side before and after the hardening changes. It is a self-contained
document generated from the page templates of both versions; open it in a browser:

```sh
python3 -m http.server 8000 --directory docs   # then open http://localhost:8000/ui-preview.html
```

Regenerate it after changing a page template (the script reads the baseline from git, so it stays in
sync with the code):

```sh
python3 tools/gen_ui_preview.py
```

## Development

Host-side unit tests cover the pure helpers and the verification state machine:

* HTML escaping, BSSID formatting, password validation, and network-row rendering
* every `advanceVerify()` transition, including the timeout recoveries that keep the device from
  getting stuck
* the login/submission throttle, including its `millis()` wrap-around behaviour
* the capture log: ring-buffer eviction, de-duplication, result updates, field truncation, and the
  uptime formatter

They do not require an ESP8266 toolchain:

```sh
make test     # build and run the host tests
make lint     # optional cppcheck pass over the host-testable sources
make preview  # regenerate docs/ui-preview.html
make clean    # remove the test binary
```

CI (`.github/workflows/ci.yml`) runs the host tests, `cppcheck` on the host-testable sources,
and compiles the sketch for several ESP8266 targets, once with the default configuration and once
with `PHISIFI_DEBUG=1`. A compile against the Spacehuhn deauther board package runs as a
best-effort, non-blocking job; that core predates ESP8266 core 3.x, so the job builds a staged copy
with `PHISIFI_NO_WRONG_PASSWORD_STATUS=1`. Analyser findings and compiler errors are echoed as
workflow annotations, so a failed job is readable straight from the checks API.

### Repository layout

| Path | Contents |
| --- | --- |
| `ESP8266_PhiSiFi.ino` | Firmware: radio, captive portal, admin panel, verification state machine |
| `phisifi_core.h`, `phisifi_core.cpp` | Host-testable helpers: escaping, formatting, state reducer, throttle, capture log |
| `tests/test_phisifi_core.cpp` | Unit tests (`make test`) |
| `tools/gen_ui_preview.py` | Regenerates `docs/ui-preview.html` from the page templates |
| `docs/ui-preview.html` | Before/after UI reference |
| `.github/workflows/ci.yml` | CI: host tests, static analysis, ESP8266 compiles |
| `CHANGELOG.md`, `SECURITY.md`, `LICENSE` | Release, security and licence information |

## Troubleshooting

* If the admin page is empty at first, wait a few seconds for the initial scan and reload.
* If the attack does not work, follow Spacehuhn's explanation: <https://blog.spacehuhn.com/deauth-attack-not-working>.
* Verify you selected the correct target BSSID/channel and that your hardware supports packet injection with the deauther core.
* Serial output at 115200 baud reports successful and failed verifications, one
  `[attempt] SSID / PASSWORD -> result` line per resolved attempt, and the captured result.
  Verbose output (`GOOD`/`BAD` link state, deauth frame summaries, scan diagnostics) is disabled by
  default; build with `-DPHISIFI_DEBUG=1` to enable it.
* `403 Invalid or missing CSRF token` after a reboot means the tab is stale: reload the page.
* `429 Too many attempts` on the victim portal means the previous submission was less than
  `PHISIFI_VERIFY_MIN_INTERVAL_MS` ago; the portal returns to `/` on its own.
* If the admin login stops accepting credentials, check `PHISIFI_AUTH_LOCKOUT_MS`: the throttle
  unlocks on its own, no reboot needed.
* If the AP stays on the Evil-Twin SSID after a correct password, wait up to
  `PHISIFI_VERIFY_RESULT_WAIT_MS`; the device restores the default AP on its own even when nobody
  opens `/result`.

## Credits

* <https://github.com/SpacehuhnTech/esp8266_deauther>
* <https://github.com/M1z23R/ESP8266-EvilTwin>
* <https://github.com/adamff1/ESP8266-Captive-Portal>

## Security

See [SECURITY.md](SECURITY.md) for the intended-use policy, the reporting process, and the
limitations that are by design (plaintext HTTP on the open AP, global login lockout, RAM-only
capture log, per-boot CSRF token).

## License

This software is licensed under the [MIT License](LICENSE). Copyright (c) 2022-2023 p3tr0s
(original PhiSiFi) and the PhiSiFi contributors; see [LICENSE](LICENSE) for the upstream
attribution of the derived Evil-Twin and captive-portal code.

## Donation / Support / Appreciation

<a href="https://www.buymeacoffee.com/p3tr0s"><img src="https://static.vecteezy.com/system/resources/previews/025/222/157/original/shawarma-sandwich-isolated-on-transparent-background-png.png"></a>