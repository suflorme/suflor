#!/usr/bin/env python3
# Toplantılar (plan Aşama 2, 11 Aralık; aktarici/rapor.py + aktarici/toplantilar.py):
#   1) Birim (rapor.py saf işlevler): taslak_dogrula, rapor_kur (bölüm bitişi/dakikası/ekranları, iş → bölüm, saat doğrulama, konuşma payı, ses alanı,
#      gece yarısı geçişi), eski_gorunum, rapor_md; eski özetin "Toplantı çıktısı" ayrıştırması (ozet_cikti_ayir) ve rapor.md/html çıktı grupları.
#   2) Uçlar (yalıtılmış aktarıcı, boş port, yapay döküm + sentetik wav; gerçek canli klasörüne dokunmaz): GET /toplantilar yeni alanları, /toplantilar/rapor
#      eski görünüm ve rapor, POST /toplanti-rapor (anahtarsız 401, yeni → yeni:false, elle proje korunur), POST /toplantilar/ses-bilet (anahtar + pano kökeni),
#      GET /toplantilar/ses (ilk istek 202 → tam_karistir ile stereo m4a; Range 206 + Content-Range, sondan aralık, 416, tamamı 200; yanlış/başka toplantının/
#      bayat bileti 403, biletsiz 401, yol kaçışı reddedilir; bilet günlüğe yazılmaz).
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/toplantilar.py      (kaldı → çıkış 1; ~10 sn, afconvert gerekir: macOS)
import array, datetime, json, math, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, wave
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = bos_port(8772)
hata = []
def bak(ad, k, ek=None):
    print(("✓ " if k else "✗ ") + ad + ("" if k or ek is None else f" → {ek}"))
    if not k: hata.append(ad)

# --- 1) Birim: rapor.py ----------------------------------------------------------------------------------------------------------------------------------
R = {}; yol = os.path.join(KOD, "aktarici", "rapor.py"); exec(compile(open(yol, encoding="utf-8").read(), yol, "exec"), R)
t, h = R["taslak_dogrula"]("x")
bak("taslak_dogrula: sözlük değilse boş + hata", t == {} and h)
t, h = R["taslak_dogrula"]({"ozet": {"cumle": "Kısa özet.", "maddeler": ["a", "", 3]}, "fazla": 1, "bolumler": [{"bas": "10:00", "baslik": "Giriş"}, {"bas": "25:99", "baslik": "Bozuk"}, {"bas": "10:15"}],
                             "isler": [{"metin": ""}, {"metin": "Rapor yaz", "tarih": "yarın", "saat": "10:02"}], "ekranlar": [{"n": 0}, {"n": 2, "aciklama": "Tablo"}]})
bak("taslak_dogrula: bilinmeyen alan, bozuk saat, başlıksız bölüm, metinsiz iş, geçersiz tarih ve ekran atılır/düzelir",
    "fazla" not in t and [b["bas"] for b in t["bolumler"]] == ["10:00"] and len(t["isler"]) == 1 and t["isler"][0]["tarih"] is None
    and t["ozet"]["maddeler"] == ["a"] and [e["n"] for e in t["ekranlar"]] == [2] and len(h) >= 5, h)

DOKUM = [("10:00:05", "Ayşe Deneme", "Hoş geldiniz, başlayalım.", "", False), ("10:02:00", "Can Örnek", "Stok sayımını cuma günü bitireceğim, raporu da paylaşırım.", "", False),
         ("10:03:00", "CLAUDE · NOT", "Karar: sayım cuma.", "", True), ("10:15:30", "Ayşe Deneme", "Bütçe tablosuna geçelim.", "", False),
         ("10:20:00", "Can Örnek", "Tablo hazır.", "", False), ("10:31:00", "Ayşe Deneme", "Tamam, teşekkürler.", "", False)]
TASLAK = {"baslik": "Depo toplantısı", "ozet": {"cumle": "Sayım ve bütçe konuşuldu.", "maddeler": ["Sayım cuma"]},
          "bolumler": [{"bas": "10:15", "baslik": "Bütçe", "metin": "Tablo gözden geçirildi."}, {"bas": "10:00", "baslik": "Sayım", "metin": "Sayım planı."}],
          "isler": [{"kim": "Can Örnek", "metin": "Stok sayımını bitir", "tarih": "2026-12-12", "saat": "10:02", "ben": False},
                    {"kim": "Ayşe Deneme", "metin": "Bütçe tablosunu gözden geçir", "ben": True, "tarih": "2026-12-15"},
                    {"kim": "Ayşe Deneme", "metin": "Uçuş biletlerini ayarla", "saat": "10:50"}],
          "sorular": [{"saat": "10:20", "kim": "Ayşe Deneme", "metin": "Tablo hazır mı?"}], "ekranlar": [{"n": 1, "aciklama": "Bütçe tablosu"}, {"n": 9, "aciklama": "yok"}],
          "proje": {"ad": "Depo", "klasor": "/tmp/depo", "guven": 0.8}}
EK = [{"n": 1, "dosya": "kanit/x/101600-1.png", "saat": "10:16:00"}, {"n": 2, "dosya": "kanit/x/100100-2.png", "saat": "10:01:00"}]
TAM = {"t0": datetime.datetime(2026, 12, 10, 9, 59, 50).timestamp(), "sn": 1900.0}
r, h = R["rapor_kur"](TASLAK, DOKUM, EK, TAM, None, {"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00", "platform": "teams"}, datetime.datetime(2026, 12, 10, 11, 0))
b = r["bolumler"]
bak("rapor_kur: başlangıç/bitiş/süre ilk ve son satırdan", r["bas"] == "2026-12-10T10:00:05" and r["bit"] == "2026-12-10T10:31:00" and r["sure_sn"] == 1855, (r["bas"], r["bit"], r["sure_sn"]))
bak("rapor_kur: bölümler sıralı, bitiş bir sonrakinin başı, son bölüm toplantı bitişinde, dakika", [x["baslik"] for x in b] == ["Sayım", "Bütçe"] and b[0]["bit"] == "10:15:00"
    and b[1]["bit"] == "10:31:00" and b[0]["dk"] == 15 and b[1]["dk"] == 16, [(x["bas"], x["bit"], x["dk"]) for x in b])
bak("rapor_kur: ekranlar bölümlere (n=2 → Sayım, n=1 → Bütçe), açıklama birleşti, kayıtta olmayan ekran uyarı", b[0]["ekranlar"] == [2] and b[1]["ekranlar"] == [1]
    and next(e for e in r["ekranlar"] if e["n"] == 1)["aciklama"] == "Bütçe tablosu" and any("ekran 9" in x for x in h))
i0, i1, i2 = r["isler"]
bak("rapor_kur: saatli iş dökümde doğrulandı, bölümü Sayım", i0["saat_dogru"] is True and i0["bolum"] == 0 and i0["sn"] == 115)
bak("rapor_kur: saatsiz iş metinden bulundu (10:15:30, Bütçe)", i1["saat"] == "10:15:30" and i1["saat_dogru"] is True and i1["bolum"] == 1, i1)
bak("rapor_kur: dökümde karşılığı olmayan saat doğrulanmadı", i2["saat_dogru"] is False and i2["saat"] == "10:50")
bak("rapor_kur: kendiliğinden gönderim yok (kendi tarihli işinde de)", i1["gonderim"] == {"hedef": None, "durum": "yok", "id": None} and i0["gonderim"]["hedef"] is None)
kp = r["konusma_payi"]
bak("rapor_kur: konuşma payı satır sürelerinden, sistem satırı yok, toplam ~%100", [x["kim"] for x in kp] == ["Ayşe Deneme", "Can Örnek"] and abs(sum(x["oran"] for x in kp) - 100) < 0.5
    and sum(x["satir"] for x in kp) == 5, kp)
