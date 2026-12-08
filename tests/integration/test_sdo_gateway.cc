#include <fstream>
#include <filesystem>
#include <cstring>
#include <thread>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include "kickcat/simulation/SimulatedSlave.h"
#include "ipc/async_model_client.h"
#include "ipc/sdo_gateway.h"
using namespace kickcat;
void require(bool condition,char const* message){if(!condition)throw std::runtime_error(message);}
int main(int argc,char** argv) {
    try {
        require(argc>=4 && argc<=6,"fixture manifest, contract and socket required");
        bool jog_test=argc==5 && std::string(argv[4])=="jog";
        bool save_test=argc==6 && std::string(argv[4])=="save";
        json manifest,spec; std::ifstream(argv[1])>>manifest; std::ifstream(argv[2])>>spec;
        AsyncModelClient client(argv[3]);
        require(client.request({{"op","describe"}})==spec,"contract mismatch");
        size_t axis=0;
        for(;!save_test && axis<spec["devices"].size();++axis)
            if(spec["devices"][axis]["device"]["model"]["type"]==(jog_test?"f_kr_cmmt":"copley_drive_sim"))break;
        require(axis<spec["devices"].size(),"Requested test model required");
        auto sim=sim::buildSlave(manifest["slaves"][axis]);
        auto& gateway=cmmt::sdoGateways[sim.mailbox.get()];
        for(auto const& e:spec["devices"][axis]["contract"]["entries"])
            gateway.entries.emplace(e["index"],e["subindex"]);
        gateway.request=[&](json r){r["slave_index"]=axis;return client.request(r);};
        gateway.submit=[&](json r){r["slave_index"]=axis;return client.submit(r);};
        unsigned calls=0;
        auto exchange=[&](uint16_t index,uint8_t sub,uint8_t command,uint32_t value=0) {
            std::vector<uint8_t> raw(128,0);
            auto h=reinterpret_cast<mailbox::Header*>(raw.data());
            h->len=10;h->type=mailbox::Type::CoE;h->count=1+(calls++%7);
            auto coe=reinterpret_cast<CoE::Header*>(raw.data()+6);coe->service=CoE::Service::SDO_REQUEST;
            raw[8]=command;raw[9]=index&255;raw[10]=index>>8;raw[11]=sub;
            for(int i=0;i<4;++i)raw[12+i]=value>>(8*i);
            auto response=sim.mailbox->processRequest(std::move(raw));
            for(unsigned wait=0;response.empty() && wait<200;++wait) {
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
                sim.mailbox->process();response=sim.mailbox->popReply();
            }
            require(response.size()==128,"mailbox buffer truncated: ESC would never signal ready");
            require(response[9]==(index&255)&&response[10]==(index>>8)&&response[11]==sub,"wrong echoed index");
            require(sim.mailbox->popReply().empty(),"more than one reply");
            // Real ESC mailbox readiness depends on writing its final byte.
            EmulatedESC esc;
            SyncManager::Register sm{};
            sm.start_address=0x1400;sm.length=128;sm.control=0x22;sm.activate=1;
            DatagramHeader setup{};setup.command=Command::BWR;
            setup.address=static_cast<uint32_t>(reg::SYNC_MANAGER)<<16;
            setup.len=sizeof(sm);uint16_t wkc=0;
            esc.processDatagram(&setup,&sm,&wkc);
            require(wkc==1,"SM setup failed");
            uint16_t state=1;
            setup.address=static_cast<uint32_t>(reg::AL_CONTROL)<<16;setup.len=2;
            esc.processDatagram(&setup,&state,&wkc);
            state=2;esc.processDatagram(&setup,&state,&wkc);
            esc.write(0x1400,response.data(),response.size());
            esc.read(reg::SYNC_MANAGER,&sm,sizeof(sm));
            require(sm.status & SM_STATUS_MAILBOX,"response did not publish ESC mailbox");

            return response;
        };
        auto aborted=[&](uint16_t index,uint8_t sub,uint8_t command,uint32_t value,uint32_t code) {
            auto r=exchange(index,sub,command,value);
            uint32_t actual=0;for(int i=0;i<4;++i)actual|=uint32_t(r[12+i])<<(8*i);
            require(r[8]==0x80,"Abort command must be exactly 0x80");
            require(reinterpret_cast<CoE::Header*>(r.data()+6)->service==CoE::Service::SDO_REQUEST,"Abort CoE service");
            require(reinterpret_cast<mailbox::Header*>(r.data())->len==10,"Abort length");
            require(actual==code,"wrong abort code");
        };
        if(save_test) {
            std::filesystem::path gate(argv[5]);
            auto read=[&](uint8_t sub) {
                auto r=exchange(0x2005,sub,0x40);
                require(r[8]==(sub<=2?0x4f:0x4b),"wrong save OD upload width");
                return unsigned(r[12])|(sub<=2?0u:unsigned(r[13])<<8);
            };
            auto write=[&](uint8_t sub,uint32_t value) {
                require(exchange(0x2005,sub,sub<=2?0x2f:0x2b,value)[8]==0x60,"save write failed");
            };
            auto wait_status=[&](unsigned expected) {
                for(unsigned i=0;i<2000;++i) {
                    unsigned status=read(2);
                    if(status==expected)return;
                    require(status==1,"unexpected save terminal status");
                    std::this_thread::sleep_for(std::chrono::milliseconds(1));
                }
                throw std::runtime_error("save completion timeout");
            };
            auto count=[&](){unsigned n=0;std::ifstream(gate/"count")>>n;return n;};
            write(1,0);require(read(2)==0,"initial Ready missing");write(3,1);write(1,1);
            for(unsigned i=0;i<2000 && !std::filesystem::exists(gate/"started");++i)
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
            require(std::filesystem::exists(gate/"started"),"save worker did not start");
            for(int i=0;i<10;++i){write(1,1);require(read(2)==1,"Executing not latched");}
            require(count()==1,"duplicate execution while busy");
            aborted(0x2005,1,0x2f,0,0x08000000);
            require(read(1)==1 && read(2)==1,"busy reset changed method");
            require(exchange(0x6041,0,0x40)[8]==0x4b,"mailbox blocked while saving");
            std::ofstream(gate/"release").put('1');wait_status(2);
            require(read(4)==0 && read(5)==1,"success result mismatch");
            for(int i=0;i<10;++i){write(1,1);require(read(2)==2,"Ended not latched");}
            require(count()==1,"duplicate execution after success");
            write(1,0);require(read(1)==0 && read(2)==0,"reset did not reach Ready");
            write(1,1);wait_status(3);require(read(4)==2004 && read(5)==0,"failure result mismatch");
            for(int i=0;i<10;++i){write(1,1);require(read(2)==3,"Error not latched");}
            require(count()==2,"duplicate execution after failure");
            write(1,0);require(read(2)==0,"failure reset failed");write(1,1);wait_status(2);
            require(count()==3 && read(4)==0 && read(5)==1,"retry did not succeed");
            write(1,0);require(read(2)==0,"final reset failed");
            require(exchange(0x6041,0,0x40)[8]==0x4b,"Slave unavailable after save tests");
            std::cout<<"TD007_SAVE_SDO_WIRE passed "<<spec["devices"][axis]["device"]["model"]["type"]<<"\n";
            return 0;
        }
        if(jog_test) {
            const bool rotary=spec["devices"][axis]["device"]["model"]["mode"]=="rotary";
            auto bits=[](float value){uint32_t result;std::memcpy(&result,&value,4);return result;};
            auto uploaded=[&](uint8_t sub){
                auto r=exchange(0x2186,sub,0x40);
                require(r[8]==0x43,"Jog upload not expedited 4-byte data");
                uint32_t value=0;for(int i=0;i<4;++i)value|=uint32_t(r[12+i])<<(8*i);
                return value;
            };
            for(uint8_t sub:{2,5}) {
                float initial=(sub==2?10.f:20.f)*(rotary?1.f:.001f);
                // Defaults are encoded from physical constants, not scaled integers.
                if(!rotary)initial=sub==2?.010f:.020f;
                require(uploaded(sub)==bits(initial),"Jog initial value mismatch");
                float changed=(sub==2?30.f:40.f)*(rotary?1.f:.001f);
                require(exchange(0x2186,sub,0x23,bits(changed))[8]==0x60,"Jog download rejected");
                require(uploaded(sub)==bits(changed),"Jog download not retained");
                aborted(0x2186,sub,0x23,bits(-1.f),0x06090030);
                aborted(0x2186,sub,0x23,0x7fc00000,0x06090030);
                aborted(0x2186,sub,0x2b,0,0x06070010);
                require(uploaded(sub)==bits(changed),"Rejected Jog request changed OD");
            }
            require(exchange(0x6041,0,0x40)[8]==0x4b,"Slave stopped serving after Jog Abort");
            std::cout<<"TD006_JOG_SDO_WIRE passed "<<(rotary?"rotary":"linear")<<"\n";
            return 0;
        }
        require(exchange(0x2000,1,0x2f,0)[8]==0x60,"restart clear failed");
        aborted(0x2000,1,0x2f,1,0x06010000);
        require(exchange(0x2000,1,0x40)[12]==0,"rejected write mutated OD");
        aborted(0x6041,0,0x2b,0,0x06010002);
        aborted(0xffff,0,0x23,0,0x06020000); // upstream Abort also normalized
        aborted(0x2000,9,0x40,0,0x06090011);
        aborted(0x2000,1,0x2b,0,0x06070010);
        aborted(0x6060,0,0x2f,8,0x06010000);
        require(exchange(0x6060,0,0x2f,1)[8]==0x60,"PP mode after Abort failed");
        require(exchange(0x216e,1,0x40)[8]==0x4b,"unit read after Abort failed");
        for(auto key:std::vector<std::pair<uint16_t,uint8_t>>{{0x2194,1},{0x2194,2},{0x2194,3},{0x2194,4},
                {0x607d,1},{0x607d,2},{0x6081,0},{0x6083,0},{0x6084,0},{0x60a4,1},
                {0x607f,0},{0x2183,12},{0x60c5,0},{0x60c6,0}}) {
            auto response=exchange(key.first,key.second,0x40);
            require((response[8]&0xe0)==0x40,"startup OD read failed");
        }
        // PDO cycles on the same IPC stream still reach operation enabled.
        for(uint16_t cw:{0x106,0x107,0x10f}) {
            std::this_thread::sleep_for(std::chrono::milliseconds(8));
            auto v=gateway.request({{"op","read"},{"index",0x6081},{"subindex",0}})["data"].get<std::string>();
            char buf[5];snprintf(buf,sizeof(buf),"%02x%02x",cw&255,cw>>8);
            auto r=gateway.request({{"op","cycle"},{"data",std::string(buf)+"01"+"00000000"+v+"00000000000000000000000000"}});
            require(r.contains("data"),"PDO cycle after SDO Abort failed");
        }
        auto r=exchange(0x6041,0,0x40);
        require(((r[12]|(r[13]<<8))&0x6f)==0x27,"operation enabled after Abort failed");
        std::cout<<"SDO Abort wire format, recovery, unchanged OD and PDO continuation passed\n";
        return 0;
    }catch(std::exception const& e){std::cerr<<e.what()<<'\n';return 1;}
}
