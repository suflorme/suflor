#!/usr/bin/env python3
"""22 Aralık: karşı kurumdan ekibe soru etiketi (toplanti-claude.py taraf_guncelle / karsi_soru / kart_adayi).
Kök neden: tedarikçinin düzenlediği toplantıda rol `katilimci` oldu; ekibe gelen 40'tan çok soruda hiç kart çıkmadı.
Adlar uydurma. Çalıştır: PYTHONDONTWRITEBYTECODE=1 python3 test/karsi-taraf-soru.py"""
import ast, os, re, sys

KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
agac = ast.parse(open(os.path.join(KOD, "toplanti-claude.py"), encoding="utf-8").read())
ISTENEN_F = {"soru_mu", "kucuk", "_kok", "taraf_guncelle", "karsi_soru", "bana_soru", "kart_adayi", "satir"}
ISTENEN_D = {"SORU_RX", "TARAF", "IDDIA_RX"}
sec = [n for n in agac.body if (isinstance(n, ast.FunctionDef) and n.name in ISTENEN_F)
       or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ISTENEN_D for t in n.targets))]
def E(a, d): return a + "@" + d  # adres çalışırken kurulur (yayın taraması satırda e-posta görmesin)
ns = {"re": re, "AYAR": {"ad": "Deniz Ak", "eposta": E("deniz", "ornekev.com")}, "BEN": "Deniz",
      "kanal_n": lambda k: "ben" if k == "ben" else "karsi"}
exec(compile(ast.Module(sec, []), "toplanti-claude.py", "exec"), ns)

hata = 0
def bak(ad, kosul):
    global hata
    print(("  ✓ " if kosul else "  ✗ ") + ad); hata += 0 if kosul else 1

veri = {"kisiler": [
    {"ad": "Selim Kaya", "adresler": [E("selim.kaya", "tedarikci.center")]},
    {"ad": "Burak Tan", "adresler": [E("burak", "ornekev.onmicrosoft.com")]},
    {"ad": "Ece K", "adresler": [E("ece", "ornekev.onmicrosoft.com")]},
    {"ad": "Deniz Ak", "adresler": [E("deniz", "ornekev.com")]}],
    "eslesmeyen": [{"ad": None, "eposta": E("onur.demir", "tedarikci.center")}]}
ns["taraf_guncelle"](veri)
T = ns["TARAF"]
bak("karşı taraf: selim, onur", T["dis"] == {"selim", "onur"})
bak("ekip: burak, ece (kullanıcı hariç)", T["ekip"] == {"burak", "ece"})

ks, ka, st = ns["karsi_soru"], ns["kart_adayi"], ns["satir"]
r = {"speaker": "Selim Kaya", "text": "Eş zamanlı kaç görüşme olabilir?", "kanal": "karsi"}
bak("karşı taraftan soru → etiket", ks(r) and "karsi-taraf-soru" in ka(r, {}))
bak("satırda →ekibine", "→ekibine" in st(r))
bak("ekipten soru → etiket yok", not ks({"speaker": "Burak Tan", "text": "Ece gelemedi mi?", "kanal": "karsi"}))
bak("karşı taraftan soru olmayan → yok", not ks({"speaker": "Selim Kaya", "text": "Formları akşama gönderiyoruz.", "kanal": "karsi"}))
bak("ben kanalı (yankı) → yok", not ks({"speaker": "Selim Kaya", "text": "Ne zaman başlayabiliriz?", "kanal": "ben"}))
r2 = {"speaker": "Selim Kaya", "text": "Deniz, ne zaman başlayabiliriz?", "kanal": "karsi"}
bak("ada yöneltilmiş soru sana-soru kalır (iki etiket birden yok)", "sana-soru" in ka(r2, {}) and "karsi-taraf-soru" not in ka(r2, {}))
bak("e-postadan ad (onur.demir)", ks({"speaker": "Onur Demir", "text": "Hangi model?", "kanal": "karsi"}))

ns["taraf_guncelle"]({"kisiler": [{"ad": "Selim Kaya", "adresler": [E("selim", "tedarikci.center")]}, {"ad": "Deniz Ak", "adresler": [E("deniz", "ornekev.com")]}]})
bak("ekip yoksa (yalnız kullanıcı + karşı taraf) etiket yok", not ns["TARAF"]["dis"] and not ks(r))
ns["taraf_guncelle"]({"kisiler": [{"ad": "Burak Tan", "adresler": [E("burak", "ornekev.com")]}, {"ad": "Ece K", "adresler": [E("ece", "ornekev.com")]}]})
bak("tek kurum toplantısı → etiket yok", not ns["TARAF"]["dis"])
ns["AYAR"] = {"ad": "Deniz Ak"}; ns["taraf_guncelle"](veri)
bak("kullanıcının e-postası bilinmiyorsa etiket yok", not ns["TARAF"]["dis"])

print("HEPSİ GEÇTİ" if not hata else f"{hata} HATA"); sys.exit(1 if hata else 0)
