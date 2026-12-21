#pragma once
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <future>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>

#include <type_traits>
#include "schedule.h"
#include "async_model_client.h"
#include "../diagnostics/timing.h"
#include "../process_data/dynamic_mapping.h"
#include "../process_data/fixed_io.h"

namespace dtc {
static_assert(std::is_same_v<Clock,cmmt::TimingClock>);
using Key = cmmt::DynamicMapping::Key;
using Feedback = std::vector<std::map<Key, std::string>>;
using Stations = std::vector<std::shared_ptr<softesc::FixedIO>>;

// The ESC event loop owns both snapshots and all OD buffers. The RPC worker
// only receives immutable request copies. It never reads live ESC memory.
class Batch {
    struct Axis {
        uint64_t sequence = 0;
        bool active = false;
        json values = json::array();
    };
    std::vector<Axis> axes_;
    Schedule schedule_;
    std::string session_;
    uint64_t id_ = 0;
    Clock::time_point sent_;
    std::shared_future<json> pending_;
    std::vector<bool> sent_active_;
    std::vector<std::size_t> sent_generation_;
    std::vector<std::size_t> generation_;

    static void check(bool ok) {
        if (!ok) throw std::invalid_argument("Invalid IPC batch feedback");
    }

    void commit(json const& response, Feedback& feedback, Stations const& stations,
                std::vector<bool>& inactive) {
        check(response.at("session") == session_ && response.at("request_id") == id_);
        auto const& devices = response.at("devices");
        check(devices.is_array() && devices.size() == axes_.size());
        auto updated = feedback;
        std::vector<softesc::FixedIO::Values> io(axes_.size());
        for (size_t i=0; i<axes_.size(); ++i) {
            auto const& item = devices.at(i);
            check(item.at("slave_index") == i);
            auto const& values = item.at("values");
            check(values.is_array());
            if (stations[i]) {
                io[i] = stations[i]->prepareFeedback(values);
                continue;
            }
            std::set<Key> seen;
            for (auto const& e : values) {
                Key key{e.at("index"),e.at("subindex")};
                check(e.at("index")==key.first && e.at("subindex")==key.second);
                check(seen.insert(key).second);
                auto& dest = updated[i].at(key);
                auto const& data = e.at("data").get_ref<std::string const&>();
                check(data.size()==dest.size() &&
                      data.find_first_not_of("0123456789abcdef")==std::string::npos);
                dest = data;
            }
            check(seen.size()==updated[i].size());
        }
        // Publish only after *every* station and axis passed validation.
        feedback.swap(updated);
        for (size_t i=0; i<axes_.size(); ++i) {
            if (stations[i]) stations[i]->commitFeedback(io[i]);
            else if (!sent_active_[i] && generation_[i]==sent_generation_[i])
                inactive[i] = true;
        }
    }

public:
    Batch(size_t count, int period_us, std::string session)
        : axes_(count), schedule_(std::chrono::microseconds(period_us), Clock::now()),
          session_(std::move(session)), sent_active_(count), generation_(count) {}

    // Ignore partial writes. Use a fresh sequence even for an identical write
    // so a repeated IPC snapshot cannot undo an intervening SDO write.
    template<class Encode>
    void sample(size_t i, bool op, bool received, uint8_t const* output,
                cmmt::DynamicMapping const& mapping, Encode encode,
                std::vector<bool>& inactive) {
        auto& axis = axes_[i];
        if (!op) {
            if (axis.active) {
                ++generation_[i];
                axis.active = false;
                axis.values.clear();
                inactive[i] = false;
            }
            return;
        }
        if (!received || !mapping.active()) return;
        if (!axis.active) ++generation_[i];
        inactive[i] = false;
        axis.active = true;
        ++axis.sequence;
        axis.values.clear();
        size_t offset=0;
        for (auto const& e : mapping.configuration().rx) {
            if (e.index) axis.values.push_back({{"index",e.index},{"subindex",e.subindex},
                                               {"data",encode(output+offset,e.bits/8)}});
            offset += e.bits/8;
        }
    }

    uint64_t sequence(size_t i) const { return axes_[i].sequence; }

    std::chrono::nanoseconds wait() const {
        return std::min(std::chrono::nanoseconds(schedule_.remaining(Clock::now())),
                        std::chrono::nanoseconds(1000000));
    }

    void pump(AsyncModelClient& client, Feedback& feedback, Stations const& stations,
              std::vector<bool>& inactive, cmmt::Timing& timing) {
        using namespace std::chrono;
        if (pending_.valid() && pending_.wait_for(seconds(0))==std::future_status::ready) {
            auto completed = std::move(pending_);
            auto const& response = completed.get(); // socket failures retain RF-018 handling
            timing.add("ipc_batch",sent_,Clock::now());
            try {
                commit(response,feedback,stations,inactive);
            } catch (std::exception const& e) {
                ++timing.ipc_failures;
                softesc::logging::emit("SYSTEM","Diagnostic","Discarded invalid IPC image",
                                       {{"reason",e.what()}},"WARN");
            }
        }
        auto now=Clock::now();
        auto before=schedule_.skipped;
        bool due=schedule_.due(now,pending_.valid());
        timing.ipc_skipped += schedule_.skipped-before;
        if (!due) return;
        json devices=json::array();
        for (size_t i=0; i<axes_.size(); ++i) {
            if (stations[i]) {
                stations[i]->sample(false);
                devices.push_back(stations[i]->snapshot(i));
            } else {
                auto const& axis=axes_[i];
                sent_active_[i]=axis.active;
                devices.push_back({{"slave_index",i},{"sequence",axis.sequence},
                                   {"active",axis.active},{"values",axis.values}});
            }
        }
        sent_generation_=generation_;
        sent_=now;
        pending_=client.submit({{"op","snapshot"},{"session",session_},
                                {"request_id",++id_},{"devices",std::move(devices)}});
    }
};
} // namespace dtc
