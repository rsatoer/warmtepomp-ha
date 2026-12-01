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
uint8_t buf[64]; uint16_t uit=0;
static void lees(){ int n; while((n=recv(rs,buf,64,0))>0){ if(buf[1]==0) uit=buf[2]|buf[3]<<8; } }
int main(){
  setvbuf(stdout,nullptr,_IONBF,0); output::BinaryOutput bz, led, led2; auto &c=wpesp::core; c.set_versie("h7"); c.set_outputs(&bz,&led,&led2);
  static auto n_node=mk(32,0,62,1), n_poort=mk(5441,1,65535,1), n_tx=mk(0,1,65535,1);
  text::Text ip_cmi, ip_p1; ip_cmi.state="127.0.0.1"; ip_p1.state=""; c.add_text("ip_cmi",&ip_cmi,""); c.add_text("ip_p1",&ip_p1,""); api::srv.c=true;
  c.add_number("coe_node",&n_node,32);
  // ontvangst-ESP-poort (wat de C.M.I. naar de ESP stuurt) = coe_poort; wat de ESP stuurt lezen we op rs
  int probe=socket(AF_INET,SOCK_DGRAM,0); sockaddr_in a{}; a.sin_family=AF_INET; a.sin_addr.s_addr=htonl(INADDR_LOOPBACK); bind(probe,(sockaddr*)&a,sizeof a);
  socklen_t l=sizeof a; getsockname(probe,(sockaddr*)&a,&l); int poort=ntohs(a.sin_port); close(probe); n_poort.state=poort;
  c.add_number("coe_poort",&n_poort,5441); esp=a; esp.sin_port=htons(5441); sock_tx=socket(AF_INET,SOCK_DGRAM,0);
  rs=socket(AF_INET,SOCK_DGRAM,0); sockaddr_in r=a; r.sin_port=htons(poort); bind(rs,(sockaddr*)&r,sizeof r); timeval tv{0,1000}; setsockopt(rs,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv);
  c.zet_boiler_regie(true);
  loop(60000); lees();
  printf("dig uit %04x\n",uit); assert(uit&8); printf("D3 aan zodra S6 en klok bekend: ok\n");
  // 1. zon: 3 kW teruglevering, 10 min
  printf("t0 %u\n",fake_ms); p1w=-3000; loop(9*60000); lees(); printf("t1 %u uit %04x\n",fake_ms,uit); assert(!(uit&4)); loop(2*60000); lees(); assert(uit&4); printf("zonneladen start na 10 min: ok\n");
  // laden: A3+A6 aan; P1 nu -3000+3500 = +500 afname -> zon ~3,0 kW blijft
  A=0x0600|(1<<11)|(1<<14); p1w=500; loop(15*60000); lees(); assert(uit&4);
  // klaar: A3/A6 uit -> verzoek weg, D2 blijft tot 20 min
  A=0x0600; s6=520; p1w=-3500; loop(2*60000); lees(); assert(uit&4);
  loop(6*60000); lees(); assert(!(uit&4)); printf("zon: klaar na laadbeurt, minimale looptijd 20 min: ok\n");
  // geen nieuwe zonstart binnen het uur (s6 52 > 48 toch al)
  s6=460; loop(20*60000); lees(); assert(!(uit&4)); printf("geen herstart binnen een uur: ok\n");
  // na het uur wel weer; dan zon weg: afname 3000 tijdens laden -> zon 0,5 kW < 1 -> stop na 5 min
  loop(45*60000); lees(); assert(uit&4); A=0x0600|(1<<11)|(1<<14); p1w=3000; loop(4*60000); lees(); assert(uit&4);
  loop(25*60000); lees(); assert(!(uit&4)); printf("zon weg: stop: ok\n");
  // 2. avondcheck 17:00 met s6 44 -> nacht laden 02:00
  A=0x0600; p1w=500; s6=440; klok=16*60+55; loop(10*60000);
  std::string st=c.status_json(); assert(st.find("\"nodig\":true")!=std::string::npos); printf("avondcheck 44 < 45: vannacht laden: ok\n");
  klok=1*60+58; loop(3*60000); lees(); assert(uit&4); printf("nachtladen start 02:00: ok\n");
  // geen start van de UVR binnen 15 min -> niet nodig
  loop(16*60000); lees(); loop(25*60000); lees(); assert(!(uit&4)); assert(c.log_json().find("niet nodig")!=std::string::npos); printf("nachtladen: UVR startte niet -> gestopt: ok\n");
  // 3. avondcheck met 47 -> niet
  s6=470; klok=16*60+58; loop(5*60000); st=c.status_json(); assert(st.find("\"nodig\":false")!=std::string::npos);
  klok=1*60+58; loop(10*60000); lees(); assert(!(uit&4)); printf("avondcheck 47: geen nachtladen: ok\n");
  // 4. schakelaar uit -> D3 uit
  c.zet_boiler_regie(false); loop(60000); lees(); assert(!(uit&8)); c.zet_boiler_regie(true); loop(60000); lees(); assert(uit&8);
  // 5. klok onbekend -> D3 uit
  wpesp::core.zet_klok(-1); klok=-100000; 
  printf("schakelaar: ok\n");
  // 6. H7b: één keer laden met de hand: puls D6 (bit 64) 30 s, D2 aan, stopt na laadbeurt
  s6=500; A=0x0600; klok=10*60; loop(2*60000); lees();
  c.boiler_een(); loop(10000); lees(); assert(uit&64); assert(uit&4); loop(40000); lees(); assert(!(uit&64));
  A=0x0600|(1<<11)|(1<<14); loop(10*60000); lees(); assert(uit&4); assert(c.boiler_een_bezig());
  A=0x0600; s6=521; loop(2*60000); assert(!c.boiler_een_bezig()); loop(25*60000); lees(); assert(!(uit&4));
  assert(std::string(c.boiler_reden())=="geen");
  printf("een keer laden: puls, D2, stopt na laadbeurt: ok\n");
  // 7. doorladen na bewolking: zon start (s6 46), laadt, zon weg -> onderbroken bij 50; zon terug -> start met puls ook al s6 50 > 48
  s6=460; klok=12*60; loop(65*60000); p1w=-3000; loop(11*60000); lees(); assert(uit&4);
  A=0x0600|(1<<11)|(1<<14); p1w=500; loop(5*60000); s6=500; p1w=3200; loop(30*60000); lees(); assert(!(uit&4));
  assert(c.status_json().find("\"onderbr\":true")!=std::string::npos);
  A=0x0600; p1w=-3000; loop(11*60000+30000); lees(); assert(uit&4); 
  assert(c.log_json().find("doorladen")!=std::string::npos);
  printf("doorladen na bewolking: ok\n");
  printf("%s\n", c.log_json().substr(0,2500).c_str());
  printf("ALLES OK\n");
}
