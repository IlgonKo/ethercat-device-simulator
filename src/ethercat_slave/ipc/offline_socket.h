#pragma once
#include <cerrno>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
#include "kickcat/AbstractSocket.h"

namespace dtc {
// Inherited Unix socketpair for NIC-free frame tests. No listener or privileges.
class OfflineSocket final : public kickcat::AbstractSocket {
    std::chrono::nanoseconds timeout_{};
public:
    void open(std::string const&) override {
        int type=0, domain=0;
        socklen_t size=sizeof(type);
        if (getsockopt(STDIN_FILENO,SOL_SOCKET,SO_TYPE,&type,&size) ||
            getsockopt(STDIN_FILENO,SOL_SOCKET,SO_DOMAIN,&domain,&size) ||
            type!=SOCK_SEQPACKET || domain!=AF_UNIX)
            throw std::runtime_error("Offline mode requires a Unix sequenced socket");
    }
    void setTimeout(std::chrono::nanoseconds timeout) override {timeout_=timeout;}
    void close() noexcept override {}
    int32_t read(void* data,int32_t size) override {
        pollfd fd{STDIN_FILENO,POLLIN,0};
        timespec wait{0,long(timeout_.count())}; // Batch::wait caps this at 1 ms
        if (ppoll(&fd,1,&wait,nullptr)<=0) return -ETIMEDOUT;
        auto n=recv(fd.fd,data,size,MSG_DONTWAIT);
        if (!n) throw std::runtime_error("Offline peer disconnected");
        return int32_t(n);
    }
    int32_t write(void const* data,int32_t size) override {
        return int32_t(send(STDIN_FILENO,data,size,MSG_DONTWAIT|MSG_NOSIGNAL));
    }
};
}
