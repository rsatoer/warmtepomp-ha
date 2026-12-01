#pragma once
#include <cstdint>
#include <cstddef>
#include <cstring>
#include <span>
#include <string>
#include <map>
#include <vector>
enum http_method { HTTP_GET = 1, HTTP_POST = 3 };
namespace esphome {
struct StringRef { const char *p; size_t n; const char *c_str() const {return p;} size_t size() const {return n;} };
namespace web_server_idf {
struct AsyncWebServerResponse { int code; std::string type, body; std::map<std::string,std::string> hdr; void addHeader(const char*k,const char*v){hdr[k]=v;} };
struct AsyncWebServerRequest {
  static constexpr size_t URL_BUF_SIZE = 513;
  std::string url; http_method m; std::map<std::string,std::string> args, headers; AsyncWebServerResponse *sent=nullptr; int code=0; std::string plain;
  http_method method() const {return m;}
  StringRef url_to(std::span<char, URL_BUF_SIZE> b) const { std::strcpy(b.data(), url.c_str()); return {b.data(), url.size()}; }
  bool hasArg(const char*k){return args.count(k);} std::string arg(const char*k){return args.count(k)?args[k]:"";}
  bool hasHeader(const char*k) const {return headers.count(k);}
  AsyncWebServerResponse *beginResponse(int c,const char*t,const uint8_t*d,size_t n){ auto*r=new AsyncWebServerResponse{c,t,std::string((const char*)d,n)}; return r; }
  AsyncWebServerResponse *beginResponse(int c,const char*t,const std::string &s){ return new AsyncWebServerResponse{c,t,s}; }
  void send(AsyncWebServerResponse*r){sent=r;code=r->code;}
  void send(int c,const char* =nullptr,const char*p=nullptr){code=c; if(p) plain=p;}
};
struct AsyncWebHandler { virtual ~AsyncWebHandler(){} virtual bool canHandle(AsyncWebServerRequest*) const {return false;} virtual void handleRequest(AsyncWebServerRequest*){} };
}
using AsyncWebHandler = web_server_idf::AsyncWebHandler;
namespace web_server_base { struct WebServerBase { std::vector<AsyncWebHandler*> h; void add_handler(AsyncWebHandler*x){h.push_back(x);} }; extern WebServerBase *global_web_server_base; }
}
