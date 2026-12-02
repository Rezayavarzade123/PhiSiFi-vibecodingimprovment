#!/usr/bin/env python3
"""Regenerate docs/ui-preview.html.

The preview is built from the firmware's own page templates: the "before"
column comes from the page literals of the base commit and the "after" column
from the current sketch, so the document cannot drift away from the code.

Usage:
    python3 tools/gen_ui_preview.py

Set PHISIFI_BEFORE_REF to compare against a different baseline commit.
"""
import html
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BEFORE_REF = os.environ.get("PHISIFI_BEFORE_REF",
                            "20862560ed76fbe2556b1132f99553c953ea6b38")
AFTER_SRC = os.path.join(ROOT, "ESP8266_PhiSiFi.ino")
OUT = os.path.join(ROOT, "docs", "ui-preview.html")


def firmware_version():
    """Read PHISIFI_VERSION from the sketch so the preview never goes stale."""
    try:
        with open(AFTER_SRC, encoding="utf-8") as handle:
            match = re.search(r'#define\s+PHISIFI_VERSION\s+"([^"]+)"', handle.read())
    except OSError:
        return "dev"
    return match.group(1) if match else "dev"

ESC = {"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}


def unescape_c(s):
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s):
            out.append(ESC.get(s[i + 1], s[i + 1]))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def literals(text):
    return [unescape_c(m) for m in re.findall(r'"((?:[^"\\]|\\.)*)"', text)]


def strings_until_semicolon(src, start):
    """Collect C string literals from start until the first ';' that is not
    inside a literal."""
    out = []
    i = start
    n = len(src)
    while i < n:
        c = src[i]
        if c == '"':
            j = i + 1
            buf = []
            while j < n and src[j] != '"':
                if src[j] == chr(92):
                    buf.append(src[j:j + 2])
                    j += 2
                    continue
                buf.append(src[j])
                j += 1
            out.append(unescape_c("".join(buf)))
            i = j + 1
            continue
        if c == ';':
            break
        i += 1
    return out


def define_value(src, name):
    m = re.search(r'#define ' + name + r' (.*)\n', src)
    return literals(m.group(1))[0]



def block(src, start_marker, end_marker=None, occurrence=0):
    idx = -1
    for _ in range(occurrence + 1):
        idx = src.index(start_marker, idx + 1)
    start = idx + len(start_marker)
    if end_marker is None:
        end = src.index(";", start)
    else:
        end = src.index(end_marker, start)
    return src[start:end]


try:
    before = subprocess.check_output(
        ["git", "-C", ROOT, "show", BEFORE_REF + ":ESP8266_PhiSiFi.ino"],
        stderr=subprocess.PIPE, universal_newlines=True)
except (OSError, subprocess.CalledProcessError) as error:
    sys.stderr.write("Cannot read %s:ESP8266_PhiSiFi.ino from git: %s\n"
                     % (BEFORE_REF, error))
    raise SystemExit(1)
after = open(AFTER_SRC).read()

# ---------------------------------------------------------------- before bits
CSS_BEFORE = "".join(strings_until_semicolon(
    before, before.index("String CSS = ") + len("String CSS = ")))
TMPL_BEFORE = "".join(strings_until_semicolon(
    before, before.index("String _tempHTML = ") + len("String _tempHTML = ")))
FOOTER_BEFORE = "".join(literals(block(before, "String footer() {", "}\n\nString index()")))
INDEX_BEFORE = literals(block(before, "String index() {", "\n}"))
WRONG_BEFORE = [x for x in literals(block(before, "void handleResult()", "\n}"))
                if x.startswith("<html><head>")][0]
VERIFYING_BEFORE = [x for x in literals(block(before, "void handleIndex()", "\n}\n\nvoid handleAdmin"))
                   if x.startswith("<!DOCTYPE html>")][0]

SUB_BEFORE = define_value(before, "SUBTITLE")
TITLE_BEFORE = define_value(before, "TITLE")
BODY_BEFORE = define_value(before, "BODY")

# ----------------------------------------------------------------- after bits
def progmem(name):
    marker = "static const char %s[] PROGMEM =" % name
    return "".join(strings_until_semicolon(after, after.index(marker) + len(marker)))


CSS_AFTER = progmem("PAGE_CSS")
TMPL_AFTER = progmem("ADMIN_TEMPLATE")
PAGE_WRONG = progmem("PAGE_WRONG_PASSWORD")
PAGE_UNREACH = progmem("PAGE_UNREACHABLE")
PAGE_VERIFYING = progmem("PAGE_VERIFYING")
PAGE_STILL = progmem("PAGE_STILL_VERIFYING")
PAGE_LOCKED = progmem("PAGE_AUTH_LOCKED")
FOOTER_AFTER = "".join(literals(block(after, "String footer() {", "}\n\nString index()")))
INDEX_AFTER = literals(block(after, "String index() {", "\n}\n\nvoid sendTransitionPage"))
SUCCESS_AFTER = "".join(literals(block(after, "const String page = header(\"Verification successful\")",
                                      ";"))).strip()
