# Suflor.me toplantı raporu (rapor.json şema v1; plan Aşama 2). Saf işlevler: dosya, ağ, saat okuma yok (simdi dışarıdan gelir) — kolay test.
# Bölüm DEĞİLDİR: relay.py'nin ad alanına yüklenmez; aktarici/toplantilar.py kendi ad alanında çalıştırır (profil.py gibi), testler doğrudan yükler. Python 3.9 uyumlu.
# Akış: Claude taslak yazar → taslak_dogrula (bilinen alanlar, tür ve uzunluk; bozuk öğe atılır, hata listesi döner) → rapor_kur aktarıcının
# hesapladığı alanları ekler: başlangıç/bitiş/süre, bölüm bitişi/dakikası/ekranları, işin bölümü ve dökümde doğrulanmış saati, ekranın bölümü,
# konuşma payı (satır sürelerinden), ses alanı (tam.json). Döküm saati yerel "SS:DD[:ss]"; toplantı başından saniye (sn) gece yarısını geçse de artar.
import datetime, re

SURUM = 1
SAAT_RX = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")
TARIH_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")
GUN = 86400
ONCE_PAY = 3600       # toplantı adındaki saatten en çok 1 sa önceki satır "önce" sayılır (gerisi gece yarısı geçişi)
SATIR_EN_UZUN = 45    # konuşma payında bir satırın en uzun süresi (sn): uzun sessizlik konuşmaya yazılmasın
SAAT_TOL = 120        # işin saati dökümde ±2 dk içinde bir satıra denk gelmeli
BOLUM_TOL = 30        # bölüm başından en çok 30 sn önceki an o bölüme sayılır (saat yuvarlaması)
ALANLAR = {"baslik", "katilimcilar", "ozet", "bolumler", "isler", "kararlar", "acik_kalanlar", "sorular", "ekranlar", "proje", "takip", "duzeltmeler", "dokum_notu", "eposta_yeterdi"}
# Toplantı sonu tek tur (plan Aşama 4, 12 Aralık): iş türü "hizli" (tek adım, bağlam gerektirmez; kartta tek düğme) ya da "proje" (raporla projeye gider).
# Hızlı eylem yalnız kullanıcının kendi işinde (ben: true) ve geçerli "eylem" ile: eposta (taslak açılır), toplanti (takvim öneri penceresi), belge (ekli taslak).
# Hiçbiri kendiliğinden gönderilmez; kullanıcı düğmeye basınca aktarıcı taslağı açar, sonucu işin "gonderim" alanına yazar.
EYLEM_TIP = ("eposta", "toplanti", "belge")
ADRES_RX = re.compile(r"^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>]+$")

def _m(v, n):  # tek satır, kırpılmış metin; metin değilse ""
    return " ".join(v.split())[:n] if isinstance(v, str) else ""
def _uzun(v, n):  # satır sonları korunur (bölüm metni, döküm notu)
    return v.strip()[:n] if isinstance(v, str) else ""
def saat_sn(s):  # "SS:DD[:ss]" → günün saniyesi; geçersiz → None
    m = SAAT_RX.match(str(s or "").strip())
    if not m: return None
    h, d, n = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
    return h * 3600 + d * 60 + n if h < 24 and d < 60 and n < 60 else None
def _saat_metin(sn):  # günün saniyesi (gece yarısını geçmiş olabilir) → "SS:DD:ss"
    sn = int(sn) % GUN; return f"{sn // 3600:02d}:{sn % 3600 // 60:02d}:{sn % 60:02d}"
def _iso(v):  # "YYYY-AA-GGTSS:DD[:ss]" → datetime; geçersiz → None
    try: return datetime.datetime.fromisoformat(str(v or "")[:19])
    except ValueError: return None

# --- Taslak doğrulama ------------------------------------------------------------------------------------------------------------------------------
def _saat_temiz(v, yer, hatalar, zorunlu=False):
    if v in (None, ""):
        if zorunlu: hatalar.append(f"{yer}: saat yok")
        return None
    if saat_sn(v) is None: hatalar.append(f"{yer}: saat geçersiz ({_m(str(v), 20)})"); return None
    return str(v).strip()
def _liste(taslak, ad, hatalar, en_cok):
    v = taslak.get(ad)
    if v is None: return []
    if not isinstance(v, list): hatalar.append(f"{ad}: liste değil"); return []
    if len(v) > en_cok: hatalar.append(f"{ad}: {len(v)} öğe, ilk {en_cok} alındı")
    return v[:en_cok]

def _kime(v):  # alıcılar: ad ya da adres listesi (virgüllü metin de olur) → (liste, hata)
    if v in (None, ""): return [], None
    if isinstance(v, str): v = re.split(r"[,;]", v)
    if not isinstance(v, list): return [], "kime liste değil"
    out = []
    for x in v[:10]:
        x = _m(x, 120).strip("<> ")
        if x and x.lower() not in [o.lower() for o in out]: out.append(x)
    return out, ("en çok 10 alıcı" if len(v) > 10 else None)
def eylem_dogrula(e):  # hızlı eylem → (temiz, hata); tip: eposta {kime, konu, metin} · toplanti {kime, konu, metin?} · belge {kime, konu?, metin?, belge}
    if not isinstance(e, dict): return None, "eylem yok"
    tip = e.get("tip")
    if tip not in EYLEM_TIP: return None, f"eylem.tip {'/'.join(EYLEM_TIP)} olmalı"
    kime, kh = _kime(e.get("kime"))
    if kh: return None, "eylem." + kh
    konu, metin = _m(e.get("konu"), 160), _uzun(e.get("metin"), 4000)
    if tip == "eposta" and not (konu and metin): return None, "eposta eyleminde konu ve metin gerekir"
    if tip == "toplanti" and not konu: return None, "toplantı eyleminde konu gerekir"
    out = {"tip": tip, "kime": kime, "konu": konu or None, "metin": metin or None}
    if tip == "belge":
        b = e.get("belge")
        if isinstance(b, dict): b = b.get("ekran") if b.get("ekran") is not None else b.get("ad")  # {"ekran": n} ya da {"ad": "…"} de olur
        if isinstance(b, int) and not isinstance(b, bool) and b >= 1: out["belge"] = {"ekran": b}
        elif isinstance(b, str) and _m(b, 200) and "/" not in b and "\\" not in b and not b.startswith("."): out["belge"] = {"ad": _m(b, 200)}
        else: return None, "belge eyleminde belge (ekran numarası ya da toplantıya eklenen dosyanın adı) gerekir"
    return out, None

# S353 (16 Aralık): madde başına proje. Karar, iş ve açık kalan maddesinin "proje" alanı (ayardaki proje adı) yalnız raporun ana projesinden farklıysa
# yazılır; alan yoksa madde ana projededir (eski raporlar dahil). "proje_kaynak": model (taslakta Claude yazdı) | tahmin (madde_proje_tahmin) | elle (panoda seçildi).
MADDE_GRUP = ("kararlar", "isler", "acik_kalanlar")
def _madde_pj(x):  # taslaktaki madde etiketi → {"proje": ad} | {} (ayarda olup olmadığını aktarıcı denetler)
    pj = _m(x.get("proje"), 120) if isinstance(x, dict) else ""
    return {"proje": pj} if pj else {}
