#!/usr/bin/env python3
# S353 (16 Aralık): toplantı raporunda madde başına proje.
#   1) Birim (aktarici/rapor.py): taslakta madde etiketi, madde_proje_tahmin, madde_dagilim, ikincil_projeler, ikincil_rapor (özet/bölüm/döküm/ekran yok),
#      tek projeli raporda rapor_md / rapor_html çıktısı önceki sürümle bire bir aynı (../_yedek/rapor-v0.272.0.py varsa).
#   2) Uçlar (yalıtılmış aktarıcı, boş port, uydurma ad ve proje; gerçek klasörlere dokunmaz):
#      tek projede bugünkü paket (ikincil yok); iki projede ana projeye tam paket, ikinci projeye yalnız rapor.md + rapor.html (kendi maddeleri, kısa bağlam,
#      "Ana rapor" satırı; döküm, ekran, özet ve öbür projenin maddeleri yok); POST /toplantilar/islem {islem: madde} kalıcı (anahtar + pano kökeni,
#      yeniden yazılan taslak elle seçimi ezmez); güvenlik: ikinci projede bağlantı (symlink), yabancı dosyalı hedef ve kök klasör reddedilir, ana gönderim
#      geçerli kalır; eski rapor (alan yok) hepsi ana projede; ana proje değişince eski tam paket klasöründen döküm ve ekranlar kalkar.
#   3) --gorsel <klasör>: headless Chrome'da Toplantılar sayfası (maddede proje seçici, başlıkta dağılım) ve Bugün'deki "Kapandı" kartının göstergesi;
#      seçiciden bir maddenin projesi değiştirilir, rapor.json'a yazıldığı ve sayfanın tazelendiği denetlenir; açık/koyu ekran görüntüsü klasöre.
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/rapor-madde-proje.py [--gorsel <klasör>]      (kaldı → çıkış 1; ~5 sn, görselle ~30 sn)
import base64, json, os, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bosport import bos_port
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PORT = bos_port(8773)
GORSEL = os.path.abspath(sys.argv[sys.argv.index("--gorsel") + 1]) if "--gorsel" in sys.argv else None
hata = []
def bak(ad, k, ek=None):
    print(("✓ " if k else "✗ ") + ad + ("" if k or ek is None else f" → {ek}"))
    if not k: hata.append(ad)
def yukle(y):
    ns = {}; exec(compile(open(y, encoding="utf-8").read(), y, "exec"), ns); return ns

# --- 1) Birim -------------------------------------------------------------------------------------------------------------------------------------------
R = yukle(os.path.join(KOD, "aktarici", "rapor.py"))
PS = [{"ad": "Kuzey", "klasor": "/tmp/k", "anahtar": ["sürüm", "uygulama"], "kisiler": ["Can Örnek"]},
      {"ad": "Güney", "klasor": "/tmp/g", "anahtar": ["depo", "sevkiyat"], "kisiler": ["Elif Deneme"]}]
t, h = R["taslak_dogrula"]({"ozet": {"cumle": "x"}, "kararlar": [{"metin": "a", "proje": "Güney"}, "b"], "isler": [{"metin": "c", "proje": " Kuzey "}], "acik_kalanlar": [{"metin": "d", "proje": 5}]})
bak("taslak_dogrula: madde etiketi korunur (yalnız metin), etiketsiz maddede alan yok", t["kararlar"][0].get("proje") == "Güney" and "proje" not in t["kararlar"][1]
    and t["isler"][0].get("proje") == "Kuzey" and "proje" not in t["acik_kalanlar"][0], t)
tah = R["madde_proje_tahmin"]
bak("madde tahmini: metinde öbür projenin ipucu sözcükleri → o proje", tah({"metin": "Depo sevkiyatı perşembeye kaydı"}, PS, "Kuzey") == "Güney")
bak("madde tahmini: zayıf metin ana projede kalır (None)", tah({"metin": "Toplantı notları paylaşılacak"}, PS, "Kuzey") is None)
bak("madde tahmini: sonuç ana projeyse None", tah({"metin": "Uygulama sürümü cuma"}, PS, "Kuzey") is None)
bak("madde tahmini: proje adı geçen madde", tah({"metin": "Güney ekibine haber ver", "kim": "Can Örnek"}, PS, "Kuzey") == "Güney")
bak("madde tahmini: tek proje varsa yok", tah({"metin": "Depo sevkiyatı"}, PS[:1], None) is None)
ESKI = {"id": "x", "baslik": "Haftalık", "proje": {"ad": "Kuzey"}, "kararlar": [{"metin": "a"}], "isler": [{"metin": "b", "kim": "Can"}], "acik_kalanlar": [{"metin": "c"}]}
bak("eski rapor (alan yok): hepsi ana projede, ikincil proje yok", R["madde_dagilim"](ESKI) == [{"ad": "Kuzey", "n": 3}] and R["ikincil_projeler"](ESKI) == [])
IKI = {"id": "2026-12-16-0930-Deneme", "baslik": "Haftalık eşgüdüm", "bas": "2026-12-16T09:30:00", "sure_sn": 1500, "platform": "teams",
       "katilimcilar": [{"ad": "Can Örnek", "tam": "Can Örnek", "eposta": None}, {"ad": "Elif Deneme", "tam": "Elif Deneme", "eposta": None}],
       "ozet": {"cumle": "GİZLİ-ÖZET-CÜMLESİ", "maddeler": ["özet maddesi"]}, "bolumler": [{"bas": "09:30", "baslik": "Bölüm", "metin": "BÖLÜM-METNİ"}],
       "ekranlar": [{"n": 1, "dosya": "kanit/x/1.png"}], "sorular": [{"metin": "SORU-METNİ"}], "takip": {"konu": "t", "metin": "TAKİP-METNİ"},
       "proje": {"ad": "Kuzey"}, "kararlar": [{"metin": "KUZEY-KARARI"}, {"metin": "GÜNEY-KARARI", "proje": "Güney", "proje_kaynak": "model"}],
       "isler": [{"metin": "GÜNEY-İŞİ", "kim": "Elif Deneme", "proje": "Güney", "eylem": {"metin": "EYLEM-GÖVDESİ"}, "gonderim": {"durum": "yok"}}, {"metin": "KUZEY-İŞİ", "kim": "Can Örnek"}],
       "acik_kalanlar": [{"metin": "KUZEY-AÇIK", "proje": "Kuzey"}], "dokum_notu": "DÖKÜM-NOTU", "duzeltmeler": ["DÜZELTME"], "konusma_payi": [{"kim": "Can Örnek", "oran": 60}]}
