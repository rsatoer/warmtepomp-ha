#pragma once
#include <string>
namespace esphome { namespace text {
class Text;
struct TextCall { Text *t; std::string v; TextCall &set_value(const std::string &x){v=x;return *this;} void perform(); };
class Text { public: std::string state; TextCall make_call(){return {this};} };
inline void TextCall::perform(){ t->state=v; }
}}
