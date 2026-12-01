// Host-test C9b: pinnen instelbaar, relaisbord laag, knop via pin, RGB-kleur.
#include "warmtepomp.h"
#include <cassert>
#include <arpa/inet.h>
#include <sys/time.h>
namespace esphome { std::map<uint32_t, std::vector<uint8_t>> pref_opslag; int pref_syncs=0; ESPPreferences prefs; ESPPreferences *global_preferences=&prefs; uint32_t fake_ms=0; Application App; namespace api{APIServer srv; APIServer *global_api_server=&srv;}
 namespace wifi{WiFiComponent w; WiFiComponent *global_wifi_component=&w;} namespace web_server_base{WebServerBase b; WebServerBase *global_web_server_base=&b;} }
using namespace esphome;
static int klok=7*60, weekdag=2; static uint32_t klok_ms=0;
static auto &c=wpesp::core; static auto &G=wpesp::nep_gpio;
static void run(uint32_t ms){ uint32_t eind=fake_ms+ms; while(fake_ms<eind){ fake_ms+=100;
  if(fake_ms-klok_ms>=60000){klok_ms=fake_ms;klok=(klok+1)%1440;} c.zet_klok(klok); c.zet_weekdag_esphome(weekdag); c.tick(1794500000+fake_ms/1000);} }
