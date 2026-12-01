#include "warmtepomp.h"
#include <cassert>
#include <arpa/inet.h>
#include <sys/time.h>
namespace esphome { std::map<uint32_t, std::vector<uint8_t>> pref_opslag; int pref_syncs=0; ESPPreferences prefs; ESPPreferences *global_preferences=&prefs; uint32_t fake_ms=0; Application App; namespace api{APIServer srv; APIServer *global_api_server=&srv;}
 namespace wifi{WiFiComponent w; WiFiComponent *global_wifi_component=&w;} namespace web_server_base{WebServerBase b; WebServerBase *global_web_server_base=&b;} }
using namespace esphome;
static int klok=10*60; static uint32_t klok_ms=0;
static void run(uint32_t tot){ while(fake_ms<tot){ fake_ms+=100; if(fake_ms%10000==0) wpesp::core.p1_ok(-200);
  if(fake_ms-klok_ms>=60000){klok_ms=fake_ms;klok=(klok+1)%1440;} wpesp::core.zet_klok(klok); wpesp::core.tick(1794500000+fake_ms/1000);} }
static number::Number mk(float v,float lo,float hi,float st){ number::Number n; n.traits={lo,hi,st}; n.state=v; n.hs=true; return n; }
int sock_tx, rs; sockaddr_in esp{};
static void stuur(uint8_t blok,const int16_t *w,const uint8_t *eh){ uint8_t p[14]{}; p[0]=1;p[1]=blok; for(int k=0;k<4;k++){p[2+2*k]=w[k]&0xff;p[3+2*k]=(w[k]>>8)&0xff;p[10+k]=eh[k];} sendto(sock_tx,p,14,0,(sockaddr*)&esp,sizeof esp);}
static void dig(uint16_t bits){ uint8_t p[14]{}; p[0]=1;p[1]=0;p[2]=bits&0xff;p[3]=bits>>8; sendto(sock_tx,p,14,0,(sockaddr*)&esp,sizeof esp);}
static uint16_t A=0x0600; static bool blok3=false;
static void cmi(){ int16_t a[4]={30,60,250,300}; uint8_t e1[4]={1,1,1,1};
  // analoog 5-8: S5, S6, RAS-stand (geen eenheid), F4 laadt tot 52,0
  int16_t b[4]={70,480,0,520}; uint8_t e2[4]={1,1,0,1};
  // analoog 9-12: gewenst kamer 20,5, gewenst aanvoer 28,3, gemeten kamer 19,8, (12 leeg)
  int16_t c3[4]={205,283,198,0}; uint8_t e3[4]={1,1,1,0};
  dig(A); stuur(1,a,e1); stuur(2,b,e2); if(blok3) stuur(3,c3,e3);}
