#!/usr/bin/env python3
# 18 Aralık — toplantı oturumunun açılışta araç şeması ön yüklemesi (aktarici/toplanti-oturum.py `topo_arac_onyukle`, `bilgi_kaynaklari`, `bilgi_kaynagi_arac`).
# Kök neden: istem "TEK ToolSearch — select:… ; desenli kaynak için ayrıca: +sunucu" diyordu, model '+sunucu'yu select listesine katıyordu; select yalnız tam adı
# eşlediği için kaynak araçları 6 Kasım'dan beri hiç yüklenmedi (veri kartı yok). Denetim: '+' select'e girmez, desen araması ayrı çağrı, ayardaki tam adlar
# (okuma) select'te, tam ad varken sunucu araması yok, '+sunucu' hiç yok (tek başına da bulmuyor), okuma listesi izin denetimini gevşetmez. Yapay sunucu ve araç adları; ağ yok.
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/arac-onyukle.py
import os, re, sys
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
src = open(os.path.join(KOD, "aktarici", "toplanti-oturum.py"), encoding="utf-8").read()
bas = src.index("BILGI_OKUMA_RX = "); son = src.index("# 10 Kasım (dış işler kişiliği")
NS = {"re": re, "os": os, "AYAR": {}, "gizli_acik": lambda: False}
exec(compile(src[bas:son], "toplanti-oturum.py(parça)", "exec"), NS)
HATA = []
def ok(ad, k, ek=""):
    print(("✓ " if k else "✗ ") + ad + (f" — {ek}" if ek and not k else ""))
    if not k: HATA.append(ad)
def secim(metin):  # istemdeki select sorgusunun ad listesi
    m = re.search(r'query "select:([^"]+)"', metin); return m.group(1).split(",") if m else None

DESEN = {"sunucu": "claude.ai Deneme Metrik", "araclar": ["get_*", "list_*", "query_*", "compare_*"], "konu": "deneme metrikleri", "ad": "Deneme"}
TAM = ["get_store_sales", "query_metrics", "list_available_metrics", "compare_channels", "get_full_list", "get_campaign_settings"]
ON = "mcp__claude_ai_Deneme_Metrik__"

# 1. yalnız desenli kaynak (okuma boş): select'te '+' yok, ayrı ikinci çağrı talimatı, birleştirme yasağı yazılı
NS["AYAR"] = {"toplanti_bilgi_kaynaklari": [DESEN], "kisi_kaynaklari": [], "web_arastirma": True, "linkedin_chrome": False}
ist = NS["topo_arac_onyukle"]()
s = secim(ist)
ok("select sorgusu istemde tırnaklı tek parça", s is not None, ist[:200])
ok("select listesinde '+' ile başlayan ad yok", s is not None and not any(x.startswith("+") for x in s), s)
ok("select listesinde Monitor ve web araçları var", s is not None and {"Monitor", "WebSearch", "WebFetch"} <= set(s), s)
ok("desen araması AYRI ikinci ToolSearch çağrısı", 'AYRI bir ToolSearch çağrısı daha yap: query "mcp__claude_ai_Deneme_Metrik", max_results 30' in ist, ist)
ok("sunucu sorgusunu select'e katma ve '+' koyma yasağı yazılı", "select listesine KATMA ve başına '+' koyma" in ist)
ok("istemde '+sunucu' sorgusu yok (tek başına da bir şey bulmuyor)", '"+' not in ist and "+claude_ai" not in ist, ist)
ok("eski 'TEK ToolSearch' + 'ayrıca:' kalıbı yok", "TEK ToolSearch" not in ist and "desenli kaynak araçları için ayrıca" not in ist)
ok("kart turunda tam adla tek select istisnası yazılı", 'select:mcp__<sunucu>__<araç>' in ist)

# 2. tam adlar (okuma) verilince: hepsi select'te, desen araması gereksiz → yok
NS["AYAR"] = {"toplanti_bilgi_kaynaklari": [dict(DESEN, okuma=TAM)], "kisi_kaynaklari": [], "web_arastirma": True, "linkedin_chrome": False}
ist2 = NS["topo_arac_onyukle"](); s2 = secim(ist2) or []
ok("okuma tam adları select'te (sunucu önekiyle)", all(ON + x in s2 for x in TAM), s2)
ok("tam ad varken sunucu araması yok", 'query "mcp__claude_ai_Deneme_Metrik"' not in ist2 and "AYRI bir ToolSearch" not in ist2, ist2)
ok("select'te yineleme yok", len(s2) == len(set(s2)))

# 3. iki kaynak: biri tam adlı, biri yalnız desenli → yalnız desenli olana ayrı arama
NS["AYAR"] = {"toplanti_bilgi_kaynaklari": [dict(DESEN, okuma=TAM), {"sunucu": "claude.ai Ikinci Kaynak", "araclar": ["get_*"], "ad": "İkinci"}], "kisi_kaynaklari": [],
              "web_arastirma": False}
ist3 = NS["topo_arac_onyukle"](); s3 = secim(ist3) or []
ok("ikinci (desenli) kaynak ayrı aramada, birinci select'te", 'query "mcp__claude_ai_Ikinci_Kaynak"' in ist3 and 'query "mcp__claude_ai_Deneme_Metrik"' not in ist3 and ON + "get_store_sales" in s3, ist3)
ok("web kapalıyken select'te web araçları yok", "WebSearch" not in s3 and s3[:1] == ["Monitor"], s3)

# 4. kişi kaynağı varsayılanı (kisi_kaynaklari yok): ücretsiz okuma araçları select'te, '+' yok
NS["AYAR"] = {"web_arastirma": False}
s4 = secim(NS["topo_arac_onyukle"]()) or []
ok("varsayılan kişi kaynağının tam adları select'te", all("mcp__plugin_sales_apollo__" + x in s4 for x in NS["KISI_VARSAYILAN"][0]["okuma"]) and not any(x.startswith("+") for x in s4), s4)

# 5. izin denetimi: okuma listesi gevşetmez
NS["AYAR"] = {"toplanti_bilgi_kaynaklari": [dict(DESEN, okuma=TAM + ["create_campaign", "update_budget", "send_report"])], "kisi_kaynaklari": []}
bk = NS["bilgi_kaynagi_arac"]
ok("okuma listesindeki okuma araçları izinli", all(bk(ON + x)["izinli"] for x in TAM))
ok("okuma listesine yazılsa da yazan araç reddedilir", not any(bk(ON + x)["izinli"] for x in ("create_campaign", "update_budget", "send_report")))
ok("listede olmayan ve desene uymayan araç reddedilir", not bk(ON + "delete_everything")["izinli"] and not bk(ON + "pause_campaign")["izinli"])
ok("başka sunucunun aracı kaynak sayılmaz", bk("mcp__claude_ai_Baska__get_store_sales") is None)

print(f"\n{'HATA: ' + str(len(HATA)) if HATA else 'hepsi geçti'}")
sys.exit(1 if HATA else 0)