e2 = R["eski_gorunum"]({"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00", "platform": None}, DOKUM + [("10:31:00", "Can Örnek", "Görüşürüz.", "", False)], [], None, "", None)  # v0.257.1: aynı saniyede iki satır
bak("konuşma payı: aynı saniyeye düşen iki satır çökertmez", sum(x["satir"] for x in e2["konusma_payi"]) == 6, e2.get("konusma_payi"))
bak("rapor_kur: ses alanı (tam.json), ofset = toplantı başı − t0", r["ses"]["var"] is True and r["ses"]["sure_sn"] == 1900.0 and r["ses"]["ofset_sn"] == 15.0, r["ses"])
bak("rapor_kur: soru bölümü, katılımcılar dökümden, proje, kuruldu", r["sorular"][0]["bolum"] == 1 and [k["ad"] for k in r["katilimcilar"]] == ["Ayşe Deneme", "Can Örnek"]
    and r["proje"]["ad"] == "Depo" and r["kuruldu"] == "2026-12-10T11:00:00" and r["surum"] == 1 and r["tur"] == "rapor")
GECE = [("23:50:00", "Ayşe Deneme", "Başlayalım.", "", False), ("23:58:00", "Can Örnek", "Gece yarısı yaklaşıyor.", "", False),
        ("00:06:00", "Can Örnek", "Sunucu taşımasını pazartesi yapalım.", "", False), ("00:20:00", "Ayşe Deneme", "Kapatalım.", "", False)]
g, _ = R["rapor_kur"]({"ozet": {"cumle": "x"}, "bolumler": [{"bas": "23:50", "baslik": "Açılış"}, {"bas": "00:00", "baslik": "Taşıma"}],
                       "isler": [{"metin": "Sunucu taşıması", "saat": "00:06"}], "ekranlar": []}, GECE, [{"n": 1, "dosya": "k.png", "saat": "00:10:00"}], None, None,
                      {"id": "2026-12-10-2350-Gece", "bas": "2026-12-10T23:50:00"})
bak("gece yarısı: bitiş ertesi gün, süre 30 dk", g["bas"] == "2026-12-10T23:50:00" and g["bit"] == "2026-12-11T00:20:00" and g["sure_sn"] == 1800, (g["bas"], g["bit"], g["sure_sn"]))
bak("gece yarısı: bölüm sırası/süresi, iş ve ekran ikinci bölümde", [x["sn"] for x in g["bolumler"]] == [0, 600] and g["bolumler"][0]["dk"] == 10 and g["bolumler"][1]["bit"] == "00:20:00"
    and g["isler"][0]["bolum"] == 1 and g["bolumler"][1]["ekranlar"] == [1], [(x["sn"], x["dk"], x["bit"]) for x in g["bolumler"]])
bak("gece yarısı: ses yoksa var false", g["ses"]["var"] is False)
e = R["eski_gorunum"]({"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00", "platform": "meet"}, DOKUM, EK, None, "# Özet\n- a\n", "s1")
bak("eski_gorunum: tur eski, süre, ekranlar, katılımcılar, eski özet metni", e["tur"] == "eski" and e["sure_sn"] == 1855 and len(e["ekranlar"]) == 2 and e["ozet_md"].startswith("# Özet")
    and e["ozet_id"] == "s1" and e["platform"] == "meet" and e["satir"] == 5)
md = R["rapor_md"](r)
bak("rapor_md: başlık, özet, işler (onay kutusu), bölüm saatleri, ekran bağlantısı, sorular", md.startswith("# Depo toplantısı") and "## Özet" in md and "- [ ] **Can Örnek** — Stok sayımını bitir · _2026-12-12_" in md
    and "## 10:15–10:31 Bütçe" in md and "](ekranlar/101600-1.png)" in md and "## Sorular" in md, md[:400])

# --- 1b) Birim: toplantı sonu tek tur (12 Aralık, plan Aşama 4) — iş türleri, proje tahmini, tek sayfa HTML, eski çıktılar ---------------------------------
t, h = R["taslak_dogrula"]({"isler": [{"metin": "Ayşe'ye yaz", "ben": True, "tur": "hizli", "eylem": {"tip": "eposta", "kime": "Ayşe Deneme, x\x40ornek.com", "konu": "K", "metin": "M"}},
                                      {"metin": "Başkasının işi", "ben": False, "tur": "hizli", "eylem": {"tip": "eposta", "kime": ["a\x40b.co"], "konu": "K", "metin": "M"}},
                                      {"metin": "Konusuz e-posta", "ben": True, "tur": "hizli", "eylem": {"tip": "eposta"}},
                                      {"metin": "Belge", "ben": True, "tur": "hizli", "eylem": {"tip": "belge", "kime": ["a\x40b.co"], "konu": "K", "metin": "M", "belge": "../gizli.txt"}},
                                      {"metin": "Toplantı ayarla", "ben": True, "tur": "hizli", "eylem": {"tip": "toplanti", "kime": ["Can Örnek"], "konu": "Sayım"}},
                                      {"metin": "Uzun iş"}], "kararlar": ["Sayım cuma", {"metin": "Bütçe sabit", "kim": "Ayşe Deneme"}], "acik_kalanlar": [{"metin": "KDV dahil mi?"}],
                             "takip": {"kime": "a\x40b.co", "konu": "Takip", "metin": "Merhaba"}})
bak("iş türleri: kendi tek adımlık iş hızlı; başkasınınki, eksik eylemli ve yol içeren belge proje işine düşer",
    [x["tur"] for x in t["isler"]] == ["hizli", "proje", "proje", "proje", "hizli", "proje"] and t["isler"][0]["eylem"]["kime"] == ["Ayşe Deneme", "x\x40ornek.com"]
    and "eylem" not in t["isler"][1] and t["isler"][4]["eylem"]["tip"] == "toplanti" and len(h) >= 3, (t["isler"], h))
bak("kararlar, açık kalanlar, takip doğrulanır", [x["metin"] for x in t["kararlar"]] == ["Sayım cuma", "Bütçe sabit"] and t["acik_kalanlar"][0]["metin"] == "KDV dahil mi?"
    and t["takip"]["kime"] == ["a\x40b.co"], t)
PJ = [{"ad": "Depo", "klasor": "/x/depo", "anahtar": ["depo", "sayım"], "kisiler": ["can\x40ornek.com"]}, {"ad": "Bütçe", "klasor": "/x/butce", "anahtar": ["bütçe"], "kisiler": []}]
pt = R["proje_tahmin"]
bak("proje_tahmin: başlıkta ipucu → proje (neden ve güven dolu, elle değil)", (pt({"baslik": "Depo sayımı"}, PJ) or {}).get("ad") == "Depo" and pt({"baslik": "Depo sayımı"}, PJ)["elle"] is False
    and pt({"baslik": "Depo sayımı"}, PJ)["neden"], pt({"baslik": "Depo sayımı"}, PJ))
bak("proje_tahmin: iki proje yarışırsa ya da ipucu yoksa None", pt({"baslik": "Depo bütçesi"}, PJ) is None and pt({"baslik": "Tanışma"}, PJ) is None and pt({"baslik": "Depo"}, []) is None)
bak("proje_tahmin: yalnız özette geçen ipucu yetmez; katılımcı + özet yeter", pt({"baslik": "Haftalık", "ozet": {"cumle": "Depo konuşuldu"}}, PJ) is None
    and (pt({"baslik": "Haftalık", "ozet": {"cumle": "Depo konuşuldu"}, "katilimcilar": [{"ad": "Can", "eposta": "can\x40ornek.com"}]}, PJ) or {}).get("ad") == "Depo")
bak("proje_tahmin: aynı dizinin önceki seçimi (tarih/sayı atılır) ve takvim adı", (pt({"baslik": "Haftalık 12"}, PJ, [{"baslik": "Haftalık 5", "proje": "Bütçe"}]) or {}).get("ad") == "Bütçe"
    and (pt({"baslik": "Pazartesi"}, PJ, None, "Bütçe toplantısı") or {}).get("ad") == "Bütçe")
rr, _ = R["rapor_kur"](dict(TASLAK, kararlar=["Sayım cuma"], acik_kalanlar=["KDV?"]), DOKUM, EK, TAM, None, {"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00"}, datetime.datetime(2026, 12, 10, 11, 0))
ht = R["rapor_html"](rr, {1: "data:image/png;base64,AAAA"})
bak("rapor_html: tek dosya — betik, dış bağlantı ve dış kaynak yok; ekran data: adresiyle; açık/koyu", ht.startswith("<!doctype html>") and "<script" not in ht.lower() and "http" not in ht
    and "src=\"data:image/png;base64,AAAA\"" in ht and "prefers-color-scheme:dark" in ht and "Kararlar" in ht and "<h1>Depo toplantısı</h1>" in ht, ht[:200])