SUB_AFTER = define_value(after, "SUBTITLE")
TITLE_AFTER = define_value(after, "TITLE")
BODY_AFTER = define_value(after, "BODY")

# ---------------------------------------------------------------- sample data
SELECTED_SSID = "FRITZ!Box 7590 QX"
SELECTED_BSSID = "38:2c:4a:1f:88:20"
NETWORKS = [
    (SELECTED_SSID, SELECTED_BSSID, 6),
    ("Vodafone-4F2A", "9c:3d:cf:4f:2a:11", 1),
    ("NETGEAR-Guest", "a0:40:a0:9c:21:7e", 11),
    ("TP-Link_9C21", "5c:e9:31:9c:21:44", 6),
    ("WLAN-Gast", "b0:be:76:11:03:9f", 11),
]
CAPTURED = ("Successfully got password for: " + SELECTED_SSID +
            " Password: sommer2024!")
CSRF = "9f3a1c7d5e60b2a4"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("'", "&#39;"))


def portal_header(css, subtitle, title, ssid):
    a = ssid
    return ("<!DOCTYPE html><html>"
            "<head><title><center>" + a + " :: " + title + "</center></title>"
            "<meta name=viewport content=\"width=device-width,initial-scale=1\">"
            "<style>" + css + "</style>"
            "<meta charset=\"UTF-8\"></head>"
            "<body><nav><b>" + a + "</b> " + subtitle +
            "</nav><div><h1>" + title + "</h1></div><div>")


# ------------------------------------------------------------------- screens
def portal_index(before=True):
    if before:
        body = INDEX_BEFORE[0] + BODY_BEFORE + "".join(INDEX_BEFORE[1:])
        return (portal_header(CSS_BEFORE, SUB_BEFORE, TITLE_BEFORE, SELECTED_SSID) +
                body + FOOTER_BEFORE)
    body = INDEX_AFTER[0] + BODY_AFTER + "".join(INDEX_AFTER[1:])
    return (portal_header(CSS_AFTER, SUB_AFTER, TITLE_AFTER, SELECTED_SSID) +
            body + FOOTER_AFTER)


def row_before(ssid, bssid, ch, selected):
    # exact markup of the base version, including the unclosed <td> and the
    # unescaped SSID
    s = ("<tr><td>" + ssid + "</td><td>" + bssid + "</td><td>" + str(ch) +
         "<td><form method='post' action='/?ap=" + bssid + "'>")
    s += ("<button style='background-color: #90ee90;'>Selected</button></form></td></tr>"
          if selected else "<button>Select</button></form></td></tr>")
    return s


def row_after(ssid, bssid, ch, selected):
    s = ("<tr><td>" + esc(ssid) + "</td><td>" + esc(bssid) + "</td><td>" +
         str(ch) + "</td><td><form method='post' action='/?ap=" + esc(bssid) +
         "'><input type='hidden' name='csrf' value='" + CSRF + "'>")
    s += ("<button style='background-color: #90ee90;'>Selected</button></form></td></tr>"
          if selected else "<button>Select</button></form></td></tr>")
    return s


ATTEMPTS = [
    ("4m03s", SELECTED_SSID, "sommer2024!", "correct", True),
    ("3m11s", SELECTED_SSID, "1234", "invalid", False),
    ("2m04s", SELECTED_SSID, "sommer2023", "wrong", False),
]


def attempts_block():
    h = ("<h3>Captured attempts (" + str(len(ATTEMPTS)) + "/32, 1 correct)</h3>"
         "<table><tr><th>#</th><th>Uptime</th><th>SSID</th><th>Password</th>"
         "<th>Result</th></tr>")
    for i, (uptime, ssid, pw, label, ok) in enumerate(ATTEMPTS, start=1):
        h += ("<tr><td>" + str(i) + "</td><td>" + uptime + "</td><td>" +
              esc(ssid) + "</td><td><code>" + esc(pw) + "</code></td><td" +
              (" style='color:#0a0;font-weight:bold'" if ok else "") + ">" +
              label + "</td></tr>")
    h += ("</table><form method='post' action='/?clear=1'>"
          "<input type='hidden' name='csrf' value='" + CSRF + "'>"
          "<button>Clear captured passwords</button></form>")
    return h


