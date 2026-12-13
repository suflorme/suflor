#!/usr/bin/env python3
# Sözlük onayı (14 Aralık; aktarici/sozluk-ogren.py so_onay_* + so_cevap_yaz, relay.py GET/POST /sozluk-onay, pano/js/10-sozluk-onay.js, Toplantılar sol sütun altı):
#   1) Ad alanında: bekleyenler yalnız sorusu yazılmış (soruldu) ve cevabı olmayan adaylar, yeni toplantı önce; tarih/cümle sorudaki kanıttan; cevap satırı döküm kontrolünün
#      (dk_so_cevap) biçiminde (id, t, sonuc, dogru_bicim?, tur "", kaynak_turu "kullanici") + so_tetik; geçersiz id/sonuç/biçim, bilinmeyen soru ve kararı verilmiş aday reddedilir.
#   2) Yalıtılmış aktarıcıda (boş port, geçici klasör, kurgu veri; öğrenme döngüsü kapalı): anahtarsız 401 (okuma ve yazma), ?say=1, gizli toplantının sorusu listede yok.
#   3) Headless Chrome (CDP, pipe): Toplantılar'da "Sözlük onayı · N" satırı, görünüm, "N kaldı", tek dolu düğme, klavye (Enter doğru, X yanlış, A atla, K geri, E düzelt + Enter),
#      cevaplanan satır listeden çıkar, ▶ yalnız sesi olan toplantının sorusunda ve cümleyi bulup çalar, kırmızı (vurgu) yok, 480 px'de taşma yok, sayfa hatası yok.
#   Görüntü: PYTHONDONTWRITEBYTECODE=1 python3 -B test/sozluk-onay.py --gorsel <klasör>   (açık/koyu, 1400 ve 480 px; giriş satırı + görünüm)
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/sozluk-onay.py      (~30 sn; kaldı → çıkış 1). Bütün ad ve sözcükler kurgu.
import ast, base64, datetime, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); AK = os.path.join(KOD, "aktarici")
GORSEL = sys.argv[sys.argv.index("--gorsel") + 1] if "--gorsel" in sys.argv else None
HATA = []
def ok(ad, k, ek=""):
    print(("✓ " if k else "✗ ") + ad + ("" if k or not ek else f"  — {ek}"))
    if not k: HATA.append(ad)
_src = open(os.path.join(KOD, "test", "toplantilar-sayfa.py"), encoding="utf-8").read().split('if "--kur" in sys.argv:')[0]
TPNS = {"__file__": os.path.join(KOD, "test", "toplantilar-sayfa.py"), "__name__": "tp"}; exec(compile(_src, "tp-bas", "exec"), TPNS)
ORNEK_ID = TPNS["ORNEK_ID"]