def taslak_dogrula(taslak):  # → (temiz, hatalar); temiz yalnız bilinen alanlar, bozuk öğe atılır (hatalarda yazar)
    hatalar = []
    if not isinstance(taslak, dict): return {}, ["taslak sözlük değil"]
    for k in sorted(set(taslak) - ALANLAR): hatalar.append(f"bilinmeyen alan atıldı: {_m(str(k), 40)}")
    t = {}
    if taslak.get("baslik") is not None:
        t["baslik"] = _m(taslak["baslik"], 160)
        if not t["baslik"]: hatalar.append("baslik: boş ya da metin değil"); t.pop("baslik")
    ey = taslak.get("eposta_yeterdi")  # "bu toplantı e-postayla çözülebilirdi" işareti (AYRINTI §9); yalnız bilgi, soru sorulmaz
    if isinstance(ey, dict): t["eposta_yeterdi"] = {"deger": ey.get("deger") is True, "gerekce": _m(ey.get("gerekce"), 300)}
    elif ey is not None: hatalar.append("eposta_yeterdi: sözlük değil")
    oz = taslak.get("ozet")
    if isinstance(oz, dict):
        ma = oz.get("maddeler") if isinstance(oz.get("maddeler"), list) else []
        t["ozet"] = {"cumle": _m(oz.get("cumle"), 600), "maddeler": [x for x in (_m(m, 500) for m in ma[:20]) if x]}
        if not t["ozet"]["cumle"]: hatalar.append("ozet.cumle yok")
    elif oz is not None: hatalar.append("ozet: sözlük değil")
    else: hatalar.append("ozet yok")
    kat = []
    for i, k in enumerate(_liste(taslak, "katilimcilar", hatalar, 60)):
        if isinstance(k, str): k = {"ad": k}
        ad = _m(k.get("ad"), 80) if isinstance(k, dict) else ""
        if not ad: hatalar.append(f"katilimcilar[{i}]: ad yok"); continue
        ep = _m(k.get("eposta"), 120)
        kat.append({"ad": ad, "tam": _m(k.get("tam"), 120) or ad, "eposta": ep if "@" in ep else None})
    if kat: t["katilimcilar"] = kat
    bl = []
    for i, b in enumerate(_liste(taslak, "bolumler", hatalar, 40)):
        if not isinstance(b, dict): hatalar.append(f"bolumler[{i}]: sözlük değil"); continue
        s = _saat_temiz(b.get("bas"), f"bolumler[{i}]", hatalar, True); bas = _m(b.get("baslik"), 160)
        if s is None: continue
        if not bas: hatalar.append(f"bolumler[{i}]: başlık yok"); continue
        bl.append({"bas": s, "baslik": bas, "metin": _uzun(b.get("metin"), 4000)})
    t["bolumler"] = bl
    isl = []
    for i, x in enumerate(_liste(taslak, "isler", hatalar, 80)):
        if not isinstance(x, dict): hatalar.append(f"isler[{i}]: sözlük değil"); continue
        me = _m(x.get("metin"), 600)
        if not me: hatalar.append(f"isler[{i}]: metin yok"); continue
        tr = _m(x.get("tarih"), 10) or None
        if tr and not TARIH_RX.match(tr): hatalar.append(f"isler[{i}]: tarih geçersiz ({tr})"); tr = None
        g = x.get("gonderim") if isinstance(x.get("gonderim"), dict) else None
        ben = x.get("ben") is True; tur = "hizli" if x.get("tur") == "hizli" else "proje"; ey = None
        if x.get("tur") not in (None, "", "hizli", "proje"): hatalar.append(f"isler[{i}]: tur hizli ya da proje olmalı")
        if tur == "hizli":
            ey, eh = eylem_dogrula(x.get("eylem"))
            if eh: hatalar.append(f"isler[{i}]: {eh}; proje işi sayıldı"); tur = "proje"
            elif not ben: hatalar.append(f"isler[{i}]: hızlı eylem yalnız kullanıcının kendi işinde; proje işi sayıldı"); tur = "proje"; ey = None
        isl.append({"kim": _m(x.get("kim"), 80), "metin": me, "tarih": tr, "tarih_metin": _m(x.get("tarih_metin"), 80) or None,
                    "saat": _saat_temiz(x.get("saat"), f"isler[{i}]", hatalar), "ben": ben, "tur": tur, **({"eylem": ey} if tur == "hizli" else {}), **_madde_pj(x),
                    **({"gonderim": {"hedef": _m(g.get("hedef"), 40) or None, "durum": _m(g.get("durum"), 40) or None, "id": _m(g.get("id"), 200) or None}} if g else {})})
    t["isler"] = isl
    ka = []
    for i, x in enumerate(_liste(taslak, "kararlar", hatalar, 60)):
        if isinstance(x, str): x = {"metin": x}
        me = _m(x.get("metin"), 600) if isinstance(x, dict) else ""
        if not me: hatalar.append(f"kararlar[{i}]: metin yok"); continue
        ka.append({"metin": me, "kim": _m(x.get("kim"), 80) or None, "saat": _saat_temiz(x.get("saat"), f"kararlar[{i}]", hatalar), **_madde_pj(x)})
    t["kararlar"] = ka
    ac = []
    for i, x in enumerate(_liste(taslak, "acik_kalanlar", hatalar, 60)):
        if isinstance(x, str): x = {"metin": x}
        me = _m(x.get("metin"), 600) if isinstance(x, dict) else ""
        if not me: hatalar.append(f"acik_kalanlar[{i}]: metin yok"); continue
        ac.append({"metin": me, "kim": _m(x.get("kim"), 80) or None, **_madde_pj(x)})
    t["acik_kalanlar"] = ac
    tk = taslak.get("takip")
    if isinstance(tk, dict):
        kime, kh = _kime(tk.get("kime"))
        if kh: hatalar.append("takip: " + kh)
        if _m(tk.get("konu"), 160) and _uzun(tk.get("metin"), 4000): t["takip"] = {"kime": kime, "konu": _m(tk.get("konu"), 160), "metin": _uzun(tk.get("metin"), 4000)}
        else: hatalar.append("takip: konu ya da metin yok")
    elif tk is not None: hatalar.append("takip: sözlük değil")
    so = []
    for i, x in enumerate(_liste(taslak, "sorular", hatalar, 60)):
        if not isinstance(x, dict): hatalar.append(f"sorular[{i}]: sözlük değil"); continue
        me = _m(x.get("metin"), 600)
        if not me: hatalar.append(f"sorular[{i}]: metin yok"); continue
        so.append({"saat": _saat_temiz(x.get("saat"), f"sorular[{i}]", hatalar), "kim": _m(x.get("kim"), 80), "metin": me, "not": _m(x.get("not"), 600) or None})
    t["sorular"] = so
    ek = []
    for i, x in enumerate(_liste(taslak, "ekranlar", hatalar, 200)):
        n = x.get("n") if isinstance(x, dict) else None
        if not isinstance(n, int) or isinstance(n, bool) or n < 1: hatalar.append(f"ekranlar[{i}]: n geçersiz"); continue
        ek.append({"n": n, "aciklama": _m(x.get("aciklama"), 400)})
    t["ekranlar"] = ek
    pr = taslak.get("proje")
    if isinstance(pr, dict) and _m(pr.get("ad"), 120):
        try: gv = max(0.0, min(1.0, float(pr.get("guven")))) if pr.get("guven") is not None else None
        except (TypeError, ValueError): gv = None; hatalar.append("proje.guven sayı değil")
        t["proje"] = {"ad": _m(pr.get("ad"), 120), "klasor": _m(pr.get("klasor"), 400) or None, "neden": _m(pr.get("neden"), 300) or None,
                      "guven": gv, "elle": pr.get("elle") is True}
    elif pr is not None: hatalar.append("proje: ad yok ya da sözlük değil")
    dz = []
    for x in _liste(taslak, "duzeltmeler", hatalar, 100):
        if isinstance(x, str) and _m(x, 300): dz.append(_m(x, 300))
        elif isinstance(x, dict):
            d = {k: _m(x.get(k), 300) for k in ("once", "sonra", "neden") if _m(x.get(k), 300)}
            if d: dz.append(d)
    t["duzeltmeler"] = dz
    t["dokum_notu"] = _uzun(taslak.get("dokum_notu"), 2000) or None
    return t, hatalar

# --- Zaman çizgisi ---------------------------------------------------------------------------------------------------------------------------------
def _satirlar(ds):  # (saat, kim, metin, isaret, sistem) ya da {"saat","kim","metin","sistem"} → [{saat, sod, kim, metin, sistem}]
    out = []
    for x in ds or []:
        if isinstance(x, dict): s, k, me, si = x.get("saat"), x.get("kim"), x.get("metin"), bool(x.get("sistem"))
        elif isinstance(x, (list, tuple)) and len(x) >= 3: s, k, me, si = x[0], x[1], x[2], bool(x[4]) if len(x) > 4 else False
        else: continue
        sod = saat_sn(s)
        if sod is not None: out.append({"saat": str(s).strip(), "sod": sod, "kim": str(k or ""), "metin": str(me or ""), "sistem": si})
    return out

class _Cizgi:  # toplantı başından saniye: ref = toplantı adındaki saat (yoksa ilk satır); gece yarısını geçen satır ertesi güne sayılır
    def __init__(s, bas_iso, satirlar):
        ref = _iso(bas_iso)
        if ref is None and satirlar:  # tarih bilinmiyorsa bugünün tarihi uydurulmaz: yalnız saat
            ref = datetime.datetime(2000, 1, 1) + datetime.timedelta(seconds=satirlar[0]["sod"])
        s.tarih_bilinir = _iso(bas_iso) is not None
        s.ref = ref or datetime.datetime(2000, 1, 1)
        s.ref_sod = s.ref.hour * 3600 + s.ref.minute * 60 + s.ref.second
        ofs = [s._ref_ofs(x["sod"]) for x in satirlar]
        s.ilk = min(ofs) if ofs else 0; s.son = max(ofs) if ofs else 0
        s.bas = s.ref + datetime.timedelta(seconds=s.ilk); s.bit = s.ref + datetime.timedelta(seconds=s.son)
    def _ref_ofs(s, sod):
        d = (sod - s.ref_sod) % GUN
        return d - GUN if d > GUN - ONCE_PAY else d
    def sn(s, saat):  # "SS:DD[:ss]" → toplantı başından saniye (None: geçersiz)
        sod = saat_sn(saat)
        return None if sod is None else s._ref_ofs(sod) - s.ilk
    def sure(s): return s.son - s.ilk

def _bolum_bul(bolumler, sn):
    if sn is None: return None
    i = None
    for j, b in enumerate(bolumler):
        if b.get("sn") is not None and b["sn"] <= sn + BOLUM_TOL: i = j
    return i

def _konusma_payi(satirlar, cz):
    ks = sorted(((cz.sn(x["saat"]), x) for x in satirlar if not x["sistem"] and x["kim"].strip()), key=lambda a: a[0])  # yalnız saate göre: aynı saniyede iki satır sözlükleri karşılaştırmasın
    pay, adet = {}, {}
    for i, (sn, x) in enumerate(ks):
        tahmin = max(2.0, len(x["metin"].split()) * 0.45)
        ara = ks[i + 1][0] - sn if i + 1 < len(ks) else 0
        d = min(ara if ara > 0 else tahmin, SATIR_EN_UZUN)
        pay[x["kim"]] = pay.get(x["kim"], 0.0) + d; adet[x["kim"]] = adet.get(x["kim"], 0) + 1
    top = sum(pay.values()) or 1.0
    return [{"kim": k, "sn": round(v), "oran": round(100.0 * v / top, 1), "satir": adet[k]} for k, v in sorted(pay.items(), key=lambda a: -a[1])]

