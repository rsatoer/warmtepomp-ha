#pragma once
// Stub voor de host-test: lwip-namen naar POSIX.
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#define lwip_socket socket
#define lwip_sendto sendto
#define lwip_close close
#define lwip_bind bind
#define lwip_recvfrom recvfrom