# --- kurgu defter ve sorular ---------------------------------------------------------------------------------------------------------------------------------------------------
def kanit(md, cumle, kaynak="hakem"): return {"kaynak": kaynak, "toplanti": md + ".md", "tur": "gercek", "cumle": cumle, "n": 1, "t": 1}
ADAY = [  # (aday kimliği, yanlış, doğru, durum, soru kimliği, kanıtlar, soru satırı yazılsın mı)
    ("a10000001", "kalendiks", "Kalendix", "soruldu", "a10000001-1", [kanit("2026-12-11-0930-Kurgu-planlama", "yeni kalendiks ekranını yarın deneyelim dedi")], True),
    ("a10000002", "nirvona", "Nirvora", "soruldu", "a10000002-2", [kanit("2026-12-10-1400-Kurgu-satis", "nirvona tarafı teklifi cuma gönderiyor", "elle"), kanit("2026-12-09-1000-Kurgu-iki", "nirvona ile görüştük")], True),
    ("a10000003", "rampaya", "Rampavo", "soruldu", "a10000003-1", [kanit(ORNEK_ID, "Salı günkü sevkiyat dört saat gecikti, araç rampaya geç yanaştı.", "claude")], True),
    ("a10000004", "tesalin", "Tessaline", "soruldu", "a10000004-1", [kanit("2026-11-20-1100-Kurgu-eski", "tesalin entegrasyonu ikinci çeyrekte")], False),  # soru satırı yok: kanıttan
    ("a10000005", "bizmora", "Vizmora", "soruldu", "a10000005-1", [kanit("2026-12-12-0900-Kurgu-cevapli", "bizmora açıldı")], True),       # cevabı var → listede yok
    ("a10000006", "dravento", "Draventa", "kabul", "a10000006-1", [kanit("2026-12-12-0901-Kurgu-kabul", "dravento kuruldu")], True),       # karar verildi
    ("a10000007", "pelvorra", "Pelvora", "bekliyor", None, [kanit("2026-12-12-0902-Kurgu-bekliyor", "pelvorra")], False),                 # sorusu yok
    ("a10000008", "morvaks", "Morvaxis", "soruldu", "a10000008-1", [kanit("2026-12-13-0900-Kurgu-gizli", "morvaks raporu")], True),       # gizli toplantı
]
def veri_kur(canli, kanal):
    os.makedirs(kanal, mode=0o700, exist_ok=True)
    with open(os.path.join(canli, "sozluk-aday.jsonl"), "w", encoding="utf-8") as f:
        for i, y, d, du, sid, kn, _ in ADAY:
            f.write(json.dumps({"id": i, "yanlis": y, "dogru": d, "durum": du, "neden": "ohot_soruldu" if du == "soruldu" else None, "kanit": kn,
                                **({"soru_id": sid, "soru_n": int(sid.split("-")[1])} if sid else {})}, ensure_ascii=False) + "\n")
    with open(os.path.join(kanal, "soru.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"id": "a10000002-1", "t": "2026-12-09T12:00:00", "yanlis": "nirvona", "aday_dogru": "Nirvora", "cumle": "eski soru"}, ensure_ascii=False) + "\n")  # aynı adayın eski sorusu
        for i, y, d, du, sid, kn, yaz in ADAY:
            if yaz: f.write(json.dumps({"id": sid, "t": "2026-12-13T10:00:00", "yanlis": y, "aday_dogru": d, "kanit": kn[0]["kaynak"] if kn[0]["kaynak"] != "elle" else "claude",
                                        "toplanti_tarihi": kn[0]["toplanti"][:10], "toplanti_turu": "gercek", "cumle": kn[0]["cumle"]}, ensure_ascii=False) + "\n")
    open(os.path.join(kanal, "cevap.jsonl"), "w", encoding="utf-8").write(json.dumps({"id": "a10000005-1", "t": "2026-12-13T11:00:00", "sonuc": "dogru", "tur": "", "kaynak_turu": "kullanici"}) + "\n")
    open(os.path.join(canli, "2026-12-13-0900-Kurgu-gizli.md"), "w", encoding="utf-8").write(  # relay.py gizli_degistir satırı
        "# Canlı transkript\n\n| Saat | Konuşmacı | Metin | İşaret |\n|---|---|---|---|\n| 09:00:01 | **GİZLİ** | açıldı | |\n")
BEKLENEN = ["a10000001-1", "a10000002-2", "a10000003-1", "a10000004-1"]  # yeni toplantı önce (11, 10, 08 Aralık, 20 Kasım)
def cevaplar(kanal): return [json.loads(l) for l in open(os.path.join(kanal, "cevap.jsonl"), encoding="utf-8")]

T = tempfile.mkdtemp(prefix="suflor-sozluk-onay-")
try:
    # --- 1) ad alanı -------------------------------------------------------------------------------------------------------------------------------------------------------
    canli = os.path.join(T, "uyg", "canli"); os.makedirs(canli); os.makedirs(os.path.join(T, "ayar")); KANAL = os.path.join(T, "ayar", "sozluk"); AYAR_YOL = os.path.join(T, "ayar", "ayar.json")
    AYAR = {"alan": "Deneme", "ad": "Deneme", "uygulama": os.path.join(T, "uyg"), "proje": T, "ortak": T}; json.dump(AYAR, open(AYAR_YOL, "w"))
    veri_kur(canli, KANAL)
    sys.path.insert(0, KOD); import baglayici as _bag
    ns = {"_baglayici_mod": lambda: _bag, "re": re, "os": os, "json": json, "time": time, "datetime": datetime, "BASE": canli, "AYAR": AYAR, "AYAR_YOL": AYAR_YOL, "LOCK": threading.Lock(), "print": lambda *a, **k: None}
    s = open(os.path.join(AK, "sozluk.py"), encoding="utf-8").read(); exec(s[:s.index('# Sesli "Claude:"')], ns)
    ag = ast.parse(open(os.path.join(AK, "bas-konus.py"), encoding="utf-8").read())
    exec(compile(ast.Module(body=[n for n in ag.body if (isinstance(n, ast.FunctionDef) and n.name in ("_ad_anahtar", "_ad_mesafe"))
                                  or (isinstance(n, ast.Assign) and any(getattr(t, "id", None) in ("_AD_HARF", "AD_ILK_ESDEGER") for t in n.targets))], type_ignores=[]), "bk", "exec"), ns)
    exec(compile(open(os.path.join(AK, "sozluk-ogren.py"), encoding="utf-8").read(), "sozluk-ogren.py", "exec"), ns)
    ns["_hk_gizli_mi"] = lambda md: "| **GİZLİ** |" in (open(os.path.join(canli, md), encoding="utf-8").read() if os.path.exists(os.path.join(canli, md)) else "")
    B = ns["so_onay_bekleyen"]()
    ok("bekleyenler: yalnız soruldu + cevapsız, gizli yok, yeni toplantı önce", [x["id"] for x in B] == BEKLENEN, str([x["id"] for x in B]))
    b1, b2, b4 = B[0], B[1], B[3]
    ok("satır alanları: toplantı, tarih, yanlış → önerilen, cümle (≤15 sözcük), kanıt", b1["t"] == "2026-12-11-0930-Kurgu-planlama" and b1["tarih"] == "2026-12-11" and b1["yanlis"] == "kalendiks"
       and b1["dogru"] == "Kalendix" and b1["cumle"] == "yeni kalendiks ekranını yarın deneyelim dedi" and b1["kanit"] == "hakem", str(b1))
    ok("son soru geçer (eski soru satırı değil); elle kanıtı ve toplantı sayısı", b2["cumle"].startswith("nirvona tarafı") and b2["elle"] and b2["toplanti_n"] == 2, str(b2))
    ok("soru satırı yoksa tarih ve cümle defterdeki kanıttan", b4["tarih"] == "2026-11-20" and b4["cumle"].startswith("tesalin"), str(b4))
    ok("?say=1 yalnız sayı", ns["so_onay_istek"]("/sozluk-onay?say=1") == {"ok": True, "n": 4} and len(ns["so_onay_istek"]("/sozluk-onay")["sorular"]) == 4)
    C = ns["so_onay_cevap"]; ns["SO_OLAY"].clear()
    ok("geçersiz id / sonuç / biçim, bilinmeyen soru, kararı verilmiş aday reddedilir; dosyaya yazılmaz",
       C({"id": "../x", "sonuc": "dogru"})["err"] == "id" and C({"id": "a10000001-1", "sonuc": "belki"})["err"] == "sonuc"
       and C({"id": "a10000001-1", "sonuc": "dogru", "dogru_bicim": "<b>x</b>"})["err"] == "dogru_bicim" and C({"id": "a10000001-1", "sonuc": "dogru", "dogru_bicim": 5})["err"] == "dogru_bicim"
       and C({"id": "a1234abcd-1", "sonuc": "dogru"})["err"] == "aday" and C({"id": "a10000006-1", "sonuc": "dogru"})["err"] == "karar_verildi"
       and len(cevaplar(KANAL)) == 1 and not ns["SO_OLAY"].is_set())
    r = C({"id": "a10000001-1", "sonuc": "dogru", "dogru_bicim": "  Kalendix   Pro "}); c = cevaplar(KANAL)[-1]
    ok("doğru + düzeltilmiş biçim → cevap.jsonl (dk_so_cevap biçimi) + so_tetik", r == {"ok": True, "id": "a10000001-1", "sonuc": "dogru"} and set(c) == {"id", "t", "sonuc", "dogru_bicim", "tur", "kaynak_turu"}
       and c["dogru_bicim"] == "Kalendix Pro" and c["tur"] == "" and c["kaynak_turu"] == "kullanici" and ns["SO_OLAY"].is_set(), str(c))
    C({"id": "a10000002-2", "sonuc": "dogru", "dogru_bicim": "Nirvora"}); C({"id": "a10000004-1", "sonuc": "yanlis", "dogru_bicim": "Başka"}); cc = cevaplar(KANAL)
    ok("önerilenle aynı biçim ve yanlış cevapta dogru_bicim yazılmaz", "dogru_bicim" not in cc[-2] and "dogru_bicim" not in cc[-1] and cc[-1]["sonuc"] == "yanlis")
    ok("cevabı okuyan so_cevaplar aynı satırları görür; cevaplananlar bekleyenden düşer", ns["so_cevaplar"]()["a10000001-1"]["dogru_bicim"] == "Kalendix Pro"
       and [x["id"] for x in ns["so_onay_bekleyen"]()] == ["a10000003-1"])
    dk = open(os.path.join(AK, "dokum-kontrol.py"), encoding="utf-8").read()
    ok("döküm kontrolünün cevap satırı aynı alanlarla (birleştirilene dek iki yer; bkz. so_cevap_yaz)", '"sonuc": sonuc, **({"dogru_bicim": db} if db else {}), "tur": "", "kaynak_turu": "kullanici"}' in dk
       and '"sonuc": sonuc, **({"dogru_bicim": db} if db else {}), "tur": "", "kaynak_turu": "kullanici"}' in open(os.path.join(AK, "sozluk-ogren.py"), encoding="utf-8").read())

    # --- 2) yalıtılmış aktarıcı ----------------------------------------------------------------------------------------------------------------------------------------------
    A = os.path.join(T, "akt"); c2 = os.path.join(A, "canli"); os.makedirs(os.path.join(c2, "ozetler")); K2 = os.path.join(A, "sozluk-kanal"); PORT = bos_port(8776)
    for f in ("relay.py", "manifest.json", "baglam.py"): shutil.copy(os.path.join(KOD, f), A)
    shutil.copytree(AK, os.path.join(A, "aktarici")); shutil.copytree(os.path.join(KOD, "pano"), os.path.join(A, "pano"))
    TPNS["ornek_kur"](c2, "Ayşe Deneme", dakika=12, png=(640, 320)); veri_kur(c2, K2)
    ay = os.path.join(A, "ayar.json"); json.dump({"alan": "Deneme", "ad": "Ayşe Deneme", "port": PORT, "uygulama": A, "proje": A, "ortak": A, "yerel_ses": False, "teshis": False, "sozluk_kanal": K2}, open(ay, "w"))
    rp = subprocess.Popen([sys.executable, "-B", "relay.py", "--dir", c2, "--port", str(PORT)], cwd=A, stdout=open(os.path.join(A, "relay.log"), "w"), stderr=subprocess.STDOUT,
                          env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=ay, SUFLOR_TEST_BASLAT="1"))
    U = f"http://127.0.0.1:{PORT}"; ch = None
    try:
        for _ in range(120):
            if os.path.exists(os.path.join(c2, "kart-anahtari.txt")) and "çalışıyor" in open(os.path.join(A, "relay.log"), encoding="utf-8").read(): break
            time.sleep(0.25)
        KEY = open(os.path.join(c2, "kart-anahtari.txt")).read().strip()
        def iste(yol, govde=None, anahtar=True):
            q = urllib.request.Request(U + yol, data=json.dumps(govde).encode() if govde is not None else None, method="POST" if govde is not None else "GET",
                                       headers={"Content-Type": "application/json", **({"X-Suflor-Anahtar": KEY} if anahtar else {})})
            try: return json.loads(urllib.request.urlopen(q, timeout=15).read())
            except urllib.error.HTTPError as e: return {"_kod": e.code}
        ok("anahtarsız 401 (GET ve POST /sozluk-onay)", iste("/sozluk-onay", anahtar=False).get("_kod") == 401 and iste("/sozluk-onay", {"id": "a10000001-1", "sonuc": "dogru"}, anahtar=False).get("_kod") == 401
           and len(cevaplar(K2)) == 1)
        g = iste("/sozluk-onay")
        ok("GET: dört bekleyen, gizli toplantınınki yok (aktarıcıda sozluk-hakem gizli denetimi)", [x["id"] for x in g.get("sorular", [])] == BEKLENEN and iste("/sozluk-onay?say=1") == {"ok": True, "n": 4}, str(g)[:300])
        ok("POST: kararı verilmiş aday → karar_verildi", iste("/sozluk-onay", {"id": "a10000006-1", "sonuc": "dogru"}).get("err") == "karar_verildi")

        # --- 3) headless Chrome ----------------------------------------------------------------------------------------------------------------------------------------------
        from gizlichrome import chrome_yolu, CHROME_EK
        class Cdp:
            def __init__(s, prof):
                r1, w1 = os.pipe(); r2, w2 = os.pipe()
                def pre(): os.dup2(r1, 3); os.dup2(w2, 4)
                s.p = subprocess.Popen([chrome_yolu(), "--headless=new", *CHROME_EK, "--disable-features=MacAppCodeSignClone", "--remote-debugging-pipe", f"--user-data-dir={prof}", "--no-first-run",
                                        "--autoplay-policy=no-user-gesture-required", "--window-size=1400,900", "about:blank"], pass_fds=(3, 4), preexec_fn=pre, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                os.close(r1); os.close(w2); s.w = os.fdopen(w1, "wb"); s.r = os.fdopen(r2, "rb"); s.i = 0; s.buf = b""
            def _oku(s):
                while b"\0" not in s.buf:
                    d = os.read(s.r.fileno(), 65536)
                    if not d: raise EOFError
                    s.buf += d
                m, s.buf = s.buf.split(b"\0", 1); return json.loads(m)
            def call(s, method, sid=None, **p):
                s.i += 1; o = {"id": s.i, "method": method, "params": p}
                if sid: o["sessionId"] = sid
                s.w.write(json.dumps(o).encode() + b"\0"); s.w.flush()
                while True:
                    m = s._oku()
                    if m.get("id") == s.i:
                        if "error" in m: raise RuntimeError(m["error"])
                        return m.get("result", {})
            def sayfa(s, url): t = s.call("Target.createTarget", url=url)["targetId"]; return s.call("Target.attachToTarget", targetId=t, flatten=True)["sessionId"]
            def ev(s, sid, x):
                r = s.call("Runtime.evaluate", sid, expression=x, awaitPromise=True, returnByValue=True)
                if r.get("exceptionDetails"): raise RuntimeError("ev: %s | %.150s" % (r["exceptionDetails"].get("exception", {}).get("description"), x))
                return r.get("result", {}).get("value")
            def tus(s, sid, key, code=None, vk=0, text=""):
                for ty in ("keyDown", "keyUp"): s.call("Input.dispatchKeyEvent", sid, type=ty, key=key, code=code or key, windowsVirtualKeyCode=vk, **({"text": text} if ty == "keyDown" and text else {}))
        subprocess.run(["pkill", "-f", "Google Chrome.*--headless.*suflor-sozluk-onay"], capture_output=True)
        ch = Cdp(os.path.join(T, "prof"))
        sid = ch.sayfa(U + "/?k=" + KEY)
        def bekle(kosul, sn=20):
            for _ in range(int(sn * 5)):
                try:
                    if ch.ev(sid, kosul): return True
                except RuntimeError: pass
                time.sleep(0.2)
            return False
        def olc(gen, h=900): ch.call("Emulation.setDeviceMetricsOverride", sid, width=gen, height=h, deviceScaleFactor=1.25, mobile=False)
        olc(1400); bekle("typeof TOP==='object'&&typeof last==='object'&&!!last", 25); time.sleep(1.5)
        ch.ev(sid, "window.__h=[];addEventListener('error',e=>__h.push(String(e.message)));addEventListener('unhandledrejection',e=>__h.push('söz: '+String(e.reason)));try{shAc(false)}catch(e){};1")
        ch.ev(sid, "git('toplantilar');1"); bekle("!!document.querySelector('#tpListe .tpOge')&&!document.getElementById('tpSzG').hidden", 20)
        ok("Toplantılar sol sütun altında 'Sözlük onayı · 4' (Araştırmalar ve çıktılar'ın altında)", ch.ev(sid, "(()=>{const b=document.getElementById('tpSzG'),a=document.querySelector('[data-tp=cikti]');return !b.hidden&&b.textContent.replace(/\\s+/g,' ').trim()==='Sözlük onayı4'&&a.nextElementSibling===b&&b.getBoundingClientRect().top>a.getBoundingClientRect().top})()"),
           ch.ev(sid, "document.getElementById('tpSzG').outerHTML"))
        if GORSEL:
            os.makedirs(GORSEL, exist_ok=True)
            def cek(ad, tema, gen=1400, h=900):
                olc(gen, h); ch.call("Emulation.setEmulatedMedia", sid, features=[{"name": "prefers-color-scheme", "value": "dark" if tema == "koyu" else "light"}])
                ch.ev(sid, f"try{{temaUygula('{'koyu' if tema == 'koyu' else 'acik'}')}}catch(e){{}};1"); time.sleep(0.8)
                y = os.path.join(GORSEL, f"{ad}-{tema}-{gen}.png"); open(y, "wb").write(base64.b64decode(ch.call("Page.captureScreenshot", sid, format="png")["data"])); print("görüntü:", y)
            for tm in ("acik", "koyu"): cek("giris", tm)
        ch.ev(sid, "document.getElementById('tpSzG').click();1"); bekle("document.querySelectorAll('.tpSzS').length===4", 15)
        ok("görünüm: dört satır yeni → eski, '4 kaldı', başlık serif", ch.ev(sid, "[...document.querySelectorAll('.tpSzS .tpSzY')].map(e=>e.textContent).join(',')") == "kalendiks,nirvona,rampaya,tesalin"
           and ch.ev(sid, "document.getElementById('tpSzKal').textContent") == "4 kaldı" and "serif" in ch.ev(sid, "getComputedStyle(document.querySelector('.tpSzBas h1')).fontFamily"))
        ok("tarih oluğu monospace; bağlam cümlesi küçük gri, yanlış sözcük işaretli", "mono" in ch.ev(sid, "getComputedStyle(document.querySelector('.tpSzOluk')).fontFamily").lower()
           and ch.ev(sid, "document.querySelector('.tpSzOluk').textContent") == "11.12" and ch.ev(sid, "document.querySelector('.tpSzCm mark').textContent") == "kalendiks")
        ok("ekranda tek dolu düğme (Doğru) ve yalnız seçili satırda", ch.ev(sid, "document.querySelectorAll('#tps .tpSzAna').length===1&&!!document.querySelector('.tpSzS.etkin .tpSzAna')&&document.querySelectorAll('.tpSzDg').length===1"))
        kirmizi = ch.ev(sid, """(()=>{const p=document.createElement('i');p.style.color='var(--vurgu)';document.getElementById('tps').appendChild(p);const v=getComputedStyle(p).color;p.remove();const k=[];
          for(const e of document.querySelectorAll('#tpGor *, #tpSzG'))for(const ps of [null,'::before']){const c=getComputedStyle(e,ps);for(const x of ['color','backgroundColor','borderTopColor','borderBottomColor','outlineColor'])if(c[x]===v&&(x!=='outlineColor'||c.outlineStyle!=='none'))k.push(e.className+(ps||'')+':'+x)}return k})()""")
        ok("kırmızı (vurgu) yok", kirmizi == [], str(kirmizi))
        ok("▶ Dinle yalnız sesi olan toplantının sorusunda", not ch.ev(sid, "!!document.querySelector('[data-sz=dinle]')"))
        ch.tus(sid, "j", "KeyJ", 74, "j"); ch.tus(sid, "ArrowDown", "ArrowDown", 40)
        ok("J ve ↓ ile gezinti; üçüncü satırda (sesli toplantı) ▶ var", ch.ev(sid, "document.querySelector('.tpSzS.etkin .tpSzY').textContent") == "rampaya" and ch.ev(sid, "!!document.querySelector('.tpSzS.etkin [data-sz=dinle]')"))
        ch.tus(sid, "p", "KeyP", 80, "p")
        caldi = bekle("SZO.ses.currentSrc.includes('/toplantilar/ses?')&&!SZO.ses.paused&&SZO.ses.currentTime>0", 90)
        sn = next((x["sn"] for x in iste("/toplantilar/dokum?id=" + ORNEK_ID).get("satirlar", []) if "rampaya" in x.get("metin", "")), None); t_ = ch.ev(sid, "SZO.ses.currentTime")
        ok("P: cümlenin satırı dökümde bulundu, toplantı sesi o andan çalıyor", caldi and sn is not None and sn - 1.5 <= t_ <= sn + 14, f"{caldi} sn={sn} t={t_} durum=" + str(ch.ev(sid, "(document.getElementById('tpSzDurum')||{}).textContent")))
        bekle("SZO.ses.paused", 20)
        ok("P: birkaç saniye sonra kendiliğinden durur", ch.ev(sid, "SZO.ses.paused&&SZO.ses.currentTime<" + str((sn or 0) + 16)))
        ch.tus(sid, "k", "KeyK", 75, "k"); ch.tus(sid, "ArrowUp", "ArrowUp", 38)
        ok("K ve ↑ ile geri", ch.ev(sid, "document.querySelector('.tpSzS.etkin .tpSzY').textContent") == "kalendiks")
        ch.tus(sid, "Enter", "Enter", 13, "\r"); bekle("document.querySelectorAll('.tpSzS').length===3", 10)
        c = cevaplar(K2)[-1]
        ok("Enter: doğru → cevap satırı, satır listeden çıktı, '3 kaldı', giriş satırı 3", c.get("id") == "a10000001-1" and c.get("sonuc") == "dogru" and "dogru_bicim" not in c and c.get("kaynak_turu") == "kullanici"
           and ch.ev(sid, "document.getElementById('tpSzKal').textContent") == "3 kaldı" and ch.ev(sid, "document.querySelector('#tpSzG .tpMono').textContent") == "3", str(c))
        ch.tus(sid, "a", "KeyA", 65, "a")
        ok("1400 px: liste kısalınca Toplantılar yukarıda kalır (pano satır 1 boşluğu yok)", ch.ev(sid, "Math.round(document.getElementById('tps').getBoundingClientRect().top)") == 0)
        ok("A: atla (cevap yazılmaz)", ch.ev(sid, "document.querySelector('.tpSzS.etkin .tpSzY').textContent") == "rampaya" and len(cevaplar(K2)) == 2)
        if GORSEL:
            for tm in ("acik", "koyu"): cek("gorunum", tm)  # seçili satır sesli toplantının sorusu: ▶ Dinle görünür
            for tm in ("acik", "koyu"): cek("gorunum-dar", tm, 480, 900)
            olc(1400)
        ch.tus(sid, "x", "KeyX", 88, "x"); bekle("document.querySelectorAll('.tpSzS').length===2", 10); c = cevaplar(K2)[-1]
        ok("X: yanlış → cevap satırı", c.get("id") == "a10000003-1" and c.get("sonuc") == "yanlis", str(c))
        ch.tus(sid, "e", "KeyE", 69, "e")
        ok("E: doğru biçim alanına odak (harf yazılmaz)", ch.ev(sid, "document.activeElement.id==='tpSzD'&&document.activeElement.value==='Tessaline'"))
        ch.call("Input.insertText", sid, text="Tessaline Bulut"); ch.tus(sid, "Enter", "Enter", 13, "\r"); bekle("document.querySelectorAll('.tpSzS').length===1", 10); c = cevaplar(K2)[-1]
        ok("E + yazı + Enter: düzeltilmiş biçimle doğru", c.get("id") == "a10000004-1" and c.get("sonuc") == "dogru" and c.get("dogru_bicim") == "Tessaline Bulut", str(c))
        ch.tus(sid, "Backspace", "Backspace", 8); bekle("document.querySelectorAll('.tpSzS').length===0", 10); c = cevaplar(K2)[-1]
        ok("Backspace: yanlış; liste bitti, giriş satırı gizlendi", c.get("id") == "a10000002-2" and c.get("sonuc") == "yanlis" and ch.ev(sid, "document.getElementById('tpSzKal').textContent") == "hepsi bitti"
           and ch.ev(sid, "document.getElementById('tpSzG').hidden") and bool(ch.ev(sid, "!!document.querySelector('.tpSzBos')")))
        ok("aktarıcı listesi boş", iste("/sozluk-onay?say=1") == {"ok": True, "n": 0})
        # dar pencere: yeniden veri, görünüm açılır, yatay taşma yok
        veri_kur(c2, K2); olc(480); ch.ev(sid, "git('toplantilar',{sozluk:true});1"); bekle("document.querySelectorAll('.tpSzS').length===4", 15)
        ok("480 px: görünüm açık (tek bölme), yatay taşma yok, düğmeler satır içinde", ch.ev(sid, "(()=>{const a=document.getElementById('tpAna');return getComputedStyle(a).display!=='none'&&a.scrollWidth<=a.clientWidth+1&&document.querySelector('.tpSzDg').getBoundingClientRect().right<=innerWidth})()"))
        ch.ev(sid, "document.querySelector('[data-tp=ray]').click();1"); time.sleep(0.3)
        ok("480 px: '‹ Toplantılar' listeye döner", ch.ev(sid, "getComputedStyle(document.getElementById('tpAna')).display==='none'"))
        h = ch.ev(sid, "JSON.stringify(window.__h)")
        ok("sayfa hatası yok", h == "[]", h)
    finally:
        try:
            if ch: ch.call("Browser.close")
        except Exception: pass
        try:
            if ch: ch.p.terminate()
        except Exception: pass
        rp.terminate()
        try: rp.wait(10)
        except Exception: rp.kill()
finally:
    shutil.rmtree(T, ignore_errors=True)
print("sözlük onayı:", "✓ hepsi geçti" if not HATA else f"✗ {len(HATA)} sorun"); sys.exit(1 if HATA else 0)
