#!/usr/bin/env python3
# Toplantı sesi saklama (12 Aralık): aktarici/toplantilar.py ses_saklama_temizle (60 gün, toplam GB sınırı, kayıt sürerken dokunmama, yalnız ses silinir, günlük),
# aktarici/whisper-hat.py tam kayıt anahtarı toplanti_sesi (kapalıyken kayıt yok, ayar yokken geliştirici açık / beta kapalı, yer toplantilar/<id>/),
# relay.py ayar şeması (toplanti_sesi false, gun 60, gb 15; beta varsayılanı kapalı). Uydurma adlar, geçici klasör; model yüklemez.
#   PYTHONDONTWRITEBYTECODE=1 python3 -B test/ses-saklama.py      (kaldı → çıkış 1)
import datetime, io, json, os, queue, re, shutil, struct, subprocess, sys, tempfile, threading, time, contextlib
sys.dont_write_bytecode = True
KOD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix="suflor-saklama-"); hatalar = []
def kontrol(ad, k, ek=None):
    print(("✓ " if k else "✗ ") + ad + ("" if k or ek is None else f" → {ek}"))
    if not k: hatalar.append(ad)
GUN = 86400
# --- temizlik ---
src = open(os.path.join(KOD, "aktarici", "toplantilar.py"), encoding="utf-8").read()
a = src.index("# Ses saklama (12 Aralık)"); b = src.index("def _tp_saklama_dongu")
AYAR = {}; LOG = []
ns = dict(os=os, re=re, json=json, time=time, AYAR=AYAR, print=lambda *x: LOG.append(" ".join(str(i) for i in x)), TOPLANTILAR_DIR=os.path.join(T, "toplantilar"))
exec(compile(src[a:b], "saklama-blok", "exec"), ns)
temizle = ns["ses_saklama_temizle"]
kontrol("zamanlama: günde bir (86400) ve açılış gecikmesi", "time.sleep(86400)" in src and "time.sleep(120)" in src and "tp_saklama_baslat()" in src)
KOK = ns["TOPLANTILAR_DIR"]; SIMDI = 1_800_000_000.0
def toplanti(ad, gun_once, mb=1, bitis=True, ses=("toplanti.m4a",), ek=True):
    kl = os.path.join(KOK, ad); os.makedirs(kl, exist_ok=True); t_bit = SIMDI - gun_once * GUN
    for f in ses:
        with open(os.path.join(kl, f), "wb") as fh: fh.write(b"\0" * mb * 1024)  # 1 "MB" = 1 KB: küçük sahte dosya, sınır da küçük
        os.utime(os.path.join(kl, f), (t_bit, t_bit))
    j = {"t0": t_bit - 100, "ornek_hizi": 16000, "kanallar": ["ben", "karsi"]}
    if bitis: j.update(sn=100.0, bitis=t_bit)
    if ek:
        json.dump(j, open(os.path.join(kl, "tam.json"), "w")); open(os.path.join(kl, "rapor.json"), "w").write("{}"); open(os.path.join(kl, "zarf.json"), "w").write("{}")
        os.makedirs(os.path.join(kl, "ekranlar"), exist_ok=True); open(os.path.join(kl, "ekranlar", "1.png"), "w").write("x")
    os.utime(kl, (t_bit, t_bit)); return kl
