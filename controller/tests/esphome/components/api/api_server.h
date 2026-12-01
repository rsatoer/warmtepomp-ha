#pragma once
namespace esphome { namespace api { struct APIServer { bool c=false; bool is_connected() const {return c;} }; extern APIServer *global_api_server; }}
