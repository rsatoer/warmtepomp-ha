#pragma once
#include <mutex>
namespace esphome {
class Mutex { public: Mutex()=default; Mutex(const Mutex&)=delete; void lock(){m.lock();} void unlock(){m.unlock();} private: std::mutex m; };
inline uint32_t random_uint32(){static uint32_t x=12345;x=x*1103515245u+12345u;return x;}
class LockGuard { public: LockGuard(Mutex &m):m_(m){m_.lock();} ~LockGuard(){m_.unlock();} private: Mutex &m_; };
}