def admin_page(version, deauthing, hotspot, captured, target_selected,
               scanning=False, stale=False, clear_button=False):
    if version == "before":
        h = TMPL_BEFORE
        for ssid, bssid, ch in NETWORKS:
            h += row_before(ssid, bssid, ch, ssid == SELECTED_SSID and target_selected)
        h = h.replace("{deauth_button}", "Stop deauthing" if deauthing else "Start deauthing")
        h = h.replace("{deauth}", "stop" if deauthing else "start")
        h = h.replace("{hotspot_button}", "Stop EvilTwin" if hotspot else "Start EvilTwin")
        h = h.replace("{hotspot}", "stop" if hotspot else "start")
        h = h.replace("{disabled}", "" if target_selected else " disabled")
        if captured:
            h += "</br><h3>" + CAPTURED + "</h3>"
        return h + "</table></div></body></html>"

    h = TMPL_AFTER.replace("{csrf}", CSRF)
    for ssid, bssid, ch in NETWORKS:
        h += row_after(ssid, bssid, ch, ssid == SELECTED_SSID and target_selected)
    h = h.replace("{deauth_button}", "Stop deauthing" if deauthing else "Start deauthing")
    h = h.replace("{deauth}", "stop" if deauthing else "start")
    h = h.replace("{hotspot_button}", "Stop EvilTwin" if hotspot else "Start EvilTwin")
    h = h.replace("{hotspot}", "stop" if hotspot else "start")
    h = h.replace("{disabled}", "" if target_selected else " disabled")
    h += "</table>"
    if scanning:
        h += "<p><i>Scanning for networks...</i></p>"
    elif deauthing or hotspot:
        h += ("<p><i>Background scans are paused during an attack; use Refresh "
              "scan if needed.</i></p>")
    if stale:
        h += ("<p style='color:#b00'>The selected network is not in the latest "
              "scan. Refresh the scan and select it again.</p>")
    if captured:
        h += attempts_block()
    return (h + "<p style='color:#777;font-size:12px'>PhiSiFi " + firmware_version() + "</p>"
            "</div></body></html>")


def transition_after(title, message):
    return (portal_header(CSS_AFTER, SUB_AFTER, title, SELECTED_SSID) +
            "<div><p>" + message + "</p></div>" + FOOTER_AFTER)


TWIN_START = transition_after(
    "Starting Evil Twin",
    "Reconnect to the open AP named <b>" + SELECTED_SSID + "</b>, then open "
    "<a href='http://192.168.4.1/admin'>http://192.168.4.1/admin</a>.")
TWIN_STOP = transition_after(
    "Evil Twin stopped",
    "Reconnect to <b>WiPhi_34732</b>, then open "
    "<a href='http://192.168.4.1/admin'>http://192.168.4.1/admin</a>.")
SCAN_START = transition_after(
    "Scan",
    "Scanning for nearby networks. Returning to the admin panel in a few "
    "seconds.<br><br><a href='/admin'>Open the admin panel</a>")
SCAN_BLOCKED = transition_after(
    "Scan",
    "A password verification is in progress. Finish it before refreshing the "
    "scan.<br><br><a href='/admin'>Back to the admin panel</a>")
DEAUTH_NO_TARGET = transition_after(
    "Deauthing",
    "Select a target network first. <a href='/admin'>Back to the admin panel</a>")
DEAUTH_STALE = transition_after(
    "Deauthing",
    "The selected network is not in the latest scan. Refresh the scan and "
    "select it again. <a href='/admin'>Back to the admin panel</a>")

SCREENS = []


def add(num, title, badge, desc, before_html, after_html, before_notes,
        after_notes, width=380, height=560):
    SCREENS.append(dict(num=num, title=title, badge=badge, desc=desc,
                        before=before_html, after=after_html,
                        before_notes=before_notes, after_notes=after_notes,
                        width=width, height=height))


# 1 -------------------------------------------------------------------------
add(1, "Captive portal / phishing page <code>/</code>", "CHANGED",
    "What the victim sees on the open Evil-Twin AP. The look is deliberately "
    "unchanged; the markup around the password field is not.",
    portal_index(True), portal_index(False),
    ["<code>minlength='8'</code> only — the field accepts more than 63 "
     "characters and the firmware never validates the length",
     "No <code>autocomplete</code>/<code>autocapitalize</code>/"
     "<code>spellcheck</code> hints, so phones offer to remember and "
     "auto-capitalise the router password",
     "Document ends at <code>&lt;/div&gt;</code> — <code>&lt;/body&gt;"
     "&lt;/html&gt;</code> are never sent, and a stray <code>&lt;/ol&gt;</code> "
     "sits before the form"],
    ["<code>minlength</code> + <code>maxlength='63'</code>, plus a server-side "
     "8–63 check that answers <code>400</code>",
     "<code>autocomplete='off' autocapitalize='off' spellcheck='false'</code>",
     "Well-formed document, <code>charset=UTF-8</code>, stray tag removed, "
     "<code>no-store</code>/<code>X-Frame-Options</code> headers"])