bak("rapor_html: metin kaçışlı", "<b>" not in R["rapor_html"]({"baslik": "<b>x</b>"}))
bak("rapor_md: Kararlar ve Açık kalanlar bölümü", "## Kararlar" in R["rapor_md"](rr) and "## Açık kalanlar" in R["rapor_md"](rr))
y = R["yapi_turet"](dict(TASLAK, kararlar=["Sayım cuma"], acik_kalanlar=["KDV?"], duzeltmeler=[{"once": "Kan", "sonra": "Can"}]), "2026-12-10")
og = y["maddeler"][0]["ogeler"]
bak("yapi_turet: karar/iş/soru ögeleri, görsel karar_is, düzeltme yanlis→dogru, e-posta yeterdi false", [o["tur"] for o in og].count("is") == 3 and og[0] == {"tur": "karar", "metin": "Sayım cuma", "kim": "", "saat": None, "netlik": "acik"}
    and og[-1]["tur"] == "soru" and y["gorsel"] == "karar_is" and y["duzeltmeler"][0]["dogru"] == "Can" and y["eposta_yeterdi"]["deger"] is False, y)
om = R["ozet_md_turet"](dict(TASLAK, kararlar=["Sayım cuma"]), "d.md")
bak("ozet_md_turet: '## Toplantı çıktısı' sayı satırları (Son toplantılar okur)", "## Toplantı çıktısı" in om and "**Kararlar (1):**" in om and "**Sahipli işler (3):**" in om and "**Açık kalanlar (0):** yok" in om, om[:400])
# --- 1c) Birim: eski özetin "Toplantı çıktısı" ayrıştırması (12 Aralık) ve rapor.md / rapor.html çıktı grupları — adlar uydurma --------------------------
ay = R["ozet_cikti_ayir"]; G = datetime.date(2026, 12, 11)
OM = ("# Özet\n\n_İç belge._\n\n## Toplantı çıktısı\n\n- **Kararlar (2):** Depo sayımı cuma yapılacak (Can; teyit bekliyor); raf düzeni değişmeyecek.\n"
      "- **Sahipli işler (3):** Can Örnek — sayım tutanağını paylaş (10:12:30) — tarihsiz; Ece — \"koli; bant\" teklifini al — 11 Aralık (bugün); sahipsiz — etiket siparişi — 15 Aralık.\n"
      "- **Açık kalanlar (2):** gündemin 3 maddesi konuşulmadı; Bora'nın iade sorusu (iki kez soruldu; cevap yok) cevapsız kaldı.\n- **Öneri:** Gündemi bir gün önce gönder.\n\n## Konuşma\n\nUzun metin.\n")
c = ay(OM, G)
bak("çıktı ayrıştırma: tek satır ';' listesi, parantez/tırnak içi bölünmez, sayılar tutar", [len(c[k]) for k in ("kararlar", "isler", "acik_kalanlar")] == [2, 3, 2]
    and c["kararlar"][0]["metin"] == "Depo sayımı cuma yapılacak (Can; teyit bekliyor)" and c["isler"][1]["metin"] == "\"koli; bant\" teklifini al" and "iki kez soruldu; cevap yok" in c["acik_kalanlar"][1]["metin"], c)
i0, i1, i2 = c["isler"]
bak("çıktı ayrıştırma: iş 'Kim — iş — tarih'; tarihsiz → yok, '(bugün)' tarih metninde, ISO tarih toplantı yılından; sahipsiz → kim yok; saat metinden",
    (i0["kim"], i0["tarih"], i0["tarih_metin"], i0["saat"]) == ("Can Örnek", None, None, "10:12:30") and (i1["kim"], i1["tarih"], i1["tarih_metin"]) == ("Ece", "2026-12-11", "11 Aralık (bugün)")
    and (i2["kim"], i2["tarih"]) == (None, "2026-12-15") and c["oneri"] == "Gündemi bir gün önce gönder", c["isler"])
bak("çıktı ayrıştırma: kullanılan satırlar özetten çıkar, kalan özet durur", "Toplantı çıktısı" not in c["kalan_md"] and "**Kararlar" not in c["kalan_md"] and "## Konuşma" in c["kalan_md"] and c["kalan_md"].startswith("# Özet"), c["kalan_md"])
c = ay("## Toplantı çıktısı\n- **Kararlar (0):** yok; açık onaylanan karar çıkmadı.\n- **Sahipli işler (0):** yok\n- **Açık kalanlar (0):** yok\n- **Öneri:** Bir dahakine kısa tut.\n", G)
bak("çıktı ayrıştırma: '(0)' / 'yok' → boş; üçü de boşsa özet aynen kalır", not (c["kararlar"] or c["isler"] or c["acik_kalanlar"]) and "Toplantı çıktısı" in c["kalan_md"], c)
c = ay("# Summary\n\n## Meeting outcome\n\n- **Decisions (1):** Ship on Friday.\n- **Action items (2):** Can — send the deck — December 14; Ece — book the room — no date\n- **Open items (0):** none\n", G)
bak("çıktı ayrıştırma: İngilizce başlık ve ad", [x["metin"] for x in c["kararlar"]] == ["Ship on Friday"] and [(x["kim"], x["tarih"]) for x in c["isler"]] == [("Can", "2026-12-14"), ("Ece", None)] and not c["acik_kalanlar"], c)
c = ay("## Toplantı çıktısı\n- **Kararlar (1):** Sayım cuma.\n- **Sahipli işler (0):** yok\n- **Açık kalanlar (0):** yok\n\n## Takip işleri\n\n- Can — tutanağı paylaş — 12 Aralık\n- Ece — teklif al — tarihsiz\n\n## Cevapsız sorular\n\n- İade kim onaylıyor?\n\n## Sözlük önerileri\n- x\n", G)
bak("çıktı ayrıştırma: işler boşsa Takip işleri, açık kalan boşsa Cevapsız sorular; kullanılan bölümler özetten çıkar", [x["kim"] for x in c["isler"]] == ["Can", "Ece"]
    and [x["metin"] for x in c["acik_kalanlar"]] == ["İade kim onaylıyor?"] and "Takip işleri" not in c["kalan_md"] and "Cevapsız sorular" not in c["kalan_md"] and "Sözlük önerileri" in c["kalan_md"], c)
c = ay("## Toplantı çıktısı\n- **Sahipli işler (2):** Can — tutanak — 12 Aralık; Ece — teklif — tarihsiz\n\n## Takip işleri\n\n| Kim | Ne | Ne zaman |\n|---|---|---|\n| Can | tutanak | 12 Aralık |\n| Ece | teklif | tarihsiz |\n", G)
bak("çıktı ayrıştırma: ikisi de varsa yineleme yok (tablo biçimli Takip işleri dahil)", len(c["isler"]) == 2 and "Takip işleri" not in (c["kalan_md"] or ""), c)
c = ay("## Toplantı çıktısı\n- **Kararlar (2):**\n  1. Sayım cuma; tutanak ortak klasörde.\n  2. Raf düzeni değişmez.\n- **Sahipli işler (1):**\n  - Can — tutanak — tarihsiz\n- **Tespitler (karar değil):**\n  - Bora iade istedi.\n", G)
bak("çıktı ayrıştırma: başlık altında girintili/numaralı maddeler; bilinmeyen grup özette kalır", [x["metin"] for x in c["kararlar"]] == ["Sayım cuma; tutanak ortak klasörde", "Raf düzeni değişmez"]
    and len(c["isler"]) == 1 and "Tespitler" in c["kalan_md"] and "Bora iade istedi" in c["kalan_md"] and "Raf düzeni" not in c["kalan_md"], c)
