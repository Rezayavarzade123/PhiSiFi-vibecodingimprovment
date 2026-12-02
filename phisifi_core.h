#ifndef PHISIFI_CORE_H
#define PHISIFI_CORE_H

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>

// Pure, Arduino-independent helpers so the security-sensitive,
// formatting-sensitive and timing-sensitive parts of the sketch can be unit
// tested on a host.
namespace phisifi {

std::string htmlEscape(const std::string &input);

std::string bytesToHexString(const std::uint8_t *bytes, std::size_t size);

bool isValidWpaPassword(const std::string &password);

std::string renderNetworkRow(const std::string &ssid,
                             const std::string &bssid,
                             int channel,
                             bool selected,
                             const std::string &csrfToken);

// ---------------------------------------------------------------------------
// Password-verification state machine.
//
// The sketch owns the radio and the timers; it feeds events into
// advanceVerify() and reacts to the returned state. Keeping the transitions in
// one pure function makes them testable and prevents the "stuck" states the
// previous inline logic could reach.
//
//   Idle       no verification running, background work allowed
//   Preparing  a password was submitted while a scan still owns the radio
//   InProgress the station interface is associating with the target
//   Success    the password is correct, waiting for the operator to read it
//   Failed     the attempt failed, waiting for the operator to read it
// ---------------------------------------------------------------------------
enum class VerifyState {
  Idle,
  Preparing,
  InProgress,
  Success,
  Failed
};

enum class VerifyEvent {
  Submit,            // password submitted while the radio is free
  SubmitWhileBusy,   // password submitted while a scan still owns the radio
  ScanFinished,      // the in-flight scan completed
  Connected,         // association with the target succeeded
  ConnectFailed,     // wrong password, unreachable target, or scan stall
  TimedOut,          // a deadline expired (verify timeout or result window)
  ResultViewed,      // the client fetched /result
  Abandoned          // operator stopped the Evil Twin or reset the flow
};

VerifyState advanceVerify(VerifyState state, VerifyEvent event);

// True while the radio must stay on the target channel and background
// scanning/deauthing must be paused.
bool verifyPausesBackground(VerifyState state);

// True while a new password submission would interrupt an attempt.
bool verifyBlocksSubmissions(VerifyState state);

const char *verifyStateName(VerifyState state);

// ---------------------------------------------------------------------------
// Failure throttle used for the admin login and for verification submissions.
//
// Locks for lockoutMs after maxFailures consecutive failures. Time is passed in
// by the caller so the logic is deterministic in tests and wrap-around safe on
// the device (millis() overflow is handled by comparing signed differences).
// ---------------------------------------------------------------------------
class FailureThrottle {
 public:
  FailureThrottle(std::uint8_t maxFailures, std::uint32_t lockoutMs);

  bool isLocked(std::uint32_t nowMs) const;
  std::uint32_t lockoutRemainingMs(std::uint32_t nowMs) const;
  void recordFailure(std::uint32_t nowMs);
  void recordSuccess();
  std::uint8_t failureCount() const;
  std::uint8_t maxFailures() const;
  std::uint32_t lockoutMs() const;