# 2 -------------------------------------------------------------------------
add(2, "Wrong password page <code>/result</code>", "CHANGED",
    "Shown when the captured password does not match the real network.",
    WRONG_BEFORE, PAGE_WRONG,
    ["No <code>&lt;!DOCTYPE&gt;</code>, no <code>charset</code>, unclosed tags",
     "Uses a made-up element <code>&lt;wrong&gt;</code> for the red cross",
     "Redirects to <code>/</code> after 4 s"],
    ["Same layout and 4 s redirect, but the cross is a styled "
     "<code>&lt;span&gt;</code> and the document is valid",
     "Reached through a real failure state — the timeout, "
     "<code>WL_NO_SSID_AVAIL</code> and <code>WL_CONNECT_FAILED</code> cases "
     "now show a different page instead of pretending the password was wrong"])

# 3 -------------------------------------------------------------------------
add(3, "Verifying page", "CHANGED",
    "Shown right after the victim submits a password.",
    VERIFYING_BEFORE, PAGE_VERIFYING,
    ["Redirects to <code>/result</code> only after 15 s — the same value as the "
     "verification timeout, so a slow attempt could already look finished",
     "No <code>&lt;head&gt;</code>, no <code>charset</code>, unclosed tags"],
    ["Redirects to <code>/result</code> after 3 s and the result page polls "
     "itself every 2 s, so a fast success is shown within seconds",
     "Valid document with <code>charset</code>"])

# 4 -------------------------------------------------------------------------
add(4, "<code>/result</code> while the attempt is still running", "NEW",
    "The page the victim polls until the association attempt resolves.",
    None, PAGE_STILL,
    ["Did not exist. The 15 s verifying page was the only wait screen, and any "
     "visit to <code>/result</code> in between showed \"Wrong Password\" "
     "because it only checked <code>WiFi.status()</code>"],
    ["Explicit waiting screen for the <code>preparing</code> and "
     "<code>in-progress</code> states, polling every 2 s"])

# 5 -------------------------------------------------------------------------
add(5, "Password verified — success page", "NEW",
    "The screen that confirms a captured password.",
    None,
    portal_header(CSS_AFTER, SUB_AFTER, "Verification successful", SELECTED_SSID) +
    "<div><h2>Password verified</h2><p>You can close this page.</p></div>" +
    FOOTER_AFTER,
    ["Did not exist. <code>handleResult()</code> had no <code>send()</code> on "
     "the success path at all: the ESP8266 tore down the AP and the victim's "
     "browser showed a network error / blank page"],
    ["A real response is sent first, then the AP is restored one second later",
     "The success state is transient: if nobody opens <code>/result</code>, the "
     "device restores the AP after <code>PHISIFI_VERIFY_RESULT_WAIT_MS</code> "
     "instead of hanging forever"])

# 6 -------------------------------------------------------------------------
add(6, "Admin panel — nothing selected", "CHANGED",
    "The operator view on the management AP.",
    admin_page("before", False, False, False, False),
    admin_page("after", False, False, False, False),
    ["<b>No authentication at all</b> — anyone on the open AP can open it",
     "No CSRF token, no scan button",
     "Rows are built with an unclosed <code>&lt;td&gt;</code> and the SSID is "
     "injected unescaped",
     "Both attack buttons are disabled until a target is selected"],
    ["HTTP <b>Digest</b> login (user <code>admin</code>) and a CSRF token in "
     "every form",
     "New <b>Refresh scan</b> button; the list is refreshed on demand instead "
     "of every 15 s",
     "Well-formed rows, escaped SSID/BSSID",
     "Same disabled-button behaviour"],
    width=440)

# 7 -------------------------------------------------------------------------
add(7, "Admin panel — deauth running", "CHANGED",
    "Same panel during an active deauthentication run.",
    admin_page("before", True, False, False, True),
    admin_page("after", True, False, False, True),
    ["Shows \"Stop deauthing\"",
     "A verification attempt during deauth silently changed "
     "<code>deauthing_active</code>, so the operator's choice could be lost"],
    ["Shows \"Stop deauthing\" and keeps it: verification pauses transmissions "
     "but never rewrites the operator's choice",
     "New note that background scans are paused during an attack",
     "New <b>Refresh scan</b> action for an explicit scan"])

# 8 -------------------------------------------------------------------------
add(8, "Admin panel — Evil Twin active", "CHANGED",
    "The panel while the twin AP is up (reached at "
    "<code>192.168.4.1/admin</code> from the twin).",
    admin_page("before", False, True, False, True),
    admin_page("after", False, True, False, True),
    ["Shows \"Stop EvilTwin\", again without authentication",
     "Stopping the twin produced no confirmation page — the AP simply vanished"],
    ["Same button, now behind the login",
     "Stopping the twin (or starting it) returns a transition page that tells "
     "the operator which AP to rejoin"])

