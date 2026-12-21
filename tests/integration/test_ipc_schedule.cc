#include "schedule.h"

int main() {
    using namespace std::chrono;
    auto start = dtc::Clock::time_point{};
    for (auto interval : {1ms, 2ms, 4ms}) {
        dtc::Schedule schedule(interval, start);
        if (!schedule.due(start, false)) return 1;
        if (schedule.due(start + interval, true)) return 2;
        if (schedule.due(start + 2*interval, true)) return 3;
        auto ready = start + 2*interval + 100us;
        if (schedule.due(ready, false) || schedule.skipped != 2) return 4;
        if (schedule.remaining(ready) != interval - 100us) return 5;
        if (!schedule.due(start + 3*interval, false)) return 6;
        // Wake up late. Count the missed ticks and submit only the latest.
        auto late = start + 7*interval + 300us;
        if (!schedule.due(late, false) || schedule.skipped != 5) return 7;
        if (schedule.due(late, false) || schedule.remaining(late) != interval - 300us) return 8;
    }
}