bak("dağılım: ana proje başta; ana projeyle aynı etiket ana sayılır", R["madde_dagilim"](IKI) == [{"ad": "Kuzey", "n": 3}, {"ad": "Güney", "n": 2}] and R["ikincil_projeler"](IKI) == ["Güney"])
r2 = R["ikincil_rapor"](IKI, "Güney", "Kuzey"); md2 = R["rapor_md"](r2); ht2 = R["rapor_html"](r2, {})
YASAK = ("GİZLİ-ÖZET-CÜMLESİ", "özet maddesi", "BÖLÜM-METNİ", "SORU-METNİ", "TAKİP-METNİ", "KUZEY-KARARI", "KUZEY-İŞİ", "KUZEY-AÇIK", "DÖKÜM-NOTU", "DÜZELTME", "EYLEM-GÖVDESİ", "ekranlar/", "Konuşma payı")
bak("ikincil rapor: yalnız o projenin maddeleri + başlık, tarih, katılımcılar, ana rapor satırı", all(x in md2 for x in ("GÜNEY-KARARI", "GÜNEY-İŞİ", "Haftalık eşgüdüm", "2026-12-16", "Elif Deneme", "Ana rapor: Kuzey", "**Proje:** Güney"))
    and all(x in ht2 for x in ("GÜNEY-KARARI", "GÜNEY-İŞİ", "Ana rapor: Kuzey")), md2)
bak("ikincil rapor: özet, bölüm, soru, takip, öbür proje maddesi, döküm notu, eylem gövdesi, ekran yok (md ve html)", not [x for x in YASAK if x in md2 or x in ht2], [x for x in YASAK if x in md2 or x in ht2])
bak("ikincil rapor: alanlar süzüldü (eylem, gönderim, iç alanlar yok)", set(r2) == {"surum", "tur", "kapsam", "id", "baslik", "bas", "sure_sn", "platform", "katilimcilar", "kararlar", "isler", "acik_kalanlar", "proje", "ana_rapor"}
    and all("eylem" not in x and "gonderim" not in x for x in r2["isler"]))
DIS = dict(IKI, kararlar=IKI["kararlar"] + [{"metin": "DIŞ-KARAR", "proje_dis": True, "proje_kaynak": "elle"}], isler=IKI["isler"] + [{"metin": "DIŞ-İŞ", "proje": "Güney", "proje_dis": True}])
ra = R["ana_rapor_suz"](DIS); mda = R["rapor_md"](ra) + R["rapor_html"](ra, {}); mdg = R["rapor_md"](R["ikincil_rapor"](DIS, "Güney", "Kuzey"))
bak("projelerim dışı: madde_projesi None, dağılımda en sonda, ikincil proje sayılmaz", R["madde_projesi"](DIS["isler"][-1], "Kuzey") is None
    and R["madde_dagilim"](DIS)[-1] == {"ad": None, "dis": True, "n": 2} and R["ikincil_projeler"](DIS) == ["Güney"], R["madde_dagilim"](DIS))
bak("projelerim dışı: ana ve ikinci proje dosyasında yok, öbür maddeler duruyor", "DIŞ-" not in mda and "DIŞ-" not in mdg and "KUZEY-KARARI" in mda and "GÜNEY-İŞİ" in mdg
    and len(ra["kararlar"]) == 2 and len(DIS["kararlar"]) == 3)
td, _ = R["taslak_dogrula"]({"ozet": {"cumle": "x"}, "kararlar": [{"metin": "a", "proje_dis": True}]})
bak("projelerim dışı: taslaktan (model) gelmez", "proje_dis" not in td["kararlar"][0], td)
ESKI_MOD = os.path.join(os.path.dirname(KOD), "_yedek", "rapor-v0.272.0.py")
if os.path.isfile(ESKI_MOD):
    E = yukle(ESKI_MOD); TEK = dict(IKI, kararlar=[{"metin": "a", "kim": "Can"}], isler=[{"metin": "b", "kim": "Can", "tarih": "2026-12-18"}], acik_kalanlar=[{"metin": "c"}])
    bak("tek projeli rapor: rapor_md ve rapor_html önceki sürümle bire bir aynı", R["rapor_md"](TEK) == E["rapor_md"](TEK) and R["rapor_html"](TEK, {}) == E["rapor_html"](TEK, {}))
    TT = {"ozet": {"cumle": "x"}, "kararlar": ["a"], "isler": [{"metin": "b", "kim": "Can"}], "acik_kalanlar": ["c"]}
    bak("tek projeli taslak: taslak_dogrula önceki sürümle aynı", R["taslak_dogrula"](TT) == E["taslak_dogrula"](TT))
    bak("projelerim dışı yokken ana rapor süzgeci aynı sözlüğü döner, çıktı önceki sürümle aynı", R["ana_rapor_suz"](TEK) is TEK and R["rapor_md"](R["ana_rapor_suz"](TEK)) == E["rapor_md"](TEK))