def _ses(tam_json, cz):  # tam.json → {var, t0, sure_sn, ofset_sn}; ses konumu = ofset_sn + sn (toplantı başından saniye)
    if not isinstance(tam_json, dict) or not isinstance(tam_json.get("t0"), (int, float)): return {"var": False, "t0": None, "sure_sn": None, "ofset_sn": None}
    sure = tam_json.get("sn")
    ofs = round(cz.bas.timestamp() - float(tam_json["t0"]), 2) if cz.tarih_bilinir else None  # yerel saat (döküm) ↔ epoch (ses)
    return {"var": True, "t0": round(float(tam_json["t0"]), 3), "sure_sn": round(float(sure), 2) if isinstance(sure, (int, float)) else None, "ofset_sn": ofs}

def _sozcukler(s): return {w[:5] for w in re.findall(r"\w{4,}", str(s or "").lower())}  # ilk 5 harf: Türkçe ek ("tablosunu" ~ "tablosuna")
def _saat_dogrula(is_, satirlar, cz):  # → (saat, sn, dogru): verilen saat ±SAAT_TOL içinde bir satıra denk geliyorsa doğru; yoksa metin benzerliğiyle satır aranır
    adaylar = [(cz.sn(x["saat"]), x) for x in satirlar if not x["sistem"]]
    if is_.get("saat"):
        h = cz.sn(is_["saat"])
        yakin = [a for a in adaylar if abs(a[0] - h) <= SAAT_TOL]
        if yakin: return is_["saat"], h, True
    w = _sozcukler(is_.get("metin"))
    if len(w) >= 2:
        en, sec = 0.0, None
        for sn, x in adaylar:
            o = len(w & _sozcukler(x["metin"])) / len(w)
            if o > en: en, sec = o, (sn, x)
        if sec and en >= 0.4 and len(w & _sozcukler(sec[1]["metin"])) >= 2: return sec[1]["saat"], sec[0], True
    if is_.get("saat"): return is_["saat"], cz.sn(is_["saat"]), False
    return None, None, False

def _katilimcilar(verilen, satirlar):
    out, gor = [], set()
    for k in verilen or []:
        if isinstance(k, str): k = {"ad": k}
        if not isinstance(k, dict) or not _m(k.get("ad"), 80) or _m(k.get("ad"), 80).lower() in gor: continue
        ep = _m(k.get("eposta"), 120); gor.add(_m(k["ad"], 80).lower())
        out.append({"ad": _m(k["ad"], 80), "tam": _m(k.get("tam"), 120) or _m(k["ad"], 80), "eposta": ep if "@" in ep else None})
    if out: return out
    for x in satirlar:  # aktarıcı da Claude da vermediyse dökümde konuşanlar
        k = x["kim"].strip()
        if k and not x["sistem"] and k.lower() not in gor: gor.add(k.lower()); out.append({"ad": k, "tam": k, "eposta": None})
    return out

def _ekranlar(ekranlar, cz, aciklama=None):
    aciklama = aciklama or {}; out = []
    for e in ekranlar or []:
        if not isinstance(e, dict) or not isinstance(e.get("n"), int): continue
        out.append({"n": e["n"], "dosya": str(e.get("dosya") or ""), "saat": str(e.get("saat") or "") or None, "sn": cz.sn(e.get("saat")),
                    "aciklama": aciklama.get(e["n"]) or None, "bolum": None})
    return sorted(out, key=lambda e: e["n"])

def rapor_kur(taslak, dokum_satirlari, ekranlar=None, tam_json=None, katilimcilar=None, meta=None, simdi=None):
    # taslak: Claude'un taslağı (doğrulanmamış da olabilir) · dokum_satirlari: _ar_oku satırları · ekranlar: [{n, dosya, saat}] · tam_json: ses arşivi tam.json
    # katilimcilar: aktarıcının listesi (yoksa taslaktaki, o da yoksa dökümde konuşanlar) · meta: {id, baslik, bas (ISO, toplantı adındaki saat), platform}
    # → (rapor, hatalar)
    meta = meta or {}; t, hatalar = taslak_dogrula(taslak)
    st = _satirlar(dokum_satirlari); cz = _Cizgi(meta.get("bas"), st)
    bl = []
    for b in t.get("bolumler") or []: bl.append(dict(b, sn=cz.sn(b["bas"])))
    bl.sort(key=lambda b: b["sn"])
    for i, b in enumerate(bl):
        bit_sn = bl[i + 1]["sn"] if i + 1 < len(bl) else max(cz.sure(), b["sn"])
        b["bit"] = _saat_metin(cz.ref_sod + cz.ilk + bit_sn); b["bit_sn"] = bit_sn; b["dk"] = max(0, round((bit_sn - b["sn"]) / 60)); b["ekranlar"] = []
    ek = _ekranlar(ekranlar, cz, {e["n"]: e["aciklama"] for e in t.get("ekranlar") or [] if e["aciklama"]})
    bilinen = {e["n"] for e in ek}
    for e in t.get("ekranlar") or []:
        if e["n"] not in bilinen: hatalar.append(f"ekran {e['n']}: kayıtta yok, açıklaması atıldı")
    for e in ek:
        e["bolum"] = _bolum_bul(bl, e["sn"])
        if e["bolum"] is not None: bl[e["bolum"]]["ekranlar"].append(e["n"])
    isl = []
    for x in t.get("isler") or []:
        s, sn, dogru = _saat_dogrula(x, st, cz)
        g = x.get("gonderim") or {"hedef": None, "durum": "yok", "id": None}  # kendiliğinden gönderim yok: tarih ve takip ilgili projede; hızlı eylem kullanıcı basınca işlenir
        isl.append(dict(x, saat=s, sn=sn, saat_dogru=dogru, bolum=_bolum_bul(bl, sn), gonderim=g))
    so = [dict(x, sn=cz.sn(x["saat"]) if x["saat"] else None, bolum=_bolum_bul(bl, cz.sn(x["saat"]) if x["saat"] else None)) for x in t.get("sorular") or []]
    ka = [dict(x, sn=cz.sn(x["saat"]) if x["saat"] else None, bolum=_bolum_bul(bl, cz.sn(x["saat"]) if x["saat"] else None)) for x in t.get("kararlar") or []]
    simdi = simdi if isinstance(simdi, datetime.datetime) else None
    r = {"surum": SURUM, "tur": "rapor", "id": str(meta.get("id") or ""), "baslik": t.get("baslik") or _m(meta.get("baslik"), 160) or str(meta.get("id") or ""),
         "bas": cz.bas.isoformat(timespec="seconds") if cz.tarih_bilinir else None, "bit": cz.bit.isoformat(timespec="seconds") if cz.tarih_bilinir else None,
         "sure_sn": cz.sure(), "platform": meta.get("platform") or None,
         "katilimcilar": _katilimcilar(katilimcilar or t.get("katilimcilar"), st),
         "ozet": t.get("ozet") or {"cumle": "", "maddeler": []}, "bolumler": bl, "isler": isl, "kararlar": ka, "acik_kalanlar": t.get("acik_kalanlar") or [],
         "sorular": so, "ekranlar": ek, "takip": t.get("takip"),
         "konusma_payi": _konusma_payi(st, cz), "ses": _ses(tam_json, cz), "proje": t.get("proje"),
         "duzeltmeler": t.get("duzeltmeler") or [], "dokum_notu": t.get("dokum_notu"), "satir": sum(1 for x in st if not x["sistem"]),
         **({"kuruldu": simdi.isoformat(timespec="seconds")} if simdi else {})}
    return r, hatalar