static number::Number mk(float v,float lo,float hi,float st){ number::Number n; n.traits={lo,hi,st}; n.state=v; n.hs=true; return n; }
static std::string st(){ run(2100); return c.status_json(); }
static bool heeft(const std::string &s,const char *w){ return s.find(w)!=std::string::npos; }
static std::string logtekst(){ return c.log_json(); }
static void zet(const char *k,const char *v){ c.wachtrij(k,v); run(700); }
static std::string niv(std::initializer_list<int> l){ std::string s; for(int p:l) s+=G.niveau[p]?'1':'0'; return s; }
int main(){
  setvbuf(stdout,nullptr,_IONBF,0);
  c.set_versie("c9b");   // geen set_outputs: alles via de pinnen
  static number::Number n[20]; int i=0;
  auto add=[&](const char *k,float v,float lo,float hi,float stp){ n[i]=mk(v,lo,hi,stp); c.add_number(k,&n[i],v); i++; };
  add("stel_soort",0,0,2,1); add("stel_altijd",56,0,654321,1); add("stel_min_open",2,1,6,1); add("stel_min_tijd",10,0,60,1);
  add("testrun_dagen",1,0,127,1); add("testrun_uur",10,0,23.75,0.25); add("stil_van",0,0,23.75,0.25); add("stil_tot",0,0,23.75,0.25);
  add("coe_node",0,0,62,1); add("relais_laag",0,0,1,1); add("bord",0,0,2,1);
  add("pin_buzzer",23,0,48,1); add("pin_led",2,0,48,1); add("pin_knop",27,0,48,1);
  add("pin_g1",16,0,48,1); add("pin_g2",17,0,48,1); add("pin_g3",18,0,48,1); add("pin_g4",19,0,48,1); add("pin_g5",21,0,48,1); add("pin_g6",22,0,48,1);
  api::srv.c=true;
  run(3000);

  // 1. standaardpinnen bij de start
  assert(G.modus[23]==1 && G.modus[2]==1 && G.modus[27]==2 && G.pulldown[27]);
  for(int p:{16,17,18,19,21,22}) assert(G.modus[p]==1 && !G.niveau[p]);
  assert(heeft(logtekst(),"Pinnen: buzzer 23, led 2, knop 27, groepen 16 17 18 19 21 22"));
  assert(heeft(st(),"\"actief\":[23,2,27,16,17,18,19,21,22]"));
  printf("1. bij de start: buzzer 23, led 2, knop 27 (ingang met pulldown), groepen 16-22 laag: ok\n");

  // 2. buzzer- en led-test op de pinnen; led knippert (heartbeat) op GPIO2
  c.wachtrij("actie","test_buzzer"); run(300); assert(G.niveau[23]);
  bool led_ooit=false; for(int k=0;k<40;k++){ run(100); led_ooit|=G.niveau[2]; } assert(led_ooit);
  printf("2. buzzer-test zet GPIO23 hoog; de led op GPIO2 knippert: ok\n");

  // 3. knop op GPIO27: een korte puls (30 ms) telt niet, 100 ms wel = bevestigen
  api::srv.c=false; run(6*60000); assert(heeft(st(),"\"ack\":false"));
  G.niveau[27]=true; run(100); G.niveau[27]=false; run(300); assert(heeft(st(),"\"ack\":false"));  // te kort: telt niet
  G.niveau[27]=true; run(400); G.niveau[27]=false; run(300);
  assert(heeft(st(),"\"ack\":true"));
  printf("3. knop op GPIO27: een tik van 0,1 s telt niet, 0,4 s bevestigt de melding: ok\n");
  api::srv.c=true; run(10000);

  // 4. NO en NC op de pinnen, en het relaisbord aan bij laag
  zet("stel_soort","1"); c.vraag_groep(2,false); run(11*60000);
  assert(niv({16,17,18,19,21,22})=="001000");
  zet("relais_laag","1"); run(1000); assert(niv({16,17,18,19,21,22})=="110111");
  assert(heeft(logtekst(),"Relaisbord: aan bij laag"));
  printf("4. NO: groep 3 dicht = GPIO18 aan; relaisbord laag: alles omgekeerd: ok\n");
  zet("relais_laag","0"); run(1000); assert(niv({16,17,18,19,21,22})=="001000");

  // 5. pin wisselen: groep 1 van 16 naar 25
  zet("pin_g1","25"); run(1000);
  assert(G.modus[16]==2 && !G.pulldown[16]); assert(G.modus[25]==1);
  assert(heeft(logtekst(),"Pin groep 1: GPIO16 -> GPIO25"));
  c.vraag_groep(0,false); run(11*60000); assert(G.niveau[25] && !G.niveau[16]);
  printf("5. groep 1 naar GPIO25: GPIO16 losgelaten, GPIO25 stuurt: ok\n");

  // 6. dubbel en onveilig weigeren
  zet("pin_g2","25"); assert(n[15].state==17); assert(heeft(logtekst(),"Pin GPIO25 kan niet voor groep 2: al in gebruik voor groep 1"));
  zet("pin_g3","12"); assert(n[16].state==18); assert(heeft(logtekst(),"Pin GPIO12 kan niet voor groep 3: geen veilige pin op deze chip"));
  zet("pin_g4","34"); assert(n[17].state==19);
  zet("pin_knop","34"); assert(n[13].state==34); run(1000); assert(G.modus[34]==2 && G.modus[27]==2 && !G.pulldown[27]);
  zet("pin_g5","2"); assert(n[18].state==21);
  printf("6. dubbele pin, GPIO12, GPIO34 als uitgang en GPIO2 voor een groep geweigerd; knop op GPIO34 mag: ok\n");

  // 7. buzzer uit (0 = geen)
  zet("pin_buzzer","0"); run(1000); assert(G.modus[23]==2);
  G.niveau[23]=false; c.wachtrij("actie","test_buzzer"); run(300); assert(!G.niveau[23]);
  assert(heeft(st(),"\"actief\":[0,2,34,25,17,18,19,21,22]"));
  printf("7. buzzer op geen: GPIO23 losgelaten en niet meer gestuurd: ok\n");

  // 8. RGB-kleur: led-test wit, daarna groen (alles goed)
  c.wachtrij("actie","test_led"); run(200); bool wit=false; for(int k=0;k<10;k++){ run(100); wit|=c.led_rgb()==0xFFFFFF; } assert(wit);
  run(12000); bool groen=false; for(int k=0;k<40;k++){ run(100); groen|=c.led_rgb()==0x00FF00; } assert(groen);
  api::srv.c=false; run(6*60000); bool blauw=false; for(int k=0;k<80;k++){ run(100); blauw|=c.led_rgb()==0x0040FF; } assert(blauw);
  printf("8. RGB-kleur: test wit, goed groen, HA weg blauw: ok\n");
  printf("%s\n", st().substr(st().find("\"pins\""),220).c_str());
  printf("ALLES OK\n");
}
