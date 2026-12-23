// SPDX-License-Identifier: GPL-3.0-or-later
#include "vr/retrace_phase_lock.h"

#include <cstdio>
#include <cstdlib>
#include <random>

using mkw::vr::RetracePhaseLock;

namespace {

void Check(bool condition, const char* what) {
    if (!condition) {
        std::fprintf(stderr, "vr_retrace_phase_lock_tests: %s\n", what);
        std::exit(1);
    }
}

constexpr int64_t kMargin = 1'500'000;

// Five minutes of a game rendering for 9 ms (give or take) on a headset refreshing every `period`,
// from every starting phase. Returns the smallest share of frames shown for exactly two refreshes,
// from `settle` frames on.
double SteadyShare(bool locked, int64_t period, int settle) {
    double worst = 1.0;
    for (int64_t start = 0; start < period; start += period / 8) {
        std::mt19937 random(1);
        std::normal_distribution<double> jitter(0.0, 500'000.0);
        RetracePhaseLock lock;
        int64_t retrace = start, shown = 0;
        int steady = 0, counted = 0;
        for (int frame = 0; frame < 18'000; ++frame) {
            const int64_t ready = retrace + 9'000'000 + static_cast<int64_t>(jitter(random));
            const int64_t refresh = (ready + kMargin + period - 1) / period;
            if (frame > settle) {
                ++counted;
                steady += refresh - shown == 2;
            }
            shown = refresh;
            const int64_t nudge = lock.Observe(ready % period, period, kMargin);
            Check(std::abs(nudge) <= RetracePhaseLock::kMaxNudgeNanos, "a nudge stays inaudible");
            retrace += RetracePhaseLock::kRetraceNanos + (locked ? nudge : 0);
        }
        worst = std::min(worst, static_cast<double>(steady) / counted);
    }
    return worst;
}

} // namespace

int main() {
    // Two seconds to reach the middle from the worst phase.
    Check(SteadyShare(true, 8'333'333, 120) > 0.999, "every frame is held for two refreshes");
    Check(SteadyShare(true, 8'334'500, 120) > 0.999, "also on a headset clock a little slow");
    Check(SteadyShare(false, 8'333'333, 120) < 0.97, "the unlocked clocks slide past each other");

    RetracePhaseLock lock;
    Check(lock.Observe(1'000'000, 11'111'111, kMargin) == 0, "90 Hz has no steady phase");
    Check(lock.Observe(1'000'000, 0, kMargin) == 0, "no period yet");
    Check(lock.Observe(1'000'000, 16'666'667, kMargin) > 0, "60 Hz locks too");
    std::puts("vr_retrace_phase_lock_tests passed");
}
