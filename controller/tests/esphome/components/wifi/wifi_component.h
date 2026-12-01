#pragma once
#include <array>
#include <cstring>
#include <span>
#include <cstdint>
namespace esphome { namespace network {
static constexpr size_t IP_ADDRESS_BUFFER_SIZE = 40;
struct IPAddress { const char *s; bool is_set() const {return s && *s;} char *str_to(char *b) const { std::strcpy(b,s); return b; } };
using IPAddresses = std::array<IPAddress,5>; }
namespace wifi {
static constexpr size_t SSID_BUFFER_SIZE = 33;
struct WiFiComponent { bool is_connected() const {return true;} network::IPAddresses get_ip_addresses(){ return {network::IPAddress{"192.168.1.160"},{""},{""},{""},{""}}; }
  const char *wifi_ssid_to(std::span<char,SSID_BUFFER_SIZE> b){ std::strcpy(b.data(),"Thuis \"net\""); return b.data(); } int8_t wifi_rssi(){return -61;} };
extern WiFiComponent *global_wifi_component; }}
