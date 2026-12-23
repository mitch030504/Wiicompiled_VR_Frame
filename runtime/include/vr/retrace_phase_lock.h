// SPDX-License-Identifier: GPL-3.0-or-later

#pragma once

// Keeps the game's 60 Hz clock in step with the headset's refreshes ([vr] repeat_frames).
//
// The two clocks are independent: a retrace is 16.666 ms, two 120 Hz refreshes are 16.6667 ms, so
// the moment a frame's eyes are ready slides across the refreshes. While it passes the last moment
// they can still make one, ordinary jitter shows frames for one and three refreshes in turn, for
// tens of seconds at a time. Each finished frame therefore moves the next retrace by a few
// microseconds, so that its eyes are ready halfway between two such moments.
// Nothing here depends on OpenXR (tests/vr_retrace_phase_lock_tests.cpp).

#include <algorithm>
#include <cstdint>
#include <cstdlib>

namespace mkw::vr {

class RetracePhaseLock {
public:
    static constexpr int64_t kRetraceNanos = 16'666'000;
    // 0.24 % of a frame: too little to hear or see, 2.4 ms of phase a second.
    static constexpr int64_t kMaxNudgeNanos = 40'000;

    // `since_wake`: from the runtime's last wake until the eyes were ready, negative when that came
    // first. `margin`: how long before a wake they have to be ready to make it. Returns how much later (or earlier, when
    // negative) the next retrace should come; 0 at refresh rates that are no multiple of 60 Hz.
    int64_t Observe(int64_t since_wake, int64_t period, int64_t margin) noexcept {
        const int64_t refreshes = period > 0 ? (kRetraceNanos + period / 2) / period : 0;
        if (refreshes == 0 ||
            std::abs(refreshes * period - kRetraceNanos) > kMaxNudgeNanos / 2) {
            return last_ = 0;
        }
        int64_t error = (period / 2 - margin - since_wake) % period;
        if (error < -period / 2) error += period;
        if (error >= period / 2) error -= period;
        // Around the worst phase both ways out are equally long, and jitter would pick a new one
        // every frame: carry on the way it was going.
        if (std::abs(error) > period / 4 && last_ != 0 && (error < 0) != (last_ < 0)) {
            error = -error;
        }
        return last_ = std::clamp(error / 32, -kMaxNudgeNanos, kMaxNudgeNanos);
    }

private:
    int64_t last_ = 0;
};

} // namespace mkw::vr