else: print("· önceki sürüm yedeği yok (../_yedek/rapor-v0.272.0.py): bire bir kıyas atlandı")

# --- 2) Uçlar -------------------------------------------------------------------------------------------------------------------------------------------
T = tempfile.mkdtemp(prefix="suflor-madde-"); canli = os.path.join(T, "canli"); os.makedirs(os.path.join(canli, "ozetler"))
for f in ("relay.py", "manifest.json"): shutil.copy(os.path.join(KOD, f), T)
shutil.copytree(os.path.join(KOD, "aktarici"), os.path.join(T, "aktarici")); shutil.copytree(os.path.join(KOD, "pano"), os.path.join(T, "pano"))
BAS = "| Saat | Konuşmacı | Metin | İşaret |\n|---|---|---|---|\n"
DOKUM = [("09:30:05", "Can Örnek", "Uygulama sürümü cuma çıkıyor. DÖKÜM-SATIRI", "", False), ("09:40:00", "Elif Deneme", "Depo sevkiyatı perşembeye kaydı.", "", False),
         ("09:55:00", "Can Örnek", "Tamam, teşekkürler.", "", False)]
def dokum(ad, baslik):
    open(os.path.join(canli, ad + ".md"), "w", encoding="utf-8").write(f"# Canlı transkript — {baslik}\n\n**Başlangıç: 2026-12-16 09:30 · Kaynak: Teams transkript paneli (otomatik döküm) · Aktarıcı: Suflor.me**\n\n" + BAS
        + "".join(f"| {s} | {k} | {m} | |\n" for s, k, m, _, si in DOKUM))
P = {a: os.path.join(T, "projeler", a) for a in ("kuzey", "guney", "bag", "dolu", "dis")}
for y in P.values(): os.makedirs(y)
os.symlink(P["dis"], os.path.join(P["bag"], "toplantilar"))  # bağlantı: yazım dışarı kaçmamalı
TEK_ID, IKI_ID, ESKI_ID = "2026-12-16-0900-Kuzey-haftalik", "2026-12-16-0930-Esgudum", "2026-12-15-1000-Eski-rapor"
os.makedirs(os.path.join(P["dolu"], "toplantilar", IKI_ID)); open(os.path.join(P["dolu"], "toplantilar", IKI_ID, "baskasinin.txt"), "w").write("dokunma")
ay = os.path.join(T, "ayar.json"); json.dump({"alan": "Deneme", "ad": "Can Örnek", "port": PORT, "uygulama": T, "proje": T, "ortak": T,
    "rapor_projeleri": [{"ad": "Kuzey", "klasor": P["kuzey"], "anahtar": ["kuzey", "uygulama", "sürüm"], "kisiler": []}, {"ad": "Güney", "klasor": P["guney"], "anahtar": ["depo", "sevkiyat"], "kisiler": []},
                        {"ad": "Bağ", "klasor": P["bag"], "anahtar": []}, {"ad": "Dolu", "klasor": P["dolu"], "anahtar": []}, {"ad": "Kök", "klasor": "/", "anahtar": []}]}, open(ay, "w"))
for i, b in ((TEK_ID, "Kuzey haftalık"), (IKI_ID, "Kuzey eşgüdüm"), (ESKI_ID, "Eski rapor")): dokum(i, b)
os.makedirs(os.path.join(canli, "kanit", IKI_ID)); open(os.path.join(canli, "kanit", IKI_ID, "094000-1.png"), "wb").write(b"\x89PNG\r\n\x1a\nE")
open(os.path.join(canli, IKI_ID + ".jsonl"), "w", encoding="utf-8").write(json.dumps({"at": "2026-12-16T09:40:00", "kanit": f"kanit/{IKI_ID}/094000-1.png", "n": 1}) + "\n")
TT = {"baslik": "Kuzey haftalık", "ozet": {"cumle": "Uygulama sürümü konuşuldu."}, "bolumler": [{"bas": "09:30", "baslik": "Sürüm"}],
      "kararlar": ["Sürüm cuma"], "isler": [{"kim": "Can Örnek", "metin": "Sürüm notlarını yaz"}], "acik_kalanlar": ["Test yeter mi?"]}
