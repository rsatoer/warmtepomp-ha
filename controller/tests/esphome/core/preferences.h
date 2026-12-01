#pragma once
// Stub voor de host-test: voorkeuren in het geheugen.
#include <cstdint>
#include <cstring>
#include <map>
#include <vector>
namespace esphome {
extern std::map<uint32_t, std::vector<uint8_t>> pref_opslag;
extern int pref_syncs;
class ESPPreferenceObject {
 public:
  ESPPreferenceObject() = default;
  explicit ESPPreferenceObject(uint32_t k) : k_(k), ok_(true) {}
  template<typename T> bool save(const T *src) {
    if (!ok_) return false;
    pref_opslag[k_].assign((const uint8_t *) src, (const uint8_t *) src + sizeof(T));
    return true;
  }
  template<typename T> bool load(T *dest) {
    auto it = pref_opslag.find(k_);
    if (!ok_ || it == pref_opslag.end() || it->second.size() != sizeof(T)) return false;
    std::memcpy(dest, it->second.data(), sizeof(T));
    return true;
  }
 private:
  uint32_t k_{0};
  bool ok_{false};
};
struct ESPPreferences {
  template<typename T> ESPPreferenceObject make_preference(uint32_t type) { return ESPPreferenceObject(type); }
  bool sync() { pref_syncs++; return true; }
};
extern ESPPreferences *global_preferences;
}  // namespace esphome