bak("çıktı ayrıştırma: bozuk/boş girdi sessizce boş", ay(None)["kalan_md"] is None and ay("düz metin")["kalan_md"] == "düz metin" and ay("## Toplantı çıktısı\n- **Kararlar:**")["kararlar"] == [])
e3 = R["eski_gorunum"]({"id": "2026-12-10-1000-Depo", "baslik": "Depo", "bas": "2026-12-10T10:00:00"}, DOKUM, [], None, OM.replace("10:12:30", "10:12:00"), "s1")
bak("eski_gorunum: kararlar/işler/açık kalanlar/öneri alanları, işin saati toplantı saniyesine çevrilir, ozet_md'den çıktı satırları çıkar", len(e3["kararlar"]) == 2 and len(e3["isler"]) == 3
    and abs(e3["isler"][0]["sn"] - 720) <= 10 and len(e3["acik_kalanlar"]) == 2 and e3["oneri"] and "Toplantı çıktısı" not in e3["ozet_md"] and e3["isler"][1]["tarih"] == "2026-12-11" and e3["isler"][1]["tarih_metin"] == "11 Aralık (bugün)",
    {k: e3.get(k) for k in ("isler", "ozet_md")})
rc = {"baslik": "D", "bas": "2026-12-11T10:00:00", "kararlar": [{"metin": "Sayım cuma", "kim": "Can", "saat": "10:05:00"}, {"metin": "Raf aynı"}],
      "isler": [{"kim": "Can", "metin": "Tutanak", "tarih": "2026-12-11"}, {"kim": "Ece", "metin": "Teklif", "tarih_metin": "haftaya"}, {"kim": "Can", "metin": "Etiket"}],
      "acik_kalanlar": [{"metin": "İade kim onaylıyor?", "kim": "Bora"}]}
mdc = R["rapor_md"](rc)
bak("rapor_md: kararlar numaralı (kim · saat), işler sahibe göre gruplu onay kutulu, açık kalanlar '— _kim_'", "## Kararlar (2)\n\n1. Sayım cuma — _Can · 10:05_\n2. Raf aynı\n" in mdc
    and "- [ ] **Can** — Tutanak · _2026-12-11_\n- [ ] **Can** — Etiket\n- [ ] **Ece** — Teklif · _haftaya_" in mdc and "- İade kim onaylıyor? — _Bora_" in mdc, mdc)
bak("rapor.md geri okunur: aynı ayrıştırıcı rapor.md biçimini de çözer", [len(ay(mdc, G)[k]) for k in ("kararlar", "isler", "acik_kalanlar")] == [2, 3, 1] and ay(mdc, G)["kararlar"][0]["kim"] == "Can", ay(mdc, G))
hc = R["rapor_html"](rc)
bak("rapor_html: üç grup sayılı; toplantı günündeki iş dikkat, tarihsiz soluk; aynı sahibin ikinci işi gruplu", "<h2>Toplantı çıktısı</h2>" in hc and "Kararlar <span class=say>2</span>" in hc
    and "class='trh dikkat'>2026-12-11" in hc and "class='trh yok'>tarihsiz" in hc and "class='trh ileri'>haftaya" in hc and hc.count("<li class=ayni>") == 1 and "class=halka" in hc and "<script" not in hc, hc[-1200:])
bak("rapor_html: çıktısız raporda blok yok", "Toplantı çıktısı" not in R["rapor_html"]({"baslik": "x"}))
tk = R["takip_taslak"]({"baslik": "Depo", "katilimcilar": [{"ad": "Ayşe Deneme", "eposta": "ayse\x40ornek.com"}, {"ad": "Can Örnek", "eposta": "can\x40ornek.com"}], "ozet": {"cumle": "Kısa."},
                         "isler": [{"kim": "Can", "metin": "Say"}]}, "Ayşe Deneme")
bak("takip_taslak: kendisi alıcı değil; konu ve sonraki adımlar", tk["kime"] == ["can\x40ornek.com"] and tk["konu"] == "Takip: Depo" and "Can — Say" in tk["metin"], tk)

# --- 2) Uçlar ----------------------------------------------------------------------------------------------------------------------------------------
if not shutil.which("afconvert"): print("afconvert yok (macOS gerekir)"); sys.exit(1)
T = tempfile.mkdtemp(prefix="suflor-toplantilar-"); canli = os.path.join(T, "canli"); os.makedirs(os.path.join(canli, "ozetler"))
for f in ("relay.py", "manifest.json"): shutil.copy(os.path.join(KOD, f), T)
shutil.copytree(os.path.join(KOD, "aktarici"), os.path.join(T, "aktarici")); shutil.copytree(os.path.join(KOD, "pano"), os.path.join(T, "pano"))
BAS = "| Saat | Konuşmacı | Metin | İşaret |\n|---|---|---|---|\n"
def dokum(ad, baslik, kaynak, satirlar):
    open(os.path.join(canli, ad + ".md"), "w", encoding="utf-8").write(f"# Canlı transkript — {baslik}\n\n**Başlangıç: 2026-12-10 10:00 · Kaynak: {kaynak} · Aktarıcı: Suflor.me**\n\n" + BAS
        + "".join(f"| {s} | {'**' + k + '**' if si else k} | {m} | |\n" for s, k, m, _, si in satirlar))
A_ID, B_ID = "2026-12-10-1000-Depo-toplantisi", "2026-12-09-1400-Haftalik"
dokum(A_ID, "Depo toplantısı", "Teams transkript paneli (otomatik döküm)", DOKUM)
dokum(B_ID, "Haftalık", "Google Meet canlı altyazı", [("14:00:00", "Can Örnek", "Haftalık başlıyor.", "", False), ("14:20:00", "Ayşe Deneme", "Bitti.", "", False)])
os.makedirs(os.path.join(canli, "kanit", A_ID))
open(os.path.join(canli, "kanit", A_ID, "101600-1.png"), "wb").write(b"\x89PNG\r\n\x1a\n")
open(os.path.join(canli, A_ID + ".jsonl"), "w", encoding="utf-8").write(json.dumps({"at": "2026-12-10T10:16:00", "kanit": f"kanit/{A_ID}/101600-1.png", "n": 1}) + "\n"
    + json.dumps({"at": "2026-12-10T10:17:00", "kanit": f"kanit/{A_ID}/101700-2.png", "n": 2}) + "\n")  # 2'nin dosyası yok: girmez
