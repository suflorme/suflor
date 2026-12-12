#!/usr/bin/env python3
# Zekâ karnesi (zeka.py + aktarici/beta-veri.py paketi + teshis süzgeci): kurgu canli/ klasöründe ölçütler, asgari örnek
# ("yetersiz veri" uydurmaz), deneme toplantısı dışlama, işlev/boyut ağırlıkları, günlük satır (günde bir, metinsiz), eğilim, haftalık kullanıcı puanı sorusu,
# beta özeti süzgeçten sızıntısız geçer. Ağ yok, gerçek veri yok.
#   PYTHONDONTWRITEBYTECODE=1 python3 test/zeka.py      (kaldı → çıkış 1)
import datetime, json, os, re, shutil, sys, tempfile, threading, time
sys.dont_write_bytecode = True
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, KOD)
sys.path.append(os.path.dirname(os.path.abspath(__file__))); from pano_kaynak import pano_kaynak  # pano.html + pano/js (adım 4); append: test/zeka.py kökteki zeka.py'yi gölgelemesin
import zeka, teshis
HATA = []
def ok(ad, k, ek=None):
    print(("✓ " if k else "✗ ") + ad + ("" if k or ek is None else f" → {ek}"))
    if not k: HATA.append(ad)
GIZLI = ["Zeynep", "Kartaloğlu", "teklif fiyatı", "Bozkurt"]
def sizinti(x): m = json.dumps(x, ensure_ascii=False).lower(); return [g for g in GIZLI if g.lower() in m]

TZ = datetime.datetime.now().astimezone().tzinfo
SIMDI = datetime.datetime(2026, 11, 12, 10, 0, tzinfo=TZ); S = SIMDI.timestamp()
def iso(gun_once, saat=10, dk=0): return (SIMDI - datetime.timedelta(days=gun_once)).replace(hour=saat, minute=dk).isoformat(timespec="seconds")
def t(gun_once, saat=10, dk=0): return datetime.datetime.fromisoformat(iso(gun_once, saat, dk)).timestamp()
U = tempfile.mkdtemp(prefix="zeka-"); C = os.path.join(U, "canli"); os.makedirs(C)
def yaz(ad, satirlar, kok=C):
    with open(os.path.join(kok, ad), "w", encoding="utf-8") as f: f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in satirlar))
def yazj(ad, v): json.dump(v, open(os.path.join(C, ad), "w", encoding="utf-8"), ensure_ascii=False)

# Konuş: 30 çağrı (3 hatalı), 40 eski (pencere dışı); sorular: 25 farklı + 1 tekrar + 1 düzeltme
yaz("claude-cagri.jsonl", [{"is": "bas-konus", "at": iso(2, 10, i), "hata": "zaman" if i < 3 else None} for i in range(30)]
    + [{"is": "bas-konus", "at": iso(45), "hata": "x"} for _ in range(40)] + [{"is": "toplanti", "etiket": "deneme", "dosya": "2026-11-10-1000-Satis.md", "at": iso(2)}])