static void loop(uint32_t ms){ uint32_t eind=fake_ms+ms; while(fake_ms<eind){ cmi(); run(std::min(eind,fake_ms+10000)); } }
uint8_t buf[64]; uint16_t uit=0;
static void lees(){ int n; while((n=recv(rs,buf,64,0))>0){ if(buf[1]==0) uit=buf[2]|buf[3]<<8; } }
static bool heeft(const std::string &s,const char *w){ return s.find(w)!=std::string::npos; }
static void actie(const char *a){ wpesp::core.wachtrij("actie",a); }
// nep-C.M.I.: stand per uitgang (0 hand uit, 1 hand aan, 2 auto)
static int cmi_st[7]={9,0,2,2,1,2,2}; static int cmi_verzoeken=0, cmi_zet=0, cmi_ander=0; static bool cmi_weg=false;
static std::string laatste_pad;
int main(){
  setvbuf(stdout,nullptr,_IONBF,0); output::BinaryOutput bz, led, led2; auto &c=wpesp::core; c.set_versie("c8"); c.set_outputs(&bz,&led,&led2);
  static auto n_node=mk(32,0,62,1), n_poort=mk(5441,1,65535,1), n_kmax=mk(120,15,480,1), n_hmax=mk(5,5,240,1);
  text::Text ip_cmi, ip_p1; ip_cmi.state="127.0.0.1"; ip_p1.state=""; c.add_text("ip_cmi",&ip_cmi,""); c.add_text("ip_p1",&ip_p1,""); api::srv.c=true;
  c.add_number("coe_node",&n_node,32); c.add_number("klus_max_min",&n_kmax,120); 
  int probe=socket(AF_INET,SOCK_DGRAM,0); sockaddr_in a{}; a.sin_family=AF_INET; a.sin_addr.s_addr=htonl(INADDR_LOOPBACK); bind(probe,(sockaddr*)&a,sizeof a);
  socklen_t l=sizeof a; getsockname(probe,(sockaddr*)&a,&l); int poort=ntohs(a.sin_port); close(probe); n_poort.state=poort;
  c.add_number("coe_poort",&n_poort,5441); esp=a; esp.sin_port=htons(5441); sock_tx=socket(AF_INET,SOCK_DGRAM,0);
  rs=socket(AF_INET,SOCK_DGRAM,0); sockaddr_in r=a; r.sin_port=htons(poort); bind(rs,(sockaddr*)&r,sizeof r); timeval tv{0,1000}; setsockopt(rs,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof tv);

  // ---------------------------------------------------------------- 1. admin
  assert(!c.admin_ingesteld()); assert(c.login("").empty()); assert(c.login("iets").empty());
  printf("zonder wachtwoord in secrets: niemand is admin: ok\n");
  c.set_admin_wachtwoord("geheim"); assert(c.admin_ingesteld());
  fake_ms=1000; for(int i=0;i<2;i++) assert(c.login("fout").empty());
  std::string t=c.login("geheim"); assert(t.size()==32); assert(c.is_admin(t)); assert(!c.is_admin("")); assert(!c.is_admin(std::string(32,'0')));
  printf("inloggen geeft sleutel van 32 tekens: ok\n");
  for(int i=0;i<5;i++) assert(c.login("fout").empty());
  assert(c.login("geheim").empty()); printf("na 5 keer fout: 1 minuut geblokkeerd, ook met goed wachtwoord: ok\n");
  fake_ms+=61000; std::string t2=c.login("geheim"); assert(t2.size()==32 && t2!=t); assert(c.is_admin(t));
  printf("na een minuut weer: ok\n");
  std::string t3=c.login("geheim"), t4=c.login("geheim"), t5=c.login("geheim");
  assert(!c.is_admin(t)); assert(c.is_admin(t2)&&c.is_admin(t5)); printf("hoogstens 4 sleutels, de oudste vervalt: ok\n");
  c.uitloggen(t5); assert(!c.is_admin(t5)); assert(c.is_admin(t4)); printf("uitloggen: ok\n");
  for(const char *x:{"log_wissen","standaard","herstart","coe_test","coe_test:20","coe_stop","inregel_wis","adm_check"}) assert(wpesp::Core::actie_admin(x));
  for(const char *x:{"ack","boiler_een","klus_start:1","klus_klaar:1.5","klus_annuleer","ond_gedaan","druk_log:1|2|3|4","test_buzzer","test_led","inregel_doel:1"}) assert(!wpesp::Core::actie_admin(x));
  printf("acties: gebruiker mag boiler, klussen, drukken, testen; admin de rest: ok\n");
  fake_ms=0; klok_ms=0;

  // ------------------------------------------------- 2. klus: D7 / D8 / D9
  loop(60000); lees(); assert(!(uit&(0x80|0x100|0x200)));
  actie("klus_start:1"); loop(10000); lees(); assert(uit&0x80); assert(!(uit&0x100));
  std::string st=c.status_json(); assert(heeft(st,"\"sein_comp\":true")); assert(heeft(st,"\"sein_pomp\":false"));
  printf("klus filter 1: compressor uit (D7) meteen: ok\n");
  loop(100000); lees(); assert(!(uit&0x100)); loop(20000); lees(); assert(uit&0x100); assert(!(uit&0x200)); assert(uit&0x80);
  printf("bronpomp uit (D8) na 2 minuten, D9 niet: ok\n");
  actie("klus_klaar:1,6"); loop(10000); lees(); assert(!(uit&0x100)); assert(uit&0x80);
  printf("na de klus: pomp meteen weer aan: ok\n");
  loop(60000); lees(); assert(!(uit&0x80)); printf("compressor mag 1 minuut later weer: ok\n");
  loop(16*60000); actie("klus_sluit"); loop(10000);
  actie("klus_start:2"); loop(130000); lees(); assert(uit&0x80); assert(uit&0x200); assert(!(uit&0x100));
  actie("klus_annuleer"); loop(10000); lees(); assert(!(uit&0x200)); assert(uit&0x80); loop(60000); lees(); assert(!(uit&0x80));
  printf("klus filter 2: D9, en afbreken geeft alles weer vrij: ok\n");
  actie("klus_sluit"); loop(10000);
  n_kmax.state=15; actie("klus_start:1"); loop(14*60000); lees(); assert(uit&0x100);
  loop(2*60000); lees(); assert(!(uit&0x100)); assert(heeft(c.log_json(),"langer dan 15 min"));
  loop(70000); lees(); assert(!(uit&0x80));
  st=c.status_json(); assert(!heeft(st,"\"fase\":1"));
  printf("klus te lang (15 min): afgebroken, pomp en compressor weer vrij: ok\n");
  actie("klus_sluit"); loop(10000); n_kmax.state=120;

  // ------------------------------------------- 3. C.M.I.-waarden analoog 8-11
  st=c.status_json(); assert(heeft(st,"\"uvrx\":{\"vers\":true,\"f4\":52.0"));
  printf("analoog 8 (laadt tot) uit blok 2: ok  %s\n", st.substr(st.find("\"uvrx\""),80).c_str());
  blok3=true; loop(20000); st=c.status_json();
  assert(heeft(st,"\"gk\":20.5")); assert(heeft(st,"\"ga\":28.3")); assert(heeft(st,"\"km\":19.8"));
  printf("analoog 9-11 uit blok 3 (gewenst kamer, gewenst aanvoer, gemeten kamer): ok\n");

  // ------------------------------------------------- 4. handbediening is eruit (C8b)
  actie("hand:6:2"); actie("hand_lees"); loop(5000); assert(!heeft(c.status_json(),"\"hand\":{\"stand\""));
  assert(!wpesp::Core::actie_admin("hand:1:0")); assert(!heeft(c.log_json(),"Handbediening"));
  printf("handbediening via de C.M.I. is eruit: ok\n");

  // ------------------------------------------------- 5. JSON geldig
  { FILE *f=fopen("outstatus_c8.json","w"); fputs(c.status_json().c_str(),f); fclose(f); }
  { FILE *f=fopen("outlog_c8.json","w"); fputs(c.log_json().c_str(),f); fclose(f); }
  { FILE *f=fopen("outhist_c8.json","w"); fputs(c.historie_json().c_str(),f); fclose(f); }
  printf("%s\n", c.log_json().substr(0,1800).c_str());
  printf("ALLES OK\n");
}