# 9 -------------------------------------------------------------------------
add(9, "Admin panel — captured attempts", "CHANGED",
    "Everything the captive portal received, newest first. The single-result "
    "line became a bounded log.",
    admin_page("before", False, False, True, True),
    admin_page("after", False, False, True, True),
    ["Only the <b>last successful</b> password survived, as one raw "
     "<code>_correct</code> string: wrong and malformed attempts were "
     "discarded the moment they failed",
     "SSID and password were injected unescaped",
     "The secret could only be removed by a reboot",
     "A target that disappeared from later scans stayed selected and kept "
     "deauthing"],
    ["Every attempt is kept: <code>correct</code>, <code>wrong</code>, "
     "<code>invalid</code>, <code>skipped</code>, <code>unreachable</code>",
     "<code>PHISIFI_MAX_ATTEMPTS</code> slots (32 by default), oldest dropped "
     "first; repeating a password refreshes its row instead of filling the log",
     "Uptime column, escaped output, and a <b>Clear captured passwords</b> "
     "button (authenticated + CSRF)",
     "New warning when the selected AP vanished; deauth stops by itself"])

# 10 ------------------------------------------------------------------------
add(10, "Verification did not finish", "NEW",
    "Shown when the target could not be reached (no SSID, association "
    "rejected, or the scan never ended).",
    None, PAGE_UNREACH,
    ["Did not exist — every non-success was reported as \"Wrong Password\", so "
     "an unreachable AP looked like a wrong password forever"],
    ["Distinct page with its own 5 s redirect; the reason is also printed to "
     "serial"])

# 11 ------------------------------------------------------------------------
add(11, "Admin login lockout <code>429</code>", "NEW",
    "Returned after <code>PHISIFI_AUTH_MAX_FAILURES</code> failed logins.",
    None, PAGE_LOCKED,
    ["Did not exist — unlimited password guesses against an unauthenticated UI"],
    ["Locked for <code>PHISIFI_AUTH_LOCKOUT_MS</code> (60 s) and sent with a "
     "<code>Retry-After</code> header"])

# 12 ------------------------------------------------------------------------
add(12, "Scan started / scan blocked", "NEW",
    "Response of the new <b>Refresh scan</b> action.",
    None, SCAN_START,
    ["Did not exist — scans were automatic only, every 15 s, even during an "
     "attack, which dropped Evil-Twin clients"],
    ["Confirms the scan and returns to the panel after 4 s",
     "Refused with an explanation while a verification owns the radio "
     "(<a href='#s12b'>second variant</a>)"])

# 13 ------------------------------------------------------------------------
add(13, "Evil-Twin start / stop confirmation", "NEW",
    "The page shown while the AP is being switched.",
    None, TWIN_START,
    ["Did not exist. Starting the twin returned the admin page over a "
     "connection that was about to disappear, so browsers showed a timeout"],
    ["Sent and flushed before the radio switches, telling the operator exactly "
     "which AP to rejoin (<code>stop</code> shows the mirrored message)"])

# 14 ------------------------------------------------------------------------
add(14, "Deauth guard messages", "NEW",
    "Refusals for actions that used to fail silently.",
    None, DEAUTH_NO_TARGET,
    ["Starting deauth with no target, or against a target that disappeared, "
     "just started transmitting a deauth frame to 00:00:00:00:00:00"],
    ["Two explicit pages: \"Select a target network first\" and \"not in the "
     "latest scan\" (<a href='#s14b'>second variant</a>)"])


# ------------------------------------------------------------------ assembly
def frame(page, label, width, height, kind):
    if page is None:
        return ('<figure class="frame ' + kind + '"><figcaption>' + label +
                '</figcaption><div class="device ghost" style="width:' +
                str(width) + 'px;height:' + str(height) + 'px">' +
                '<span>Did not exist<br><small>see notes</small></span>'
                '</div></figure>')
    return ('<figure class="frame ' + kind + '"><figcaption>' + label +
            '</figcaption><div class="device" style="width:' + str(width) +
            'px;height:' + str(height) + 'px"><iframe sandbox="" srcdoc="' +
            html.escape(page, quote=True) + '"></iframe></div></figure>')


BADGE = {"NEW": "b-new", "CHANGED": "b-chg", "SAMESAME": "b-same"}

