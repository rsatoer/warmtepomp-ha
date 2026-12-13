#include "warmtepomp.h"
#include <cassert>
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
  setvbuf(stdout,nullptr,_IONBF,0); output::BinaryOutput bz, led, led2; c.set_versie("c11"); c.set_outputs(&bz,&led,&led2);
  static auto n_node=mk(32,0,62,1), n_poort=mk(5441,1,65535,1), n_buf=mk(1,0,1,1), n_stopkw=mk(0.5,0,3,0.1), n_stopmin=mk(5,1,30,1), n_loop=mk(20,5,60,1);
  text::Text ip_cmi, ip_p1; ip_cmi.state="127.0.0.1"; ip_p1.state=""; c.add_text("ip_cmi",&ip_cmi,""); c.add_text("ip_p1",&ip_p1,""); api::srv.c=true;
  c.add_number("coe_node",&n_node,32); c.add_number("buffer",&n_buf,1); c.add_number("buffer_stop_kw",&n_stopkw,0.5);
  c.add_number("buffer_stop_min",&n_stopmin,5); c.add_number("buffer_min_loop",&n_loop,20);
  int probe=socket(AF_INET,SOCK_DGRAM,0); sockaddr_in a{}; a.sin_family=AF_INET; a.sin_addr.s_addr=htonl(INADDR_LOOPBACK); bind(probe,(sockaddr*)&a,sizeof a);
  socklen_t l=sizeof a; getsockname(probe,(sockaddr*)&a,&l); int poort=ntohs(a.sin_port); close(probe); n_poort.state=poort;
  c.add_number("coe_poort",&n_poort,5441); esp=a; esp.sin_port=htons(5441); sock_tx=socket(AF_INET,SOCK_DGRAM,0);
  c.zet_boiler_regie(true);
  loop(60000);

  // 1. laadvermogen meten: 4 kW teruglevering, laden begint, P1 gaat naar 0 -> 4 kW verschil
  p1w=-4000; loop(11*60000); assert(zon()); printf("1a. zonneladen gestart bij 4 kW: ok\n");
  A=LAADT; p1w=0; loop(6*60000);
  // C12: niet meer na 5 minuten meten, maar aan het eind van de lading
  assert(!inlog("Laadvermogen gemeten")); assert(std::fabs(c.laad_w()-3500.0f)<1.0f);
  printf("1b. C12: na 5 minuten nog niets gemeten (dat gebeurt aan het eind), 3,5 kW: ok\n");

  // 2. buffer: de wasmachine gaat aan na 7 minuten laden. Overschot 3,5 - 2,5 = 1,0 kW, onder 2,0
  p1w=2500; loop(11*60000); assert(zon()); printf("2a. 13 min laden, waarvan 11 min te weinig overschot: nog niet stoppen (minimale looptijd 20): ok\n");
  loop(9*60000); assert(!zon()); assert(inlog("(boiler als buffer)")); assert(inlog("onder 2.0 kW"));
  printf("2b. na de minimale looptijd gestopt (boiler als buffer): ok\n");
  A=0x0600; loop(60000); assert(inlog("Laadvermogen niet gemeten: de controller stopte het zonneladen"));
  printf("2c. C12: die lading telt niet mee voor het laadvermogen: ok\n");

  // 3. wasmachine klaar, de zon is er weer: doorladen tot vol (na 10 min genoeg)
  p1w=-3300; loop(11*60000); assert(zon()); assert(inlog("doorladen"));
  printf("3. weer genoeg zon: doorladen: ok\n");

  // 4. een korte piek (waterkoker, 3 min) stopt niet
  A=LAADT; p1w=100; loop(25*60000); p1w=2000; loop(3*60000); p1w=100; loop(10*60000); assert(zon());
  printf("4. korte piek van 3 min: blijft laden: ok\n");
  A=0x0600; s6=520; p1w=-3500; loop(10*60000); assert(!zon());

  // 5. starten bij 2,5 kW, een beetje van het net bijhalen mag
  s6=460; klok=12*60; p1w=0; loop(65*60000); p1w=-2300; loop(15*60000); assert(!zon());
  printf("5a. 2,3 kW teruglevering: geen start (grens 2,5): ok\n");
  p1w=-2600; loop(11*60000); assert(zon()); printf("5b. 2,6 kW: start: ok\n");
  A=LAADT; p1w=1050; loop(40*60000); assert(zon());
  printf("5c. laden haalt 1,05 kW van het net (overschot 2,6 kW): laadt door: ok\n");

  // 6. buffer uit: alleen de oude regel (overschot onder 1 kW)
  n_buf.state=0; p1w=2500; loop(40*60000); assert(zon());
  printf("6. buffer uit: overschot ongeveer 1,0 kW, laadt door (zoals C10): ok\n");
  printf("ALLES OK\n");
}
