# Changelog

All notable changes to this fork of [PhiSiFi](https://github.com/p3tr0s/PhiSiFi) are recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.0] - 2026-12-02

Hardening and usability pass over the original firmware. The attacks themselves are unchanged: the
device still deauthenticates a target AP and runs a captive portal on an Evil-Twin AP, verifying
captured passwords against the real network.

### Added

- **Captured attempts log.** Every password the portal receives is kept (uptime, SSID, password,
  result) instead of only the last successful one. `PHISIFI_MAX_ATTEMPTS` slots (32 by default),
  oldest dropped first, identical submissions refreshed in place. Clearable from the admin panel
  without a reboot.
- **Real verification state machine** (`Idle → Preparing → InProgress → Success/Failed`) with
  timeouts in both directions, so the device can no longer hang on a result page nobody opens.
- **Success page.** The original firmware sent no HTTP response at all when a password was correct.
- **`/result` waiting page** and a **"verification did not finish"** page, so an unreachable target
  is no longer reported as a wrong password.
- **HTTP Digest authentication** for the admin interface (replacing no authentication at all) plus a
  login lockout (`PHISIFI_AUTH_MAX_FAILURES`, `PHISIFI_AUTH_LOCKOUT_MS`, `429` + `Retry-After`).
- **Per-boot CSRF tokens** on every admin action.
- **Refresh scan** action; automatic scans now only run while idle.
- **Confirmation pages** for Evil-Twin start/stop, scan start, and refused deauth actions.
- **Stale-target handling:** selections are reconciled by BSSID after every scan and deauth stops if
  the AP disappears.
- Security headers on every response (`Cache-Control: no-store`, `X-Frame-Options`,
  `X-Content-Type-Options`, `Referrer-Policy`) and `autocomplete`/`autocapitalize`/`spellcheck`
  suppression on the victim password field.
- `PHISIFI_VERSION` banner on serial and in the admin panel.
- Host unit tests (`make test`), `cppcheck` target (`make lint`), GitHub Actions CI (host tests,
  static analysis, multi-board compile, `PHISIFI_DEBUG` compile, best-effort deauther-core compile).
- `docs/ui-preview.html`: every screen side by side, before and after, generated from the firmware's
  own templates by `tools/gen_ui_preview.py`.

### Changed

- Deauthing is an operator choice stored separately from verification: an attempt pauses
  transmissions but never rewrites the setting.
- Verification waits for an in-flight scan to finish instead of calling `WiFi.scanDelete()` and
  hoping the scan stops.
- Password submissions are limited to one every `PHISIFI_VERIFY_MIN_INTERVAL_MS` (3 s).
- Static pages, the admin template and the CSS live in flash (`PROGMEM`); responses are pre-sized.
- Promiscuous mode is off by default (`PHISIFI_ENABLE_PROMISCUOUS`) and verbose serial output is
  behind `PHISIFI_DEBUG`.
- Admin panel markup is valid and escaped; the version is shown in the footer.
- README documents every macro, the verification states, the capture log and the remaining risks.

### Fixed

- Wrong-password and verifying pages were not valid HTML (missing `DOCTYPE`/`charset`, invented
  `<wrong>` element, unclosed tags).
- Admin rows were emitted with an unclosed `<td>` and the SSID/captured password were injected
  unescaped.
- `String` over-reservation and duplicated page literals caused avoidable heap churn.
- The documented `16`-network limit is now `PHISIFI_MAX_NETWORKS`.
- The device no longer stays associated with the target network after a verification attempt
  (`WiFi.disconnect()` on AP restore).

### Security

- Wi-Fi credential persistence stays disabled; captured secrets live in RAM only and are wiped by
  the Clear action or a reboot. Attempts are never written to flash.
- Digest auth keeps the admin password (and its base64 encoding) off the wire; the remaining
  plaintext-HTTP risk on the open AP is documented in the README.

## Original project

`2086256` — last upstream commit of the base firmware that this fork starts from
(p3tr0s/PhiSiFi). See the [UI preview](docs/ui-preview.html) for a screen-by-screen comparison.

[1.1.0]: https://github.com/Rezayavarzade123/PhiSiFi-vibecodingimprovment/compare/20862560ed76fbe2556b1132f99553c953ea6b38...HEAD
