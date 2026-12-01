#pragma once
namespace esphome { struct Application { int reboots=0; void safe_reboot(){reboots++;} }; extern Application App; }
