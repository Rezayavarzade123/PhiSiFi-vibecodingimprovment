#include "phisifi_core.h"

namespace phisifi {
namespace {

char hexDigit(std::uint8_t value) {
  return value < 10 ? static_cast<char>('0' + value)
                    : static_cast<char>('a' + (value - 10));
}

std::string intToString(int value) {
  if (value == 0) {
    return "0";
  }

  const bool negative = value < 0;
  unsigned int magnitude = negative
                               ? static_cast<unsigned int>(-(value + 1)) + 1U
                               : static_cast<unsigned int>(value);

  char buffer[12];
  std::size_t position = sizeof(buffer);
  while (magnitude > 0) {
    buffer[--position] = static_cast<char>('0' + (magnitude % 10U));
    magnitude /= 10U;
  }
  if (negative) {
    buffer[--position] = '-';
  }

  return std::string(buffer + position, buffer + sizeof(buffer));
}


// Appends an unsigned number, returns the characters written (0 when the
// buffer is too small).
std::size_t appendNumber(char *out, std::size_t size, unsigned long value) {
  char digits[11];
  std::size_t count = 0;
  do {
    digits[count++] = static_cast<char>('0' + (value % 10UL));
    value /= 10UL;
  } while (value > 0 && count < sizeof(digits));

  if (count >= size) {
    return 0;
  }
  for (std::size_t i = 0; i < count; ++i) {
    out[i] = digits[count - 1 - i];
  }
  return count;
}

std::size_t appendChar(char *out, std::size_t size, char value) {
  if (size < 2) {
    return 0;
  }
  out[0] = value;
  return 1;
}

// Two digits, zero padded.
std::size_t appendPadded(char *out, std::size_t size, unsigned long value) {
  if (size < 3) {
    return 0;
  }
  out[0] = static_cast<char>('0' + ((value / 10UL) % 10UL));
  out[1] = static_cast<char>('0' + (value % 10UL));
  return 2;
}

}  // namespace

std::string htmlEscape(const std::string &input) {
  std::string escaped;
  escaped.reserve(input.size());

  for (std::string::const_iterator it = input.begin(); it != input.end(); ++it) {
    switch (*it) {
      case '&':
        escaped += "&amp;";
        break;
      case '<':
        escaped += "&lt;";
        break;
      case '>':
        escaped += "&gt;";
        break;
      case '"':
        escaped += "&quot;";
        break;
      case '\'':
        escaped += "&#39;";
        break;
      default:
        escaped += *it;
        break;
    }
  }

  return escaped;
}

std::string bytesToHexString(const std::uint8_t *bytes, std::size_t size) {
  std::string result;
  if (bytes == NULL || size == 0) {
    return result;
  }

  result.reserve(size * 3 - 1);
  for (std::size_t i = 0; i < size; ++i) {
    if (i > 0) {
      result += ':';
    }
    result += hexDigit(static_cast<std::uint8_t>(bytes[i] >> 4));
    result += hexDigit(static_cast<std::uint8_t>(bytes[i] & 0x0F));
  }
  return result;
}

bool isValidWpaPassword(const std::string &password) {
  return password.size() >= 8 && password.size() <= 63;
}

std::string renderNetworkRow(const std::string &ssid,
                             const std::string &bssid,
                             int channel,
                             bool selected,
                             const std::string &csrfToken) {
  const std::string escapedSsid = htmlEscape(ssid);
  const std::string escapedBssid = htmlEscape(bssid);
  const std::string escapedToken = htmlEscape(csrfToken);

  std::string row;
  row.reserve(256);
  row += "<tr><td>";
  row += escapedSsid;
  row += "</td><td>";
  row += escapedBssid;
  row += "</td><td>";
  row += intToString(channel);
  row += "</td><td>";
  row += "<form method='post' action='/?ap=";
  row += escapedBssid;
  row += "'>";
  row += "<input type='hidden' name='csrf' value='";
  row += escapedToken;
  row += "'>";
  row += selected
             ? "<button style='background-color: #90ee90;'>Selected</button>"
             : "<button>Select</button>";
  row += "</form></td></tr>";
  return row;
}

VerifyState advanceVerify(VerifyState state, VerifyEvent event) {
  // An operator reset always returns to Idle, whatever the previous state was.
  if (event == VerifyEvent::Abandoned) {
    return VerifyState::Idle;
  }

  switch (state) {
    case VerifyState::Idle:
      if (event == VerifyEvent::Submit) {
        return VerifyState::InProgress;
      }
      if (event == VerifyEvent::SubmitWhileBusy) {
        return VerifyState::Preparing;
      }
      return VerifyState::Idle;

    case VerifyState::Preparing:
      if (event == VerifyEvent::ScanFinished) {
        return VerifyState::InProgress;
      }
      if (event == VerifyEvent::ConnectFailed || event == VerifyEvent::TimedOut) {
        return VerifyState::Failed;
      }
      // Repeated submissions while the radio is busy must not restart the flow.
      return VerifyState::Preparing;

    case VerifyState::InProgress:
      if (event == VerifyEvent::Connected) {
        return VerifyState::Success;
      }
      if (event == VerifyEvent::ConnectFailed || event == VerifyEvent::TimedOut) {
        return VerifyState::Failed;
      }
      return VerifyState::InProgress;

    case VerifyState::Success:
      // The result is transient: reading it or reaching the deadline ends it.
      if (event == VerifyEvent::ResultViewed || event == VerifyEvent::TimedOut) {
        return VerifyState::Idle;
      }
      return VerifyState::Success;

    case VerifyState::Failed:
      if (event == VerifyEvent::ResultViewed || event == VerifyEvent::TimedOut) {
        return VerifyState::Idle;
      }
      return VerifyState::Failed;
  }

  return VerifyState::Idle;
}

bool verifyPausesBackground(VerifyState state) {
  return state == VerifyState::Preparing || state == VerifyState::InProgress ||
         state == VerifyState::Success;
}

bool verifyBlocksSubmissions(VerifyState state) {
  return state == VerifyState::Preparing || state == VerifyState::InProgress;
}

const char *verifyStateName(VerifyState state) {
  switch (state) {
    case VerifyState::Idle:
      return "idle";
    case VerifyState::Preparing:
      return "preparing";
    case VerifyState::InProgress:
      return "in-progress";
    case VerifyState::Success:
      return "success";
    case VerifyState::Failed:
      return "failed";
  }
  return "unknown";
}

FailureThrottle::FailureThrottle(std::uint8_t maxFailures, std::uint32_t lockoutMs)
    : maxFailures_(maxFailures == 0 ? 1 : maxFailures),
      failures_(0),
      lockoutMs_(lockoutMs),
      lockedUntil_(0),
      locked_(false) {}

bool FailureThrottle::isLocked(std::uint32_t nowMs) const {
  if (!locked_) {
    return false;
  }
  // Signed difference keeps this correct across millis() wrap-around.
  return static_cast<std::int32_t>(nowMs - lockedUntil_) < 0;
}

std::uint32_t FailureThrottle::lockoutRemainingMs(std::uint32_t nowMs) const {
  if (!isLocked(nowMs)) {
    return 0;
  }
  return lockedUntil_ - nowMs;
}

void FailureThrottle::recordFailure(std::uint32_t nowMs) {
  if (isLocked(nowMs)) {
    // Already locked: keep the existing window instead of extending it.
    return;
  }

  if (failures_ < 0xFF) {
    ++failures_;
  }

  if (failures_ >= maxFailures_) {
    failures_ = 0;
    locked_ = true;
    lockedUntil_ = nowMs + lockoutMs_;
  }
}

void FailureThrottle::recordSuccess() {
  failures_ = 0;
  locked_ = false;
  lockedUntil_ = 0;
}

std::uint8_t FailureThrottle::failureCount() const { return failures_; }

std::uint8_t FailureThrottle::maxFailures() const { return maxFailures_; }

std::uint32_t FailureThrottle::lockoutMs() const { return lockoutMs_; }

const char *attemptResultLabel(AttemptResult result) {
  switch (result) {
    case AttemptResult::Pending:
      return "pending";
    case AttemptResult::Success:
      return "correct";
    case AttemptResult::WrongPassword:
      return "wrong";
    case AttemptResult::Unreachable:
      return "unreachable";
    case AttemptResult::Invalid:
      return "invalid";
    case AttemptResult::Skipped:
      return "skipped";
  }
  return "unknown";
}

std::size_t formatUptime(std::uint32_t uptimeMs, char *out, std::size_t size) {
  if (out == NULL || size == 0) {
    return 0;
  }

  const std::uint32_t totalSeconds = uptimeMs / 1000U;
  const std::uint32_t hours = totalSeconds / 3600U;
  const std::uint32_t minutes = (totalSeconds / 60U) % 60U;
  const std::uint32_t seconds = totalSeconds % 60U;

  char buffer[16];
  std::size_t length = 0;
  if (hours > 0) {
    length += static_cast<std::size_t>(
        appendNumber(buffer + length, sizeof(buffer) - length, hours));
    length += appendChar(buffer + length, sizeof(buffer) - length, 'h');
    length += appendPadded(buffer + length, sizeof(buffer) - length, minutes);
    length += appendChar(buffer + length, sizeof(buffer) - length, 'm');
    length += appendPadded(buffer + length, sizeof(buffer) - length, seconds);
    length += appendChar(buffer + length, sizeof(buffer) - length, 's');
  } else if (minutes > 0) {
    length += static_cast<std::size_t>(
        appendNumber(buffer + length, sizeof(buffer) - length, minutes));
    length += appendChar(buffer + length, sizeof(buffer) - length, 'm');
    length += appendPadded(buffer + length, sizeof(buffer) - length, seconds);
    length += appendChar(buffer + length, sizeof(buffer) - length, 's');
  } else {
    length += static_cast<std::size_t>(
        appendNumber(buffer + length, sizeof(buffer) - length, seconds));
    length += appendChar(buffer + length, sizeof(buffer) - length, 's');
  }

  const std::size_t copied = length < size - 1 ? length : size - 1;
  for (std::size_t i = 0; i < copied; ++i) {
    out[i] = buffer[i];
  }
  out[copied] = '\0';
  return copied;
}

std::string formatUptime(std::uint32_t uptimeMs) {
  const std::uint32_t totalSeconds = uptimeMs / 1000U;
  const std::uint32_t hours = totalSeconds / 3600U;
  const std::uint32_t minutes = (totalSeconds / 60U) % 60U;
  const std::uint32_t seconds = totalSeconds % 60U;

  std::string out;
  if (hours > 0) {
    out += intToString(static_cast<int>(hours));
    out += 'h';
    if (minutes < 10) {
      out += '0';
    }
    out += intToString(static_cast<int>(minutes));
    out += 'm';
    if (seconds < 10) {
      out += '0';
    }
    out += intToString(static_cast<int>(seconds));
    out += 's';
    return out;
  }

  if (minutes > 0) {
    out += intToString(static_cast<int>(minutes));
    out += 'm';
    if (seconds < 10) {
      out += '0';
    }
    out += intToString(static_cast<int>(seconds));
    out += 's';
    return out;
  }

  out += intToString(static_cast<int>(seconds));
  out += 's';
  return out;
}

}  // namespace phisifi