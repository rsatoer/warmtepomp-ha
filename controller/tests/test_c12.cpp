#include "warmtepomp.h"
#include <cassert>
#include <cstring>
#include <arpa/inet.h>
#include <sys/time.h>
namespace esphome { std::map<uint32_t, std::vector<uint8_t>> pref_opslag; int pref_syncs=0; ESPPreferences prefs; ESPPreferences *global_preferences=&prefs; uint32_t fake_ms=0; Application App; namespace api{APIServer srv; APIServer *global_api_server=&srv;}
 namespace wifi{WiFiComponent w; WiFiComponent *global_wifi_component=&w;} namespace web_server_base{WebServerBase b; WebServerBase *global_web_server_base=&b;} }
using namespace esphome;
static float p1w=0; static int klok=13*60; static uint32_t klok_ms=0;
static void run(uint32_t tot){ while(fake_ms<tot){ fake_ms+=100; if(fake_ms%10000==0) wpesp::core.p1_ok(p1w);
  if(fake_ms-klok_ms>=60000){klok_ms=fake_ms;klok=(klok+1)%1440;} wpesp::core.zet_klok(klok); wpesp::core.tick(1794500000+fake_ms/1000);} }
static number::Number mk(float v,float lo,float hi,float st){ number::Number n; n.traits={lo,hi,st}; n.state=v; n.hs=true; return n; }
int sock_tx, rs; sockaddr_in esp{};
static void stuur(uint8_t blok,const int16_t *w){ uint8_t p[14]{}; p[0]=1;p[1]=blok; for(int k=0;k<4;k++){p[2+2*k]=w[k]&0xff;p[3+2*k]=(w[k]>>8)&0xff;p[10+k]=1;} sendto(sock_tx,p,14,0,(sockaddr*)&esp,sizeof esp);}
static void dig(uint16_t bits){ uint8_t p[14]{}; p[0]=1;p[1]=0;p[2]=bits&0xff;p[3]=bits>>8; sendto(sock_tx,p,14,0,(sockaddr*)&esp,sizeof esp);}
static uint16_t A=0x0600; static int s6=460;
static void cmi(){ int16_t a[4]={30,60,250,300}; int16_t b[4]={70,(int16_t)s6,0,0}; dig(A); stuur(1,a); stuur(2,b);}
static void loop(uint32_t ms){ uint32_t eind=fake_ms+ms; while(fake_ms<eind){ cmi(); run(std::min(eind,fake_ms+30000)); } }
static auto &c=wpesp::core;
static bool zon(){ return c.status_json().find("\"zon\":true")!=std::string::npos; }
static bool inlog(const char *w){ return c.log_json().find(w)!=std::string::npos; }
static const uint16_t LAADT=0x0600|(1<<11)|(1<<14);
int main(){
  setvbuf(stdout,nullptr,_IONBF,0); output::BinaryOutput bz, led, led2; c.set_versie("c12"); c.set_outputs(&bz,&led,&led2);
  static auto n_node=mk(32,0,62,1), n_poort=mk(5441,1,65535,1);
  text::Text ip_cmi, ip_p1; ip_cmi.state="127.0.0.1"; ip_p1.state=""; c.add_text("ip_cmi",&ip_cmi,""); c.add_text("ip_p1",&ip_p1,""); api::srv.c=true;
  c.add_number("coe_node",&n_node,32);
  int probe=socket(AF_INET,SOCK_DGRAM,0); sockaddr_in a{}; a.sin_family=AF_INET; a.sin_addr.s_addr=htonl(INADDR_LOOPBACK); bind(probe,(sockaddr*)&a,sizeof a);
  socklen_t l=sizeof a; getsockname(probe,(sockaddr*)&a,&l); int poort=ntohs(a.sin_port); close(probe); n_poort.state=poort;
  c.add_number("coe_poort",&n_poort,5441); esp=a; esp.sin_port=htons(5441); sock_tx=socket(AF_INET,SOCK_DGRAM,0);
  // 0. bewaard laadvermogen van voor de herstart (3,0 kW) wordt geladen
  { struct { uint16_t v; float w; } t{1, 3000.0f}; pref_opslag[0x57504C31UL].assign((uint8_t*)&t,(uint8_t*)&t+sizeof t); }
  klok=22*60; loop(60000);
  assert(inlog("Laadvermogen na herstart: 3.0 kW (bewaard)")); assert(std::fabs(c.laad_w()-3000.0f)<1.0f);
  printf("0. na een herstart: bewaard laadvermogen 3,0 kW geladen: ok\n");
  const uint16_t VERW=0x0600|(1<<11);   // compressor voor het verwarmen (A3 zonder A6)

  // 1. nachtlading zoals op 7 december: vooraf 760 W, de compressor loopt op van
  //    2,0 naar 3,5 kW in 63 minuten. Gemiddelde vanaf minuut 5 ongeveer 2,9 kW.
  p1w=760; loop(5*60000);
  A=LAADT; for(int m=0;m<63;m++){ p1w=760+2000+1500.0f*m/62; loop(60000); }
  A=0x0600; p1w=760; loop(60000);
  assert(inlog("Laadvermogen gemeten over 6")); float w1=c.laad_w();
  // verwacht: gemiddelde van minuut 5..62 = 760+2000+1500*(5+62)/2/62 = 3570 -> verschil ongeveer 2810
  assert(w1>2900 && w1<2990); printf("1. nachtlading 63 min: gemeten ongeveer 2,8 kW, gemiddeld nu %.0f W: ok\n", w1);
  assert(pref_opslag.count(0x57504C31UL)==1); printf("   bewaard (WPL1): ok\n");

  // 2. een korte lading (10 min) telt niet mee
  loop(5*60000); A=LAADT; p1w=3000; loop(10*60000); A=0x0600; p1w=760; loop(60000);
  assert(std::fabs(c.laad_w()-w1)<1.0f); printf("2. lading van 10 min: niet gemeten: ok\n");

  // 3. de compressor draaide vlak voor het laden voor het verwarmen: niet meten
  loop(10*60000); A=VERW; p1w=2900; loop(5*60000); A=LAADT; p1w=3500; loop(40*60000); A=0x0600; p1w=760; loop(60000);
  assert(inlog("de compressor draaide vlak voor het laden")); assert(std::fabs(c.laad_w()-w1)<1.0f);
  printf("3. compressor draaide al (verwarmen): niet gemeten: ok\n");

  // 4. een waterkoker vlak voor het laden: het gemiddelde over 2 minuten dempt dat
  loop(10*60000); p1w=760; loop(100000); p1w=2760; loop(20000);
  A=LAADT; p1w=760+3000; loop(30*60000); A=0x0600; p1w=760; loop(60000);
  float w4=c.laad_w(); float d4=(w4-0.7f*w1)/0.3f;
  assert(d4>2500 && d4<3000); printf("4. waterkoker in de 2 min ervoor: gemeten %.1f kW (zonder demping 1,0): ok\n", d4/1000);

  // 5. na een herstart komt het bewaarde laadvermogen terug
  float bewaard; std::memcpy(&bewaard, pref_opslag[0x57504C31UL].data()+4, 4);
  assert(std::fabs(bewaard-w4)<1.0f); printf("5. bewaarde waarde %.0f W = de laatste meting: ok\n", bewaard);
  printf("ALLES OK\n");
}
