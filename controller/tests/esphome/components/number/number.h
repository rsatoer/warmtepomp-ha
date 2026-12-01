#pragma once
#include <cmath>
namespace esphome { namespace number {
struct NumberTraits { float mn=0,mx=100,st=1; float get_min_value() const {return mn;} float get_max_value() const {return mx;} float get_step() const {return st;} };
class Number;
struct NumberCall { Number *n; float v=NAN; NumberCall &set_value(float x){v=x;return *this;} void perform(); };
class Number { public: float state=NAN; bool hs=false; NumberTraits traits; bool has_state() const {return hs;} NumberCall make_call(){return {this};} };
inline void NumberCall::perform(){ n->state=v; n->hs=true; }
}}