KB = 1024
eski = toplanti("2026-09-01-1000-Eski", 90); sinirda = toplanti("2026-10-20-1000-Sinirda", 59); yeni = toplanti("2026-12-11-1000-Yeni", 1)
n = temizle(gun=60, sinir_bayt=10 ** 9, simdi=SIMDI)
kontrol("60 gün: 90 günlük toplantının sesi silindi, 59 günlük ve yeni kaldı", n == 1 and not os.path.exists(os.path.join(eski, "toplanti.m4a")) and os.path.exists(os.path.join(sinirda, "toplanti.m4a")) and os.path.exists(os.path.join(yeni, "toplanti.m4a")))
kontrol("yalnız ses: tam.json, rapor.json, zarf.json, ekranlar duruyor", all(os.path.exists(os.path.join(eski, f)) for f in ("tam.json", "rapor.json", "zarf.json", "ekranlar/1.png")))
kontrol("günlük: silinen toplantı adı, dosya sayısı ve neden yazıldı", any("2026-09-01-1000-Eski" in l and "günden eski" in l for l in LOG) and not any("Sinirda" in l or "Yeni" in l for l in LOG), LOG)
LOG.clear()
# GB sınırı: 5 toplantı x 4 KB = 20 KB, sınır 10 KB → en eski ikisi (tarih sırasıyla) gider
for k in list(os.listdir(KOK)): shutil.rmtree(os.path.join(KOK, k))
adlar = [f"2026-12-0{i}-1000-Boy{i}" for i in range(1, 6)]
for i, ad in enumerate(adlar): toplanti(ad, 10 - i, mb=4)
n = temizle(gun=60, sinir_bayt=10 * KB, simdi=SIMDI)
kal = [ad for ad in adlar if os.path.exists(os.path.join(KOK, ad, "toplanti.m4a"))]
kontrol("boyut sınırı: en eskiden başlayıp sınırın altına inene dek silindi (kalan en yeni 2)", n == 3 and kal == adlar[3:], kal)
kontrol("boyut: günlükte neden 'toplam sınır'", sum("toplam sınır" in l for l in LOG) == 3, LOG)
kontrol("boyut: silinenlerin raporu duruyor", all(os.path.exists(os.path.join(KOK, ad, "rapor.json")) for ad in adlar))
n2 = temizle(gun=60, sinir_bayt=10 * KB, simdi=SIMDI); kontrol("ikinci çalıştırma bir şey silmez", n2 == 0)
# gigabayt ayarı: AYAR'dan (gün ve gb)
for k in list(os.listdir(KOK)): shutil.rmtree(os.path.join(KOK, k))
toplanti("2026-06-01-1000-Cok-eski", 200); AYAR.update(toplanti_sesi_gun=30, toplanti_sesi_gb=15); toplanti("2026-11-01-1000-Otuz", 41)
n = temizle(simdi=SIMDI); kontrol("ayardan gün sınırı (30): 41 ve 200 günlük silindi", n == 2)
AYAR.clear()
# kayıt sürerken: bitis yok + ses yeni → dokunulmaz (sınır sıfır olsa da)
for k in list(os.listdir(KOK)): shutil.rmtree(os.path.join(KOK, k))
suren = toplanti("2026-12-12-0900-Suren", 0, mb=50, bitis=False, ses=("tam-ben.wav", "tam-karsi.wav")); eskisi = toplanti("2026-08-01-1000-Eski2", 130)
n = temizle(gun=1, sinir_bayt=0, simdi=SIMDI)
kontrol("kayıt sürerken (bitis yok, ses taze) hiçbir şey silinmez; eski olan gider", os.path.exists(os.path.join(suren, "tam-ben.wav")) and os.path.exists(os.path.join(suren, "tam-karsi.wav")) and n == 1 and not os.path.exists(os.path.join(eskisi, "toplanti.m4a")))
bayat = toplanti("2026-11-30-1000-Cokmus", 12, mb=5, bitis=False, ses=("tam-ben.wav",)); n = temizle(gun=1, sinir_bayt=10 ** 9, simdi=SIMDI)
kontrol("bitis hiç yazılmamış ve ses 6 saatten eski (çökmüş kayıt): temizlik kuralına girer", not os.path.exists(os.path.join(bayat, "tam-ben.wav")))
kl = toplanti("2026-12-12-0800-Parcali", 0.01, mb=1, ses=("toplanti.m4a",)); open(os.path.join(kl, "tam-2.json"), "w").write('{"t0": 1}')
n = temizle(gun=0.00001, sinir_bayt=0, simdi=SIMDI); kontrol("tam-2.json bitissiz (ikinci bölüm sürüyor): dokunulmaz", os.path.exists(os.path.join(kl, "toplanti.m4a")))
# ses dışı dosyaya ve klasör kaçışına dokunmaz
for k in list(os.listdir(KOK)): shutil.rmtree(os.path.join(KOK, k))
kl = toplanti("2026-05-01-1000-Not", 200, ses=("toplanti.m4a", "tam-ben.wav", "tam-2-karsi.m4a")); open(os.path.join(kl, "notlar.txt"), "w").write("a"); os.symlink(T, os.path.join(KOK, "baglanti"))
temizle(gun=60, sinir_bayt=10 ** 9, simdi=SIMDI)
kontrol("tüm ses adları (toplanti.m4a, tam-*.wav, tam-N-*.m4a) silinir, notlar.txt ve sembolik bağ kalır", sorted(os.listdir(kl)) == ["ekranlar", "notlar.txt", "rapor.json", "tam.json", "zarf.json"] and os.path.islink(os.path.join(KOK, "baglanti")) and os.path.isdir(T))
kontrol("klasör yokken çökmez", temizle(kok=os.path.join(T, "yok"), simdi=SIMDI) == 0)
# --- tam kayıt anahtarı ---
w = open(os.path.join(KOD, "aktarici", "whisper-hat.py"), encoding="utf-8").read()
a = w.index("# Tam ses kaydı"); b = w.index("# --- Konuşmacı ses izi")
blok = w[a:b].replace("try: _sa_t = threading.Timer(30", "try: None and threading.Timer(30")
AY2 = {}; GEL = [True]; GIZLI = [False]; AKTIF = ["2026-12-12-1000-deneme.md"]
def write(pairs):
    for p, t in pairs:
        with open(p, "a", encoding="utf-8") as f: f.write(t)
