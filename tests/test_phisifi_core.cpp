#include <cstdlib>
#include <iostream>
#include <string>

#include "phisifi_core.h"

namespace {

int failures = 0;
int checks = 0;

void check(bool condition, const std::string &description) {
  ++checks;
  if (!condition) {
    ++failures;
    std::cerr << "FAIL: " << description << std::endl;
  }
}

void checkEqual(const std::string &actual,
                const std::string &expected,
                const std::string &description) {
  ++checks;
  if (actual != expected) {
    ++failures;
    std::cerr << "FAIL: " << description << "\n  expected: " << expected
              << "\n  actual:   " << actual << std::endl;
  }
}

bool contains(const std::string &haystack, const std::string &needle) {
  return haystack.find(needle) != std::string::npos;
}

void testHtmlEscape() {
  checkEqual(phisifi::htmlEscape(""), "", "empty string is unchanged");
  checkEqual(phisifi::htmlEscape("plain text 123"),
             "plain text 123",
             "plain text is unchanged");
  checkEqual(phisifi::htmlEscape("A&B <script> \"x\" 'y'"),
             "A&amp;B &lt;script&gt; &quot;x&quot; &#39;y&#39;",
             "HTML metacharacters are escaped");
  checkEqual(phisifi::htmlEscape("&amp;"),
             "&amp;amp;",
             "existing entities are escaped exactly once");
}

void testBytesToHexString() {
  const std::uint8_t bytes[] = {0x00, 0x0A, 0xFF, 0x10};
  checkEqual(phisifi::bytesToHexString(bytes, 4),
             "00:0a:ff:10",
             "bytes are zero-padded lowercase hex separated by colons");

  const std::uint8_t single[] = {0x05};
  checkEqual(phisifi::bytesToHexString(single, 1),
             "05",
             "single byte has no trailing colon");

  checkEqual(phisifi::bytesToHexString(NULL, 0),
             "",
             "null buffer with zero length is empty");
  checkEqual(phisifi::bytesToHexString(bytes, 0),
             "",
             "zero length is empty");
}

void testPasswordValidation() {
  check(!phisifi::isValidWpaPassword(std::string(7, 'a')),
        "7-character password is rejected");
  check(phisifi::isValidWpaPassword(std::string(8, 'a')),
        "8-character password is accepted");
  check(phisifi::isValidWpaPassword(std::string(63, 'a')),
        "63-character password is accepted");
  check(!phisifi::isValidWpaPassword(std::string(64, 'a')),
        "64-character password is rejected");
  check(!phisifi::isValidWpaPassword(""),
        "empty password is rejected");
}

void testVerifyStateMachine() {
  using phisifi::VerifyEvent;
  using phisifi::VerifyState;

  // Idle: submissions start either immediately or behind a running scan.
  check(phisifi::advanceVerify(VerifyState::Idle, VerifyEvent::Submit) ==
            VerifyState::InProgress,
        "submit while idle starts the attempt");
  check(phisifi::advanceVerify(VerifyState::Idle, VerifyEvent::SubmitWhileBusy) ==
            VerifyState::Preparing,
        "submit while scanning waits for the scan");
  check(phisifi::advanceVerify(VerifyState::Idle, VerifyEvent::Connected) ==
            VerifyState::Idle,
        "unsolicited connect event is ignored");

  // Preparing: only the scan finishing moves the attempt forward, and repeated
  // submissions must not restart it.
  check(phisifi::advanceVerify(VerifyState::Preparing, VerifyEvent::ScanFinished) ==
            VerifyState::InProgress,
        "scan completion starts the association");
  check(phisifi::advanceVerify(VerifyState::Preparing, VerifyEvent::SubmitWhileBusy) ==
            VerifyState::Preparing,
        "repeated submission keeps waiting");
  check(phisifi::advanceVerify(VerifyState::Preparing, VerifyEvent::TimedOut) ==
            VerifyState::Failed,
        "a stalled scan fails the attempt instead of hanging");

  // InProgress: success/failure/timeout transitions.
  check(phisifi::advanceVerify(VerifyState::InProgress, VerifyEvent::Connected) ==
            VerifyState::Success,
        "successful association is a success");
  check(phisifi::advanceVerify(VerifyState::InProgress, VerifyEvent::ConnectFailed) ==
            VerifyState::Failed,
        "failed association is a failure");
  check(phisifi::advanceVerify(VerifyState::InProgress, VerifyEvent::TimedOut) ==
            VerifyState::Failed,
        "verification timeout is a failure");
  check(phisifi::advanceVerify(VerifyState::InProgress, VerifyEvent::Submit) ==
            VerifyState::InProgress,
        "submission during verification is ignored");

  // Success: transient, so either reading the result or the deadline ends it.
  check(phisifi::advanceVerify(VerifyState::Success, VerifyEvent::ResultViewed) ==
            VerifyState::Idle,
        "reading the result ends the success state");
  check(phisifi::advanceVerify(VerifyState::Success, VerifyEvent::TimedOut) ==
            VerifyState::Idle,
        "an unread result cannot leave the device stuck");
  check(phisifi::advanceVerify(VerifyState::Success, VerifyEvent::ConnectFailed) ==
            VerifyState::Success,
        "unrelated events keep the success state");

  // Failed: same recovery rules.
  check(phisifi::advanceVerify(VerifyState::Failed, VerifyEvent::ResultViewed) ==
            VerifyState::Idle,
        "reading the failure ends it");
  check(phisifi::advanceVerify(VerifyState::Failed, VerifyEvent::TimedOut) ==
            VerifyState::Idle,
        "an unread failure cannot leave the device stuck");

  // Abandoned always returns to Idle.
  const VerifyState allStates[] = {VerifyState::Idle, VerifyState::Preparing,
                                   VerifyState::InProgress, VerifyState::Success,
                                   VerifyState::Failed};
  for (std::size_t i = 0; i < sizeof(allStates) / sizeof(allStates[0]); ++i) {
    check(phisifi::advanceVerify(allStates[i], VerifyEvent::Abandoned) ==
              VerifyState::Idle,
          "operator reset returns to idle");
  }

  check(phisifi::verifyPausesBackground(VerifyState::InProgress),
        "verification pauses background work");
  check(phisifi::verifyPausesBackground(VerifyState::Preparing),
        "waiting for a scan pauses background work");
  check(phisifi::verifyPausesBackground(VerifyState::Success),
        "a pending result pauses background work");
  check(!phisifi::verifyPausesBackground(VerifyState::Idle),
        "idle allows background work");
  check(!phisifi::verifyPausesBackground(VerifyState::Failed),
        "a failure allows background work");

  check(phisifi::verifyBlocksSubmissions(VerifyState::InProgress),
        "submissions are blocked during verification");
  check(!phisifi::verifyBlocksSubmissions(VerifyState::Failed),
        "submissions are allowed after a failure");

  check(std::string(phisifi::verifyStateName(VerifyState::Success)) == "success",
        "state names are stable for logging");
}

void testFailureThrottle() {
  phisifi::FailureThrottle throttle(3, 1000);
  check(!throttle.isLocked(0), "throttle starts unlocked");
  checkEqual(std::to_string(static_cast<int>(throttle.maxFailures())), "3",
             "max failures is reported");
  checkEqual(std::to_string(static_cast<int>(throttle.failureCount())), "0",
             "failure count starts at zero");

  throttle.recordFailure(10);
  throttle.recordFailure(20);
  check(!throttle.isLocked(30), "two of three failures do not lock");
  checkEqual(std::to_string(static_cast<int>(throttle.failureCount())), "2",
             "failures are counted");

  throttle.recordFailure(30);
  check(throttle.isLocked(31), "the third failure locks the throttle");
  checkEqual(std::to_string(static_cast<int>(throttle.failureCount())), "0",
             "the counter resets when the lock starts");
  check(throttle.lockoutRemainingMs(31) == 999, "remaining lock time is tracked");
  check(throttle.lockoutRemainingMs(1030) == 0, "expired locks report no time");

  // Failing again while locked must not extend the window.
  throttle.recordFailure(500);
  check(throttle.lockoutRemainingMs(500) == 530, "lock window is not extended");

  check(!throttle.isLocked(1030), "the throttle unlocks after the window");
  check(throttle.lockoutRemainingMs(1030) == 0, "unlocked throttle has no wait");

  throttle.recordFailure(1100);
  checkEqual(std::to_string(static_cast<int>(throttle.failureCount())), "1",
             "counting resumes after the lock");
  throttle.recordSuccess();
  checkEqual(std::to_string(static_cast<int>(throttle.failureCount())), "0",
             "a success clears the failure count");
  check(!throttle.isLocked(1101), "a success clears the lock");

  // Wrap-around safety: a lock that spans the millis() overflow stays locked
  // until the 32-bit difference says otherwise.
  phisifi::FailureThrottle wrapping(1, 1000);
  wrapping.recordFailure(0xFFFFFF00u);
  check(wrapping.isLocked(0xFFFFFF10u), "lock survives near overflow");
  check(!wrapping.isLocked(0x00000400u), "lock expires after overflow");

  phisifi::FailureThrottle zero(0, 100);
  zero.recordFailure(0);
  check(zero.isLocked(1), "a zero threshold is treated as one");
}


void testFormatUptime() {
  checkEqual(phisifi::formatUptime(0), "0s", "uptime 0 renders as 0s");
  checkEqual(phisifi::formatUptime(999), "0s", "sub-second uptime rounds down");
  checkEqual(phisifi::formatUptime(45000), "45s", "seconds only");
  checkEqual(phisifi::formatUptime(61000), "1m01s", "single-digit seconds are padded");
  checkEqual(phisifi::formatUptime(754000), "12m34s", "minutes and seconds");
  checkEqual(phisifi::formatUptime(3600000), "1h00m00s", "exact hour is padded");
  checkEqual(phisifi::formatUptime(3723000), "1h02m03s", "hours, minutes and seconds");
  checkEqual(phisifi::formatUptime(86400000UL), "24h00m00s", "more than a day keeps counting");
}

void testFormatUptimeBuffer() {
  char buffer[16];
  check(phisifi::formatUptime(3723000, buffer, sizeof(buffer)) == 8,
        "buffer variant reports its length");
  checkEqual(std::string(buffer), "1h02m03s", "buffer variant matches the string variant");

  char tiny[4];
  phisifi::formatUptime(3723000, tiny, sizeof(tiny));
  checkEqual(std::string(tiny), "1h0", "buffer variant truncates safely");

  check(phisifi::formatUptime(1000, NULL, 0) == 0, "a null buffer is ignored");
  check(phisifi::formatUptime(1000, buffer, 0) == 0, "a zero-size buffer is ignored");
}

void testAttemptResultLabels() {
  using phisifi::AttemptResult;
  checkEqual(phisifi::attemptResultLabel(AttemptResult::Pending), "pending",
             "pending label");
  checkEqual(phisifi::attemptResultLabel(AttemptResult::Success), "correct",
             "success label");
  checkEqual(phisifi::attemptResultLabel(AttemptResult::WrongPassword), "wrong",
             "wrong-password label");
  checkEqual(phisifi::attemptResultLabel(AttemptResult::Unreachable), "unreachable",
             "unreachable label");
  checkEqual(phisifi::attemptResultLabel(AttemptResult::Invalid), "invalid",
             "invalid label");
  checkEqual(phisifi::attemptResultLabel(AttemptResult::Skipped), "skipped",
             "skipped label");
}

void testAttemptLog() {
  using phisifi::AttemptResult;
  phisifi::AttemptLog<4> log;

  check(log.empty() && log.size() == 0, "log starts empty");
  check(log.capacity() == 4, "capacity is reported");

  log.record("HomeAP", "wrongpass1", AttemptResult::WrongPassword, 1000);
  log.record("HomeAP", "wrongpass2", AttemptResult::WrongPassword, 5000);
  log.record("HomeAP", "correct123", AttemptResult::Pending, 9000);

  check(log.size() == 3, "three attempts are stored");
  check(log.successCount() == 0, "no success yet");
  checkEqual(std::string(log.at(0).password), "wrongpass1",
             "index 0 is the oldest attempt");
  checkEqual(std::string(log.newest().password), "correct123",
             "newest() is the latest attempt");
  checkEqual(std::string(log.at(2).ssid), "HomeAP", "ssid is stored");
  check(log.at(2).at_ms == 9000, "timestamp is stored");
  check(log.newest(1).result == AttemptResult::WrongPassword,
        "newest(1) walks back one entry");

  check(log.setResult("HomeAP", "correct123", AttemptResult::Success),
        "a pending attempt resolves");
  check(log.newest().result == AttemptResult::Success, "result is updated in place");
  check(log.successCount() == 1, "successful attempts are counted");
  check(!log.setResult("HomeAP", "never-tried", AttemptResult::Success),
        "unknown attempts cannot be resolved");

  // Repeating an attempt must not consume a second slot: it moves to the
  // newest position instead.
  log.record("HomeAP", "wrongpass1", AttemptResult::WrongPassword, 12000);
  check(log.size() == 3, "a repeated attempt does not grow the log");
  checkEqual(std::string(log.newest().password), "wrongpass1",
             "the repeated attempt becomes the newest entry");
  check(log.newest().at_ms == 12000, "the repeated attempt is re-timestamped");

  // Overflow drops the oldest entry.
  log.record("HomeAP", "fourthpass", AttemptResult::WrongPassword, 15000);
  log.record("HomeAP", "fifthpass", AttemptResult::WrongPassword, 18000);
  check(log.size() == 4, "the log stays at capacity");
  checkEqual(std::string(log.newest().password), "fifthpass",
             "the newest attempt is kept");
  checkEqual(std::string(log.at(0).password), "correct123",
             "the oldest attempt at that moment is evicted");

  log.clear();
  check(log.empty() && log.size() == 0, "clear empties the log");
  check(log.successCount() == 0, "clear resets the success count");

  // Field truncation: SSIDs are capped at 32 bytes, passwords at 63.
  phisifi::AttemptLog<2> small;
  const std::string longSsid(40, 's');
  const std::string longPass(70, 'p');
  small.record(longSsid.c_str(), longPass.c_str(), AttemptResult::Invalid, 1);
  checkEqual(std::string(small.newest().ssid), std::string(32, 's'),
             "ssid is truncated to 32 characters");
  checkEqual(std::string(small.newest().password), std::string(63, 'p'),
             "password is truncated to 63 characters");

  const std::string maxPass(63, 'x');
  small.record("AP", maxPass.c_str(), AttemptResult::Pending, 2);
  checkEqual(std::string(small.newest().password), maxPass,
             "a 63-character password round-trips");
  check(small.setResult("AP", maxPass.c_str(), AttemptResult::Success),
        "a 63-character password can be resolved");

  // A single-slot log still works.
  phisifi::AttemptLog<1> one;
  one.record("A", "one", AttemptResult::WrongPassword, 1);
  one.record("A", "two", AttemptResult::WrongPassword, 2);
  check(one.size() == 1, "capacity 1 keeps one entry");
  checkEqual(std::string(one.newest().password), "two", "capacity 1 keeps the newest");
}

void testRenderNetworkRow() {
  const std::string row = phisifi::renderNetworkRow(
      "<img src=x onerror=alert(1)>", "aa:bb:cc:dd:ee:ff", 6, false, "token");

  check(contains(row, "&lt;img src=x onerror=alert(1)&gt;"),
        "SSID is HTML escaped");
  check(!contains(row, "<img src=x"),
        "raw SSID markup is not present");
  check(contains(row, "</td><td>6</td><td>"),
        "channel cell is closed correctly");
  check(contains(row, "action='/?ap=aa:bb:cc:dd:ee:ff'"),
        "BSSID is used in the select form");
  check(contains(row, "name='csrf' value='token'"),
        "CSRF token is included");
  check(contains(row, ">Select</button>"),
        "unselected row shows Select");

  const std::string selectedRow = phisifi::renderNetworkRow(
      "Net", "00:11:22:33:44:55", 1, true, "t'oken");
  check(contains(selectedRow, "Selected</button>"),
        "selected row shows Selected");
  check(contains(selectedRow, "value='t&#39;oken'"),
        "CSRF token is HTML escaped");
}

}  // namespace

int main() {
  testHtmlEscape();
  testBytesToHexString();
  testPasswordValidation();
  testVerifyStateMachine();
  testFailureThrottle();
  testFormatUptime();
  testFormatUptimeBuffer();
  testAttemptResultLabels();
  testAttemptLog();
  testRenderNetworkRow();

  if (failures != 0) {
    std::cerr << failures << " of " << checks << " checks failed" << std::endl;
    return EXIT_FAILURE;
  }

  std::cout << "All " << checks << " checks passed" << std::endl;
  return EXIT_SUCCESS;
}