// Host-test C9: verdeler met zes stelmotoren en de buzzer 's nachts stil.
#include "warmtepomp.h"
#include <cassert>
#include <arpa/inet.h>
#include <sys/time.h>
namespace esphome { std::map<uint32_t, std::vector<uint8_t>> pref_opslag; int pref_syncs=0; ESPPreferences prefs; ESPPreferences *global_preferences=&prefs; uint32_t fake_ms=0; Application App; namespace api{APIServer srv; APIServer *global_api_server=&srv;}
 namespace wifi{WiFiComponent w; WiFiComponent *global_wifi_component=&w;} namespace web_server_base{WebServerBase b; WebServerBase *global_web_server_base=&b;} }
using namespace esphome;
static int klok=7*60, weekdag=2; static uint32_t klok_ms=0;   // maandag 07:00
static auto &c=wpesp::core;
static void run(uint32_t ms){ uint32_t eind=fake_ms+ms; while(fake_ms<eind){ fake_ms+=100;
  if(fake_ms-klok_ms>=60000){klok_ms=fake_ms;klok=(klok+1)%1440;} c.zet_klok(klok); c.zet_weekdag_esphome(weekdag); c.tick(1794500000+fake_ms/1000);} }
static number::Number mk(float v,float lo,float hi,float st){ number::Number n; n.traits={lo,hi,st}; n.state=v; n.hs=true; return n; }
static output::BinaryOutput g[6], bz, led;
static std::string st(){ run(2100); return c.status_json(); }
static bool heeft(const std::string &s,const char *w){ return s.find(w)!=std::string::npos; }
static std::string stroom(){ std::string s; for(auto &o:g) s+=o.st?'1':'0'; return s; }
static std::string logtekst(){ return c.log_json(); }
static void zet(const char *k,const char *v){ c.wachtrij(k,v); run(200); }
int main(){
  setvbuf(stdout,nullptr,_IONBF,0);
  c.set_versie("c9"); c.set_outputs(&bz,nullptr,&led); c.set_groep_outputs(&g[0],&g[1],&g[2],&g[3],&g[4],&g[5]);
  static auto n_soort=mk(0,0,2,1), n_altijd=mk(56,0,654321,1), n_minopen=mk(2,1,6,1), n_mintijd=mk(10,0,60,1),
              n_odag=mk(1,0,127,1), n_ouur=mk(10,0,23.75,0.25), n_svan=mk(0,0,23.75,0.25), n_stot=mk(0,0,23.75,0.25), n_node=mk(0,0,62,1);
  c.add_number("stel_soort",&n_soort,0); c.add_number("stel_altijd",&n_altijd,56); c.add_number("stel_min_open",&n_minopen,2);
  c.add_number("stel_min_tijd",&n_mintijd,10); c.add_number("testrun_dagen",&n_odag,1); c.add_number("testrun_uur",&n_ouur,10);
  c.add_number("stil_van",&n_svan,0); c.add_number("stil_tot",&n_stot,0); c.add_number("coe_node",&n_node,0);
  api::srv.c=true;
  run(5000);

  // 1. standaard: geen stelmotoren
  assert(stroom()=="000000"); assert(c.verdeler_tekst()=="Geen stelmotoren: alle groepen open");
  assert(heeft(st(),"\"verd\":{\"soort\":0,\"oef\":0,"));
  c.vraag_groep(2,false); run(2000); assert(stroom()=="000000");
  printf("1. zonder stelmotoren: alle uitgangen uit, ook als HA een groep dicht vraagt: ok\n");

  // 2. NO: open = geen stroom; dicht wacht op de minimale tijd (10 min na de start)
  zet("stel_soort","1"); run(2000);
  assert(heeft(logtekst(),"stelmotoren NO (stroomloos open), alle groepen open"));
  assert(stroom()=="000000"); assert(c.groep_open(2));
  assert(heeft(st(),"{\"o\":true,\"w\":false,\"r\":\"t\",\"s\":false}"));
  printf("2. NO aan: alles open; groep 3 dicht gevraagd, wacht op de minimale tijd: ok\n");
  run(10*60000); assert(!c.groep_open(2)); assert(stroom()=="001000");
  assert(heeft(logtekst(),"Verdeler: groep 3 (hobby) dicht (Home Assistant)"));
  printf("   na 10 minuten dicht: GPIO groep 3 hoog (stroom = dicht bij NO): ok\n");

  // 3. altijd open: 5 en 6
  c.vraag_groep(4,false); c.vraag_groep(5,false); run(2000);
  assert(c.groep_open(4)&&c.groep_open(5)); assert(heeft(st(),"{\"o\":true,\"w\":false,\"r\":\"a\",\"s\":false}"));
  printf("3. woonkamer en keuken (5, 6) blijven open, ook als HA dicht vraagt: ok\n");

  // 4. openen mag meteen
  c.vraag_groep(2,true); run(2000); assert(c.groep_open(2)); assert(stroom()=="000000");
  printf("4. openen gaat meteen, zonder wachttijd: ok\n");

  // 5. minimaal open: altijd open leeg, alles dicht gevraagd -> 2 blijven open (6 en 5)
  zet("stel_altijd","0"); for(int i=0;i<6;i++) c.vraag_groep(i,false); run(11*60000);
  { int n=0; for(int i=0;i<6;i++) n+=c.groep_open(i); assert(n==2); assert(c.groep_open(5)&&c.groep_open(4)); }
  assert(stroom()=="111100"); assert(heeft(st(),"\"r\":\"m\""));
  printf("5. nooit alles dicht: minimaal 2 open (groep 6 en 5): ok  %s\n", c.verdeler_tekst().c_str());
  zet("stel_min_open","3"); run(2000); assert(c.groep_open(3)); assert(stroom()=="111000");
  printf("   minimaal 3: groep 4 gaat ook open: ok\n");

  // 6. HA weg: na 5 minuten alle groepen open
  int w0=bz.wissel; api::srv.c=false; run(4*60000); assert(!c.groep_open(0));
  run(2*60000+5000); for(int i=0;i<6;i++) assert(c.groep_open(i)); assert(stroom()=="000000");
  assert(heeft(logtekst(),"Home Assistant weg: alle groepen van de verdeler open"));
  assert(bz.wissel>w0);
  printf("6. Home Assistant weg (na 5 min): alle groepen open, en de buzzer gaat (overdag): ok\n");
  api::srv.c=true; run(5000);

  // 7. NC: open = stroom
  zet("stel_soort","2"); run(2000); assert(stroom()=="111111");
  assert(heeft(logtekst(),"stelmotoren NC (stroomloos dicht), alle groepen open"));
  c.vraag_groep(0,false); run(11*60000); assert(!c.groep_open(0)); assert(stroom()=="011111");
  printf("7. NC: open = stroom op de stelmotor, dicht = geen stroom: ok\n");
  zet("stel_soort","0"); run(2000); assert(stroom()=="000000");
  printf("   terug naar 0: alle uitgangen uit: ok\n");

  // 8a. testrun alleen op woensdag (bit 2): op maandag gebeurt niets
  zet("testrun_dagen","4"); { int q0=((klok+2)/15+1)*15; char u0[16]; std::snprintf(u0,sizeof u0,"%.2f",q0/60.0); zet("testrun_uur",u0);
    run((uint32_t)(q0-klok+2)*60000); assert(!heeft(logtekst(),"testrun begint")); }
  zet("testrun_dagen","5");   // maandag en woensdag
  printf("8a. testrun alleen op de aangevinkte dagen (woensdag: niet op maandag): ok\n");
  // 8. oefenen: maandag om het ingestelde uur, elke groep 10 minuten de andere kant op
  zet("stel_soort","1"); zet("stel_altijd","56"); zet("stel_min_open","2");
  c.vraag_groep(0,true); c.vraag_groep(1,false); run(11*60000);   // groep 2 dicht
  printf("   klok %02d:%02d, weekdag %d\n", klok/60, klok%60, weekdag);
  int q=((klok+2)/15+1)*15; char u[16]; std::snprintf(u,sizeof u,"%.2f",q/60.0); zet("testrun_uur",u);
  run((uint32_t)(q-klok+1)*60000); assert(heeft(logtekst(),"testrun begint"));
  assert(!c.groep_open(0)); assert(heeft(logtekst(),"groep 1 (bad) dicht (testrun)"));
  printf("8. oefenen begint: groep 1 (open) gaat 10 min dicht: ok  %s\n", c.verdeler_tekst().c_str());
  run(10*60000); assert(c.groep_open(0)); assert(c.groep_open(1));
  assert(heeft(logtekst(),"groep 2 (slaapkamer) open (testrun)"));
  printf("   daarna groep 2 (dicht) 10 min open: ok\n");
  run(50*60000); assert(heeft(logtekst(),"Verdeler: testrun klaar")); assert(!c.groep_open(1)); assert(c.groep_open(0));
  printf("   na zes groepen klaar, alles terug in de gewone stand: ok\n");
  run(2*60000);
  { std::string l=logtekst(); size_t n=0,p=0; while((p=l.find("testrun begint",p))!=std::string::npos){n++;p++;} assert(n==1); }
  printf("   maar één keer per dag: ok\n");

  // 9. buzzer 's nachts stil
  std::snprintf(u,sizeof u,"%.2f",(klok/15)*15/60.0); zet("stil_van",u); std::snprintf(u,sizeof u,"%.2f",((klok/15)*15+120)/60.0); zet("stil_tot",u);
  c.wachtrij("actie","test_buzzer"); run(300); assert(bz.st);
  printf("9. buzzer-test werkt ook in de stille uren: ok\n");
  run(10000); assert(!bz.st);
  int w1=bz.wissel; api::srv.c=false; run(8*60000); assert(bz.wissel==w1 && !bz.st);
  printf("10. Home Assistant weg in de stille uren: buzzer blijft stil: ok\n");
  api::srv.c=true; run(5000);
  assert(heeft(st(),"\"verd\":{\"soort\":1,"));
  printf("%s\n", st().substr(st().find("\"verd\""),200).c_str());
  printf("ALLES OK\n");
}