 private:
  std::uint8_t maxFailures_;
  std::uint8_t failures_;
  std::uint32_t lockoutMs_;
  std::uint32_t lockedUntil_;
  bool locked_;
};

// ---------------------------------------------------------------------------
// Capture log.
//
// The original firmware kept a single "Successfully got password" string, so
// every attempt but the last successful one was lost. This log keeps up to
// Capacity attempts in static storage: no heap, no flash writes (captured
// secrets stay in RAM exactly like before). When the log is full the oldest
// attempt is dropped; repeating the same SSID/password refreshes that entry
// instead of filling the buffer with duplicates.
// ---------------------------------------------------------------------------
enum class AttemptResult : std::uint8_t {
  Pending,       // submitted, association in progress
  Success,       // correct password
  WrongPassword, // association rejected
  Unreachable,   // target gone / could not associate
  Invalid,       // rejected before it was tried (length outside 8..63)
  Skipped        // arrived while another attempt owned the radio
};

const char *attemptResultLabel(AttemptResult result);

// "45s", "12m34s", "1h02m03s" - uptime at which the attempt happened.
std::string formatUptime(std::uint32_t uptimeMs);

// Heap-free variant for the device: writes at most size bytes including the
// terminator. Returns the number of characters written.
std::size_t formatUptime(std::uint32_t uptimeMs, char *out, std::size_t size);

struct AttemptRecord {
  char ssid[33];
  char password[64];
  AttemptResult result;
  std::uint32_t at_ms;
};

namespace detail {

inline void copyField(char *destination, std::size_t size, const char *source) {
  if (destination == NULL || size == 0) {
    return;
  }
  if (source == NULL) {
    destination[0] = '\0';
    return;
  }
  std::size_t i = 0;
  while (i + 1 < size && source[i] != '\0') {
    destination[i] = source[i];
    ++i;
  }
  destination[i] = '\0';
}

inline bool sameAttempt(const AttemptRecord &record, const char *ssid,
                        const char *password) {
  const char *a = ssid == NULL ? "" : ssid;
  const char *b = password == NULL ? "" : password;
  std::size_t i = 0;
  for (; record.ssid[i] != '\0' || a[i] != '\0'; ++i) {
    if (record.ssid[i] != a[i]) {
      return false;
    }
  }
  for (i = 0; record.password[i] != '\0' || b[i] != '\0'; ++i) {
    if (record.password[i] != b[i]) {
      return false;
    }
  }
  return true;
}

}  // namespace detail

template <std::size_t Capacity>
class AttemptLog {
 public:
  // Value-initialise the storage so no attempt record is ever
  // reported as uninitialised (and never holds a stale secret).
  AttemptLog() : entries_(), count_(0) {}

  void clear() { count_ = 0; }

  std::size_t size() const { return count_; }
  std::size_t capacity() const { return Capacity; }
  bool empty() const { return count_ == 0; }

  std::size_t successCount() const {
    std::size_t total = 0;
    for (std::size_t i = 0; i < count_; ++i) {
      if (entries_[i].result == AttemptResult::Success) {
        ++total;
      }
    }
    return total;
  }

  // Adds an attempt (or refreshes an identical one) and makes it the newest.
  // Index 0 is the oldest entry, size()-1 the newest.
  void record(const char *ssid, const char *password, AttemptResult result,
              std::uint32_t at_ms) {
    const long existing = find(ssid, password);
    if (existing >= 0) {
      erase(static_cast<std::size_t>(existing));
    } else if (count_ == Capacity) {
      erase(0);
    }
    // Capacity is always >= 1, so the assignment below is in range.
    AttemptRecord &slot = entries_[count_ < Capacity ? count_ : Capacity - 1];
    detail::copyField(slot.ssid, sizeof(slot.ssid), ssid);
    detail::copyField(slot.password, sizeof(slot.password), password);
    slot.result = result;
    slot.at_ms = at_ms;
    if (count_ < Capacity) {
      ++count_;
    }
  }

  // Resolves a pending attempt; returns false when it is no longer stored.
  bool setResult(const char *ssid, const char *password, AttemptResult result) {
    const long existing = find(ssid, password);
    if (existing < 0) {
      return false;
    }
    entries_[existing].result = result;
    return true;
  }

  const AttemptRecord &at(std::size_t index) const {
    return entries_[index < count_ ? index : (count_ == 0 ? 0 : count_ - 1)];
  }

  // newest(0) == latest attempt.
  const AttemptRecord &newest(std::size_t back = 0) const {
    if (count_ == 0) {
      return entries_[0];
    }
    const std::size_t index = back < count_ ? count_ - 1 - back : 0;
    return entries_[index];
  }

 private:
  long find(const char *ssid, const char *password) const {
    for (std::size_t i = 0; i < count_; ++i) {
      if (detail::sameAttempt(entries_[i], ssid, password)) {
        return static_cast<long>(i);
      }
    }
    return -1;
  }

  void erase(std::size_t index) {
    if (index >= count_) {
      return;
    }
    if (index + 1 < count_) {
      std::memmove(&entries_[index], &entries_[index + 1],
                   (count_ - index - 1) * sizeof(AttemptRecord));
    }
    --count_;
  }

  AttemptRecord entries_[Capacity];
  std::size_t count_;
};

}  // namespace phisifi

#endif  // PHISIFI_CORE_H