SK = os.path.join(canli, "ses-arsivi", A_ID); os.makedirs(SK)
def wav(yol, sn, frek):
    a = array.array("h", [int(6000 * math.sin(2 * math.pi * frek * i / 16000)) for i in range(int(16000 * sn))])
    with wave.open(yol, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(a.tobytes())
wav(os.path.join(SK, "tam-ben.wav"), 3, 440); wav(os.path.join(SK, "tam-karsi.wav"), 2, 660)
json.dump({"t0": TAM["t0"], "ornek_hizi": 16000, "kanallar": ["ben", "karsi"]}, open(os.path.join(SK, "tam.json"), "w"))  # kayıt sürüyor: henüz ses yok
SURUYOR = os.path.join(SK, "tam.json")
PD, PB = os.path.join(T, "projeler", "depo"), os.path.join(T, "projeler", "butce"); os.makedirs(PD); os.makedirs(PB)
ay = os.path.join(T, "ayar.json"); json.dump({"alan": "Deneme", "ad": "Ayşe Deneme", "port": PORT, "uygulama": T, "proje": T, "ortak": T,
    "rapor_projeleri": [{"ad": "Depo", "klasor": PD, "anahtar": ["depo", "sayım"], "kisiler": []}, {"ad": "Bütçe", "klasor": PB, "anahtar": ["bütçe"], "kisiler": []},
                        {"ad": "Kök", "klasor": "/", "anahtar": ["kök"]}]}, open(ay, "w"))
C_ID, G_ID = "2026-12-11-0900-Depo-sayimi", "2026-12-11-0800-Gizli-gorusme"  # gizli önce: son rapor C_ID kalır
dokum(C_ID, "Depo sayımı", "Teams transkript paneli (otomatik döküm)", DOKUM)
dokum(G_ID, "Gizli görüşme", "Teams transkript paneli (otomatik döküm)", DOKUM[:2] + [("08:05:00", "GİZLİ", "gizli bölüm başladı", "", True)])
os.makedirs(os.path.join(canli, "kanit", C_ID)); open(os.path.join(canli, "kanit", C_ID, "090500-1.png"), "wb").write(b"\x89PNG\r\n\x1a\nC")
open(os.path.join(canli, C_ID + ".jsonl"), "w", encoding="utf-8").write(json.dumps({"at": "2026-12-11T09:05:00", "kanit": f"kanit/{C_ID}/090500-1.png", "n": 1}) + "\n")
os.makedirs(os.path.join(canli, "ses-arsivi", C_ID)); wav(os.path.join(canli, "ses-arsivi", C_ID, "tam-ben.wav"), 1, 300)  # sesi var: projeye gitmemeli
TC = {"baslik": "Depo sayımı", "ozet": {"cumle": "Sayım planı konuşuldu.", "maddeler": ["Sayım cuma"]}, "bolumler": [{"bas": "09:00", "baslik": "Sayım", "metin": "Plan."}],
      "kararlar": ["Sayım cuma"], "acik_kalanlar": ["Etiketler yeter mi?"], "ekranlar": [{"n": 1, "aciklama": "Sayım tablosu"}],
      "isler": [{"kim": "Can Örnek", "metin": "Stok sayımını bitir", "tarih": "2026-12-12", "ben": False},
                {"kim": "Ayşe Deneme", "metin": "Can'a sayım listesini sor", "ben": True, "tur": "hizli", "eylem": {"tip": "eposta", "kime": ["can\x40ornek.com"], "konu": "Sayım listesi", "metin": "Merhaba Can"}},
                {"kim": "Ayşe Deneme", "metin": "Sayım tablosunu gönder", "ben": True, "tur": "hizli", "eylem": {"tip": "belge", "kime": ["can\x40ornek.com"], "konu": "Tablo", "metin": "Ekte", "belge": {"ekran": 1}}},
                {"kim": "Ayşe Deneme", "metin": "Can ile sayım toplantısı ayarla", "ben": True, "tur": "hizli", "eylem": {"tip": "toplanti", "kime": ["can\x40ornek.com"], "konu": "Sayım"}}],
      "takip": {"kime": ["can\x40ornek.com"], "konu": "Depo sayımı — özet", "metin": "Merhaba,\n\nTeşekkürler."}}
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=ay, SUFLOR_TEST_BASLAT="1", SUFLOR_TEST_BILET_SN="4")
rp = subprocess.Popen([sys.executable, "-B", "relay.py", "--dir", canli, "--port", str(PORT)], cwd=T, stdout=open(os.path.join(T, "relay.log"), "w"), stderr=subprocess.STDOUT, env=env)
def anahtar(): return open(os.path.join(canli, "kart-anahtari.txt")).read().strip()
PANO = f"http://127.0.0.1:{PORT}"
def istek(yol, govde=None, anahtarli=True, koken=None, baslik=None):  # → (kod, başlıklar, gövde bayt)
    hd = dict(baslik or {})
    if anahtarli: hd["X-Suflor-Anahtar"] = anahtar()
    if koken: hd["Origin"] = koken
    if govde is not None: hd["Content-Type"] = "application/json"
    q = urllib.request.Request(PANO + yol, data=json.dumps(govde).encode() if govde is not None else None, method="POST" if govde is not None else "GET", headers=hd)
    try:
        with urllib.request.urlopen(q, timeout=20) as y: return y.status, dict(y.headers), y.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()
def js(x):
    try: return json.loads(x[2])
    except ValueError: return {}
