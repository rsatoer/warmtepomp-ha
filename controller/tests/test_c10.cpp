// Host-test C10: regelen per kamer.
#include "warmtepomp.h"
#include <cassert>
#include <arpa/inet.h>
#include <sys/time.h>
namespace esphome { std::map<uint32_t, std::vector<uint8_t>> pref_opslag; int pref_syncs=0; ESPPreferences prefs; ESPPreferences *global_preferences=&prefs; uint32_t fake_ms=0; Application App; namespace api{APIServer srv; APIServer *global_api_server=&srv;}
 namespace wifi{WiFiComponent w; WiFiComponent *global_wifi_component=&w;} namespace web_server_base{WebServerBase b; WebServerBase *global_web_server_base=&b;} }
using namespace esphome;
static int klok=7*60, weekdag=3; static uint32_t klok_ms=0;
static auto &c=wpesp::core;
// kamergegevens zoals de integratie ze stuurt
static std::vector<float> T{20,20,20,20,20,20}, H{50,50,50,50,50,50}, D{20,20,20,20,20,20}, B{0,0,0,0,0,0}, V{0,0,0,0,0,0};
static std::vector<int32_t> S{1,1,1,1,1,1};
static std::vector<std::string> N{"Badkamer","Slaapkamer","Hobby","Flinn","Woonkamer","Keuken"};
static bool stuur_kamers=true; static uint32_t kam_ms=0;
static void kamers(){ c.zet_kamers(T,H,D,S,B,V,N); }
int sock_tx; sockaddr_in esp{}; static uint16_t A=0x0600;
static void dig(uint16_t bits){ uint8_t p[14]{}; p[0]=1;p[1]=0;p[2]=bits&0xff;p[3]=bits>>8; sendto(sock_tx,p,14,0,(sockaddr*)&esp,sizeof esp);}
static void blok(uint8_t b,const int16_t *w){ uint8_t p[14]{}; p[0]=1;p[1]=b; for(int k=0;k<4;k++){p[2+2*k]=w[k]&0xff;p[3+2*k]=(w[k]>>8)&0xff;p[10+k]=1;} sendto(sock_tx,p,14,0,(sockaddr*)&esp,sizeof esp);}
static void cmi(){ int16_t a[4]={30,60,250,300}; int16_t b2[4]={70,480,0,520}; dig(A); blok(1,a); blok(2,b2); }
static void run(uint32_t ms){ uint32_t eind=fake_ms+ms; while(fake_ms<eind){ fake_ms+=100;
  if(fake_ms%10000==0) cmi();
  if(stuur_kamers && fake_ms-kam_ms>=60000){ kam_ms=fake_ms; kamers(); }
  if(fake_ms-klok_ms>=60000){klok_ms=fake_ms;klok=(klok+1)%1440;} c.zet_klok(klok); c.zet_weekdag_esphome(weekdag); c.tick(1794500000+fake_ms/1000);} }