parts = []
parts.append("""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>PhiSiFi — UI preview (before / after)</title>
<style>
:root{--bg:#0f1216;--panel:#171b21;--panel2:#1d222a;--line:#2a313b;--ink:#e7ecf3;
--dim:#9aa6b5;--accent:#5ac8fa;--good:#4ade80;--warn:#fbbf24;--bad:#f87171;}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,
BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
a{color:var(--accent)}
code{font:13px/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
background:#0b0e12;border:1px solid var(--line);border-radius:5px;padding:1px 5px}
.hero{padding:44px 28px 26px;border-bottom:1px solid var(--line);
background:linear-gradient(160deg,#141a22,#0f1216 60%)}
.hero h1{margin:0 0 8px;font-size:30px;letter-spacing:-.5px}
.hero p{margin:0;color:var(--dim);max-width:820px}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}
.chip{font-size:12px;padding:5px 10px;border-radius:999px;border:1px solid var(--line);
background:var(--panel);color:var(--dim)}
.wrap{max-width:1180px;margin:0 auto;padding:0 28px 90px}
.toc{display:flex;flex-wrap:wrap;gap:8px;padding:22px 0 8px}
.toc a{font-size:13px;text-decoration:none;padding:6px 10px;border:1px solid var(--line);
border-radius:8px;background:var(--panel);color:var(--ink)}
.toc a:hover{border-color:var(--accent)}
h2{font-size:19px;margin:34px 0 6px}
table.sum{width:100%;border-collapse:collapse;margin-top:12px;font-size:14px}
table.sum th,table.sum td{border-bottom:1px solid var(--line);padding:9px 10px;text-align:left;
vertical-align:top}
table.sum th{color:var(--dim);font-weight:600;font-size:12px;text-transform:uppercase;
letter-spacing:.4px}
section.screen{border-top:1px solid var(--line);padding:26px 0 6px}
section.screen h3{margin:0 0 4px;font-size:17px;display:flex;gap:10px;align-items:center;
flex-wrap:wrap}
.desc{margin:0 0 16px;color:var(--dim);max-width:900px}
.badge{font-size:11px;letter-spacing:.6px;text-transform:uppercase;padding:3px 8px;
border-radius:999px;border:1px solid}
.b-new{color:#0b0e12;background:var(--good);border-color:var(--good)}
.b-chg{color:#0b0e12;background:var(--warn);border-color:var(--warn)}
.pair{display:flex;gap:28px;flex-wrap:wrap;align-items:flex-start}
.frame{margin:0}
figcaption{font-size:12px;text-transform:uppercase;letter-spacing:.7px;color:var(--dim);
margin-bottom:8px}
.frame.before figcaption{color:var(--bad)}
.frame.after figcaption{color:var(--good)}
.device{background:#fff;border:10px solid #0a0d11;border-radius:18px;overflow:hidden;
box-shadow:0 14px 34px rgba(0,0,0,.45);position:relative}
.device iframe{width:100%;height:100%;border:0;display:block;background:#fff}
.device.ghost{background:repeating-linear-gradient(45deg,#151920,#151920 10px,#191e26 10px,
#191e26 20px);border-style:dashed;border-color:#39414d;display:flex;align-items:center;
justify-content:center;color:#6b7788;font-size:13px;text-align:center}
.notes{list-style:none;padding:0;margin:12px 0 0;max-width:330px;font-size:13px}
.notes li{position:relative;padding-left:18px;margin-bottom:7px;color:#c3ccd8}
.notes li:before{content:"▸";position:absolute;left:0;color:var(--accent)}
.before .notes li:before,.before-notes li:before{content:"×";color:var(--bad)}
.after-notes li:before{color:var(--good)}
.variant{margin-top:16px;display:flex;gap:20px;flex-wrap:wrap}
.variant .frame figcaption{color:var(--dim)}
.headers{font:12.5px/1.5 ui-monospace,Menlo,Consolas,monospace;background:#0b0e12;
border:1px solid var(--line);border-radius:10px;padding:14px 16px;margin:12px 0 0;
white-space:pre-wrap;color:#c3ccd8;max-width:520px}
.headers b{color:var(--accent);font-weight:600}
.dialog{margin:0;background:#20242b;border:1px solid #3a4250;border-radius:12px;
width:330px;overflow:hidden;box-shadow:0 16px 30px rgba(0,0,0,.5);font-size:13px}
.dialog .bar{padding:8px 12px;background:#2a3038;color:#cfd7e2;font-size:12px}
.dialog .body{padding:14px 16px;display:grid;gap:9px;color:#dbe3ec}
.dialog .row{display:grid;grid-template-columns:86px 1fr;align-items:center;gap:10px}
.dialog input{background:#161a20;border:1px solid #3a4250;border-radius:5px;color:#9aa6b5;
padding:5px 7px;font-size:12px}
.dialog .btns{display:flex;justify-content:flex-end;gap:8px;padding-top:6px}
.dialog .btns span{border:1px solid #3a4250;border-radius:6px;padding:4px 12px;
background:#262c34}
.flow{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:14px 0 0}
.flow .step{border:1px solid var(--line);background:var(--panel);border-radius:10px;
padding:9px 12px;font-size:13px}
.flow .arrow{color:var(--dim)}
.flow .new{border-color:var(--good);box-shadow:inset 0 0 0 1px rgba(74,222,128,.25)}
.flow .gone{border-color:var(--bad);color:#8d97a5;text-decoration:line-through}
footer{border-top:1px solid var(--line);padding:26px 0;color:var(--dim);font-size:13px}
</style></head><body>""")