kon = [{"at": iso(3, 9, 0) if i == 0 else iso(3, 9 + i // 2, (i % 2) * 30), "soru": f"Zeynep {i} numaralı konu kelime{i} başka{i} şey{i} hakkında ne düşünüyorsun"} for i in range(25)]
kon += [{"at": iso(3, 9, 5), "soru": "Zeynep 0 numaralı konu kelime0 başka0 şey0 hakkında ne düşünüyorsun acaba"},  # 5 dk sonra aynı soru → tekrar
        {"at": iso(3, 21, 1), "soru": "Hayır, teklif fiyatı öyle değil"}]  # öncekinden 1 dk sonra → düzeltme
yaz("konus-gecmis.jsonl", sorted(kon, key=lambda r: r["at"]))
# Kartlar: 18 gerçek (12 yapıldı, 4 geçildi, 2 okundu) + deneme toplantısı (sayılmaz) + uyarı kartları 3 (2 ✓ 1 ✕)
k = []
for i in range(18):
    k.append({"id": f"k{i}", "kind": "cevap", "file": "2026-11-09-1000-Haftalik.md", "at": iso(3), "text": "Zeynep kart metni"})
    k.append({"id": f"k{i}", "status": "yapildi" if i < 12 else "gecildi" if i < 16 else "okundu", "at": iso(3)})
for i in range(10):
    k += [{"id": f"d{i}", "kind": "soyle", "file": "2026-11-10-1000-Satis.md", "at": iso(2)}, {"id": f"d{i}", "status": "gecildi", "at": iso(2)}]  # deneme etiketli
    k += [{"id": f"t{i}", "kind": "soyle", "file": "2026-11-10-test.md", "at": iso(2)}, {"id": f"t{i}", "status": "gecildi", "at": iso(2)}]   # adında test
for i in range(3): k += [{"id": f"u{i}", "kind": "dikkat", "file": "x.md", "at": iso(3)}, {"id": f"u{i}", "status": "yapildi" if i < 2 else "gecildi", "at": iso(3)}]
yaz("kartlar.jsonl", k)
# Söz kapısı: kişisel tarih 12 sunuldu (3 kabul, 2 ertele, 7 yoksay), 1 iptal
sz = []
for i in range(12):
    sz += [{"olay": "sunuldu", "karar": "simdi", "id": f"g{i}", "kaynak": "kisisel_tarih", "t": t(4)}, {"olay": "sonuc", "id": f"g{i}", "kaynak": "kisisel_tarih", "t": t(4) + 60, "sonuc": "kabul" if i < 3 else "ertele" if i < 5 else "yoksay"}]
sz += [{"olay": "sunuldu", "karar": "simdi", "id": "x", "kaynak": "kisisel_tarih", "t": t(4)}, {"olay": "iptal", "id": "x", "kaynak": "kisisel_tarih", "t": t(4)}]
yaz("soz.jsonl", sz)
yaz("karneler.jsonl", [{"at": iso(3), "dosya": "a.md", "olcu": {"gundem": "0/10"}}, {"at": iso(3, 11), "dosya": "a.md", "olcu": {"gundem": "8/10"}},
                       {"at": iso(2), "dosya": "b.md", "olcu": {"gundem": "2/4"}}, {"at": iso(2), "dosya": "c-test.md", "olcu": {"gundem": "0/20"}},
                       {"at": iso(2), "dosya": "d.md", "olcu": {"gundem": "0/12"}}, {"at": iso(2), "dosya": "e.md", "olcu": {"gundem": "0/5"}},
                       {"at": iso(2), "dosya": "f.md", "olcu": {"gundem": "0/6"}, "gundem_izlendi": True}, {"at": iso(2), "dosya": "g.md", "olcu": {"gundem": "0/3"}, "gundem_izlendi": False}])
open(os.path.join(C, "g.md"), "w", encoding="utf-8").write("| 10:00:00 | **GÜNDEM** | ✗ Açılış | |\n")  # g: satırdaki alan (izlenmedi) dosyadan önce gelir; f: alan "izlendi" (döküm yok) = gerçek sıfır
open(os.path.join(C, "e.md"), "w", encoding="utf-8").write("| 10:00:00 | **GÜNDEM** | ✗ Açılış | |\n")  # e: gündem izlendi, hiçbiri işaretlenmedi = gerçek sıfır; d: döküm/GÜNDEM satırı yok = izlenmedi
# güncellik satırları (yapi.guncellik_karne): 12 önerilen kayıt (3'ü sonra bitti), 10 bayat + 3 sonra_kapandi çıkarımı (2'si sonra yeniden açık), 1 kesin kapanmış (sayılmaz), 1 özet satırı
gs = [{"at": iso(4), "is": "hazirlik", "olay": "x", "id": f"g{i}", "tur": "is", "durum": "acik", "ilgi": .5, "karar": "gundeme_bagla", "neden": []} for i in range(1, 13)]
gs += [{"at": iso(1), "is": "hazirlik", "olay": "y", "id": f"g{i}", "tur": "is", "durum": "bitti", "ilgi": .5, "karar": "gecmis", "neden": ["sonra_kapandi"]} for i in (1, 2, 3)]
gs += [{"at": iso(4), "is": "hazirlik", "olay": "x", "id": f"k{i}", "tur": "is", "durum": "bayat", "ilgi": .1, "karar": "ele", "neden": ["vade_cok_gecti"]} for i in range(1, 11)]
gs += [{"at": iso(1), "is": "hazirlik", "olay": "y", "id": f"k{i}", "tur": "is", "durum": "acik", "ilgi": .1, "karar": "ele", "neden": []} for i in (1, 2)]
gs += [{"at": iso(3), "is": "hazirlik", "olay": "x", "id": "z1", "tur": "is", "durum": "bitti", "ilgi": .1, "karar": "ele", "neden": ["kapandi"]}, {"at": iso(3), "is": "hazirlik", "olay": "x", "ozet": {"bitti": 1}}]
yaz("guncellik.jsonl", gs)
yaz("hakem-olcum.jsonl", [{"t": iso(3), "toplanti": "x.md", "kelime": 1000, "wer_sozluk": 0.2}, {"t": iso(2), "toplanti": "y.md", "kelime": 3000, "wer_sozluk": 0.1},
                          {"t": iso(2), "toplanti": "z-test.md", "kelime": 9000, "wer_sozluk": 0.9}])

K = zeka.karne(C, 30, S); O = {f"{o['islev']}.{o['anahtar']}": o for o in K["olcut"]}
ok("konuş: hatasız 27/30 (pencere dışı 40 hatalı sayılmaz)", O["konus.hatasiz"]["n"] == 30 and O["konus.hatasiz"]["puan"] == 90, O["konus.hatasiz"])
ok("konuş: 10 dk içinde benzer soru tekrar sayılır (26/27)", O["konus.tekrarsiz"]["n"] == 27 and O["konus.tekrarsiz"]["oran"] == round(26 / 27, 3), O["konus.tekrarsiz"])
ok("konuş: 'Hayır, …' düzeltme analiz hatası (25/26)", O["konus.duzeltilmeyen"]["n"] == 26 and O["konus.duzeltilmeyen"]["oran"] == round(25 / 26, 3), O["konus.duzeltilmeyen"])
ok("konuş: öngörü ölçütü kaynak yok, puan uydurulmaz", O["konus.ihtiyac"]["durum"] == "kaynak_yok" and K["islev"]["konus"]["boyut"]["ongoru"] is None and K["islev"]["konus"]["kismi"])
ok("kart: deneme toplantısı (etiket ve adında test) dışlanır, okunan sayılmaz → 12/16; 16 < asgari 20 → puan yok", O["toplanti.kart"]["n"] == 16 and O["toplanti.kart"]["oran"] == 0.75 and O["toplanti.kart"]["puan"] is None, O["toplanti.kart"])
ok("uyarı kartı: 3 < asgari 10 → yetersiz veri, puan yok", O["toplanti.uyari"]["durum"] == "yetersiz" and O["toplanti.uyari"]["puan"] is None)
ok("öneri: iptal edilen sunulmuş sayılmaz; 3/12 kabul, 2 ertele", O["proaktif.kabul"]["n"] == 12 and O["proaktif.kabul"]["puan"] == 25 and O["proaktif.zaman"]["n"] == 12, (O["proaktif.kabul"], O["proaktif.zaman"]))
ok("gündem: son karne, deneme dışı; GÜNDEM satırı olmayan 0/12 izlenmemiştir (payda dışı), satırlı 0/5 gerçek sıfırdır; satırdaki gundem_izlendi alanı dosyadan önce gelir (f 0/6 sayılır, g 0/3 payda dışı) → 10/25",
   O["hazirlik.gundem"]["n"] == 25 and O["hazirlik.gundem"]["puan"] == 40 and "2 toplantıda gündem izlenmedi" in O["hazirlik.gundem"]["kanit"], O["hazirlik.gundem"])
ok("bayat öneri: 12 önerilenden 3'ü sonra bitmiş çıktı → bayat çıkmayan 9/12", O["hazirlik.bayat_oneri"]["n"] == 12 and O["hazirlik.bayat_oneri"]["puan"] == 75, O["hazirlik.bayat_oneri"])
ok("döküm: deneme dışı, kelimeyle ağırlıklı 1 − WER = 0,875", O["dokum.wer"]["oran"] == 0.875 and O["dokum.wer"]["n"] == 2, O["dokum.wer"])
# döküm: elle referans (wer_elle) — dinlenip düzeltilmeyen satır Whisper doğru; dinlenmeyen ölçüme girmez; deneme toplantısı dışlanır; sürüm 2 hakem satırı eskisini ezer
def elle(ad, parcalar, duz, din):
    kl = os.path.join(C, "ses-arsivi", ad); os.makedirs(kl, exist_ok=True)
    open(os.path.join(kl, "parcalar.jsonl"), "w", encoding="utf-8").write("".join(json.dumps({"dosya": f"{i}.wav", "metin": t}) + "\n" for i, t in enumerate(parcalar)))
    json.dump({"toplanti": ad, "kaydedildi": datetime.datetime.utcfromtimestamp(S - 3600).isoformat() + "Z", "duzeltmeler": [{"dosya": f"{i}.wav", "whisper": parcalar[i], "dogru": d} for i, d in duz.items()],
               "dinlenen": [f"{i}.wav" for i in din]}, open(os.path.join(kl, "duzeltme-elle.json"), "w", encoding="utf-8"))
elle("2026-11-05-1800-Gercek", ["bugün yüzde yirmi arttı", "toplantıyı yarın yapalım", "bu satır hiç dinlenmedi bence", "tamam hı kapatalım"], {0: "bugün %20 arttı", 1: "toplantıyı bugün yapalım"}, [0, 1, 3])
elle("2026-11-03-1135-Test-1", ["deneme satırı bir iki"], {0: "tamamen başka bir cümle yazdım"}, [0])
O = {f"{o['islev']}.{o['anahtar']}": o for o in zeka.karne(C, 30, S)["olcut"]}
ok("wer_elle: 3 satır dinlendi (1 düzeltilen kelime; %20 = yüzde yirmi hata değil; dinlenmeyen ve deneme toplantısı yok) → 1 hata / 9 kelime", O["dokum.wer_elle"]["n"] == 3 and O["dokum.wer_elle"]["oran"] == round(1 - 1 / 9, 3) and O["dokum.wer_elle"]["durum"] == "yetersiz", O["dokum.wer_elle"])
yaz("hakem-olcum.jsonl", [{"t": iso(3), "toplanti": "x.md", "kelime": 1000, "wer_sozluk": 0.2}, {"t": iso(2), "toplanti": "y.md", "kelime": 3000, "wer_sozluk": 0.1},
                          {"t": iso(2), "toplanti": "z-test.md", "kelime": 9000, "wer_sozluk": 0.9}, {"t": iso(1), "toplanti": "y.md", "kelime": 1000, "wer_sozluk": 0.3, "surum": 2}])
O = {f"{o['islev']}.{o['anahtar']}": o for o in zeka.karne(C, 30, S)["olcut"]}
ok("hakem: sürüm 2 satırı aynı toplantının eski satırını ezer (x 0,2·1000 + y 0,3·1000 → 1 − 0,25)", O["dokum.wer"]["oran"] == 0.75 and O["dokum.wer"]["n"] == 2 and "Gemini" in O["dokum.wer"]["ad"], O["dokum.wer"])
ok("elle referans yetersizken hakem ölçütü güven notu taşır, puana girer", "referans: hakem, güven düşük" in O["dokum.wer"]["kanit"] and O["dokum.wer"]["agirlik"] == 1)
for i in range(30): elle(f"2026-11-0{1 + i % 4}-{1000 + i}-Gercek-{i}", ["a b c d e f g h i j"], {0: "a b c d e f g h i k"}, [0])
K2 = zeka.karne(C, 30, S); O = {f"{o['islev']}.{o['anahtar']}": o for o in K2["olcut"]}
ok("wer_elle yeterli (≥ 30 satır): puan elle ölçütten; hakem ölçütü yalnız bilgi, ağırlığı 0", O["dokum.wer_elle"]["durum"] == "tamam" and O["dokum.wer"]["agirlik"] == 0 and "yalnız bilgi" in O["dokum.wer"]["kanit"] and K2["islev"]["dokum"]["puan"] == O["dokum.wer_elle"]["puan"], (O["dokum.wer_elle"], K2["islev"]["dokum"]))
ok("proje bulma: olcum-gecmis verilmezse yetersiz (uydurmaz)", O["hazirlik.bulma"]["puan"] is None)
e = K["islev"]["proaktif"]; beklenen = round((e["boyut"]["basari"] * .5 + e["boyut"]["analiz"] * .25) / .75)
ok("işlev puanı: boyut ağırlıkları (0,5/0,25/0,25; ongoru boyutu tanımsızsa kalanlar yeniden ölçeklenir)", e["puan"] == beklenen and not e["kismi"], e)
ok("işlev puanı: verisi olmayan işlev puansız, genel ortalamaya girmez", K["islev"]["tazi"]["puan"] is None and K["islev_sayi"] == sum(1 for v in K["islev"].values() if v["puan"] is not None))

# Günlük satır: günde bir, yalnız sayı
r1 = zeka.gunluk(C, S); r2 = zeka.gunluk(C, S + 3600)
satir = open(os.path.join(C, zeka.KARNE), encoding="utf-8").read()
ok("günlük: bugünün satırı bir kez yazılır", r1 and r2 is None and satir.count("\n") == 1)
ok("günlük: satırda metin yok (kanıt/ad/soru metni sızmaz)", not sizinti(satir) and "kanit" not in satir and "Hatasız" not in satir, satir[:200])
ok("günlük: dosya 0600", oct(os.stat(os.path.join(C, zeka.KARNE)).st_mode & 0o777) == "0o600")
eski = dict(json.loads(satir)); eski.update(tarih=(SIMDI.date() - datetime.timedelta(days=8)).isoformat(), t=S - 8 * 86400); eski["islev"] = dict(eski["islev"], proaktif=dict(eski["islev"]["proaktif"], p=50))
open(os.path.join(C, zeka.KARNE), "w", encoding="utf-8").write(json.dumps(eski) + "\n" + satir)
eg = zeka.egilim(C, {a: v["puan"] for a, v in K["islev"].items()}, S, 7)
ok("eğilim: 7 gün önceki kayda göre fark", eg["proaktif"] == e["puan"] - 50 and eg["konus"] == 0, eg)

# Kullanıcı puanı sorusu (haftada bir)
ok("soru: karnenin ilk kaydı 8 gün önce, hiç cevap yok → kullanılan işlevler sorulur (en çok 4)", zeka.soru_gerekli(C, S) == ["konus", "toplanti"], zeka.soru_gerekli(C, S))
ok("puan satırı: geçersiz işlev/puan reddedilir", zeka.puan_satiri("tazi", 3) is None and zeka.puan_satiri("konus", 6) is None and zeka.puan_satiri("konus", True) is None and zeka.puan_satiri("konus", "4") is None)
open(os.path.join(C, zeka.PUAN), "a").write(zeka.puan_satiri("konus", 4, simdi=S - 3 * 86400))
ok("soru: 3 gün önce cevaplandı → bu hafta sorulmaz", zeka.soru_gerekli(C, S) == [])
ok("soru: 8 gün sonra yeniden sorulur", zeka.soru_gerekli(C, S + 5 * 86400 + 60) != [])
PY = open(os.path.join(C, zeka.PUAN)).read()
open(os.path.join(C, zeka.PUAN), "w").write(zeka.puan_satiri("konus", 4, simdi=S - 10 * 86400) + zeka.puan_satiri(gec=True, simdi=S - 86400)); a1 = zeka.soru_gerekli(C, S)
open(os.path.join(C, zeka.PUAN), "w").write(zeka.puan_satiri("konus", 4, simdi=S - 10 * 86400) + zeka.puan_satiri(gec=True, simdi=S - 3 * 86400)); a2 = zeka.soru_gerekli(C, S)
open(os.path.join(C, zeka.PUAN), "w").write(PY)
ok("soru: 'Şimdi değil' 2 gün erteler", a1 == [] and a2 != [], (a1, a2))
ok("kullanıcı puanı karneye karışmaz, ayrı döner", zeka.karne(C, 30, S)["kullanici"] == {"konus": {"n": 1, "ort": 4.0}} and zeka.karne(C, 30, S)["islev"]["konus"]["puan"] == K["islev"]["konus"]["puan"])

# Yeni sinyaller: tepki, Kesişim (yalnız sayı, az veride oran yok)
SG0 = zeka.karne(C, 30, S)["sinyal"]
ok("sinyal: veri yokken sıfır ve oran None (puan uydurulmaz)", "mutabakat" not in SG0 and not SG0["tepki"] and SG0["kesisim"]["geri_orani"] is None, SG0)
yaz("tepki.jsonl", [{"zaman": iso(2), "kaynak": "tazi", "id": f"b{i}", "deger": "iyi" if i < 4 else "yanlis"} for i in range(6)] + [{"zaman": iso(2), "kaynak": "kesisim", "id": "k1", "deger": "yanlis"}])
yaz("kesisim-coz.jsonl", [{"t": iso(2), "id": f"c{i}", "karar": "duzelt", "eylem": "tazi_dosya_eklendi", "guven": 0.9} for i in range(5)] + [{"t": iso(2), "id": "a", "karar": "arastir", "eylem": "tazi_kuyrukta"}, {"t": iso(2), "id": "b", "karar": "birak", "eylem": "birakildi"},
     {"t": iso(1), "id": "c0", "karar": "duzelt", "eylem": "geri_alindi"}, {"t": iso(2), "id": "y", "karar": "duzelt", "eylem": "oh_yazilacakti_kapali"}])
SG = zeka.karne(C, 30, S)["sinyal"]; tp, ke = SG["tepki"], SG["kesisim"]
ok("sinyal tepki: kaynak başına iyi/yanlış; 6 örnekle oran var, 1 örnekle yok", tp["tazi"] == {"iyi": 4, "yanlis": 2, "n": 6, "iyi_orani": 0.667} and tp["kesisim"]["iyi_orani"] is None and tp["kesisim"]["n"] == 1, tp)
ok("sinyal tepki: tazi/kesisim ölçütleri karneye girer (6 ≥ asgari 5 → puan 67; kesisim yetersiz)", {o["anahtar"]: o for o in zeka.karne(C, 30, S)["olcut"] if o["islev"] in ("tazi", "kesisim")}["bulgu"]["puan"] == 67 and {o["anahtar"]: o for o in zeka.karne(C, 30, S)["olcut"] if o["islev"] == "kesisim"}["celiski"]["durum"] == "yetersiz")
gk = list(ke["gunler"].values())[0] if len(ke["gunler"]) == 1 else None
ok("sinyal kesişim: düzeltilen 5 (kapalı yazma sayılmaz), araştırılan 1, bırakılan 1, geri alınan 1 → geri oranı %20", ke["duzeltilen"] == 5 and ke["geri_alinan"] == 1 and ke["geri_orani"] == 0.2 and sum(v["araştırılan".replace("ş", "s").replace("ı", "i")] for v in ke["gunler"].values()) == 1 and sum(v["birakilan"] for v in ke["gunler"].values()) == 1, ke)
ok("sinyal: karne özet satırına metinsiz girer", zeka.ozet_satir(zeka.karne(C, 30, S), S)["sinyal"]["tepki"]["tazi"]["iyi"] == 4 and "mutabakat" not in SG and not sizinti(SG))
for _a in ("tepki.jsonl", "kesisim-coz.jsonl"): os.remove(os.path.join(C, _a))
# Beta özeti + teshis süzgeci
bo = zeka.beta_ozet(C, S - 7 * 86400, S + 86400); tz = teshis.temizle({"zeka": bo})["zeka"]
ok("beta: işlev puanı ve kullanıcı puanı süzgeçten geçer", tz["zeka_karne"]["proaktif"]["puan"] == e["puan"] and tz["zeka_kullanici"]["konus"]["ort"] == 4.0 and tz["zeka_gec"] == 0, tz)
ok("beta: bilinmeyen işlev anahtarı '?n' olur, metin yok", "?1" in teshis.temizle({"zeka_karne": {"Zeynep Bozkurt": {"puan": 3}}})["zeka_karne"] and not sizinti(tz))

# Kaynak denetimi: kurulum KOPYA, teshis KOD_DOSYALARI, pano/dil
src = lambda p: pano_kaynak() if p == "pano/pano.html" else open(os.path.join(KOD, p), encoding="utf-8").read()
ok("kurulum.py KOPYA ve teshis.py KOD_DOSYALARI zeka.py içerir", '"zeka.py"' in src("kurulum.py").split("KOPYA = [", 1)[1].split("]", 1)[0] and "zeka.py" in teshis.KOD_DOSYALARI)
ok("beta-veri.py haftalık pakette 'zeka' alanı", '"zeka": _beta_zeka(bas, son)' in src("aktarici/beta-veri.py"))
ok("pano: /dusunme ucu ve zeka_puan düğmeleri kalktı (puan sorusu panoda yok)", "/dusunme" not in src("pano/pano.html") and "zeka_puan" not in src("pano/pano.html") and not os.path.exists(os.path.join(KOD, "aktarici", "dusunme.py")))
# toplanti-claude.py karne_satiri_yaz (12 Kasım): karneler.jsonl'e metinsiz satır + gundem_izlendi; gündemsiz ve gizli toplantıda yazılmaz
import types as _ty
_tc = open(os.path.join(KOD, "toplanti-claude.py"), encoding="utf-8").read(); _kd = tempfile.mkdtemp(prefix="karne-satir-")
_ns = {"os": os, "json": json, "datetime": datetime, "A": _ty.SimpleNamespace(dir=_kd), "_yapi": lambda: _ty.SimpleNamespace(gizli_mi=lambda d, f: f == "gizli.md")}
exec(_tc[_tc.index("def karne_satiri_yaz(v):"):_tc.index("def sonuc_cmd():")], _ns)
_ns["karne_satiri_yaz"]({"dosya": "x.md", "olcu": {"gundem": "3/5"}, "gundem_izlendi": True, "baslik": "GİZLİ-BAŞLIK"}); _ns["karne_satiri_yaz"]({"dosya": "y.md", "olcu": {}, "gundem_izlendi": False})
_ns["karne_satiri_yaz"]({"dosya": "gizli.md", "olcu": {"gundem": "1/2"}, "gundem_izlendi": True})
_kl = [json.loads(l) for l in open(os.path.join(_kd, "karneler.jsonl"), encoding="utf-8")]
ok("karne_satiri_yaz: yalnız gündemli ve gizli olmayan toplantı; dosya, gündem x/y, gundem_izlendi; başlık/metin yok", len(_kl) == 1 and _kl[0]["dosya"] == "x.md" and _kl[0]["olcu"] == {"gundem": "3/5"} and _kl[0]["gundem_izlendi"] is True and "BAŞLIK" not in json.dumps(_kl, ensure_ascii=False), _kl)
ok("toplanti-claude.py: sonuc karne_hesap'tan hemen sonra karne satırını yazar; karne_hesap gundem_izlendi'yi işaretlerden çıkarır", "v = karne_hesap(md); sf = v[\"suflor\"]; o = v[\"olcu\"]\n    karne_satiri_yaz(v)" in _tc and '"gundem_izlendi": bool(ticks)' in _tc)
print("\n" + ("hepsi geçti" if not HATA else f"{len(HATA)} kaldı")); sys.exit(1 if HATA else 0)
