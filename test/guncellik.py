#!/usr/bin/env python3
# Güncellik ve ilgi katmanı (yapi.guncellik, davet_gundemi, guncellik_blogu, guncellik_karne): yapay toplantı — gündemli davet, cevaplanmış e-posta, açık e-posta,
# bilgi e-postası. Aday yalnız e-posta konularıdır (karar/iş kaydı yok). Beklenen: davet gündemi omurga; bitmiş e-posta açık diye çıkmaz; her aday için karne satırı (metin yok).
#   PYTHONDONTWRITEBYTECODE=1 python3 test/guncellik.py      (kaldı → çıkış 1)
import datetime, json, os, shutil, sys, tempfile
sys.dont_write_bytecode = True; KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, KOD)
import yapi
AT = "@"
hata = []
def bak(ad, k, ek=""):
    print(("✓ " if k else "✗ ") + ad + (f" — {ek}" if ek and not k else ""))
    if not k: hata.append(ad)
# 1. davet gündemi ayrıştırma
NOT = ("12 Kasım 2026 · 07.00–08.00 PST / 18.00–19.00 TSİ\r\n\r\nGündem\r\n\r\n18.00 · 5 dk\r\nAçılış\r\n18.05 · 10 dk\r\nMevcut organizasyon yapısı\r\n18.15 · 15 dk\r\n"
       "Hedeflenen organizasyon yapısı\r\n18.30 · 20 dk\r\nOrganizasyon yapısına ilişkin tartışma ve kararlar\r\n18.50 · 10 dk\r\nTeknik konular\r\n\r\n  *   Workspace acil durum hesabının açılması\r\n"
       "  *   Kullanılmayan hesapların askıya alınması / kapatılması\r\n\r\nÖn okuma (isteğe bağlı)\r\n• PDF<https://ornek.test/x>\r\n\r\n________________\r\nMicrosoft Teams toplantısı\r\nKatıl: https://ornek.test")
g = yapi.davet_gundemi(NOT)
bak("davet gündemi: saat satırı + başlık satırı, süre, alt maddeler; tarih satırı, ön okuma ve katılım bloğu girmez",
    [(x["no"], x["saat"], x["dk"], x["baslik"]) for x in g] == [(1, "18.00", 5, "Açılış"), (2, "18.05", 10, "Mevcut organizasyon yapısı"), (3, "18.15", 15, "Hedeflenen organizasyon yapısı"),
                                                                (4, "18.30", 20, "Organizasyon yapısına ilişkin tartışma ve kararlar"), (5, "18.50", 10, "Teknik konular")]
    and g[4]["alt"] == ["Workspace acil durum hesabının açılması", "Kullanılmayan hesapların askıya alınması / kapatılması"], g)
bak("davet gündemi: numaralı/işaretli liste ve '(10 dk)' süre eki", [(x["baslik"], x["dk"]) for x in yapi.davet_gundemi("Gündem:\n1. Bütçe durumu (10 dk)\n2. Tedarikçi seçimi\n- alt madde")] ==
    [("Bütçe durumu", 10), ("Tedarikçi seçimi", None), ("alt madde", None)] or [(x["baslik"], x["dk"]) for x in yapi.davet_gundemi("Gündem:\n1. Bütçe durumu (10 dk)\n2. Tedarikçi seçimi")] == [("Bütçe durumu", 10), ("Tedarikçi seçimi", None)])
bak("davet gündemi: başlıksız iki işaretli madde gündemdir; tek madde ya da düz metin değildir", len(yapi.davet_gundemi("- Bütçe\n- Plan")) == 2 and yapi.davet_gundemi("- Bütçe için karar") == []
    and yapi.davet_gundemi("Merhaba, haftalık görüşmemiz.\nGörüşmek üzere") == [] and yapi.davet_gundemi("") == [] and yapi.davet_gundemi(None) == [])
bak("kök: ünsüz yumuşaması (hesabı/hesap), kısaltma (org), genel sözcük atılır", yapi._gn_kokler("hesabı") == yapi._gn_kokler("hesap") and "organ" in yapi._gn_kokler("org şeması")
    and not yapi._gn_kokler("toplantı gündemi açılış"))