TI = {"baslik": "Kuzey eşgüdüm", "ozet": {"cumle": "ÖZET-İKİ-PROJE: sürüm ve depo konuşuldu."}, "bolumler": [{"bas": "09:30", "baslik": "Sürüm", "metin": "BÖLÜM-İKİ"}],
      "ekranlar": [{"n": 1, "aciklama": "Sevkiyat tablosu"}],
      "kararlar": [{"metin": "Uygulama sürümü cuma çıkar"}, {"metin": "Depo sevkiyatı perşembeye kaydı"}, {"metin": "Yeni raf düzeni onaylandı", "proje": "Güney"}],
      "isler": [{"kim": "Can Örnek", "metin": "Sürüm notlarını yaz"}, {"kim": "Elif Deneme", "metin": "Kargo firmasını ara", "proje": "Olmayan proje"}],
      "acik_kalanlar": [{"metin": "Sevkiyat sigortası kimde?"}, {"metin": "Test cihazı yeter mi?"}], "proje": {"ad": "Kuzey"}}
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", SUFLOR_AYAR=ay, SUFLOR_TEST_BASLAT="1")
rp = subprocess.Popen([sys.executable, "-B", "relay.py", "--dir", canli, "--port", str(PORT)], cwd=T, stdout=open(os.path.join(T, "relay.log"), "w"), stderr=subprocess.STDOUT, env=env)
PANO = f"http://127.0.0.1:{PORT}"
def anahtar(): return open(os.path.join(canli, "kart-anahtari.txt")).read().strip()
def istek(yol, govde=None, anahtarli=True, koken=None):
    hd = {}
    if anahtarli: hd["X-Suflor-Anahtar"] = anahtar()
    if koken: hd["Origin"] = koken
    if govde is not None: hd["Content-Type"] = "application/json"
    q = urllib.request.Request(PANO + yol, data=json.dumps(govde).encode() if govde is not None else None, method="POST" if govde is not None else "GET", headers=hd)
    try:
        with urllib.request.urlopen(q, timeout=20) as y: return y.status, y.read()
    except urllib.error.HTTPError as e: return e.code, e.read()
def js(x):
    try: return json.loads(x[1])
    except ValueError: return {}
def dosyalar(k):
    return sorted(os.path.relpath(os.path.join(a, f), k) for a, _, fs in os.walk(k) for f in fs) if os.path.isdir(k) else []
