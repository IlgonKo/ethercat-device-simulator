#pragma once
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <stdexcept>

namespace dtc {
using Clock = std::chrono::steady_clock;
// Single-owner scheduler. Keep the original phase, never replay elapsed ticks.
class Schedule {
    Clock::duration period_;
    Clock::time_point next_;
public:
    uint64_t skipped = 0;
    Schedule(std::chrono::microseconds period, Clock::time_point start)
        : period_(period), next_(start) {
        if (period_.count() <= 0) throw std::invalid_argument("Invalid IPC period");
    }
    bool due(Clock::time_point now, bool busy) {
        if (now < next_) return false;
        auto missed = (now - next_) / period_;
        next_ += period_ * (missed + 1);
        skipped += missed + (busy ? 1 : 0);
        return !busy;
    }
    Clock::duration remaining(Clock::time_point now) const {
        return std::max(next_ - now, Clock::duration::zero());
    }
};

} // namespace dtc
