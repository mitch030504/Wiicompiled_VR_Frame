// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

// Debug-only per-eye frame trace: what each eye was rendered with and what was handed to the
// compositor for it, one CSV line per event. Off unless WIICOMPILED_EYE_TRACE names a file to
// write; it stops after kMaxLines lines so a long session can't fill the disk.
//
// Shared by Aurora and the runtime through function-local statics in inline functions, so both
// write to the one file.

#include <atomic>
#include <chrono>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <mutex>

namespace aurora::eye_trace {

inline constexpr uint64_t kMaxLines = 400000;

struct State {
  std::mutex mutex;
  std::FILE* file = nullptr;
  uint64_t lines = 0;
  bool enabled = false;
};

inline State& state() {
  static State* const s = [] {
    auto* created = new State();
    if (const char* path = std::getenv("WIICOMPILED_EYE_TRACE"); path != nullptr && path[0] != '\0') {
      created->file = std::fopen(path, "w");
      created->enabled = created->file != nullptr;
      if (created->enabled) {
        std::fputs("# event,steady_ns,fields...\n", created->file);
      }
    }
    return created;
  }();
  return *s;
}

inline bool enabled() { return state().enabled; }

inline uint64_t now_ns() {
  return static_cast<uint64_t>(
      std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch())
          .count());
}

// One line: "<event>,<steady ns>,<formatted fields>".
inline void line(const char* event, const char* format, ...) {
  State& s = state();
  if (!s.enabled) return;
  std::lock_guard lock(s.mutex);
  if (s.lines >= kMaxLines) return;
  std::fprintf(s.file, "%s,%llu,", event, static_cast<unsigned long long>(now_ns()));
  va_list args;
  va_start(args, format);
  std::vfprintf(s.file, format, args);
  va_end(args);
  std::fputc('\n', s.file);
  if (++s.lines == kMaxLines) {
    std::fputs("# line limit reached\n", s.file);
  }
  if ((s.lines & 255u) == 0) std::fflush(s.file);
}

} // namespace aurora::eye_trace