BASE = os.path.join(T, "canli"); os.makedirs(BASE)
n2 = dict(os=os, json=json, time=time, datetime=datetime, shutil=shutil, subprocess=subprocess, threading=threading, queue=queue, struct=struct, BASE=BASE, AYAR=AY2, write=write,
          aktif_dosya=lambda: AKTIF[0], _kapi_mikrofon=lambda: "x", gelistirici_mi=lambda: GEL[0], gizli_acik=lambda: GIZLI[0], print=lambda *x: None)
exec(compile(blok, "tam-blok", "exec"), n2)
TM = []; n2["_sa_tmutil"] = lambda y: TM.append(y)  # gerçek tmutil çağrılmaz
pcm = struct.pack("<h", 900) * 16000
def kuyruk(): return n2["_TAM"]["q"].qsize()
GEL[0] = False; n2["_TAM"]["gel"] = (0.0, False); q0 = kuyruk(); n2["tam_besle"]("ben", time.time(), pcm)
kontrol("beta varsayılanı: ayar yok + geliştirici değil → kayıt yok", kuyruk() == q0 and not n2["_tam_acik"]())
GEL[0] = True; n2["_TAM"]["gel"] = (0.0, False)
kontrol("geliştirici varsayılanı: ayar yok → açık", n2["_tam_acik"]())
AY2["toplanti_sesi"] = False; q0 = kuyruk(); n2["tam_besle"]("karsi", time.time(), pcm); time.sleep(0.2)
kontrol("toplanti_sesi kapalı (geliştiricide de): kuyruğa girmez, klasör oluşmaz", kuyruk() == q0 and not os.path.isdir(os.path.join(BASE, "toplantilar")))
AY2["toplanti_sesi"] = True; GEL[0] = False; n2["_TAM"]["gel"] = (0.0, False)
kontrol("beta kullanıcısı açarsa açık", n2["_tam_acik"]())
n2["TAM_BOSTA_SN"] = 1; n2["tam_besle"]("ben", time.time() - 2, pcm)
t = time.time()
while time.time() - t < 10 and not os.path.exists(os.path.join(BASE, "toplantilar", "2026-12-12-1000-deneme", "tam-ben.wav")): time.sleep(0.05)
kontrol("kayıt toplantilar/<id>/ altına, ses-arsivi'ne değil", os.path.exists(os.path.join(BASE, "toplantilar", "2026-12-12-1000-deneme", "tam.json")) and not os.path.exists(os.path.join(BASE, "ses-arsivi")))

t = time.time()
while time.time() - t < 5 and len(TM) < 2: time.sleep(0.05)
kontrol("tmutil dosya bazında: tam-ben.wav ve tam-karsi.wav, klasör yok", sorted(os.path.basename(x) for x in TM) == ["tam-ben.wav", "tam-karsi.wav"], TM)
kontrol("karışım sonrası toplanti.m4a da dışlanır (kodda bağlı)", "_sa_tmutil, args=(h,)" in blok)
GIZLI[0] = True; q0 = kuyruk(); n2["tam_besle"]("ben", time.time(), pcm); kontrol("gizli toplantıda kayıt yok (mevcut kural)", kuyruk() == q0); GIZLI[0] = False
kontrol("kapanışta karışım + wav silme bağlı (tam_karistir → _tam_karistir_sil)", "_tam_karistir_sil" in blok and "tam_karistir(kl)" in blok and "os.remove(os.path.join(kl, f\"tam-{k}.wav\"))" in blok)
# --- ayar şeması ---
r = open(os.path.join(KOD, "relay.py"), encoding="utf-8").read()
kontrol("AYAR_PANO: toplanti_sesi bool varsayılan False, gun 60, gb 15", '"toplanti_sesi": ("bool", False, None)' in r and '"toplanti_sesi_gun": ("sayi", 60,' in r and '"toplanti_sesi_gb": ("sayi", 15,' in r)
kontrol("ayarlar_view: ayar yoksa geliştirici durumu gösterilir", 'if AYAR.get("toplanti_sesi") is None: d["toplanti_sesi"] = bool(gelistirici_mi())' in r)
js = open(os.path.join(KOD, "pano", "pano.html"), encoding="utf-8").read() if False else open(os.path.join(KOD, "pano", "js", "07-gezinti-ayarlar.js"), encoding="utf-8").read()
kontrol("Ayarlar satırı var, beta'da görünür ve {g}/{b} ayardan dolar", "['toplanti_sesi','bool'" in js and "AYG_GORUNUR=new Set(['kart_katmani','rapor_projeleri','rapor_dokum','toplanti_sesi'" in js and "toplanti_sesi_gun" in js)
shutil.rmtree(T, ignore_errors=True)
print("\n" + ("TÜMÜ GEÇTİ" if not hatalar else f"KALDI: {len(hatalar)}")); sys.exit(1 if hatalar else 0)