try:
    for _ in range(80):
        if "çalışıyor" in open(os.path.join(T, "relay.log"), encoding="utf-8").read(): break
        time.sleep(0.2)
    a0 = next((x for x in js(istek("/toplantilar")).get("toplantilar") or [] if x["id"] == A_ID), {})
    bak("liste: kaydı süren (tam.json'da bitiş yok) toplantının sesi yok sayılır", a0.get("ses") is False, a0)
    json.dump({"t0": TAM["t0"], "ornek_hizi": 16000, "kanallar": ["ben", "karsi"], "sn": 3.0, "bitis": TAM["t0"] + 3}, open(SURUYOR, "w"))
    ls = js(istek("/toplantilar")).get("toplantilar") or []
    a = next((x for x in ls if x["id"] == A_ID), {}); bb = next((x for x in ls if x["id"] == B_ID), {})
    bak("liste: yeni alanlar (ad, bas, süre, platform, satır, ekran, rapor, ses, proje)", a.get("ad") == "Depo toplantısı" and a.get("bas") == "2026-12-10T10:00" and a.get("sure_sn") == 31 * 60
        and a.get("platform") == "teams" and a.get("satir") == 5 and a.get("ekran") == 1 and a.get("rapor") is False and a.get("ses") is True and a.get("proje") is None, a)
    bak("liste: sessiz, ekransız toplantı; Meet platformu; eski alanlar duruyor", bb.get("ses") is False and bb.get("ekran") == 0 and bb.get("platform") == "meet" and "sure_dk" in bb and "kisiler" in bb, bb)
    bak("anahtarsız /toplantilar/rapor 401", istek("/toplantilar/rapor?id=" + A_ID, anahtarli=False)[0] == 401)
    e = js(istek("/toplantilar/rapor?id=" + A_ID))
    bak("rapor ucu: rapor.json yoksa eski görünüm (ekran, ses kaynağı)", e.get("ok") and e.get("tur") == "eski" and [x["n"] for x in e.get("ekranlar") or []] == [1]
        and e.get("ses", {}).get("var") is True and e.get("ses_durum") == "kaynak", e)
    bak("rapor ucu: yol kaçışı reddedilir", js(istek("/toplantilar/rapor?id=" + urllib.parse.quote("../ayar"))).get("ok") is False
        and js(istek("/toplantilar/rapor?id=" + urllib.parse.quote("2026-12-10-1000-a/../../x"))).get("ok") is False)
    bak("döküm ucu aynı davranış", len(js(istek("/toplantilar/dokum?id=" + A_ID)).get("satirlar") or []) == 6)
    bak("anahtarsız /toplanti-rapor 401", istek("/toplanti-rapor", {"id": A_ID, "taslak": TASLAK}, anahtarli=False)[0] == 401)
    y1 = js(istek("/toplanti-rapor", {"id": A_ID, "taslak": TASLAK}))
    rj = os.path.join(canli, "toplantilar", A_ID, "rapor.json")
    bak("/toplanti-rapor: ilk gönderim yeni, rapor.json yazıldı, uyarı döndü", y1.get("ok") and y1.get("yeni") is True and os.path.isfile(rj) and any("ekran 9" in x for x in y1.get("uyarilar") or []), y1)
    k = json.load(open(rj, encoding="utf-8")); k["proje"] = {"ad": "Elle seçilen", "klasor": None, "neden": None, "guven": None, "elle": True}
    k["isler"][0]["gonderim"] = {"hedef": "animsatici", "durum": "gonderildi", "id": "x1"}; json.dump(k, open(rj, "w", encoding="utf-8"), ensure_ascii=False)
    y2 = js(istek("/toplanti-rapor", {"id": A_ID, "taslak": dict(TASLAK, baslik="Depo toplantısı (düzeltildi)")}))
    k2 = json.load(open(rj, encoding="utf-8"))
    bak("/toplanti-rapor: tekrar gönderim güncellenir, yeni:false; elle proje ve gönderilmiş iş korunur", y2.get("ok") and y2.get("yeni") is False and k2["baslik"] == "Depo toplantısı (düzeltildi)"
        and k2["proje"]["ad"] == "Elle seçilen" and k2["isler"][0]["gonderim"]["durum"] == "gonderildi" and k2.get("ilk_kuruldu"), y2)
    bak("/toplanti-rapor: geçersiz id ve taslaksız istek reddedilir", js(istek("/toplanti-rapor", {"id": "../x", "taslak": {}})).get("ok") is False
        and js(istek("/toplanti-rapor", {"id": A_ID})).get("ok") is False and js(istek("/toplanti-rapor", {"id": "2026-12-01-0900-Yok", "taslak": {}})).get("ok") is False)
    r2 = js(istek("/toplantilar/rapor?id=" + A_ID)); a2 = next((x for x in js(istek("/toplantilar")).get("toplantilar") or [] if x["id"] == A_ID), {})
    bak("rapor ucu ve liste rapor.json'u gösteriyor", r2.get("tur") == "rapor" and len(r2.get("bolumler") or []) == 2 and a2.get("rapor") is True and a2.get("proje") == "Elle seçilen"
        and a2.get("ad") == "Depo toplantısı (düzeltildi)" and a2.get("sure_sn") == 1855, a2)
    # ses bileti ve ses ucu
    bak("ses-bilet: anahtarsız 401", istek("/toplantilar/ses-bilet", {"id": A_ID}, anahtarli=False, koken=PANO)[0] == 401)
    bak("ses-bilet: pano kökeni olmadan 403", istek("/toplantilar/ses-bilet", {"id": A_ID})[0] == 403)
    bak("ses-bilet: sesi olmayan toplantıya bilet yok; yol kaçışı reddedilir", js(istek("/toplantilar/ses-bilet", {"id": B_ID}, koken=PANO)).get("ok") is False
        and js(istek("/toplantilar/ses-bilet", {"id": "../" + A_ID}, koken=PANO)).get("ok") is False)
    def bilet(i=A_ID): return js(istek("/toplantilar/ses-bilet", {"id": i}, koken=PANO))
    bl = bilet(); BT = bl.get("bilet") or ""
    bak("ses-bilet: bilet ve adres", bl.get("ok") and len(BT) >= 24 and bl.get("url") == f"/toplantilar/ses?id={urllib.parse.quote(A_ID)}&b={BT}", bl)
    sy = lambda b, i=A_ID, **kw: istek(f"/toplantilar/ses?id={urllib.parse.quote(i)}&b={b}", anahtarli=False, **kw)
    ilk = sy(BT)
    bak("ses: ilk istek 202 (arka planda hazırlanıyor)", ilk[0] == 202 and json.loads(ilk[2]).get("hazirlaniyor") is True, ilk[0])
    m4a = os.path.join(canli, "toplantilar", A_ID, "toplanti.m4a")
    for _ in range(100):
        if os.path.isfile(m4a): break
        time.sleep(0.2)
    time.sleep(0.3)
    bak("tam_karistir: toplanti.m4a üretildi, geçici dosya kalmadı", os.path.isfile(m4a) and os.path.getsize(m4a) > 0
        and sorted(os.listdir(os.path.dirname(m4a))) == ["rapor.json", "toplanti.m4a", "zarf.json"] and sorted(os.listdir(SK)) == ["tam-ben.wav", "tam-karsi.wav", "tam.json"], os.listdir(os.path.dirname(m4a)))
    bi = subprocess.run(["afinfo", m4a], capture_output=True, text=True).stdout
    bak("tam_karistir: stereo AAC, süre uzun kanal kadar (~3 sn)", "2 ch" in bi and "aac" in bi and any(abs(float(x.split()[-2]) - 3.0) < 0.2 for x in bi.splitlines() if "estimated duration" in x), bi[:300])
    VERI = open(m4a, "rb").read(); N = len(VERI); BT = bilet()["bilet"]
    c = sy(BT, baslik={"Range": "bytes=0-99"})
    bak("ses: Range 0-99 → 206, Content-Range, Accept-Ranges, audio/mp4, 100 bayt", c[0] == 206 and c[1].get("Content-Range") == f"bytes 0-99/{N}" and c[1].get("Accept-Ranges") == "bytes"
        and c[1].get("Content-Type") == "audio/mp4" and c[2] == VERI[:100], (c[0], c[1].get("Content-Range")))
    c = sy(BT, baslik={"Range": "bytes=-50"})
    bak("ses: sondan 50 bayt → 206", c[0] == 206 and c[2] == VERI[-50:] and c[1].get("Content-Range") == f"bytes {N - 50}-{N - 1}/{N}")
    c = sy(BT, baslik={"Range": f"bytes=100-{N + 500}"})
    bak("ses: taşan son uç dosya sonuna kırpılır", c[0] == 206 and c[2] == VERI[100:])
    c = sy(BT, baslik={"Range": f"bytes={N}-"})
    bak("ses: karşılanamayan aralık 416 + Content-Range */boy", c[0] == 416 and c[1].get("Content-Range") == f"bytes */{N}")
    c = sy(BT)
    bak("ses: aralıksız istek 200, dosyanın tamamı", c[0] == 200 and c[2] == VERI and c[1].get("Accept-Ranges") == "bytes")
    bak("ses: yanlış bilet 403", sy("x" * 32)[0] == 403)
    bak("ses: başka toplantının adı, aynı bilet 403", sy(BT, B_ID)[0] == 403)
    bak("ses: yol kaçışı, aynı bilet 403", sy(BT, "../" + A_ID)[0] == 403)
    bak("ses: biletsiz ve anahtarsız 401", istek("/toplantilar/ses?id=" + A_ID, anahtarli=False)[0] == 401)
    bak("ses: anahtarla (bilet yok) okunur; anahtarla yol kaçışı 400", istek("/toplantilar/ses?id=" + A_ID, baslik={"Range": "bytes=0-9"})[0] == 206
        and istek("/toplantilar/ses?id=" + urllib.parse.quote("../x"))[0] == 400)
    bak("ses: bilet başka uçta geçmez", istek(f"/toplantilar/rapor?id={A_ID}&b={BT}", anahtarli=False)[0] == 401)
    time.sleep(4.5)
    bak("ses: bayat bilet 403", sy(BT, baslik={"Range": "bytes=0-9"})[0] == 403)
    bak("rapor ucu: ses hazır", js(istek("/toplantilar/rapor?id=" + A_ID)).get("ses_durum") == "hazir")
    # kayıt sonrası m4a'ya çevrilmiş kanal (ses_arsivi_tam_m4a): tam_karistir önce wav'a açar — bölüm dosyası küçük ad alanında
    import re, secrets, threading
    NS = {"re": re, "os": os, "sys": sys, "json": json, "time": time, "datetime": datetime, "threading": threading, "secrets": secrets, "BASE": os.path.join(T, "ns"),
          "KANIT_DIR": os.path.join(T, "ns", "kanit"), "_t": lambda a, b: a, "gecici_ad": lambda fp: f"{fp}.{os.getpid()}.tmp", "__file__": os.path.join(T, "relay.py")}
    exec(compile(open(os.path.join(KOD, "aktarici", "toplantilar.py"), encoding="utf-8").read(), "toplantilar.py", "exec"), NS)
    K2 = os.path.join(T, "ns", "ses", "2026-12-08-0900-M4a"); os.makedirs(K2); wav(os.path.join(K2, "tam-karsi.wav"), 1, 300); wav(os.path.join(T, "b.wav"), 2, 500)
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "32000", os.path.join(T, "b.wav"), os.path.join(K2, "tam-ben.m4a")], check=True, capture_output=True)
    hd = NS["tam_karistir"](K2); bi = subprocess.run(["afinfo", hd or "/yok"], capture_output=True, text=True).stdout
    bak("tam_karistir: m4a kanal açılıp karıştırıldı, hedef toplantilar/<id>/toplanti.m4a, geçici dosya yok", hd == os.path.join(T, "ns", "toplantilar", "2026-12-08-0900-M4a", "toplanti.m4a")
        and "2 ch" in bi and sorted(os.listdir(os.path.dirname(hd))) == ["toplanti.m4a", "zarf.json"] and sorted(os.listdir(K2)) == ["tam-ben.m4a", "tam-karsi.wav"], bi[:200])
    bak("tam_karistir: kaynaksız klasör None", NS["tam_karistir"](os.path.join(T, "ns", "ses", "yok")) is None)
    # --- toplantı sonu tek tur (12 Aralık, plan Aşama 4) ----------------------------------------------------------------------------------------------------
    st0 = js(istek("/status"))
    bak("/status: ses_caliyor alanı (Sus düğmesi) ve rapor_son", st0.get("ses_caliyor") is False and "rapor_son" in st0, {k: st0.get(k) for k in ("ses_caliyor", "rapor_son")})
    yc = js(istek("/toplanti-rapor", {"id": C_ID, "taslak": TC}))
    rc = os.path.join(canli, "toplantilar", C_ID, "rapor.json"); kc = json.load(open(rc, encoding="utf-8"))
    bak("rapor: proje başlıktan tahmin edildi (klasör ayardan), ilk gönderim bildirildi", yc.get("ok") and yc.get("bildirildi") is True and yc.get("proje") == "Depo" and yc.get("proje_tahmin") is True
        and kc["proje"]["klasor"] == PD and kc.get("bildirildi"), yc)
    yc2 = js(istek("/toplanti-rapor", {"id": C_ID, "taslak": dict(TC, baslik="Depo sayımı (düzeltildi)")}))
    lg = open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    bak("çift bildirim yok: aynı toplantının ikinci gönderimi güncellenir, bildirim ve ses yok", yc2.get("ok") and yc2.get("bildirildi") is False and yc2.get("yeni") is False
        and lg.count("BİLDİRİM (deneme): Toplantı raporu hazır") == 2, lg.count("BİLDİRİM (deneme): Toplantı raporu hazır"))  # A_ID ilk gönderimi + C_ID ilk gönderimi
    oz = os.path.join(T, "ozet-c.md"); open(oz, "w", encoding="utf-8").write("# Depo sayımı\n\n## Toplantı çıktısı\n\n- **Kararlar (1):** Sayım cuma\n")
    s1 = js(istek("/son-toplanti", {"ozet": oz, "baslik": "Depo sayımı", "dosya": C_ID + ".md", "metin": "ilk"}))
    s2 = js(istek("/son-toplanti", {"ozet": oz, "baslik": "Depo sayımı", "dosya": C_ID + ".md", "metin": "düzeltilmiş özet"}))
    oz2 = os.path.join(T, "ozet-b.md"); open(oz2, "w", encoding="utf-8").write("# Haftalık\n")
    s3 = js(istek("/son-toplanti", {"ozet": oz2, "baslik": "Haftalık", "dosya": B_ID + ".md", "metin": "bir"}))
    s4 = js(istek("/son-toplanti", {"ozet": oz2, "baslik": "Haftalık", "dosya": B_ID + ".md", "metin": "iki (içerik değişti)"}))
    lg = open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    bak("son-toplanti: rapor varsa özet bildirimi yok; raporsuz toplantıda içerik değişse de tek bildirim, kimlik aynı", s1.get("ok") and s2.get("guncellendi") and s3.get("ok") and s4.get("guncellendi")
        and s4.get("id") == s3.get("id") and lg.count("BİLDİRİM (deneme): Toplantı özeti hazır") == 1 and len([x for x in js(istek("/status")).get("son_toplantilar") or [] if x.get("dosya") == B_ID + ".md"]) == 1,
        lg.count("BİLDİRİM (deneme): Toplantı özeti hazır"))
    ka = js(istek("/status")).get("rapor_son") or {}
    bak("/status rapor_son: kart verisi (başlık, tek cümle, proje, projeler, hızlı işler); klasör yolu yok", ka.get("id") == C_ID and ka.get("cumle") == "Sayım planı konuşuldu."
        and ka.get("proje", {}).get("ad") == "Depo" and ka.get("projeler") == ["Depo", "Bütçe", "Kök"] and [x["tip"] for x in ka.get("hizli") or []] == ["eposta", "belge", "toplanti"]
        and PD not in json.dumps(ka), ka)
    bak("gönder: pano kökeni olmadan 403, anahtarsız 401", istek("/toplantilar/gonder", {"id": C_ID})[0] == 403 and istek("/toplantilar/gonder", {"id": C_ID}, anahtarli=False, koken=PANO)[0] == 401)
    g1 = js(istek("/toplantilar/gonder", {"id": C_ID}, koken=PANO)); hd = os.path.join(PD, "toplantilar", C_ID)
    dosyalar = sorted(os.path.relpath(os.path.join(a_, f), hd) for a_, _, fs in os.walk(hd) for f in fs)
    bak("gönder: rapor.md, rapor.html, dokum.md, ekranlar/ ve işaret yazıldı; SES YOK", g1.get("ok") and dosyalar == [".suflor-rapor.json", "dokum.md", "ekranlar/090500-1.png", "rapor.html", "rapor.md"]
        and not any(f.endswith((".m4a", ".wav", ".mp3", ".caf")) for f in dosyalar), (g1, dosyalar))
    hh = open(os.path.join(hd, "rapor.html"), encoding="utf-8").read()
    bak("gönder: rapor.html tek dosya (ekran gömülü, betik yok); dokum.md dökümü taşır", "data:image/png;base64," in hh and "<script" not in hh and "Sayım planı konuşuldu." in hh
        and "Stok sayımını cuma günü bitireceğim" in open(os.path.join(hd, "dokum.md"), encoding="utf-8").read())
    kc = json.load(open(rc, encoding="utf-8"))
    bak("gönder: rapor.json'da disa (gönderildi, proje, kısa yol)", kc.get("disa", {}).get("durum") == "gonderildi" and kc["disa"]["proje"] == "Depo" and kc["disa"].get("dosya") == 4, kc.get("disa"))
    open(os.path.join(hd, "notum.txt"), "w").write("kullanıcının notu")
    g2 = js(istek("/toplantilar/gonder", {"id": C_ID}, koken=PANO))
    bak("yeniden gönderim zararsız: aynı dosyalar yenilenir, kullanıcının dosyasına dokunulmaz", g2.get("ok") and open(os.path.join(hd, "notum.txt")).read() == "kullanıcının notu"
        and sorted(os.listdir(hd)) == [".suflor-rapor.json", "dokum.md", "ekranlar", "notum.txt", "rapor.html", "rapor.md"], (g2, os.listdir(hd)))
    bak("gönder: ayarda olmayan proje, kök klasör ve bilinmeyen toplantı reddedilir", js(istek("/toplantilar/gonder", {"id": C_ID, "proje": "Yok"}, koken=PANO)).get("proje_yok") is True
        and js(istek("/toplantilar/gonder", {"id": C_ID, "proje": "Kök"}, koken=PANO)).get("ok") is False and js(istek("/toplantilar/gonder", {"id": "../" + C_ID}, koken=PANO)).get("ok") is False
        and not os.path.exists("/toplantilar"))
    bak("gönder: başka projeye elle seçim kaydedilir (elle: true)", js(istek("/toplantilar/gonder", {"id": C_ID, "proje": "Bütçe"}, koken=PANO)).get("ok")
        and json.load(open(rc, encoding="utf-8"))["proje"] == {"ad": "Bütçe", "klasor": PB, "neden": json.load(open(rc, encoding="utf-8"))["proje"]["neden"], "guven": json.load(open(rc, encoding="utf-8"))["proje"]["guven"], "elle": True}
        and os.path.isfile(os.path.join(PB, "toplantilar", C_ID, "rapor.md")))
    # yol kaçışı: hedefte bağlantı ve yabancı klasör
    os.makedirs(os.path.join(T, "disari")); shutil.rmtree(os.path.join(PB, "toplantilar", C_ID)); os.symlink(os.path.join(T, "disari"), os.path.join(PB, "toplantilar", C_ID))
    gk = js(istek("/toplantilar/gonder", {"id": C_ID, "proje": "Bütçe"}, koken=PANO))
    bak("yol kaçışı: hedef bağlantıysa yazılmaz", gk.get("ok") is False and os.listdir(os.path.join(T, "disari")) == [], gk)
    os.remove(os.path.join(PB, "toplantilar", C_ID)); os.makedirs(os.path.join(PB, "toplantilar", C_ID)); open(os.path.join(PB, "toplantilar", C_ID, "baska.txt"), "w").write("x")
    gy = js(istek("/toplantilar/gonder", {"id": C_ID, "proje": "Bütçe"}, koken=PANO))
    bak("üzerine yazma yok: işaretsiz dolu klasöre yazılmaz", gy.get("ok") is False and os.listdir(os.path.join(PB, "toplantilar", C_ID)) == ["baska.txt"], gy)
    shutil.rmtree(os.path.join(PB, "toplantilar")); os.symlink(os.path.join(T, "disari"), os.path.join(PB, "toplantilar"))
    gt = js(istek("/toplantilar/gonder", {"id": C_ID, "proje": "Bütçe"}, koken=PANO))
    bak("yol kaçışı: proje klasöründeki toplantilar/ bağlantıysa yazılmaz", gt.get("ok") is False and os.listdir(os.path.join(T, "disari")) == [], gt)
    # gizli toplantı
    js(istek("/toplanti-rapor", {"id": G_ID, "taslak": dict(TC, baslik="Depo gizli")}))
    gg = js(istek("/toplantilar/gonder", {"id": G_ID, "proje": "Depo"}, koken=PANO)); ge = js(istek("/toplantilar/islem", {"id": G_ID, "islem": "eylem", "i": 1}, koken=PANO))
    gtk = js(istek("/toplantilar/islem", {"id": G_ID, "islem": "takip"}, koken=PANO))
    bak("gizli toplantı: projeye gönderilmez, hızlı eylem ve takip taslağı açılmaz", gg.get("gizli") is True and ge.get("gizli") is True and gtk.get("gizli") is True
        and not os.path.exists(os.path.join(PD, "toplantilar", G_ID)), (gg, ge))
    # hızlı eylemler ve takip
    lg0 = open(os.path.join(T, "relay.log"), encoding="utf-8").read().count("TASLAK (deneme)")
    e1 = js(istek("/toplantilar/islem", {"id": C_ID, "islem": "eylem", "i": 1}, koken=PANO)); e2 = js(istek("/toplantilar/islem", {"id": C_ID, "islem": "eylem", "i": 2}, koken=PANO))
    e3 = js(istek("/toplantilar/islem", {"id": C_ID, "islem": "eylem", "i": 3}, koken=PANO)); e0 = js(istek("/toplantilar/islem", {"id": C_ID, "islem": "eylem", "i": 0}, koken=PANO))
    tkp = js(istek("/toplantilar/islem", {"id": C_ID, "islem": "takip"}, koken=PANO))
    kc = json.load(open(rc, encoding="utf-8")); lg = open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    bak("hızlı eylem: e-posta ve belge taslağı açıldı (gönderilmedi), toplantı öneri sayfası; durum işin gonderim alanında", e1.get("ok") and e2.get("ok") and e3.get("ok")
        and [kc["isler"][k].get("gonderim", {}).get("durum") for k in (1, 2, 3)] == ["acildi"] * 3 and kc["isler"][3]["gonderim"]["hedef"] == "takvim"
        and lg.count("TASLAK (deneme)") - lg0 == 3 and "TAKVİM (deneme)" in lg, (e1, e2, e3))
    bak("hızlı eylem: proje işi düğme değildir; takip taslağı açıldı ve kayıtlı", e0.get("ok") is False and tkp.get("ok") and kc.get("takip_durum", {}).get("durum") == "acildi", (e0, tkp))
    ka = js(istek("/status")).get("rapor_son") or {}
    bak("kart: hızlı işlerin durumu ve takip durumu görünür", [x.get("durum") for x in ka.get("hizli") or []] == ["acildi"] * 3 and ka.get("takip", {}).get("durum") == "acildi", ka.get("hizli"))
    pr = js(istek("/toplantilar/islem", {"id": C_ID, "islem": "proje", "proje": "Depo"}, koken=PANO))
    bak("proje seçimi: tek tıkla değişir, elle; ayarda olmayan reddedilir", pr.get("ok") and pr["kart"]["proje"]["ad"] == "Depo" and pr["kart"]["proje"]["elle"]
        and js(istek("/toplantilar/islem", {"id": C_ID, "islem": "proje", "proje": "Yok"}, koken=PANO)).get("ok") is False)
    yc3 = js(istek("/toplanti-rapor", {"id": C_ID, "taslak": dict(TC, proje={"ad": "Bütçe"})}))
    kc = json.load(open(rc, encoding="utf-8"))
    bak("yeniden gönderilen taslak elle seçimi, dışa aktarım ve eylem durumunu ezmez", yc3.get("bildirildi") is False and kc["proje"]["ad"] == "Depo" and kc["disa"]["durum"] == "gonderildi"
        and kc["isler"][1]["gonderim"]["durum"] == "acildi" and kc.get("takip_durum"), kc.get("proje"))
    bak("kartı kapat: rapor_son boşalır", js(istek("/toplantilar/islem", {"id": C_ID, "islem": "kapat"}, koken=PANO)).get("ok") and js(istek("/status")).get("rapor_son") is None)
    bak("raporu aç (mini panodan): rapor_ac /status'ta", js(istek("/toplantilar/islem", {"id": C_ID, "islem": "ac"}, koken=PANO)).get("ok") and (js(istek("/status")).get("rapor_ac") or {}).get("id") == C_ID)
    rk = js(istek("/toplantilar/rapor?id=" + C_ID))
    bak("rapor ucu: sayfa için kart verisi", rk.get("kart", {}).get("disa", {}).get("durum") == "gonderildi" and len(rk["kart"]["hizli"]) == 3)
    # ayar: rapor_projeleri doğrulaması
    ay_ = lambda v: js(istek("/ayar", {"degisen": {"rapor_projeleri": v}}, koken=PANO))
    a1 = ay_([{"ad": "Yeni", "klasor": os.path.join(T, "yok-klasor")}]); a2 = ay_([{"ad": "Yeni", "klasor": "goreli/yol"}]); a3 = ay_([{"ad": "Depo", "klasor": PD, "anahtar": "depo, sayım", "kisiler": ["can\x40ornek.com"]}])
    bak("ayar rapor_projeleri: olmayan ya da göreli klasör reddedilir; virgüllü ipucu listeye çevrilir", a1.get("ok") is False and a2.get("ok") is False and a3.get("ok")
        and json.load(open(ay, encoding="utf-8"))["rapor_projeleri"] == [{"ad": "Depo", "klasor": PD, "anahtar": ["depo", "sayım"], "kisiler": ["can\x40ornek.com"]}], (a1, a2, a3))
    pk = open(os.path.join(KOD, "pano", "js", "05-konus-cevap.js"), encoding="utf-8").read() + open(os.path.join(KOD, "pano", "js", "06-sohbet-paneli.js"), encoding="utf-8").read()
    p8 = open(os.path.join(KOD, "pano", "js", "08-son-toplanti.js"), encoding="utf-8").read(); ph = open(os.path.join(KOD, "pano", "pano.html"), encoding="utf-8").read()
    bak("Sus düğmesi: aktarıcı ses çalarken de görünür (kaynak: 05 ve 06)", "k.durum==='konusuyor'||s.ses_caliyor?`<button class=gh data-sus>" in pk and "if(s.ses_caliyor)return`<div class=\"shd ok\"" in pk)
    bak("pano: toplantı sonu soru arayüzü (#kts, #tos günlüğü) yok; oturum kartı #tsk ve Rapor hazır kartı var", "id=kts" not in ph and "id=tos " not in ph and "id=tsk" in ph and "renderKapanis" not in p8
        and "function rpKart(" in p8 and "data-rp=gonder" in p8)
    # sohbet yönlendirmesi: canlı toplantı yokken kutudaki yazı toplantı oturumuna gitmez (kaynak denetimi; davranış test/toplanti-oturum.py)
    rs = open(os.path.join(KOD, "relay.py"), encoding="utf-8").read()
    bak("sohbet yönlendirmesi: oturuma yalnız canlı toplantıda (toplanti_durum algılandı/sürüyor)", 'canli = toplanti_durum() in ("algilandi", "suruyor")' in rs and "if canli and not soru:" in rs
        and "if soru and canli:" in rs and "if not bos and not soru:" not in rs)
    log = open(os.path.join(T, "relay.log"), encoding="utf-8").read()
    bak("günlükte bilet yok, hata yok; rapor ve ses satırı var", BT not in log and "Traceback" not in log and "RAPOR: yazıldı" in log and "RAPOR: güncellendi" in log and "TOPLANTI SESİ: hazır" in log,
        [l for l in log.splitlines() if "Traceback" in l or "Error" in l][:5])
finally:
    rp.terminate(); rp.wait(5); shutil.rmtree(T, ignore_errors=True)
print("toplantılar: ✓ hepsi geçti" if not hata else f"toplantılar: ✗ {len(hata)} kaldı")
sys.exit(1 if hata else 0)
