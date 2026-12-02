# Security policy

## Intended use

PhiSiFi is an offensive-security **lab tool**. It deauthenticates a target access point and runs a
captive portal on an Evil-Twin AP to capture and verify WiFi passwords. Running it against networks
you do not own or have written permission to test is illegal in most jurisdictions. The licence
grants no permission to use it that way, and the maintainers accept no liability for misuse.

## Reporting a vulnerability

Open a private security advisory through GitHub
(*Security → Advisories → Report a vulnerability*) rather than a public issue, and include the
firmware version (`PHISIFI_VERSION`), the board/core you built for, and a reproduction.

Please do not publish proof-of-concept code before a fix is available.

## Supported versions

Only the current release series receives fixes. This firmware is not a supported product; see the
README for the operational caveats.

## Known limitations (by design, not vulnerabilities)

- **Plaintext HTTP.** The captive portal and admin panel run over HTTP on an access point the
  victims are already on. Digest authentication keeps the admin password off the wire, but a client
  on the same AP can still observe and replay traffic. Treat the device as lab equipment and change
  the default credentials before use.
- **Open Evil-Twin AP by design.** `/admin` is reachable from that open AP; only the credentials
  protect it.
- **Global login lockout.** Five failed admin logins lock the interface for a minute. An attacker on
  the open AP can therefore also lock the operator out; this is accepted in exchange for
  brute-force protection.
- **RAM-only capture log.** Captured passwords are never written to flash, so they are lost on
  reboot unless copied from the admin panel or the serial console.
- **Per-boot CSRF token.** An admin tab left open across a reboot posts a stale token and gets
  `403`; reload the page.
- **No remote attestation or firmware signing.** Flash whatever you built yourself.

## Secrets in the repository

No credentials are committed. The default AP and admin credentials (`WiPhi_34732` / `d347h320`) are
compile-time defaults intended to be replaced with `PHISIFI_AP_SSID`, `PHISIFI_AP_PASSWORD`,
`PHISIFI_ADMIN_USER` and `PHISIFI_ADMIN_PASSWORD` before any real use.