def oku(y): return open(y, encoding="utf-8").read()
rj = lambda i: json.load(open(os.path.join(canli, "toplantilar", i, "rapor.json"), encoding="utf-8"))
def gorsel():  # headless Chrome: madde seçicisi ve kart göstergesi (yalnız --gorsel)
    from gizlichrome import chrome_yolu, CHROME_EK
    subprocess.run(["pkill", "-f", "Google Chrome.*--headless.*suflor-madde-"], capture_output=True)
    r1, w1 = os.pipe(); r2, w2 = os.pipe()
    def pre(): os.dup2(r1, 3); os.dup2(w2, 4)
    ch = subprocess.Popen([chrome_yolu(), "--headless=new", *CHROME_EK, "--disable-features=MacAppCodeSignClone", "--remote-debugging-pipe", f"--user-data-dir={os.path.join(T, 'prof')}",
                           "--no-first-run", "--window-size=1400,900", "about:blank"], pass_fds=(3, 4), preexec_fn=pre, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.close(r1); os.close(w2); w = os.fdopen(w1, "wb"); rd = os.fdopen(r2, "rb"); st = {"i": 0, "buf": b""}
    def call(method, sid=None, **p):
        st["i"] += 1; o = {"id": st["i"], "method": method, "params": p}
        if sid: o["sessionId"] = sid
        w.write(json.dumps(o).encode() + b"\0"); w.flush()
        while True:
            while b"\0" not in st["buf"]:
                d = os.read(rd.fileno(), 65536)
                if not d: raise EOFError
                st["buf"] += d
            m, st["buf"] = st["buf"].split(b"\0", 1); m = json.loads(m)
            if m.get("id") == st["i"]:
                if "error" in m: raise RuntimeError(m["error"])
                return m.get("result", {})
    def ev(x):
        r = call("Runtime.evaluate", sid, expression=x, awaitPromise=True, returnByValue=True)
        if r.get("exceptionDetails"): raise RuntimeError("ev: %s | %.150s" % (r["exceptionDetails"].get("exception", {}).get("description"), x))
        return r.get("result", {}).get("value")
    def bekle(k, sn=20):
        for _ in range(int(sn * 5)):
            try:
                if ev(k): return True
            except RuntimeError: pass
            time.sleep(0.2)
        return False
    def cek(ad, tema, gen=1400, h=900):
        call("Emulation.setDeviceMetricsOverride", sid, width=gen, height=h, deviceScaleFactor=1.25, mobile=False)
        call("Emulation.setEmulatedMedia", sid, features=[{"name": "prefers-color-scheme", "value": "dark" if tema == "koyu" else "light"}])
        ev(f"try{{temaUygula('{'koyu' if tema == 'koyu' else 'acik'}')}}catch(e){{}};1"); time.sleep(0.8)
        y = os.path.join(GORSEL, f"madde-{ad}-{tema}-{gen}.png"); open(y, "wb").write(base64.b64decode(call("Page.captureScreenshot", sid, format="png")["data"])); print("görüntü:", y)
    try:
        os.makedirs(GORSEL, exist_ok=True)
        t_ = call("Target.createTarget", url=PANO + "/?k=" + anahtar())["targetId"]; sid = call("Target.attachToTarget", targetId=t_, flatten=True)["sessionId"]
        call("Emulation.setDeviceMetricsOverride", sid, width=1400, height=900, deviceScaleFactor=1.25, mobile=False)
        bekle("typeof TOP==='object'&&typeof last==='object'&&!!last", 25); time.sleep(1.5)
        ev("window.__h=[];addEventListener('error',e=>__h.push(String(e.message)));addEventListener('unhandledrejection',e=>__h.push('söz: '+String(e.reason)));try{shAc(false)}catch(e){};1")
        ev("git('bugun');1"); bekle("!!document.querySelector('.rpk .rpMd')", 15)
        bak("görsel: Bugün 'Kapandı' kartında dağılım satırı", "Güney: 3 madde" in (ev("(document.querySelector('.rpk .rpMd')||{}).textContent||''") or ""), ev("(document.querySelector('.rpk')||{}).innerText"))
        for tm in ("acik", "koyu"): cek("bugun-kart", tm)
        ev(f"git('toplantilar',{{id:'{IKI_ID}'}});1"); bekle("document.querySelectorAll('select.tpPr').length>=7", 20)
        bak("görsel: her maddede seçici (3 karar, 2 iş, 2 açık kalan); başka projedekiler işaretli (3)", ev("document.querySelectorAll('select.tpPr').length") == 7 and ev("document.querySelectorAll('select.tpPr.fark').length") == 3
            and "Güney: 3 madde" in (ev("document.getElementById('tpPrOz').textContent") or ""), ev("[...document.querySelectorAll('select.tpPr')].map(e=>e.value+(e.classList.contains('fark')?'*':'')).join(',')"))
        bak("görsel: ana projedeki seçici satır üstüne gelinmeden görünmez, başka projedeki görünür", ev("getComputedStyle(document.querySelector('select.tpPr:not(.fark)')).opacity") == "0"
            and ev("getComputedStyle(document.querySelector('select.tpPr.fark')).opacity") == "1")
        ev("(()=>{const a=document.getElementById('tpAna'),e=document.getElementById('tpCikti');a.scrollTop+=e.getBoundingClientRect().top-200})();1")
        for tm in ("acik", "koyu"): cek("toplantilar", tm)
        ev("(()=>{const e=document.querySelector('select.tpPr[data-g=kararlar][data-i=\"0\"]');e.value='Güney';e.dispatchEvent(new Event('change',{bubbles:true}))})();1")
        bekle("document.querySelector('select.tpPr[data-g=kararlar][data-i=\"0\"]').classList.contains('fark')", 10)
        k0 = rj(IKI_ID)["kararlar"][0]
        bak("görsel: seçiciden değişen madde rapor.json'a yazıldı, sayfa tazelendi (dağılım 4)", k0.get("proje") == "Güney" and k0.get("proje_kaynak") == "elle"
            and "Güney: 4 madde" in (ev("document.getElementById('tpPrOz').textContent") or ""), (k0, ev("document.getElementById('tpPrOz').textContent")))
        ev("(()=>{const a=document.getElementById('tpAna'),e=document.getElementById('tpCikti');a.scrollTop+=e.getBoundingClientRect().top-200})();1")
        for tm in ("acik", "koyu"): cek("toplantilar-degisti", tm)
        cek("toplantilar-dar", "acik", 480, 900)
        ev("(()=>{const e=document.querySelector('select.tpPr[data-g=acik_kalanlar][data-i=\"1\"]');e.value='__dis__';e.dispatchEvent(new Event('change',{bubbles:true}))})();1")
        bekle("document.querySelector('select.tpPr[data-g=acik_kalanlar][data-i=\"1\"]').classList.contains('dis')", 10)
        a1 = rj(IKI_ID)["acik_kalanlar"][1]
        bak("görsel: seçicide 'Projelerim dışı' seçeneği; seçilen madde soluk etiketle görünür, rapor.json'a yazıldı, dağılımda", a1.get("proje_dis") is True
            and ev("[...document.querySelector('select.tpPr').options].some(o=>o.value==='__dis__'&&o.textContent==='Projelerim dışı')")
            and ev("getComputedStyle(document.querySelector('select.tpPr.dis')).opacity") == "1" and "Projelerim dışı: 1 madde" in (ev("document.getElementById('tpPrOz').textContent") or ""),
            (a1, ev("document.getElementById('tpPrOz').textContent")))
        call("Emulation.setDeviceMetricsOverride", sid, width=1400, height=900, deviceScaleFactor=1.25, mobile=False); time.sleep(1); ev("(()=>{const a=document.getElementById('tpAna'),e=document.querySelector('.tpAcikL');a.scrollTop+=e.getBoundingClientRect().top-420})();1"); time.sleep(0.5)
        for tm in ("acik", "koyu"): cek("projelerim-disi", tm)
        js(istek("/toplantilar/islem", {"id": IKI_ID, "islem": "madde", "grup": "acik_kalanlar", "i": 1, "proje": ""}, koken=PANO))
        bak("görsel: sayfada hata yok", ev("window.__h.length") == 0, ev("window.__h"))
        js(istek("/toplantilar/islem", {"id": IKI_ID, "islem": "madde", "grup": "kararlar", "i": 0, "proje": ""}, koken=PANO))  # sonraki denetimler için eski hâline
    finally:
        try: ch.terminate(); ch.wait(5)
        except Exception: pass
try:
    for _ in range(80):
        if os.path.exists(os.path.join(T, "relay.log")) and "çalışıyor" in oku(os.path.join(T, "relay.log")): break
        time.sleep(0.2)
    # tek proje: bugünkü davranış
    y = js(istek("/toplanti-rapor", {"id": TEK_ID, "taslak": TT})); kt = rj(TEK_ID)
    bak("tek proje: maddelerde proje alanı yok, kartta gösterge yok", y.get("ok") and y.get("maddeler") is None
        and not any("proje" in x or "proje_kaynak" in x for g in ("kararlar", "isler", "acik_kalanlar") for x in kt[g]) and js(istek("/toplantilar/rapor?id=" + TEK_ID))["kart"]["maddeler"] is None, y)
    g = js(istek("/toplantilar/gonder", {"id": TEK_ID}, koken=PANO)); hk = os.path.join(P["kuzey"], "toplantilar", TEK_ID)
    bak("tek proje: ana projeye bugünkü paket, ikincil yok, başka klasöre yazım yok", g.get("ok") and g.get("ikincil") == [] and "ikincil_hata" not in g
        and dosyalar(hk) == [".suflor-rapor.json", "dokum.md", "rapor.html", "rapor.md"] and not dosyalar(P["guney"]) and "ikincil" not in rj(TEK_ID)["disa"], g)
    if os.path.isfile(ESKI_MOD):
        rr = dict(rj(TEK_ID)); rr["proje"] = dict(rr["proje"], elle=False)
        bak("tek proje: projeye giden rapor.md önceki sürümün çıktısıyla aynı", oku(os.path.join(hk, "rapor.md")) == E["rapor_md"](rr))
    # iki proje
    y = js(istek("/toplanti-rapor", {"id": IKI_ID, "taslak": TI})); ki = rj(IKI_ID)
    pj = lambda g_, n: (ki[g_][n].get("proje"), ki[g_][n].get("proje_kaynak"))
    bak("iki proje: metinden tahmin (Güney), Claude'un etiketi (model), ayarda olmayan etiket atılır, zayıf madde ana projede",
        pj("kararlar", 0) == (None, None) and pj("kararlar", 1) == ("Güney", "tahmin") and pj("kararlar", 2) == ("Güney", "model") and pj("isler", 1) == (None, None)
        and pj("acik_kalanlar", 0) == ("Güney", "tahmin") and pj("acik_kalanlar", 1) == (None, None), [(g_, x.get("proje"), x.get("proje_kaynak")) for g_ in ("kararlar", "isler", "acik_kalanlar") for x in ki[g_]])
    km = js(istek("/toplantilar/rapor?id=" + IKI_ID))["kart"]["maddeler"]
    bak("kart göstergesi: dağılım ve başka projedeki madde sayısı; /toplanti-rapor dönüşünde de", km == {"ana": "Kuzey", "dagilim": [{"ad": "Kuzey", "n": 4}, {"ad": "Güney", "n": 3}], "diger": 3, "dis": 0}
        and y.get("maddeler") == km, km)
    g = js(istek("/toplantilar/gonder", {"id": IKI_ID}, koken=PANO)); hk, hg = os.path.join(P["kuzey"], "toplantilar", IKI_ID), os.path.join(P["guney"], "toplantilar", IKI_ID)
    bak("gönder: ana projeye tam paket (döküm, ekran dahil)", g.get("ok") and dosyalar(hk) == [".suflor-rapor.json", "dokum.md", "ekranlar/094000-1.png", "rapor.html", "rapor.md"]
        and "Sevkiyat sigortası" in oku(os.path.join(hk, "rapor.md")), (g, dosyalar(hk)))
    md, ht = oku(os.path.join(hg, "rapor.md")), oku(os.path.join(hg, "rapor.html"))
    bak("gönder: ikinci projeye yalnız rapor.md + rapor.html + işaret", dosyalar(hg) == [".suflor-rapor.json", "rapor.html", "rapor.md"]
        and json.load(open(os.path.join(hg, ".suflor-rapor.json"))).get("kapsam") == "madde", dosyalar(hg))
    bak("gönder: ikinci projede kendi 3 maddesi, başlık, tarih, katılımcılar, ana rapor satırı", all(x in md for x in ("Depo sevkiyatı perşembeye kaydı", "Yeni raf düzeni onaylandı",
        "Sevkiyat sigortası kimde?", "Kuzey eşgüdüm", "2026-12-16", "Elif Deneme", "Ana rapor: Kuzey")), md)
    sz = [x for x in ("Uygulama sürümü cuma çıkar", "Sürüm notlarını yaz", "Kargo firmasını ara", "Test cihazı yeter mi?", "ÖZET-İKİ-PROJE", "BÖLÜM-İKİ", "DÖKÜM-SATIRI", "data:image", "ekranlar/", "Sevkiyat tablosu")
          if x in md or x in ht]
    bak("gönder: ikinci projeye öbür projenin maddeleri, özet, bölüm, döküm, ekran gitmez", not sz, sz)
    bak("gönder: dönüş her projenin yolunu ve madde sayısını listeler; rapor.json'da disa.ikincil", g.get("proje") == "Kuzey" and [(x["proje"], x["madde"]) for x in g.get("ikincil") or []] == [("Güney", 3)]
        and g["ikincil"][0]["yol"].endswith(os.path.join("toplantilar", IKI_ID)) and rj(IKI_ID)["disa"]["ikincil"][0]["madde"] == 3
        and js(istek("/toplantilar/rapor?id=" + IKI_ID))["kart"]["disa"]["ikincil"][0]["proje"] == "Güney", g)
    if GORSEL: gorsel()
    # madde ucu
    M = lambda **k: istek("/toplantilar/islem", dict({"id": IKI_ID, "islem": "madde"}, **k), koken=PANO)
    bak("madde ucu: pano kökeni olmadan 403, anahtarsız 401", istek("/toplantilar/islem", {"id": IKI_ID, "islem": "madde", "grup": "kararlar", "i": 0, "proje": "Güney"})[0] == 403
        and istek("/toplantilar/islem", {"id": IKI_ID, "islem": "madde", "grup": "kararlar", "i": 0, "proje": "Güney"}, anahtarli=False, koken=PANO)[0] == 401)
    bak("madde ucu: geçersiz grup, numara, proje ve uymayan metin reddedilir", js(M(grup="sorular", i=0, proje="Güney")).get("ok") is False and js(M(grup="kararlar", i=9, proje="Güney")).get("ok") is False
        and js(M(grup="kararlar", i=0, proje="Yok")).get("ok") is False and js(M(grup="kararlar", i=0, proje="Güney", metin="başka")).get("ok") is False and pj("kararlar", 0) == (None, None))
    m1 = js(M(grup="kararlar", i=0, proje="Güney", metin="Uygulama sürümü cuma çıkar")); m2 = js(M(grup="acik_kalanlar", i=0, proje="Kuzey")); ki = rj(IKI_ID)
    bak("madde ucu: seçim rapor.json'a kalıcı (elle); ana projeye dönen madde ana sayılır", m1.get("ok") and m1.get("proje") == "Güney" and pj("kararlar", 0) == ("Güney", "elle")
        and pj("acik_kalanlar", 0) == ("Kuzey", "elle") and m2["kart"]["maddeler"]["diger"] == 3, (m1, m2))
    y2 = js(istek("/toplanti-rapor", {"id": IKI_ID, "taslak": TI})); ki = rj(IKI_ID)
    bak("yeniden yazılan taslak elle seçimi ezmez", y2.get("ok") and y2.get("bildirildi") is False and pj("kararlar", 0) == ("Güney", "elle") and pj("acik_kalanlar", 0) == ("Kuzey", "elle"))
    g2 = js(istek("/toplantilar/gonder", {"id": IKI_ID}, koken=PANO)); md = oku(os.path.join(hg, "rapor.md"))
    bak("yeniden gönder: ikinci proje seçimi izler (yeni madde girdi, geri alınan çıktı)", g2.get("ok") and "Uygulama sürümü cuma çıkar" in md and "Sevkiyat sigortası" not in md
        and [(x["proje"], x["madde"]) for x in g2["ikincil"]] == [("Güney", 3)], md)
    # güvenlik: ikinci projede bağlantı, yabancı dosya, kök
    for g_, n, p_ in (("isler", 0, "Bağ"), ("isler", 1, "Dolu"), ("kararlar", 1, "Kök")): js(M(grup=g_, i=n, proje=p_))
    g3 = js(istek("/toplantilar/gonder", {"id": IKI_ID}, koken=PANO)); hh = {x["proje"]: x["err"] for x in g3.get("ikincil_hata") or []}
    bak("güvenlik: ikinci projede bağlantı (symlink), yabancı dosyalı hedef ve kök klasör reddedilir; ana ve öbür ikincil gönderim geçerli",
        g3.get("ok") and set(hh) == {"Bağ", "Dolu", "Kök"} and not os.listdir(P["dis"]) and dosyalar(os.path.join(P["dolu"], "toplantilar", IKI_ID)) == ["baskasinin.txt"]
        and [x["proje"] for x in g3["ikincil"]] == ["Güney"] and dosyalar(hk)[1] == "dokum.md", (g3, hh))
    for g_, n in (("isler", 0), ("isler", 1), ("kararlar", 1)): js(M(grup=g_, i=n, proje=""))  # boş: ana projeye döner
    bak("madde ucu: boş proje etiketi kaldırır (ana projeye döner)", all(rj(IKI_ID)[g_][n].get("proje") is None for g_, n in (("isler", 0), ("isler", 1), ("kararlar", 1))))
    # ana proje değişince: eski tam paket klasörü yalnız madde alır, döküm ve ekran kalkar
    js(istek("/toplantilar/islem", {"id": IKI_ID, "islem": "proje", "proje": "Güney"}, koken=PANO)); js(M(grup="isler", i=0, proje="Kuzey"))
    g4 = js(istek("/toplantilar/gonder", {"id": IKI_ID}, koken=PANO))
    bak("ana proje değişti: Güney tam paket, Kuzey'de yalnız kendi maddesi; Kuzey'deki eski döküm ve ekranlar silindi", g4.get("ok") and g4.get("proje") == "Güney"
        and dosyalar(hk) == [".suflor-rapor.json", "rapor.html", "rapor.md"] and "dokum.md" in dosyalar(hg) and "Sürüm notlarını yaz" in oku(os.path.join(hk, "rapor.md"))
        and "Depo sevkiyatı" not in oku(os.path.join(hk, "rapor.md")) and [(x["proje"], x["madde"]) for x in g4["ikincil"]] == [("Kuzey", 2)], (g4, dosyalar(hk)))
    # projelerim dışı: gönderilmiş rapordaki madde dışarı alınır → yeniden gönderimde hiçbir proje dosyasında yok, Suflor raporunda var
    bak("projelerim dışı: önceki gönderimde 'Yeni raf düzeni' ana projede", "Yeni raf düzeni onaylandı" in oku(os.path.join(hg, "rapor.md")))
    d1 = js(M(grup="kararlar", i=2, proje="", dis=True)); d2 = js(M(grup="isler", i=0, proje="", dis=True)); ki = rj(IKI_ID)
    bak("projelerim dışı: uç kalıcı (proje_dis, elle, proje alanı yok), dönüşte dis", d1.get("ok") and d1.get("dis") is True and d1.get("proje") is None
        and ki["kararlar"][2].get("proje_dis") is True and ki["kararlar"][2].get("proje_kaynak") == "elle" and "proje" not in ki["kararlar"][2] and ki["isler"][0].get("proje_dis") is True, (d1, ki["kararlar"][2]))
    km = d2["kart"]["maddeler"]
    bak("projelerim dışı: dağılım (Güney 4 · Kuzey 1 · dışı 2) ve kart göstergesi", km["dagilim"] == [{"ad": "Güney", "n": 4}, {"ad": "Kuzey", "n": 1}, {"ad": None, "dis": True, "n": 2}]
        and km["dis"] == 2 and km["diger"] == 1, km)
    y3 = js(istek("/toplanti-rapor", {"id": IKI_ID, "taslak": dict(TI, kararlar=TI["kararlar"][:2] + [dict(TI["kararlar"][2], proje="Kuzey")])})); ki = rj(IKI_ID)
    bak("projelerim dışı: yeniden yazılan taslak (model başka proje yazsa da) elle seçimi ezmez", y3.get("ok") and ki["kararlar"][2].get("proje_dis") is True and "proje" not in ki["kararlar"][2]
        and ki["isler"][0].get("proje_dis") is True)
    g6 = js(istek("/toplantilar/gonder", {"id": IKI_ID}, koken=PANO)); mg, mk = oku(os.path.join(hg, "rapor.md")) + oku(os.path.join(hg, "rapor.html")), oku(os.path.join(hk, "rapor.md")) + oku(os.path.join(hk, "rapor.html"))
    rs = json.dumps(js(istek("/toplantilar/rapor?id=" + IKI_ID)), ensure_ascii=False)
    bak("projelerim dışı: yeniden gönderimde ana ve ikinci proje dosyasında yok; Suflor raporunda var; döküm tam gidiyor ve dönüşte belirtiliyor",
        g6.get("ok") and g6.get("dis") == 2 and g6.get("dis_dokum") is True and "Yeni raf düzeni" not in mg and "Sürüm notlarını yaz" not in mg and "Yeni raf düzeni" not in mk
        and "Sürüm notlarını yaz" not in mk and "Sevkiyat sigortası" in mk and "Depo sevkiyatı" in mg and "dokum.md" in dosyalar(hg)
        and "Yeni raf düzeni onaylandı" in rs and "Sürüm notlarını yaz" in rs and [(x["proje"], x["madde"]) for x in g6["ikincil"]] == [("Kuzey", 1)], (g6, mk))
    js(M(grup="kararlar", i=2, proje="")); g7 = js(istek("/toplantilar/gonder", {"id": IKI_ID}, koken=PANO))
    bak("projelerim dışı: geri alınan madde ana projeye döner", "Yeni raf düzeni onaylandı" in oku(os.path.join(hg, "rapor.md")) and g7.get("dis") == 1)
    # eski rapor (S353 öncesi biçim): hepsi ana projede
    os.makedirs(os.path.join(canli, "toplantilar", ESKI_ID))
    json.dump({"surum": 1, "tur": "rapor", "id": ESKI_ID, "baslik": "Eski rapor", "proje": {"ad": "Kuzey", "klasor": P["kuzey"], "elle": True}, "ozet": {"cumle": "Eski."},
               "kararlar": [{"metin": "Depo sevkiyatı eski karar"}], "isler": [{"metin": "Eski iş", "kim": "Can Örnek"}], "acik_kalanlar": [], "bolumler": [], "ekranlar": []},
              open(os.path.join(canli, "toplantilar", ESKI_ID, "rapor.json"), "w", encoding="utf-8"), ensure_ascii=False)
    re_ = js(istek("/toplantilar/rapor?id=" + ESKI_ID)); g5 = js(istek("/toplantilar/gonder", {"id": ESKI_ID}, koken=PANO))
    bak("eski rapor: gösterge yok, gönderimde ikincil yok (tahmin eski rapora sonradan uygulanmaz)", re_.get("ok") and re_["kart"]["maddeler"] is None and g5.get("ok") and g5.get("ikincil") == []
        and not os.path.exists(os.path.join(P["guney"], "toplantilar", ESKI_ID)), (re_.get("kart"), g5))
    log = oku(os.path.join(T, "relay.log"))
    bak("günlükte hata yok, proje adı yok", "Traceback" not in log and "Güney" not in log and "RAPOR: projeye gönderildi" in log, [l for l in log.splitlines() if "Traceback" in l or "Güney" in l][:5])
    p8, p10 = oku(os.path.join(KOD, "pano", "js", "08-son-toplanti.js")), oku(os.path.join(KOD, "pano", "js", "10-toplantilar.js"))
    bak("pano kaynağı: kart göstergesi (rpMadde), gönderim metni, maddede seçici (data-rp=madde) ve tazeleme", "function rpMadde(" in p8 and "islem:'madde'" in p8 and "rpGonMetin(ds,pr)" in p10
        and "data-rp=madde" in p10 and "prSec('kararlar',i,x)" in p10 and "prSec('isler',i,x)" in p10 and "prSec('acik_kalanlar',i,x)" in p10 and "select.tpPr" in p10)
finally:
    rp.terminate(); rp.wait(5); shutil.rmtree(T, ignore_errors=True)
print("madde projesi: ✓ hepsi geçti" if not hata else f"madde projesi: ✗ {len(hata)} kaldı")
sys.exit(1 if hata else 0)