# 2. yapay e-posta adayları
T = tempfile.mkdtemp(prefix="suflor-gunc-"); C = os.path.join(T, "canli"); os.makedirs(C); bugun = datetime.date(2026, 11, 12)
try:
    OLAY = {"id": "ev-org", "baslik": "Organizasyonel Dönüşüm — Organizasyon Yapısı", "notlar": NOT, "katilimcilar": ["Ali Örnek", "Ozan Katılımcı"],
            "katilimci_eposta": ["ali" + AT + "sirket.onmicrosoft.test", "ozan" + AT + "sirket.onmicrosoft.test"]}
    EP = [{"id": "m1", "konu": "Workspace acil durum hesabı kurulumu", "durum": "cozuldu", "t": "2026-11-10"},               # cevaplanmış/çözülmüş → bitti
          {"id": "m2", "konu": "Kullanılmayan hesapların askıya alınması onayı", "durum": "senden_bekleniyor", "t": "2026-11-11"},  # açık → G5
          {"id": "m3", "konu": "Haftalık bülten", "durum": "bilgi", "t": "2026-11-11"}]
    v = yapi.guncellik_olay(C, OLAY, "Ayşe Deneme", bugun=bugun, epostalar=EP)
    kr = {k["id"]: k for k in v["kararlar"]}
    bagli = {g_["no"]: [x["id"] for x in g_["adaylar"]] for g_ in v["gundem"]}
    tum_acik = [x["id"] for g_ in v["gundem"] for x in g_["adaylar"]] + [x["id"] for x in v["ek_oneri"]]
    bak("omurga: davet kipi, beş madde sırasıyla; Suflor yeni gündem maddesi eklemez", v["davet"] and [g_["baslik"] for g_ in v["gundem"]] == [x["baslik"] for x in g])
    bak("G5 (teknik): açık e-posta (askıya alma onayı) bağlanır", "em2" in bagli[5], bagli)
    bak("cevaplanmış e-posta (çözüldü) bitti; açık listelerde yok; bilgi e-postası da yok", kr.get("em1", {}).get("durum") == "bitti" and "em1" not in tum_acik and "em3" not in tum_acik, kr.get("em1"))
    bak("ayıklanan sayısı: bitmiş e-posta sayılır; kayıt adayı olmadığından bayat/yerini aldı sıfır", v["ayiklanan"]["bitti"] >= 1 and v["ayiklanan"]["bayat"] == 0 and v["ayiklanan"]["yerini_aldi"] == 0, v["ayiklanan"])
    blk = yapi.guncellik_blogu(v)
    bak("istem bloğu: omurga, durum etiketi ve kaynak; bitmiş/bilgi e-postası açık listede yok", "G5. Teknik konular (18.50, 10 dk)" in blk and "[açık;" in blk and "e-posta" in blk
        and "Haftalık bülten" not in blk and "bunları açık diye önerme" in blk, blk)
    bak("istem bloğu İngilizce", "Invitation agenda" in yapi.guncellik_blogu(v, "en") and "do not bring these up as open" in yapi.guncellik_blogu(v, "en"))
    ks = [json.loads(l) for l in yapi.guncellik_karne(v, "hazirlik", "ev-org", at="2026-11-12T10:00:00+03:00")]
    bak("karne: her bağlı aday için satır + özet satırı; metin yok, olay kimliği özetli", len(ks) == len(v["kararlar"]) + 1 and all("metin" not in k and k["olay"] != "ev-org" and len(k["olay"]) == 12 for k in ks)
        and ks[-1]["ozet"] == v["ayiklanan"] and "gundeme_bagla" in {k.get("karar") for k in ks[:-1]})
    bak("yapi.py'de karar/iş kaydı adayı kalmadı: kayıt kaynaklı satır yok", not any(x["tur"] != "eposta" for g_ in v["gundem"] for x in g_["adaylar"]) and not v["taslak"])
finally: shutil.rmtree(T, ignore_errors=True)
print(f"\nKALDI: {hata}" if hata else "\nhepsi geçti"); sys.exit(1 if hata else 0)