static number::Number mk(float v,float lo,float hi,float st){ number::Number n; n.traits={lo,hi,st}; n.state=v; n.hs=true; return n; }
static std::string st(){ run(2100); return c.status_json(); }
static bool heeft(const std::string &s,const char *w){ return s.find(w)!=std::string::npos; }
static std::string logt(){ return c.log_json(); }
static void zet(const char *k,const char *v){ c.wachtrij(k,v); run(2100); }
// groep g (1-6) uit "kam": zou open en reden
static std::string kamg(int g){ std::string s=st(); size_t p=s.find("\"kam\":"); assert(p!=std::string::npos); size_t q=p; for(int i=0;i<g;i++) q=s.find("{\"n\":",q+1); return s.substr(q, s.find('}',q)-q+1); }
static std::string verdg(int g){ std::string s=st(); size_t p=s.find("\"verd\":"); size_t q=p; for(int i=0;i<g;i++) q=s.find("{\"o\":",q+1); return s.substr(q, s.find('}',q)-q+1); }
int main(){
  setvbuf(stdout,nullptr,_IONBF,0);
  c.set_versie("c10");
  static number::Number n[40]; int i=0;
  auto add=[&](const char *k,float v,float lo,float hi,float stp){ n[i]=mk(v,lo,hi,stp); c.add_number(k,&n[i],v); i++; };
  add("stel_soort",0,0,2,1); add("stel_altijd",56,0,654321,1); add("stel_min_open",2,1,6,1); add("stel_min_tijd",30,0,120,1);
  add("testrun_dagen",0,0,127,1); add("testrun_uur",10,0,23.75,0.25);
  add("regeling",0,0,1,1); add("kamer_marge_onder",0.2,0,2,0.1); add("kamer_marge_boven",0.2,0,2,0.1); add("max_starts",3,0,10,1);
  add("kamer_weg_min",15,5,120,1); add("vocht_duur",30,5,240,1);
  add("ruimte_gewenst",20,15,25,0.5); add("ruimte_min",15,5,20,0.5); add("ruimte_max",25,18,28,0.5); add("koel_min",18,16,22,0.5); add("wacht_ha",5,1,60,1);
  add("coe_node",32,0,62,1);
  int probe=socket(AF_INET,SOCK_DGRAM,0); sockaddr_in a{}; a.sin_family=AF_INET; a.sin_addr.s_addr=htonl(INADDR_LOOPBACK); bind(probe,(sockaddr*)&a,sizeof a);
  socklen_t l=sizeof a; getsockname(probe,(sockaddr*)&a,&l); int poort=ntohs(a.sin_port); close(probe);
  add("coe_poort",poort,1,65535,1); esp=a; esp.sin_port=htons(5441); sock_tx=socket(AF_INET,SOCK_DGRAM,0);
  text::Text ip_cmi, ip_p1; ip_cmi.state="127.0.0.1"; ip_p1.state=""; c.add_text("ip_cmi",&ip_cmi,""); c.add_text("ip_p1",&ip_p1,"");
  api::srv.c=true; c.zet_gemeten(19.5);
  run(70000);

  // 1. regeling woonkamer: kamergegevens komen binnen, maar de HA-schakelaars en de woonkamer tellen
  assert(heeft(logt(),"Kamers: eerste gegevens ontvangen (6 groepen met een kamer)"));
  assert(heeft(st(),"\"kam\":{\"reg\":0,\"pk\":false"));
  assert(c.kamerregeling_tekst()=="Woonkamer");
  assert(std::fabs(c.coe_ana(1)-20.0f)<0.01f);
  printf("1. regeling woonkamer: kamers ontvangen, A1 = 20,0 van de woonkamer: ok\n");

  // 2. per kamer zonder stelmotoren: alleen tonen. Badkamer te warm -> zou dicht na de minimale tijd
  zet("regeling","1");
  assert(heeft(logt(),"Regeling per kamer actief (geen stelmotoren: alleen tonen)"));
  assert(c.kamerregeling_tekst()=="Per kamer, alleen tonen (geen stelmotoren)");
  stuur_kamers=true; T[0]=22; kamers(); run(5000);
  assert(heeft(kamg(1),"\"zo\":true,\"zr\":\"t\""));          // wacht op de minimale tijd (30 min)
  run(31*60000);
  assert(heeft(kamg(1),"\"zo\":false,\"zr\":\"w\""));
  assert(heeft(verdg(1),"\"o\":true"));                       // echt: alles open
  assert(heeft(logt(),"Verdeler: groep 1 (Badkamer) zou dicht (kamer warm genoeg)"));
  assert(std::fabs(c.coe_ana(1)-20.0f)<0.01f);                // UVR blijft op de woonkamer
  printf("2. per kamer zonder stelmotoren: groep 1 zou dicht na 30 min, echt open, UVR = woonkamer: ok\n");

  // 3. hysterese: 19,9 blijft dicht, 19,7 gaat open (marge 0,2)
  T[0]=19.9; kamers(); run(3000); assert(heeft(kamg(1),"\"zo\":false"));
  T[0]=19.7; kamers(); run(3000); assert(heeft(kamg(1),"\"zo\":true,\"zr\":\"k\""));
  printf("3. hysterese 0,2: bij 19,9 dicht, bij 19,7 open: ok\n");

  // 4. stand uit: dicht; onder de bodem open
  S[1]=2; B[1]=16; T[1]=17; kamers(); run(31*60000); assert(heeft(kamg(2),"\"st\":2") && heeft(kamg(2),"\"zo\":false,\"zr\":\"u\""));
  T[1]=15.8; kamers(); run(3000); assert(heeft(kamg(2),"\"zo\":true,\"zr\":\"b\""));
  T[1]=16.3; kamers(); run(3000); assert(heeft(kamg(2),"\"zr\":\"b\""));       // nog binnen 0,5 boven de bodem
  T[1]=16.6; kamers(); run(31*60000); assert(heeft(kamg(2),"\"zo\":false,\"zr\":\"u\""));
  printf("4. stand uit: dicht; onder de bodem (16) open tot 16,5: ok\n");

  // 5. vocht te hoog: pas na 30 minuten open, met melding 17
  V[2]=70; H[2]=80; T[2]=21; kamers(); run(31*60000);
  assert(heeft(kamg(3),"\"vh\":true")); assert(heeft(kamg(3),"\"zr\":\"v\""));
  assert(heeft(logt(),"Melding 17: Luchtvochtigheid te hoog: Hobby"));
  assert(c.melding_tekst().find("Luchtvochtigheid te hoog: Hobby")!=std::string::npos);
  H[2]=68; kamers(); run(3000); assert(heeft(kamg(3),"\"vh\":true"));           // nog niet 5 % lager
  H[2]=60; kamers(); run(3000); assert(heeft(logt(),"Opgelost: Luchtvochtigheid te hoog: Hobby"));
  printf("5. vocht 80 %% boven 70: na 30 min open en melding 17; onder 65 opgelost: ok\n");

  // 6. sensor weg: open en melding 16
  T[3]=-100; kamers(); run(3000);
  assert(heeft(kamg(4),"\"t\":null") && heeft(kamg(4),"\"zr\":\"x\""));
  assert(heeft(logt(),"Melding 16: Kamersensor weg: Flinn"));
  T[3]=19; kamers(); run(3000); assert(heeft(logt(),"Opgelost: Kamersensor weg: Flinn"));
  printf("6. kamersensor weg: open en melding 16, terug: opgelost: ok\n");

  // 7. met stelmotoren (NO): de UVR krijgt de kamer met de grootste vraag
  for(int k=0;k<6;k++){ T[k]=20; D[k]=20; S[k]=1; B[k]=0; V[k]=0; H[k]=50; }
  T[0]=19; D[0]=21;            // badkamer 2 graden tekort
  T[4]=20; D[4]=20.5;          // woonkamer 0,5
  kamers(); zet("stel_soort","1"); run(5000);
  assert(heeft(logt(),"UVR volgt nu kamer Badkamer (19.0 °C, doel 21.0 °C)"));
  assert(std::fabs(c.coe_ana(1)-21.0f)<0.01f && std::fabs(c.coe_ana(5)-19.0f)<0.01f);
  assert(c.kamerregeling_tekst()=="Per kamer, UVR volgt Badkamer");
  D[4]=21.1; T[4]=19.0; kamers(); run(3000); assert(std::fabs(c.coe_ana(1)-21.0f)<0.01f);    // 2,1 < 2,0 + 0,2: blijft
  D[4]=21.5; kamers(); run(3000); assert(std::fabs(c.coe_ana(1)-21.5f)<0.01f);                // 2,5: woonkamer neemt over
  assert(heeft(logt(),"UVR volgt nu kamer Woonkamer"));
  printf("7. met stelmotoren: A1/A5 = badkamer 21,0/19,0; woonkamer neemt pas over bij 0,2 meer: ok\n");

  // 8. buffer: alles warm genoeg, niets altijd open -> de koudste twee blijven open
  zet("stel_altijd","0");
  float tk[6]={1,2,0.5,3,0.2,4}; for(int k=0;k<6;k++){ D[k]=20; T[k]=20+tk[k]; } kamers(); run(32*60000);
  std::string s=st();
  for(int g:{1,2,4,6}) assert(heeft(verdg(g),"\"o\":false"));
  assert(heeft(verdg(5),"\"o\":true") && heeft(verdg(3),"\"o\":true,\"w\":true,\"r\":\"m\""));   // 5: 20,2 is nog binnen de marge
  printf("8. buffer: alleen de twee koudste groepen (5 en 3) blijven open: ok\n");

  // 9. te veel starts: 4 starts in een uur -> een extra groep open
  for(int k=0;k<4;k++){ A|=0x0800; cmi(); run(11000); A&=~0x0800; cmi(); run(11000); }
  run(3000);
  assert(heeft(logt(),"Te veel starts (4 in het laatste uur): 1 extra groep open"));
  assert(heeft(verdg(1),"\"r\":\"p\""));      // groep 1 is nu de koudste dichte groep
  printf("9. 4 starts in een uur: een extra groep open (groep 1, de koudste dichte): ok\n");

  // 10. geen kamergegevens meer: terug naar de woonkamer
  stuur_kamers=false; run(16*60000);
  assert(heeft(logt(),"Regeling: de woonkamer regelt (geen kamergegevens)"));
  assert(heeft(logt(),"UVR volgt weer de woonkamer"));
  assert(std::fabs(c.coe_ana(1)-20.0f)<0.01f);
  for(int g=1;g<=6;g++) assert(heeft(verdg(g),"\"o\":true"));
  printf("10. 16 min geen kamergegevens: woonkamer regelt, A1 = 20,0, alle groepen weer open: ok\n");

  // 11. HA weg: ook terug
  stuur_kamers=true; kamers(); run(3000); assert(c.per_kamer());
  api::srv.c=false; run(6*60000); assert(!c.per_kamer()); assert(heeft(logt(),"(Home Assistant weg)"));
  api::srv.c=true; run(5000); assert(c.per_kamer());
  printf("11. HA weg: woonkamer regelt; HA terug: weer per kamer: ok\n");

  // 12. klep reageert niet: 3 uur open op warmtevraag, compressor aan, kamer niet warmer
  for(int k=0;k<6;k++){ D[k]=20; T[k]=20.5; } T[0]=18; D[0]=21; kamers();
  A|=0x0800; cmi(); run(3*3600000+5*60000);
  assert(heeft(logt(),"Melding 18: Klep reageert niet: Badkamer"));
  T[0]=18.4; kamers(); run(3000); assert(heeft(logt(),"Opgelost: Klep reageert niet: Badkamer"));
  A&=~0x0800; cmi(); run(3000);
  printf("12. klep reageert niet na 3 uur zonder opwarming: melding 18; kamer warmer: opgelost: ok\n");

  // 13. koelen voorbereid: dauwpunt vlak onder de laagste aanvoer -> dicht
  c.vraag_verwarmen(false); c.vraag_koelen(true);
  for(int k=0;k<6;k++){ D[k]=24; T[k]=26; H[k]=50; } H[0]=85; kamers(); run(31*60000);   // badkamer: dauwpunt ~23 >= 18-2
  assert(heeft(kamg(1),"\"zr\":\"d\"")); assert(heeft(kamg(2),"\"zr\":\"k\""));
  c.vraag_koelen(false); c.vraag_verwarmen(true); run(3000);
  printf("13. koelen: kamer met hoog dauwpunt dicht, de rest koelt: ok\n");

  // 14. historie per kamer
  for(int k=0;k<3;k++){ c.sample(); run(1000); }
  std::string h=c.kamer_hist_json(1); assert(heeft(h,"\"g\":1") && heeft(h,"\"t\":[") && heeft(h,"\"k\":["));
  assert(heeft(c.kamer_hist_json(9),"fout"));
  { FILE*f=fopen("out_status_c10_pk.json","w"); std::string j=st(); fputs(j.c_str(),f); fclose(f); }
  printf("14. /api/kamerhist?g=1: temperatuur, doel en klep: ok  %s\n", h.substr(0,90).c_str());

  // 15. terug naar regeling woonkamer: alles zoals C9b
  zet("regeling","0"); run(3000); assert(!c.per_kamer()); assert(std::fabs(c.coe_ana(1)-20.0f)<0.01f);
  printf("15. regeling woonkamer: UVR weer op de woonkamer: ok\n");
  { FILE*f=fopen("out_status_c10.json","w"); std::string j=st(); fputs(j.c_str(),f); fclose(f);
    f=fopen("out_kamerhist_c10.json","w"); j=c.kamer_hist_json(2); fputs(j.c_str(),f); fclose(f); }
  printf("ALLES OK\n");
}