# --- Eski özetin "Toplantı çıktısı" → yapılandırılmış kararlar / işler / açık kalanlar (rapor.json'u olmayan toplantı; 12 Aralık) ---------------------
# Biçim (toplanti-claude.py ozet_cikti ile aynı satırlar): "- **Kararlar (n):** a; b" · "- **Sahipli işler (n):** Kim — iş — tarih; …" · "- **Açık kalanlar (n):** …"
# · "- **Öneri:** …". Liste tek satırda ";" ya da " · " ile ayrılır, ya da başlık satırının altında girintili/numaralı maddedir. "(0)" ya da "yok" → boş.
# Yedek bölümler: "## Kararlar", "## Takip işleri" (madde ya da Kim | Ne | Ne zaman tablosu), "## Cevapsız sorular": çıktı satırı boşsa (ya da bölüm daha çok
# madde taşıyorsa: Kararlar, Takip işleri) onlar kullanılır. Kullanılan satır ve bölümler özet metninden çıkarılır (sayfada yineleme olmasın).
# Ayrıştırılamazsa boş döner; özet metni aynen kalır.
_AYLAR = {a: i + 1 for i, a in enumerate(("ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"))}
_AYLAR.update({a: i + 1 for i, a in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"))})
_CIKTI_BAS = re.compile(r"^##\s*(?:Toplantı çıktısı|Meeting outcome)\b", re.I)
_BOLUM_BAS = re.compile(r"^#{1,2}(?!#)\s*(.*?)\s*$")
_GRUP_SATIR = re.compile(r"^[-*]\s*\*\*([^*(:]+?)\s*(?:\((\d+)\))?\s*:?\s*\*\*\s*:?\s*(.*)$")
_MADDE = re.compile(r"^\s*(?:[-*•]|\d{1,3}[.)])\s+(.*\S)\s*$")
_TIRE = re.compile(r"\s+[—–]\s+")
_SAAT_IC = re.compile(r"(?<![\d:])([01]?\d|2[0-3]):([0-5]\d)(?::([0-5]\d))?(?![\d:])")
_YOK = re.compile(r"^(?:(?:yok|none)\b|[-—–]\s*$)", re.I)
def _grup_turu(ad):
    ad = _kucuk(ad).strip()
    if ad.startswith(("karar", "decision")): return "karar"
    if ad.startswith(("açık", "open", "unresolved")): return "acik"
    if ad.startswith(("öneri", "suggest", "recommend")): return "oneri"
    if re.search(r"\biş|işler|action|task|follow", ad): return "is"
    return None
def _bol(govde, n=None):  # ";" ya da " · " ile böl; parantez, köşeli parantez ve tırnak içinde bölme (n: satırdaki sayı)
    out, buf, d, trn, i = [], [], 0, False, 0
    while i < len(govde):
        c = govde[i]
        if c in "([": d += 1
        elif c in ")]": d = max(0, d - 1)
        elif c in "“«": trn = True
        elif c in "”»": trn = False
        elif c == '"': trn = not trn
        if d == 0 and not trn and (c == ";" or govde.startswith(" · ", i)):
            out.append("".join(buf)); buf = []; i += 3 if c != ";" else 1; continue
        buf.append(c); i += 1
    out.append("".join(buf)); out = [x for x in (_madde_temiz(s) for s in out) if x]
    if n and len(out) > n:  # sayı satırdakinden çoksa ";" madde içinde de kullanılmış: küçük harfle başlayan parça öncekine eklenir (sayıya yaklaşıyorsa)
        bir = []
        for x in out:
            if bir and x[:1].islower(): bir[-1] += "; " + x
            else: bir.append(x)
        if abs(len(bir) - n) < abs(len(out) - n): out = bir
    return out
def _madde_temiz(s):
    s = " ".join(str(s or "").split()); m = _MADDE.match(s)
    if m: s = m.group(1)
    s = re.sub(r"^\[[ xX]\]\s*", "", s); s = re.sub(r"^\*\*(.+?)\*\*\s*", r"\1 ", s).strip()
    return s[:-1].rstrip() if s.endswith(".") and not s.endswith("..") else s
def _buyuk(s): return (("İ" if s[0] == "i" else s[0].upper()) + s[1:]) if s else s  # madde başı büyük harf (Türkçe i → İ)
def _ilk_saat(s):
    m = _SAAT_IC.search(s or "")
    return f"{int(m.group(1)):02d}:{m.group(2)}" + (f":{m.group(3)}" if m.group(3) else "") if m else None
def _tarih_coz(tm, gun):  # "11 Aralık (bugün)" / "bugün" / "yarın" → ISO (yıl toplantı gününden); çözülemezse None
    k = _kucuk(tm)
    if not gun: return None
    if re.match(r"^(bugün|today)\b", k): return gun.isoformat()
    if re.match(r"^(yarın|tomorrow)\b", k): return (gun + datetime.timedelta(days=1)).isoformat()
    m = re.match(r"^(\d{1,2})\s+([a-zçğıöşü]+)", k); e = re.match(r"^([a-z]+)\s+(\d{1,2})\b", k); yil = re.search(r"\b(20\d\d)\b", k)
    gs, ad = (m.group(1), m.group(2)) if m else (e.group(2), e.group(1)) if e else (None, None)
    ay = next((n for a, n in _AYLAR.items() if ad and ad.startswith(a)), None)
    if not ay: return None
    y = int(yil.group(1)) if yil else gun.year + (1 if ay < gun.month - 6 else -1 if ay > gun.month + 6 else 0)
    try: return datetime.date(y, ay, int(gs)).isoformat()
    except ValueError: return None
def _kim_mi(s): return bool(s) and len(s) <= 48 and len(s.split()) <= 6 and not re.search(r"[:;?!]|\d{2}", s)
def _is_coz(s, gun):  # "Kim — iş — tarih" → {kim, metin, tarih, tarih_metin}
    p = _TIRE.split(s); kim = tm = None
    if len(p) >= 2 and _kim_mi(p[0]): kim, p = p[0], p[1:]
    if len(p) >= 2 and len(p[-1]) <= 60: tm, p = p[-1], p[:-1]
    metin = re.sub(r"\s*\((?:\d{1,2}:\d{2}(?::\d{2})?(?:\s*[–-]\s*\d{1,2}:\d{2}(?::\d{2})?)?)\)", "", " — ".join(p)).strip()  # yalnız saat olan parantez: saat ayrı gösterilir
    if not metin: return None
    if tm:
        tm = re.sub(r"\btarihsiz\b|\btarih yok\b|\bno (?:due )?date\b|\bundated\b|\(\s*\)", "", tm, flags=re.I); tm = " ".join(tm.split()).replace(" ,", ",").strip(" ,;.—–-/")
        if re.fullmatch(r"\(.*\)", tm or ""): tm = ""
        tm = re.sub(r"^\((.*)\)$", r"\1", tm).strip() or None
    if kim and _kucuk(kim) in ("sahipsiz", "unowned", "-"): kim = None
    return {"kim": kim, "metin": metin, "tarih": _tarih_coz(tm, gun) if tm else None, "tarih_metin": tm, "saat": _ilk_saat(s), "ben": False, "tur": "proje"}
def _bolumler(md):  # "## Ad" bölümleri → [(ad, bas satırı, bit satırı)]
    sat = md.split("\n"); bas = [(i, _BOLUM_BAS.match(l).group(1)) for i, l in enumerate(sat) if _BOLUM_BAS.match(l)]
    return [(ad, i, bas[k + 1][0] if k + 1 < len(bas) else len(sat)) for k, (i, ad) in enumerate(bas)], sat
def _bolum_maddeleri(satirlar):  # madde ya da tablo satırları → [metin] / [[hücre]]; devam satırı önceki maddeye eklenir
    out, tablo = [], []
    for l in satirlar:
        if l.strip().startswith("|"):
            h = [c.strip() for c in l.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in h if c): tablo.append(h)
            continue
        m = re.match(r"^(?:[-*•]|\d{1,3}[.)])\s+\S", l)
        if m: out.append(l)
        elif l.strip() and out and l.startswith((" ", "\t")): out[-1] += " " + l.strip()
    return [x for x in (_madde_temiz(x) for x in out) if x], tablo[1:] if tablo and re.search(r"kim|who|owner", _kucuk(tablo[0][0])) else tablo
def ozet_cikti_ayir(md, gun=None):
    # md: eski özet .md · gun: toplantı günü (datetime.date; tarih yılı ve "bugün" için) → {kararlar, isler, acik_kalanlar, oneri, kalan_md}
    bos = {"kararlar": [], "isler": [], "acik_kalanlar": [], "oneri": None, "kalan_md": md}
    if not isinstance(md, str) or not md.strip(): return bos
    try:
        bl, sat = _bolumler(md); sil = set(); g = {"karar": [], "is": [], "acik": []}; oneri = None
        cb = next((b for b in bl if _CIKTI_BAS.match(sat[b[1]])), None)
        if cb:
            tur = n = girinti = None; alt = {}
            for i in range(cb[1] + 1, cb[2]):
                l = sat[i]; m = _GRUP_SATIR.match(l)
                if m:
                    tur = _grup_turu(m.group(1)); n = int(m.group(2)) if m.group(2) else None; govde = " ".join(m.group(3).split()); girinti = None
                    if tur: sil.add(i)
                    if tur == "oneri": oneri = None if _YOK.match(govde) else _madde_temiz(govde) or None
                    elif tur: g[tur] = [] if n == 0 or (n is None and _YOK.match(govde)) else _bol(govde, n); alt[tur] = []
                    continue
                ic = len(l) - len(l.lstrip())
                if tur and l.strip() and (ic > 0 or re.match(r"^\d{1,3}[.)]\s", l)):  # başlık satırının altındaki girintili ya da numaralı madde
                    sil.add(i)
                    if tur == "oneri": oneri = ((oneri + " ") if oneri else "") + l.strip(); continue
                    if n == 0: continue
                    if _MADDE.match(l) and (girinti is None or ic <= girinti): girinti = ic if girinti is None else girinti; alt[tur].append(l)
                    elif alt[tur]: alt[tur][-1] += " " + l.strip()
                elif l.strip(): tur = None
            for k in ("karar", "is", "acik"):
                a = [x for x in (_madde_temiz(x) for x in alt.get(k) or []) if x]
                if a: g[k] = a
        def yedek(adlar):
            b = next((b for b in bl if any(_kucuk(b[0]).startswith(a) for a in adlar)), None)
            return (b, *_bolum_maddeleri(sat[b[1] + 1:b[2]])) if b else (None, [], [])
        b, mad, _ = yedek(("kararlar", "decisions"))
        if b and mad and len(mad) >= len(g["karar"]): g["karar"] = mad; sil.update(range(b[1], b[2]))
        elif b and mad and g["karar"]: sil.update(range(b[1], b[2]))
        b, mad, tab = yedek(("takip işleri", "işler", "follow-up", "follow up", "action items", "tasks"))
        mad = [re.sub(r"\s+·\s+_([^_]+)_$", r" — \1", x) for x in mad]  # rapor.md biçimi: "**Kim** — iş · _tarih_"
        isy = [" — ".join(x for x in (h + ["", "", ""])[:3] if x) if len(h) >= 2 else h[0] for h in tab if h and any(h)] or mad
        if b and isy and len(isy) > len(g["is"]): g["is"] = isy; sil.update(range(b[1], b[2]))
        elif b and isy and g["is"]: sil.update(range(b[1], b[2]))
        b, mad, _ = yedek(("cevapsız sorular", "açık kalanlar", "unanswered", "open items", "still open"))
        if b and mad and not g["acik"]: g["acik"] = mad; sil.update(range(b[1], b[2]))
        def kimli(x):  # rapor.md biçimi: "metin — _kim · saat_" → (metin, kim)
            m = re.match(r"^(.*\S)\s+—\s+_([^_]+)_$", x)
            if not m: return x, None
            k = re.sub(r"\s*·?\s*\d{1,2}:\d{2}(?::\d{2})?\s*$", "", m.group(2)).strip(" ·"); return m.group(1) + (" " + m.group(2) if not k and _ilk_saat(m.group(2)) else ""), k or None
        ka = [{"metin": _buyuk(_m(kimli(x)[0], 600)), "kim": _m(kimli(x)[1], 80) or None, "saat": _ilk_saat(x)} for x in g["karar"][:60]]
        isl = [x for x in (_is_coz(s, gun) for s in g["is"][:80] if not re.match(r"(yapıldı|tamamlandı|done)\s*:", s, re.I)) if x]  # yapılmış iş takip edilmez
        for x in isl: x["metin"] = _m(x["metin"], 600); x["kim"] = _m(x["kim"], 80) or None
        ac = [{"metin": _buyuk(_m(kimli(x)[0], 600)), "kim": _m(kimli(x)[1], 80) or None} for x in g["acik"][:60]]
        if cb and all(i in sil or not sat[i].strip() for i in range(cb[1] + 1, cb[2])): sil.update(range(cb[1], cb[2]))
        if not (ka or isl or ac): return dict(bos, oneri=_m(oneri, 600) or None)
        kalan = re.sub(r"\n{3,}", "\n\n", "\n".join(l for i, l in enumerate(sat) if i not in sil)).strip()
        return {"kararlar": ka, "isler": isl, "acik_kalanlar": ac, "oneri": _m(oneri, 600) or None, "kalan_md": kalan + "\n" if kalan else None}
    except Exception: return bos  # biçim bozuksa eski görünüm aynen sürer
def eski_gorunum(meta, dokum_satirlari, ekranlar=None, tam_json=None, ozet_md=None, ozet_id=None):
    # rapor.json'u olmayan toplantı: döküm, ekranlar, ses ve (varsa) eski özetin metni. Döküm satırları ayrı uçtan (/toplantilar/dokum) gelir.
    # ozet_md'nin "Toplantı çıktısı" yapılandırılır (kararlar, isler, acik_kalanlar, oneri; rapor.json alanlarıyla aynı biçim); kullanılan satırlar ozet_md'den çıkar
    meta = meta or {}; st = _satirlar(dokum_satirlari); cz = _Cizgi(meta.get("bas"), st)
    c = ozet_cikti_ayir(ozet_md, cz.bas.date() if cz.tarih_bilinir else None); om = c["kalan_md"]
    for x in c["kararlar"] + c["isler"]: x["sn"] = cz.sn(x["saat"]) if x.get("saat") else None
    return {"surum": SURUM, "tur": "eski", "id": str(meta.get("id") or ""), "baslik": _m(meta.get("baslik"), 160) or str(meta.get("id") or ""),
            "bas": cz.bas.isoformat(timespec="seconds") if cz.tarih_bilinir else None, "bit": cz.bit.isoformat(timespec="seconds") if cz.tarih_bilinir else None,
            "sure_sn": cz.sure(), "platform": meta.get("platform") or None, "katilimcilar": _katilimcilar(None, st),
            "ekranlar": _ekranlar(ekranlar, cz), "konusma_payi": _konusma_payi(st, cz), "ses": _ses(tam_json, cz),
            "satir": sum(1 for x in st if not x["sistem"]), "ozet_md": om if isinstance(om, str) and om.strip() else None, "ozet_id": ozet_id or None,
            "kararlar": c["kararlar"], "isler": c["isler"], "acik_kalanlar": c["acik_kalanlar"], "oneri": c["oneri"]}

# --- Projeye giden sade metin ------------------------------------------------------------------------------------------------------------------------
def _sure_metin(sn):
    dk = int(round((sn or 0) / 60)); return f"{dk // 60} sa {dk % 60} dk" if dk >= 60 else f"{dk} dk"
def _kisa_saat(s): return str(s or "")[:5]
def _sahibe_gore(isl):  # işler sahibe göre gruplu (grup sırası ilk geçiş; kullanıcının kendi işleri başta), grup içinde sıra korunur → [(sıra no, iş)]
    sira = {}
    for i, x in enumerate(isl): sira.setdefault(_kucuk(x.get("kim")).strip() or "\uffff", (0 if x.get("ben") else 1, i))
    return sorted(enumerate(isl), key=lambda a: (sira[_kucuk(a[1].get("kim")).strip() or "\uffff"], a[0]))
def cikti_md(r):  # Toplantı çıktısı → Markdown satırları: kararlar numaralı, işler onay kutulu ("- [ ] **Kim** — iş · _tarih_"), açık kalanlar madde
    y = []; ka, isl, ac = r.get("kararlar") or [], [x for x in r.get("isler") or [] if isinstance(x, dict)], r.get("acik_kalanlar") or []
    if ka:
        y += [f"## Kararlar ({len(ka)})", ""]
        for i, x in enumerate(ka, 1):
            alt = " · ".join(v for v in (x.get("kim"), _kisa_saat(x.get("saat"))) if v); y.append(f"{i}. {x.get('metin')}" + (f" — _{alt}_" if alt else ""))
        y.append("")
    if isl:
        y += [f"## İşler ({len(isl)})", ""]
        for _, x in _sahibe_gore(isl):
            tr = x.get("tarih_metin") or x.get("tarih")
            y.append(f"- [ ] {('**' + x['kim'] + '** — ') if x.get('kim') else ''}{x.get('metin')}" + (f" · _{tr}_" if tr else ""))
        y.append("")
    if ac: y += [f"## Açık kalanlar ({len(ac)})", ""] + [f"- {x.get('metin')}" + (f" — _{x['kim']}_" if x.get("kim") else "") for x in ac] + [""]
    return y
def rapor_md(r):  # rapor.json → Markdown (rapor.md); ekran görüntüleri ekranlar/<dosya adı> olarak yanında durur
    r = r or {}; y = [f"# {r.get('baslik') or r.get('id') or 'Toplantı'}", ""]
    bas = _iso(r.get("bas")); bil = []
    if bas: bil.append(bas.strftime("%Y-%m-%d %H:%M"))
    if r.get("sure_sn"): bil.append(_sure_metin(r["sure_sn"]))
    if r.get("platform"): bil.append(str(r["platform"]))
    if bil: y += [" · ".join(bil), ""]
    if r.get("katilimcilar"): y += ["**Katılımcılar:** " + ", ".join(k.get("tam") or k.get("ad") for k in r["katilimcilar"]), ""]
    if (r.get("proje") or {}).get("ad"): y += [f"**Proje:** {r['proje']['ad']}", ""]
    if r.get("ana_rapor"): y += [f"_Bu dosyada yalnız bu projeye atanan maddeler var. Ana rapor: {r['ana_rapor']}_", ""]
    oz = r.get("ozet") or {}
    if oz.get("cumle") or oz.get("maddeler"):
        y += ["## Özet", ""] + ([oz["cumle"], ""] if oz.get("cumle") else []) + [f"- {m}" for m in oz.get("maddeler") or []] + ([""] if oz.get("maddeler") else [])
    y += cikti_md(r)
    ekb = {e["n"]: e for e in r.get("ekranlar") or []}
    for i, b in enumerate(r.get("bolumler") or []):
        y += [f"## {_kisa_saat(b.get('bas'))}–{_kisa_saat(b.get('bit'))} {b.get('baslik')}", ""]
        if b.get("metin"): y += [b["metin"], ""]
        for n in b.get("ekranlar") or []:
            e = ekb.get(n) or {}; ad = str(e.get("dosya") or "").rsplit("/", 1)[-1]
            if ad: y += [f"![Ekran {n}{(': ' + e['aciklama']) if e.get('aciklama') else ''}](ekranlar/{ad})", ""]
    so = r.get("sorular") or []
    if so:
        y += ["## Sorular", ""] + [f"- {(_kisa_saat(x.get('saat')) + ' ') if x.get('saat') else ''}{(x.get('kim') + ': ') if x.get('kim') else ''}{x.get('metin')}"
                                   + (f" ({x['not']})" if x.get("not") else "") for x in so] + [""]
    kalan = [e for e in r.get("ekranlar") or [] if e.get("bolum") is None and str(e.get("dosya") or "")]
    if kalan:
        y += ["## Ekranlar", ""] + [f"![Ekran {e['n']}{(': ' + e['aciklama']) if e.get('aciklama') else ''}](ekranlar/{str(e['dosya']).rsplit('/', 1)[-1]})" for e in kalan] + [""]
    kp = r.get("konusma_payi") or []
    if kp: y += ["## Konuşma payı", ""] + [f"- {x['kim']}: %{x['oran']:g}" for x in kp] + [""]
    if r.get("duzeltmeler") or r.get("dokum_notu"):
        y += ["## Döküm notu", ""] + ([r["dokum_notu"], ""] if r.get("dokum_notu") else [])
        y += [f"- {d}" if isinstance(d, str) else f"- {d.get('once', '')} → {d.get('sonra', '')}" + (f" ({d['neden']})" if d.get("neden") else "") for d in r.get("duzeltmeler") or []]
        if r.get("duzeltmeler"): y.append("")
    return "\n".join(y).rstrip() + "\n"

# --- Proje tahmini (plan Aşama 4) ---------------------------------------------------------------------------------------------------------------------------
# projeler: ayar rapor_projeleri [{ad, klasor, anahtar: [sözcük], kisiler: [ad ya da adres]}]; gecmis: önceki raporların seçimi [{baslik, proje}] (elle seçilen
# ya da projeye gönderilen); takvim: takvimdeki toplantı adı. Puan: başlıkta/takvim adında anahtar ya da proje adı 3, özette anahtar 1, katılımcı 2 (en çok 4),
# aynı dizinin (başlığın sayı/tarih atılmış hâli) önceki seçimi 4. Emin değilse None: en yüksek puan 3'ten az ya da ikinciyle arası 2'den az.
def _kucuk(s): return str(s or "").replace("İ", "i").replace("I", "ı").lower()
def _seri(s): return " ".join(re.sub(r"[\d:./-]+", " ", re.sub(r"\([^)]*\)", " ", _kucuk(s))).split())
def _gecer(ifade, metin):  # ifade metinde sözcük başında geçiyor mu (Türkçe ek serbest: "bütçe" ~ "bütçesi")
    ifade = " ".join(_kucuk(ifade).split())
    return len(ifade) >= 2 and re.search(r"(?<!\w)" + re.escape(ifade), metin) is not None
def proje_tahmin(r, projeler, gecmis=None, takvim=None):
    ps = [p for p in projeler or [] if isinstance(p, dict) and _m(p.get("ad"), 120)]
    if not ps or not isinstance(r, dict): return None
    bas = _kucuk(" ".join([str(r.get("baslik") or ""), str(takvim or "")])); oz = r.get("ozet") or {}
    ozet = _kucuk(" ".join([str(oz.get("cumle") or "")] + [str(x) for x in oz.get("maddeler") or []]))
    kat = []
    for k in r.get("katilimcilar") or []:
        if isinstance(k, dict): kat += [_kucuk(k.get(a)) for a in ("ad", "tam", "eposta") if k.get(a)]
    seri = _seri(r.get("baslik")); puan = []
    for p in ps:
        n, ned = 0, []
        if _gecer(p["ad"], bas): n += 3; ned.append("başlıkta proje adı")
        for a in [str(x) for x in p.get("anahtar") or [] if isinstance(x, str)][:30]:
            if _gecer(a, bas): n += 3; ned.append(f"başlıkta «{_m(a, 40)}»")
            elif _gecer(a, ozet): n += 1; ned.append(f"özette «{_m(a, 40)}»")
        kp = 0
        for k in [_kucuk(x).strip() for x in p.get("kisiler") or [] if isinstance(x, str)][:30]:
            if k and any(k == x or ("@" not in k and _gecer(k, x)) for x in kat): kp += 2
        if kp: n += min(4, kp); ned.append("katılımcı")
        if seri and any(isinstance(g, dict) and g.get("proje") == p["ad"] and _seri(g.get("baslik")) == seri for g in gecmis or []): n += 4; ned.append("aynı dizinin önceki toplantısı")
        puan.append((n, p, ned))
    puan.sort(key=lambda x: -x[0]); n, p, ned = puan[0]; ikinci = puan[1][0] if len(puan) > 1 else 0
    if n < 3 or n - ikinci < 2: return None
    return {"ad": _m(p["ad"], 120), "klasor": _m(p.get("klasor"), 400) or None, "neden": "; ".join(dict.fromkeys(ned))[:300] or None, "guven": round(min(1.0, n / 8.0), 2), "elle": False}

# --- Asistanın toplantıda ayırdığı öneriler (S362) ------------------------------------------------------------------------------------------------------------
# Toplantıda kart açılmaz; rapor kurulurken taslağa eklenir: hitapsız iş sözü → işler (kullanıcının), sahipsiz iş → açık kalanlar. Taslakta ya da eylem kuyruğunda
# benzeri olan eklenmez. Madde metninin sonundaki işaret onu öneri olarak gösterir (pano, rapor.md, rapor.html, proje klasörü).
def _oneri_benzer(a, b):
    s, o = _sozcukler(a), _sozcukler(b)
    if not s or not o: return _kucuk(a).strip() == _kucuk(b).strip()
    k = len(s & o)
    return k / len(s | o) >= 0.5 or (k >= 2 and k / min(len(s), len(o)) >= 0.6)
def oneri_ekle(taslak, oneriler, mevcut=(), ben="", isaret="asistan önerisi", sahipsiz="Sahipsiz iş", ileti="{}na ileti"):
    # mevcut: eylem kuyruğundaki işler [(metin, duyulan)] · → yeni taslak (verilen değişmez)
    if not oneriler or not isinstance(taslak, dict): return taslak
    var = []
    for g in ("isler", "kararlar", "acik_kalanlar"):
        for x in taslak.get(g) if isinstance(taslak.get(g), list) else []:
            me = x.get("metin") if isinstance(x, dict) else x
            if isinstance(me, str): var.append(me)
    var += [m for m, _ in mevcut]; duyulan = [d for _, d in mevcut if d]; ek = {"isler": [], "acik_kalanlar": []}
    for o in oneriler:
        b = _m(o.get("baslik"), 500)
        if not b or any(_oneri_benzer(b, m) for m in var) or any(_oneri_benzer(o.get("duyulan") or "", d) for d in duyulan): continue
        var.append(b)
        if o.get("etiket"): b = f"{ileti.format(o['etiket'])}: {b}"
        if o.get("tur") == "sahipsiz": ek["acik_kalanlar"].append({"metin": f"{sahipsiz}: {b} ({isaret})"}); continue
        z = str(o.get("zaman") or "")[:10]
        ek["isler"].append({"kim": ben, "metin": f"{b} ({isaret})", "ben": True, "tur": "proje", "saat": o.get("saat"), **({"tarih": z} if TARIH_RX.match(z) else {})})
    return dict(taslak, **{g: (taslak.get(g) if isinstance(taslak.get(g), list) else []) + v for g, v in ek.items() if v})

# --- Madde başına proje (S353, 16 Aralık) --------------------------------------------------------------------------------------------------------------------
# Toplantı birden çok projeyi ilgilendirince her karar, iş ve açık kalan ayrı projeye atanabilir. Ana proje tam raporu ve dökümü alır; öbür projeye yalnız kendi
# maddeleri ve kısa bağlam (başlık, tarih, katılımcılar) gider: özet, bölümler, döküm, ekranlar, sorular ve öbür projenin maddeleri gitmez.
# Madde tahmini yalnız madde metnine (ve işin sahibine) bakar: metinde proje adı 3, ipucu sözcüğü 3 (en çok 6), sahibi projenin kişisi 1. Emin değilse (en yüksek
# puan 3'ten az ya da ikinciyle arası 2'den az) ya da sonuç ana projeyse None: madde ana projede kalır.
# "Projelerim dışı" (kullanıcının isteği, v0.273.0 sonrası): maddede "proje_dis": true (ayrı alan; ayardaki hiçbir proje adıyla çakışmaz). Yalnız kullanıcı panoda
# seçer: model etiketi ve tahmin bu değeri vermez (taslak_dogrula alanı tanımaz). Böyle madde hiçbir projeye gitmez (ana projenin rapor.md/html'inde de yok);
# Suflor'un kendi raporunda (rapor.json, Toplantılar sayfası) kalır. Döküm (dokum.md) kısıtlanmaz: ana projeye tamamı gider.
def madde_dis(x): return isinstance(x, dict) and x.get("proje_dis") is True
def madde_projesi(x, ana=None):  # maddenin projesi: kendi etiketi, yoksa ana proje (eski rapor: hepsi ana projede); projelerim dışı → None
    if madde_dis(x): return None
    pj = _m(x.get("proje"), 120) if isinstance(x, dict) else ""
    return pj or (_m(ana, 120) or None)
def madde_proje_tahmin(x, projeler, ana=None):
    ps = [p for p in projeler or [] if isinstance(p, dict) and _m(p.get("ad"), 120)]
    if len(ps) < 2 or not isinstance(x, dict): return None
    me = _kucuk(x.get("metin")); kim = _kucuk(x.get("kim")).strip(); puan = []
    for p in ps:
        n = 3 if _gecer(p["ad"], me) else 0; ip = 0
        for a in [str(a) for a in p.get("anahtar") or [] if isinstance(a, str)][:30]:
            if _gecer(a, me): ip += 3
        n += min(6, ip)
        if kim and any(k and (k == kim or ("@" not in k and _gecer(k, kim))) for k in (_kucuk(v).strip() for v in p.get("kisiler") or [] if isinstance(v, str))): n += 1
        puan.append((n, _m(p["ad"], 120)))
    puan.sort(key=lambda v: -v[0]); n, ad = puan[0]
    if n < 3 or n - puan[1][0] < 2 or ad == _m(ana, 120): return None
    return ad
def madde_dagilim(r):  # → [{ad, n}] maddeler projeye göre (ana proje başta; ad None = proje seçilmedi); projelerim dışı en sonda {ad: None, dis: true, n}
    ana = (r.get("proje") or {}).get("ad") if isinstance(r, dict) else None; say = {}; dis = 0
    for g in MADDE_GRUP:
        for x in (r or {}).get(g) or []:
            if madde_dis(x): dis += 1
            elif isinstance(x, dict): k = madde_projesi(x, ana); say[k] = say.get(k, 0) + 1
    return sorted(({"ad": k, "n": v} for k, v in say.items()), key=lambda d: (d["ad"] != ana, -d["n"])) + ([{"ad": None, "dis": True, "n": dis}] if dis else [])
def ana_rapor_suz(r):  # ana projeye giden rapor: projelerim dışı maddeler çıkar (yoksa aynı sözlük döner: tek projede çıktı bire bir aynı)
    if not any(madde_dis(x) for g in MADDE_GRUP for x in r.get(g) or []): return r
    return dict(r, **{g: [x for x in r.get(g) or [] if not madde_dis(x)] for g in MADDE_GRUP})
def ikincil_projeler(r):  # ana projeden farklı etiketli maddelerin projeleri (sırası ilk geçiş)
    ana = _m((r.get("proje") or {}).get("ad"), 120); out = []
    for g in MADDE_GRUP:
        for x in r.get(g) or []:
            pj = madde_projesi(x, ana) if isinstance(x, dict) else None
            if pj and pj != ana and pj not in out: out.append(pj)
    return out
def ikincil_rapor(r, ad, ana):  # öbür projeye giden rapor: kısa bağlam + yalnız o projenin maddeleri (özet, bölüm, döküm, ekran, soru, takip yok)
    gizle = ("eylem", "gonderim", "proje", "proje_kaynak", "proje_dis", "sn", "bolum", "saat_dogru")
    sec = lambda ls: [{k: v for k, v in x.items() if k not in gizle} for x in ls or [] if isinstance(x, dict) and madde_projesi(x, ana) == ad]
    return {"surum": SURUM, "tur": "rapor", "kapsam": "madde", "id": r.get("id"), "baslik": r.get("baslik"), "bas": r.get("bas"), "sure_sn": r.get("sure_sn"),
            "platform": r.get("platform"), "katilimcilar": [k for k in r.get("katilimcilar") or [] if isinstance(k, dict)],
            "kararlar": sec(r.get("kararlar")), "isler": sec(r.get("isler")), "acik_kalanlar": sec(r.get("acik_kalanlar")), "proje": {"ad": ad}, "ana_rapor": ana or None}

# --- Takip e-postası (taslak yoksa aktarıcı kurar; gönderimi kullanıcı yapar) --------------------------------------------------------------------------------
def takip_taslak(r, ben=None, en=False):
    if (r or {}).get("takip"): return dict(r["takip"])
    r = r or {}; bk = _kucuk(ben).split()[:1]
    kime = [k["eposta"] for k in r.get("katilimcilar") or [] if isinstance(k, dict) and k.get("eposta") and not (bk and _kucuk(k.get("ad")).split()[:1] == bk)]
    oz = r.get("ozet") or {}; y = ["Hi," if en else "Merhaba,", "", "Thanks for today's meeting. In short:" if en else "Bugünkü toplantı için teşekkürler. Kısaca:"]
    if oz.get("cumle"): y.append(oz["cumle"])
    y += [f"- {m}" for m in (oz.get("maddeler") or [])[:4]]
    isl = [x for x in r.get("isler") or [] if isinstance(x, dict)]
    if isl:
        y += ["", "Next steps:" if en else "Sonraki adımlar:"]
        y += [f"- {(x.get('kim') + ' — ') if x.get('kim') else ''}{x.get('metin')}" + (f" — {x.get('tarih_metin') or x.get('tarih')}" if x.get("tarih_metin") or x.get("tarih") else "") for x in isl[:10]]
    if r.get("acik_kalanlar"): y += ["", "Open points:" if en else "Açık kalanlar:"] + [f"- {x.get('metin')}" for x in r["acik_kalanlar"][:6]]
    return {"kime": kime[:10], "konu": _m(("Follow-up: " if en else "Takip: ") + str(r.get("baslik") or ""), 160), "metin": "\n".join(y)}

# --- Projeye giden döküm ve tek sayfa HTML -------------------------------------------------------------------------------------------------------------------
def dokum_md(baslik, satirlar):  # _ar_oku satırları → Markdown tablo (gizli bölüm dökümde zaten yok)
    y = [f"# {baslik or 'Toplantı'} — döküm", "", "_İç belge: kişi adı içerir._", "", "| Saat | Konuşmacı | Metin |", "|---|---|---|"]
    for x in _satirlar(satirlar):
        y.append("| {} | {} | {} |".format(x["saat"], (x["kim"] or "").replace("|", "¦"), " ".join(x["metin"].split()).replace("|", "¦")))
    return "\n".join(y) + "\n"
_HTML_CSS = (":root{color-scheme:light dark;--z:#FBFBFC;--y:#FFFFFF;--c:#E1E3E7;--m:#0F1216;--m2:#414852;--m3:#666D77;--v:#BC2A15;--vz:rgba(214,51,28,.09)}"
             "@media(prefers-color-scheme:dark){:root{--z:#0D0F12;--y:#16191E;--c:#22262C;--m:#ECEEF1;--m2:#AEB4BD;--m3:#838A95;--v:#FF7459;--vz:rgba(255,83,53,.14)}}"
             "body{margin:0;background:var(--z);color:var(--m);font:15px/1.55 system-ui,-apple-system,'Helvetica Neue',sans-serif}"
             "main{max-width:760px;margin:0 auto;padding:48px 24px 64px}h1,h2{font-family:ui-serif,'New York',Georgia,serif;font-weight:600;letter-spacing:-.01em}"
             "h1{font-size:30px;line-height:1.2;margin:0 0 8px}h2{font-size:20px;margin:36px 0 10px;padding-top:16px;border-top:1px solid var(--c)}"
             ".kunye{color:var(--m3);font-size:13px}.ozet{font-family:ui-serif,'New York',Georgia,serif;font-size:19px;line-height:1.45;margin:24px 0 8px}"
             "ul,ol{padding-left:20px}li{margin:4px 0}.kim{font-weight:600}.saat{font:12px ui-monospace,'SF Mono',Menlo,monospace;color:var(--m3)}"
             ".tarih{color:var(--v);font-size:13px;margin-left:6px}.bolum p{color:var(--m2);white-space:pre-wrap}figure{margin:14px 0}"
             "img{max-width:100%;border:1px solid var(--c);border-radius:6px}figcaption{color:var(--m3);font-size:13px;margin-top:4px}"
             ".pay span{display:inline-block;margin-right:14px}"
             # Toplantı çıktısı: üç grup (sayfadaki .tpCikti ile aynı görünüm); tek kırmızı yalnız toplantı günü ya da öncesine tarihli işte
             ".cikti h3{font:600 11px/1.4 system-ui,sans-serif;letter-spacing:.09em;text-transform:uppercase;color:var(--m3);margin:22px 0 4px}.say{font:12px ui-monospace,'SF Mono',Menlo,monospace;letter-spacing:0;margin-left:4px}"
             ".cikti ol,.cikti ul{list-style:none;padding:0;margin:0}.cikti li{margin:0;border-top:1px solid var(--c)}.cikti li:last-child{border-bottom:1px solid var(--c)}.cikti p{margin:0}"
             ".karar li,.acik li{display:grid;grid-template-columns:22px minmax(0,1fr);column-gap:10px;padding:10px 0 11px}.karar .no{font:12px/22px ui-monospace,'SF Mono',Menlo,monospace;color:var(--m3)}"
             ".alt{color:var(--m3);font-size:13px;margin-top:2px}.halka{width:9px;height:9px;border:1.5px solid var(--m3);border-radius:50%;margin-top:7px;box-sizing:border-box}"
             ".isler li{display:grid;grid-template-columns:minmax(80px,150px) minmax(0,1fr) auto;column-gap:16px;padding:10px 0 11px;align-items:baseline}.isler li.ayni{border-top-color:transparent;padding-top:0}.isler li.ayni .kim{visibility:hidden}"
             ".isler .kim{font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.trh{font-size:12px;font-weight:600;white-space:nowrap;padding:1px 8px;border-radius:999px;color:var(--m2);border:1px solid var(--c)}"
             ".trh.yok{color:var(--m3);font-weight:500;border-color:transparent}.trh.dikkat{color:var(--v);background:var(--vz);border-color:transparent}"
             "@media(max-width:480px){.isler li{grid-template-columns:minmax(0,1fr) auto;row-gap:2px}.isler .ne{grid-column:1/3;grid-row:2}.isler li.ayni .kim{display:none}.isler li.ayni .trh{grid-row:1}.isler li.ayni .ne{grid-row:1;grid-column:1}}"
             "@media print{body{background:#fff;color:#000}}")
def cikti_html(r, e):  # Toplantı çıktısı → HTML (sayfadaki üç grubun görünümü; gün etiketi toplantı gününe göre: o gün ya da önce → dikkat)
    ka, isl, ac = r.get("kararlar") or [], [x for x in r.get("isler") or [] if isinstance(x, dict)], r.get("acik_kalanlar") or []
    if not (ka or isl or ac): return ""
    b = _iso(r.get("bas")); gun = b.date().isoformat() if b else None
    say = lambda ad, n: f"<h3>{ad} <span class=say>{n}</span></h3>"
    y = ["<section class=cikti><h2>Toplantı çıktısı</h2>"]
    if ka:
        y.append(say("Kararlar", len(ka)) + "<ol class=karar>" + "".join(
            f"<li><span class=no>{i}</span><div><p>{e(x.get('metin'))}</p>" + (f"<p class=alt>{e(' · '.join(v for v in (x.get('kim'), _kisa_saat(x.get('saat'))) if v))}</p>" if x.get("kim") or x.get("saat") else "") + "</div></li>"
            for i, x in enumerate(ka, 1)) + "</ol>")
    if isl:
        h, onceki = [], None
        for _, x in _sahibe_gore(isl):
            k = _kucuk(x.get("kim")).strip(); tr = x.get("tarih_metin") or x.get("tarih")
            sn = "dikkat" if x.get("tarih") and gun and x["tarih"] <= gun else "ileri" if tr else "yok"
            h.append(f"<li{' class=ayni' if onceki is not None and k == onceki else ''}><span class=kim>{e(x.get('kim') or '—')}</span><span class=ne>{e(x.get('metin'))}</span>"
                     f"<span class='trh {sn}'>{e(tr or 'tarihsiz')}</span></li>"); onceki = k
        y.append(say("İşler", len(isl)) + "<ul class=isler>" + "".join(h) + "</ul>")
    if ac:
        y.append(say("Açık kalanlar", len(ac)) + "<ul class=acik>" + "".join(f"<li><i class=halka></i><div><p>{e(x.get('metin'))}</p>" + (f"<p class=alt>{e(x['kim'])}</p>" if x.get("kim") else "") + "</div></li>" for x in ac) + "</ul>")
    return "".join(y) + "</section>"
def rapor_html(r, resimler=None):  # tek dosya, kendi içinde: CSS gömülü, ekranlar data: adresiyle (resimler {n: "data:image/…;base64,…"}); betik ve dış bağlantı yok
    import html as H
    r = r or {}; e = lambda v: H.escape(str(v or ""), quote=True); resimler = resimler or {}
    def sekil(n):
        x = next((k for k in r.get("ekranlar") or [] if k.get("n") == n), None)
        if not x or n not in resimler: return ""
        return f'<figure><img src="{resimler[n]}" alt="{e("Ekran " + str(n))}"><figcaption>{e("Ekran " + str(n) + (": " + x["aciklama"] if x.get("aciklama") else ""))}</figcaption></figure>'
    bas = _iso(r.get("bas")); kun = [bas.strftime("%Y-%m-%d %H:%M")] if bas else []
    if r.get("sure_sn"): kun.append(_sure_metin(r["sure_sn"]))
    if r.get("platform"): kun.append(str(r["platform"]))
    if (r.get("proje") or {}).get("ad"): kun.append("Proje: " + str(r["proje"]["ad"]))
    y = [f"<!doctype html><html lang=tr><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{e(r.get('baslik') or 'Toplantı')}</title>",
         f"<style>{_HTML_CSS}</style><main><h1>{e(r.get('baslik') or r.get('id') or 'Toplantı')}</h1><div class=kunye>{e(' · '.join(kun))}</div>"]
    if r.get("katilimcilar"): y.append(f"<div class=kunye>{e(', '.join(k.get('tam') or k.get('ad') or '' for k in r['katilimcilar']))}</div>")
    if r.get("ana_rapor"): y.append(f"<div class=kunye>{e('Bu dosyada yalnız bu projeye atanan maddeler var. Ana rapor: ' + str(r['ana_rapor']))}</div>")
    oz = r.get("ozet") or {}
    if oz.get("cumle"): y.append(f"<p class=ozet>{e(oz['cumle'])}</p>")
    if oz.get("maddeler"): y.append("<ul>" + "".join(f"<li>{e(m)}</li>" for m in oz["maddeler"]) + "</ul>")
    y.append(cikti_html(r, e))
    for b in r.get("bolumler") or []:
        y.append(f"<section class=bolum><h2><span class=saat>{e(_kisa_saat(b.get('bas')))}–{e(_kisa_saat(b.get('bit')))}</span> {e(b.get('baslik'))}</h2>"
                 + (f"<p>{e(b['metin'])}</p>" if b.get("metin") else "") + "".join(sekil(n) for n in b.get("ekranlar") or []) + "</section>")
    kalan = [x["n"] for x in r.get("ekranlar") or [] if x.get("bolum") is None and x.get("n") in resimler]
    if kalan: y.append("<h2>Ekranlar</h2>" + "".join(sekil(n) for n in kalan))
    if r.get("sorular"): y.append("<h2>Sorular</h2><ul>" + "".join(f"<li>{('<span class=saat>' + e(_kisa_saat(x.get('saat'))) + '</span> ') if x.get('saat') else ''}{e(x.get('metin'))}</li>" for x in r["sorular"]) + "</ul>")
    if r.get("konusma_payi"): y.append("<h2>Konuşma payı</h2><p class=pay>" + "".join(f"<span>{e(x['kim'])} %{e(format(x['oran'], 'g'))}</span>" for x in r["konusma_payi"]) + "</p>")
    y.append("</main></html>")
    return "".join(y)

# --- Taslaktan eski çıktılar (geriye uyum, Aşama 6'ya kadar): özet .md ve yapı dosyası (karar grafı, defter, Son toplantılar sayıları) ---------------------
def yapi_turet(taslak, tarih=None):  # rapor taslağı → yapı dosyası sözlüğü (yapi.py YAPI_ORNEK biçimi); soru sorulmaz, teyit istenmez
    t, _ = taslak_dogrula(taslak); og = []
    og += [{"tur": "karar", "metin": x["metin"], "kim": x.get("kim") or "", "saat": x.get("saat"), "netlik": "acik"} for x in t.get("kararlar") or []]
    og += [{"tur": "is", "metin": x["metin"], "sahip": x.get("kim") or "", "tarih": x.get("tarih") or "", "saat": x.get("saat")} for x in t.get("isler") or []]
    og += [{"tur": "soru", "metin": x["metin"], "kim": x.get("kim") or ""} for x in t.get("acik_kalanlar") or []]
    dz = [{"saat": "", "yanlis": d.get("once", ""), "dogru": d.get("sonra", "")} for d in t.get("duzeltmeler") or [] if isinstance(d, dict) and d.get("once") and d.get("sonra")]
    return {"baslik": t.get("baslik") or "", "tarih": tarih or "", "gorsel": "karar_is" if any(o["tur"] in ("karar", "is") for o in og) else "harita",
            "maddeler": [{"baslik": t.get("baslik") or "Toplantı", "durum": "konuşuldu", "ogeler": og}], "oneri": "",
            "eposta_yeterdi": t.get("eposta_yeterdi") or {"deger": False, "gerekce": ""}, "duzeltmeler": dz, **({"dokum_notu": t["dokum_notu"]} if t.get("dokum_notu") else {})}
def ozet_md_turet(taslak, dokum_adi=""):  # rapor taslağı → eski özet .md (pano "Özeti aç", Son toplantılar sayıları "## Toplantı çıktısı"tan)
    t, _ = taslak_dogrula(taslak); ka, isl, ac = t.get("kararlar") or [], t.get("isler") or [], t.get("acik_kalanlar") or []
    y = [f"# {t.get('baslik') or 'Toplantı'}", "", f"_İç belge, kişi adı içerir. Döküm: {dokum_adi}_" if dokum_adi else "_İç belge, kişi adı içerir._", "", "## Toplantı çıktısı", "",
         f"- **Kararlar ({len(ka)}):** " + ("; ".join(x["metin"] for x in ka) or "yok"),
         f"- **Sahipli işler ({len(isl)}):** " + ("; ".join(f"{x.get('kim') or 'sahipsiz'} — {x['metin']} — {x.get('tarih_metin') or x.get('tarih') or 'tarihsiz'}" for x in isl) or "yok"),
         f"- **Açık kalanlar ({len(ac)}):** " + ("; ".join(x["metin"] for x in ac) or "yok"), ""]
    r, _ = rapor_kur(taslak, [], meta={"baslik": t.get("baslik")})
    return "\n".join(y) + "\n" + "\n".join(rapor_md(r).split("\n")[1:])
