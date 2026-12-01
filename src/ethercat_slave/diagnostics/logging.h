#pragma once
#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstdlib>
#include <ctime>
#include <cstdio>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <sstream>
#include <string>
#include <cmath>
#include <nlohmann/json.hpp>

namespace softesc::logging {
using json = nlohmann::json;
inline std::string env(char const* key, std::string fallback) {
    auto p=std::getenv(key);return p?std::string(p):fallback;
}
struct Settings {
    bool system=true, device=false, debug=false;
    double period=1.;
    std::string format="text", run="standalone";
    static bool flag(char const* key, bool fallback) {
        auto v=env(key,fallback?"1":"0");
        std::transform(v.begin(),v.end(),v.begin(),[](unsigned char c){return std::tolower(c);});
        if(v=="1" || v=="true" || v=="TRUE")return true;
        if(v=="0" || v=="false" || v=="FALSE")return false;
        throw std::runtime_error(std::string(key)+" must be true/false or 1/0");
    }
    Settings() {
        system=flag("DEVICE_SIMULATOR_SYSTEM_LOGS",true);
        device=flag("DEVICE_SIMULATOR_DEVICE_LOGS",false);
        debug=flag("DEVICE_SIMULATOR_DEBUG_LOGS",flag("DEVICE_SIMULATOR_CYCLE_STATS_LOGS",false));
        if(debug) {
            auto raw=env("DEVICE_SIMULATOR_DEBUG_LOG_PERIOD","1.0");size_t end=0;
            period=std::stod(raw,&end);
            if(end!=raw.size() || !std::isfinite(period) || period<=0)throw std::runtime_error("Invalid debug log period");
        }
        format=env("DEVICE_SIMULATOR_LOG_FORMAT","text");
        std::transform(format.begin(),format.end(),format.begin(),[](unsigned char c){return std::tolower(c);});
        if(format!="text" && format!="json")throw std::runtime_error("Invalid log format");
        run=env("DEVICE_SIMULATOR_RUN_ID","standalone");if(run.empty())run="standalone";
    }
};
inline Settings& settings() {static Settings s;return s;}
inline bool on(char const* category) {
    auto& s=settings();return std::string(category)=="SYSTEM"?s.system:std::string(category)=="DEVICE"?s.device:s.debug;
}
inline std::string hex(uint64_t v,int width) {std::ostringstream s;s<<"0x"<<std::hex<<std::setw(width)<<std::setfill('0')<<v;return s.str();}
inline void emit(char const* category,char const* kind,std::string const& message,json fields=json::object(),char const* level="INFO") noexcept {
    try {
        if(!on(category))return;
        auto now=std::chrono::system_clock::now();auto t=std::chrono::system_clock::to_time_t(now);
        std::tm tm{};gmtime_r(&t,&tm);
        auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()).count()%1000;
        std::ostringstream stamp;stamp<<std::put_time(&tm,"%Y-%m-%dT%H:%M:%S")<<'.'<<std::setw(3)<<std::setfill('0')<<ms<<"+00:00";
        auto& s=settings();std::string line;
        if(s.format=="json") {
            json record={{"timestamp",stamp.str()},{"level",level},{"category",category},{"kind",kind},
                {"component","slave"},{"run_id",s.run},{"message",message}};
            record.update(fields);line=record.dump();
        } else {
            line=stamp.str()+" "+level+" "+category+" ["+kind+"] slave run="+s.run+" | "+message;
            for(auto const& [key,value]:fields.items())line+=" | "+key+"="+value.dump();
            std::string escaped;for(char c:line){if(c=='\n')escaped+="\\n";else if(c=='\r')escaped+="\\r";else escaped+=c;}line=std::move(escaped);
        }
        static std::mutex lock;std::lock_guard<std::mutex> guard(lock);
        std::cout<<line<<std::endl;
    } catch(...) { /* Logging must never change the EtherCAT/Fault result. */ }
}
inline void diagnostic(json const& d,std::string action="detected") {
    auto level=action=="resolved" || action=="acknowledged"?"INFO":d.at("definition").at("level")=="alarm"?"WARN":"ERROR";
    emit("SYSTEM","Diagnostic",d.at("detail"),{{"action",action},{"code",d.at("definition").at("code")},
        {"source",d.at("source")},{"diagnostic_id",d.at("diagnostic_id")},{"context",d.value("context",json::object())}},level);
    if(on("DEBUG"))emit("DEBUG","Diagnostic","Diagnostic detail",{{"diagnostic",d},{"action",action}},"DEBUG");
}
inline char const* stateName(unsigned state) {
    switch(state){case 1:return "INIT";case 2:return "PRE-OP";case 3:return "BOOT";case 4:return "SAFE-OP";case 8:return "OP";default:return "UNKNOWN";}
}
}