HERO_HTML = """
<div class="hero">
  <h1>PhiSiFi — every screen, before &amp; after</h1>
  <p>The “before” frames are rendered from the page templates of the
  original sketch (commit <code>2086256</code>). The “after” frames are
  rendered from the current working tree with the same sample scan data, the
  same selected network and the same captured password, so the only differences
  are the ones the firmware actually makes.</p>
  <div class="chips">
    <span class="chip">@N@ configuration screens</span>
    <span class="chip" style="color:var(--good);border-color:#2f5c40">@NEW@ new</span>
    <span class="chip" style="color:var(--warn);border-color:#5c4a2f">@CHG@ changed</span>
    <span class="chip">frames are the firmware's own HTML, scripts stripped</span>
  </div>
</div>
<div class="wrap">
<div class="toc">"""

parts.append(HERO_HTML
             .replace("@N@", str(len(SCREENS)))
             .replace("@NEW@", str(sum(1 for x in SCREENS if x["badge"] == "NEW")))
             .replace("@CHG@", str(sum(1 for x in SCREENS if x["badge"] == "CHANGED"))))

for s in SCREENS:
    parts.append('<a href="#s%d">%d \u00b7 %s</a>' % (s["num"], s["num"], s["title"]))
parts.append('<a href="#auth">15 \u00b7 Admin login prompt</a>')
parts.append('<a href="#http">16 \u00b7 Error responses</a>')

parts.append("""</div>

<h2>What was added to the UI</h2>
<table class="sum">
<tr><th>Screen / element</th><th>State</th><th>Why</th></tr>
<tr><td>Password verified (success page)</td><td>NEW</td>
<td>Before, the success path sent <b>no HTTP response at all</b> — the victim
saw a browser error while the AP disappeared.</td></tr>
<tr><td>/result “still verifying” page</td><td>NEW</td>
<td>Waiting for the association now has its own screen instead of falling
through to “Wrong Password”.</td></tr>
<tr><td>Verification did not finish</td><td>NEW</td>
<td>Unreachable APs are no longer reported as a wrong password.</td></tr>
<tr><td>Admin login dialog (Digest) + 429 lockout</td><td>NEW</td>
<td>The admin panel used to have no authentication whatsoever.</td></tr>
<tr><td>Refresh scan button</td><td>NEW</td>
<td>Scans are no longer fired every 15 s during an attack, so a manual refresh
replaces them.</td></tr>
<tr><td>Captured attempts table (32 slots, uptime + result)</td><td>NEW</td>
<td>Only the last successful password was kept; every wrong or malformed
attempt was thrown away.</td></tr>
<tr><td>Clear captured passwords button</td><td>NEW</td>
<td>Captured secrets could only be removed by a reboot.</td></tr>
<tr><td>Scan / Evil-Twin / deauth confirmation pages</td><td>NEW</td>
<td>AP switches and refused actions now explain what happened instead of
timing out.</td></tr>
<tr><td>Stale-target warning</td><td>NEW</td>
<td>Tells the operator why deauthing stopped by itself.</td></tr>
<tr><td>CSRF fields in every form</td><td>NEW</td>
<td>Admin actions were forgeable from any page on the open AP.</td></tr>
</table>

<h2>Captive-portal flow</h2>
<p class="desc">What the victim experiences, before and after.</p>

<p><b style="color:var(--bad)">Before</b></p>
<div class="flow">
  <span class="step">Open AP</span><span class="arrow">→</span>
  <span class="step">/ password form</span><span class="arrow">→</span>
  <span class="step">Verifying (15 s)</span><span class="arrow">→</span>
  <span class="step gone">/result: connection error</span><span class="arrow">→</span>
  <span class="step gone">wrong password shown for slow APs</span>
</div>

<p style="margin-top:20px"><b style="color:var(--good)">After</b></p>
<div class="flow">
  <span class="step">Open AP</span><span class="arrow">→</span>
  <span class="step">/ password form</span><span class="arrow">→</span>
  <span class="step">Verifying (3 s poll)</span><span class="arrow">→</span>
  <span class="step new">/result: still verifying</span><span class="arrow">→</span>
  <span class="step new">Password verified</span>
  <span class="arrow">/</span>
  <span class="step new">Wrong password</span>
  <span class="arrow">/</span>
  <span class="step new">did not finish</span>
</div>
""")

