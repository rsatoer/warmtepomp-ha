#pragma once
namespace esphome { namespace output {
class BinaryOutput { public: bool st=false; int wissel=0; virtual void set_state(bool s){ if(s!=st) wissel++; st=s;} void turn_off(){set_state(false);} };
}}