for s in SCREENS:
    parts.append('<section class="screen" id="s%d">' % s["num"])
    parts.append('<h3><span>%d. %s</span><span class="badge %s">%s</span></h3>' %
                 (s["num"], s["title"], BADGE[s["badge"]], s["badge"]))
    parts.append('<p class="desc">%s</p>' % s["desc"])
    parts.append('<div class="pair">')
    parts.append(frame(s["before"], "Before", s["width"], s["height"], "before"))
    parts.append(frame(s["after"], "After", s["width"], s["height"], "after"))
    parts.append('</div>')
    parts.append('<div class="pair" style="margin-top:14px">')
    parts.append('<ul class="notes before-notes">' +
                 "".join("<li>%s</li>" % n for n in s["before_notes"]) + '</ul>')
    parts.append('<ul class="notes after-notes" style="margin-left:0">' +
                 "".join("<li>%s</li>" % n for n in s["after_notes"]) + '</ul>')
    parts.append('</div>')
    if s["num"] == 12:
        parts.append('<div class="variant" id="s12b">' +
                     frame(SCAN_BLOCKED, "After — blocked during verification",
                           s["width"], s["height"], "after") + '</div>')
    if s["num"] == 13:
        parts.append('<div class="variant">' +
                     frame(TWIN_STOP, "After — stop confirmation", s["width"],
                           s["height"], "after") + '</div>')
    if s["num"] == 14:
        parts.append('<div class="variant" id="s14b">' +
                     frame(DEAUTH_STALE, "After — stale target", s["width"],
                           s["height"], "after") + '</div>')
    parts.append("</section>")

parts.append("""
<section class="screen" id="auth">
<h3><span>15. Admin authentication prompt</span>
<span class="badge b-chg">CHANGED</span></h3>
<p class="desc">The browser-owned login dialog cannot be embedded, so here are
its two states plus the exact response headers the device sends.</p>
<div class="pair">
  <div>
    <figure class="frame before"><figcaption>Before — no prompt at all</figcaption>
      <div class="device ghost" style="width:330px;height:150px">
        <span>No authentication<br><small>admin page opens directly</small></span>
      </div>
    </figure>
    <div class="headers">GET /admin → <b>200 OK</b>
&lt;html&gt;…admin panel…&lt;/html&gt;</div>
  </div>
  <div>
    <figure class="frame after"><figcaption>After — Digest challenge</figcaption>
      <div class="dialog">
        <div class="bar">192.168.4.1 — Sign in</div>
        <div class="body">
          <div style="color:#9aa6b5;font-size:12px">“PhiSiFi Admin” is
          requesting your username and password.</div>
          <div class="row"><span>Username</span><input value="admin" readonly></div>
          <div class="row"><span>Password</span><input value="•••••••••" readonly></div>
          <div class="btns"><span>Cancel</span><span>Sign in</span></div>
        </div>
      </div>
    </figure>
    <div class="headers">GET /admin → <b>401 Unauthorized</b>
WWW-Authenticate: <b>Digest</b> realm="PhiSiFi Admin",
  qop="auth", nonce="…", opaque="…"
Cache-Control: no-store, no-cache, must-revalidate, max-age=0
X-Frame-Options: DENY
Referrer-Policy: no-referrer</div>
    <ul class="notes" style="max-width:520px">
      <li>Only a hash travels; neither the password nor its base64 encoding</li>
      <li>Five bad attempts answer <code>429</code> with
      <code>Retry-After</code></li>
    </ul>
  </div>
</div>
</section>

<section class="screen" id="http">
<h3><span>16. Non-HTML responses</span>
<span class="badge b-chg">CHANGED</span></h3>
<p class="desc">Validation and refusal paths. The left column is what the
original firmware did in the same situation.</p>
<table class="sum">
<tr><th>Situation</th><th>Before</th><th>After</th></tr>
<tr><td>No target selected, password submitted</td>
<td>associates with an empty SSID, then “Wrong Password”</td>
<td><code>400 No target network selected.</code></td></tr>
<tr><td>Password shorter than 8 or longer than 63</td>
<td>passed straight to <code>WiFi.begin()</code></td>
<td><code>400 The WiFi password must be between 8 and 63 characters.</code></td></tr>
<tr><td>Admin form without a token</td>
<td>no token existed</td>
<td><code>403 Invalid or missing CSRF token. Reload the admin page.</code></td></tr>
<tr><td>Second password within 3 s</td>
<td>restarted the attempt immediately</td>
<td><code>429 Too many attempts, please wait a few seconds.</code></td></tr>
<tr><td>Sixth failed admin login</td>
<td>unlimited attempts</td>
<td><code>429</code> + locked page + <code>Retry-After</code></td></tr>
<tr><td>Unknown path</td>
<td>fell through to the admin/portal handler</td>
<td>same captive-portal fall-through, now with security headers</td></tr>
</table>
</section>

<footer>
  Generated from <code>git show HEAD:ESP8266_PhiSiFi.ino</code> and the current
  <code>ESP8266_PhiSiFi.ino</code>. Scripts inside the frames are stripped
  (the auto-redirect timers); every other byte is the firmware's own output.
</footer>
</div></body></html>""")

open(OUT, "w").write("".join(parts))
print("wrote", OUT, len("".join(parts)), "bytes")
print("screens:", len(SCREENS))
