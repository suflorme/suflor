# Suflor.me aktarıcı bölümü: Whisper hattı: işçi, ses izi, taslak, yankı. Ayrı modül değildir — relay.py bunu kendi ad alanında, eski yerinde çalıştırır (bolum("whisper-hat")):
# STATE, LOCK, AYAR, write, _t … relay.py'nin; buradaki tanımlar da relay.py'ye aittir. import etme. Python 3.9 uyumlu.
# --- Whisper: yerel konuşma tanıma -------------------------------------------------------------------------------
# 1 Ekim gerçek ses testi (iç test raporu): aynı kayıtta Teams altyazısı Türkçede %25 kelime
# hatası, proje terimlerinde 3/12; Whisper (large-v3-turbo, yerel) %8, 9/12. kullanıcı: Whisper'a geç.
# Akış: eklenti ses parçalarını POST /ses ile gönderir — kanal "ben" (Teams sayfasındaki mikrofon, içerik betiği) ve
# "karsi" (Teams sekmesinin sesi = diğer katılımcılar; popup ile, offscreen belgesi — ya da yerel ses yardımcısı). Aktarıcı her kanalı
# sessizliğe göre konuşma parçalarına böler (enerji tabanlı VAD: ses etkinliği algılama), parçaları Whisper işçisine
# (whisper-isci.py, whisper-venv Python'uyla alt süreç; model bir kez yüklenir) verir, metni ingest() ile normal satır
# olarak yazar (src "whisper"). Konuşmacı: ben kanalı → kullanıcının adı; karsi kanalı → aynı anlarda Teams altyazısında
# görünen ad (altyazı açıksa), tek karşı konuşmacı varsa onun adı, yoksa "Karşı taraf".
# Çift satır olmasın: bir kanal Whisper'a akarken o tarafın altyazı/döküm satırları .md/.jsonl'e değil
# <toplantı>.altyazi.log'a gider (konuşmacı eşleme ve karşılaştırma için). Whisper o kanaldan 90 sn satır üretmezse
# altyazı yeniden yazılır (sessiz kalma/bozulma güvencesi). Ses diske yazılmaz; yalnız metin.
import base64, subprocess, queue, struct, math
try: import audioop  # Python ≤ 3.12 (sistem 3.9)
except ImportError: audioop = None
_UYG = os.path.dirname(os.path.abspath(__file__)); _APP = AYAR["uygulama"]; _ORT = AYAR["ortak"]
if "agir_kilit_al" not in globals():  # 28 Ekim: iki hesap aynı anda ağır model yüklemesin (aktarici/agir-kilit.py)
    _ak = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aktarici", "agir-kilit.py"); exec(compile(open(_ak, encoding="utf-8").read(), _ak, "exec"), globals())
def _ilk(*yollar): return next((y for y in yollar if os.path.exists(y)), yollar[-1])
# önce ortak klasör (ayar ortak; varsayılan /Users/Shared/Suflor), sonra eski yerler (aktarıcının yanı, hesabın App Support'u)
WH_PY = _ilk(os.path.join(_ORT, "whisper-venv", "bin", "python"), os.path.join(_UYG, "whisper-venv", "bin", "python"), os.path.join(_APP, "whisper-venv", "bin", "python"))
WH_ISCI = _ilk(os.path.join(_UYG, "whisper-isci.py"), os.path.join(_APP, "whisper-isci.py"))
WH_MODELLER = _ilk(os.path.join(_ORT, "whisper-modeller"), os.path.join(_UYG, "whisper-modeller"), os.path.join(_APP, "whisper-modeller"))
# Model diskteki anlık görüntüsünden (snapshot) doğrudan açılır: ortak klasör diğer hesap için salt okunur, HF önbelleği
# kilit dosyası yazamaz. Bulunamazsa eskisi gibi depo adı + HF_HOME.
WH_MODEL = next(iter(sorted(glob.glob(os.path.join(WH_MODELLER, "hub", "models--mlx-community--whisper-large-v3-turbo", "snapshots", "*", "weights.safetensors")))), None)
WH_MODEL = os.path.dirname(WH_MODEL) if WH_MODEL else None
# kurulumun yerelde ürettiği 8 bit turbo (aktarici-kur / modeller-kur) varsa o kullanılır — 0,6 GB daha az bellek,
# aynı doğruluk, parça +0,06 sn. Ayar "whisper_model": "turbo" tam modele döndürür.
_WH_Q8 = os.path.join(WH_MODELLER, "hub", "models--suflor--whisper-large-v3-turbo-q8", "snapshots", "yerel")
if AYAR.get("whisper_model") != "turbo" and os.path.exists(os.path.join(_WH_Q8, "weights.safetensors")): WH_MODEL = _WH_Q8
# whisper.cpp + Core ML canlı döngüde (aynı turbo q8, kodlayıcı Neural Engine'de; ~2,3 kat hızlı, doğruluk ve uydurma süzgeci aynı — 20 Ekim kıyası).
# S188 (3 Kasım): Apple Silicon'da varsayılan motor; ayar "whisper_motor" ("cpp" | "mlx") varsa o kazanır. Dosyalar <ortak>/whisper-cpp/ (whisper-server,
# ggml-large-v3-turbo-q8_0.bin, Core ML kodlayıcı; kurulum.py whispercpp_kur indirir); yoksa MLX. Toplu etiketleme ses izi, MLX.
# Geçici MLX yedeği: işçi cpp'yi açamazsa aynı süreçte MLX'e geçer ("cpp": {"sonuc": "yedek", "hata": sınıf}); aktarıcı o gün cpp'yi yeniden denemez
# (<uygulama>/whisper-cpp-yedek.json), her açılış sonucunu canli/whisper-cpp-acilis.jsonl'e yazar (beta verisi sayar). MLX modeli diskte yoksa iner (wh_mlx_indir).
WH_CPP = os.path.join(_ORT, "whisper-cpp")
WH_CPP_DOSYA = ("whisper-server", "ggml-large-v3-turbo-q8_0.bin", "ggml-large-v3-turbo-encoder.mlmodelc")
WH_CPP_YEDEK = os.path.join(_APP, "whisper-cpp-yedek.json"); WH_CPP_ILK = os.path.join(_APP, "whisper-cpp-ilk.json")
def _wh_arm():  # Rosetta altında Python x86_64 görünür; donanım yine Apple Silicon (kurulum.py mac() ile aynı)
    import platform
    if platform.machine() == "arm64": return True
    try: return subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True, timeout=3).stdout.strip() == "1"
    except Exception: return False
WH_ARM = _wh_arm()
def wh_motor():  # istenen motor (açılabilir olup olmadığından bağımsız)
    m = AYAR.get("whisper_motor"); return m if m in ("cpp", "mlx") else ("cpp" if WH_ARM else "mlx")
def wh_cpp_yedek():  # bugün cpp açılamadıysa işaret ({gun, hata}); aynı gün yeniden denenmez — ertesi gün (ya da işaret silinince) yeniden
    try: d = json.load(open(WH_CPP_YEDEK, encoding="utf-8")); return d if d.get("gun") == time.strftime("%Y-%m-%d") else None
    except (OSError, ValueError, AttributeError): return None
def wh_cpp(): return wh_motor() == "cpp" and all(os.path.exists(os.path.join(WH_CPP, f)) for f in WH_CPP_DOSYA) and not wh_cpp_yedek()
def _wh_cpp_parmak():  # Core ML kodlayıcı + sunucu değişince ilk açılış (Neural Engine derlemesi) yeniden sayılır
    try: return "|".join(f"{os.path.getsize(y)}:{int(os.path.getmtime(y))}" for y in (os.path.join(WH_CPP, "whisper-server"), os.path.join(WH_CPP, "ggml-large-v3-turbo-encoder.mlmodelc", "weights", "weight.bin")))
    except OSError: return ""
def wh_cpp_kaydet(c):  # işçinin "cpp" alanı → kayıt, günlük, o günün işareti
    c = c if isinstance(c, dict) else {}; w = STATE["whisper"]
    r = {"at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "sonuc": c.get("sonuc"), "hata": c.get("hata"), "sn": c.get("sn"), "acilis_sn": c.get("acilis_sn")}
    if c.get("sonuc") == "basarili":
        pm = _wh_cpp_parmak()
        try: eski = json.load(open(WH_CPP_ILK, encoding="utf-8")).get("parmak")
        except (OSError, ValueError, AttributeError): eski = None
        if pm and pm != eski:
            r["coreml_ilk"] = True
            try: json.dump({"parmak": pm, "sn": c.get("acilis_sn"), "t": time.time()}, open(WH_CPP_ILK, "w", encoding="utf-8"))
            except OSError: pass
    else:
        try: json.dump({"gun": time.strftime("%Y-%m-%d"), "hata": c.get("hata"), "t": time.time()}, open(WH_CPP_YEDEK, "w", encoding="utf-8"))
        except OSError: pass
        print(f"WHISPER: cpp açılamadı ({c.get('hata')}: {c.get('mesaj') or '?'}) — MLX yedeği (bugün yeniden denenmez)")
    w["cpp"] = {k: v for k, v in r.items() if k != "at" and v is not None}
    try: _log("whisper-cpp-acilis.jsonl", r)
    except Exception: pass
# MLX modeli yalnız yedekte gerekirse indirilir (S188); bu adımda kurulum yine indiriyor (toplu döküm ve konuşmacı etiketlemesi MLX'e muhtaç).
# İnerken durum "indiriliyor": parçalar atlanır, kanallar altyazıyla sürer; inince işçi MLX'le açılır. Ortak klasör yazılamıyorsa (öbür hesap) "yok".
WH_MLX_REV = "a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb"  # kurulum.py WHISPER_REV ile aynı
_WH_INDIR = {"th": None}
def wh_mlx_indir():
    if _WH_INDIR["th"] and _WH_INDIR["th"].is_alive(): return
    w = STATE["whisper"]
    w.update(durum="indiriliyor", hata=_t("whisper.cpp açılamadı; yedek MLX Whisper modeli iniyor (~1,6 GB) — bitene kadar döküm altyazıdan",
                                          "whisper.cpp couldn't start; downloading the fallback MLX Whisper model (~1.6 GB) — captions are used until it finishes"))
    print("WHISPER: MLX modeli diskte yok — yedek için indiriliyor")
    def is_():
        global WH_MODEL
        t = time.time(); neden = ""
        hedef = os.path.join(WH_MODELLER, "hub", "models--mlx-community--whisper-large-v3-turbo", "snapshots", WH_MLX_REV)
        try:
            os.makedirs(WH_MODELLER, exist_ok=True)
            if not os.access(WH_MODELLER, os.W_OK): raise PermissionError("model klasörü yazılamıyor (başka hesabın)")
            kaynak = os.environ.get("SUFLOR_TEST_MLX_KAYNAK")  # test: ağ yerine diskteki bir anlık görüntüden kopya
            if kaynak:
                time.sleep(float(os.environ.get("SUFLOR_TEST_MLX_BEKLE") or 0)); shutil.copytree(kaynak, hedef + ".indir", dirs_exist_ok=True); os.replace(hedef + ".indir", hedef)
            else:
                r = subprocess.run([WH_PY, "-c", "import sys; from huggingface_hub import snapshot_download as s; s('mlx-community/whisper-large-v3-turbo', revision=sys.argv[1])", WH_MLX_REV],
                                   env=dict(os.environ, HF_HOME=WH_MODELLER, HF_HUB_OFFLINE="0", PYTHONDONTWRITEBYTECODE="1"), capture_output=True, text=True, timeout=3600)
                if r.returncode: raise RuntimeError((r.stderr or r.stdout or "").strip().splitlines()[-1][:160] if (r.stderr or r.stdout).strip() else f"çıkış {r.returncode}")
                try: os.makedirs(os.path.join(os.path.dirname(os.path.dirname(hedef)), "refs"), exist_ok=True); open(os.path.join(os.path.dirname(os.path.dirname(hedef)), "refs", "main"), "w").write(WH_MLX_REV)
                except OSError: pass
            if not os.path.exists(os.path.join(hedef, "weights.safetensors")): raise RuntimeError("indirilen modelde ağırlık yok")
            WH_MODEL = hedef
        except Exception as e: neden = f"{e.__class__.__name__}: {str(e)[:160]}"
        if neden:
            w.update(durum="yok", hata=_t(f"Whisper açılamadı: whisper.cpp çalışmadı, MLX modeli inemedi ({neden})", f"Whisper unavailable: whisper.cpp failed, MLX model download failed ({neden})"))
            print(f"WHISPER: MLX modeli inemedi ({neden}) — altyazıyla devam")
        else:
            w.update(durum="kapali", hata=None); print(f"WHISPER: MLX modeli indi ({time.time() - t:.0f} sn) — işçi MLX'le açılacak")
    _WH_INDIR["th"] = threading.Thread(target=is_, daemon=True); _WH_INDIR["th"].start()
WH_SR = 16000; WH_KARE = 320  # 20 ms
# parça üst sınırı 12 → 6 sn. Ölçüm (6 Ekim, 115 sn kesintisiz Türkçe, gerçek zamanlı): kelime → satır ortanca 7,7 → 4,6 sn,
# %90 12,2 → 6,7 sn; WER 12 sn %16,0 · 8 sn %11,9 · 6 sn %15,6–18,1 (aynı ayarda tur farkı kadar — kesim noktasına bağlı gürültü)
WH_SESSIZ_MS = 700; WH_SESSIZ_OKUMA_MS = 450; WH_ON_MS = 300; WH_MAX_SN = 6; WH_MIN_KONUSMA_MS = 400; WH_BOSTA_KAPAT_SN = 600
WH_AKIS_SN = 20; WH_GUVENCE_SN = 90; WH_ATLA_SN = 120; WH_DIP_BLOK = 50  # taban penceresi: 50 blok × 100 ms = 5 sn
# kuyruk birikince aynı kanalın sıradaki parçaları tek çağrıda: işçi süresi parça boyundan bağımsız ~1,2 sn (7 Ekim 18:03 ölçümü:
# <2 sn 1,15 · 4–6 sn 1,24), kuyruk iki dönemde 25–27 parçaya çıkıp gecikme 135 sn'yi buldu. ben kanalı yalnız karşı akmıyorken
# birleşir: yankı süzgeci parçanın tamamını atar, birleşik parçada kullanıcının gerçek sözleri de giderdi.
WH_BIRLES_ESIK = 3; WH_BIRLES_MAX_SN = 18; WH_BIRLES_ARA = b"\x00\x00" * int(WH_SR * 0.25)
STATE["whisper"] = {"durum": "kapali", "model": None, "kuyruk": 0, "satir": 0, "atlanan": 0, "son_sn": None, "gecikme_sn": None,
                    "hata": None, "kanallar": {}, "kanal_son_satir": {}, "kanal_son_parca": {}, "gecikme_max": 0.0, "durgun_max": 0.0,
                    "parca": {}, "eski_atlanan": {}, "birlesen": {}, "yavas": False}  # kanal başına: kuyruğa giren · 120 sn'yi geçip atılan · birleştirilen
W_LOCK = threading.Lock(); WH_Q = queue.Queue(); ALTYAZI_SON = []  # (epoch, konuşmacı) son 10 dk
def wh_one_al(is_):  # bas-konuş işi kuyruğun başına (S24): toplantı sonundan kalan parçalar "evet"i bekletmesin
    with WH_Q.not_empty: WH_Q.queue.appendleft(is_); WH_Q.unfinished_tasks += 1; WH_Q.not_empty.notify()
def wh_bas_sira(is_):  # bas-konuş akış parçası (v0.47.1): kuyruğun başındaki bas-konuş işlerinin ARKASINA — parçalar sırayla (önce gelen önce) dökülür
    with WH_Q.not_empty:
        q = WH_Q.queue; i = 0
        while i < len(q) and q[i].get("bas"): i += 1
        q.insert(i, is_); WH_Q.unfinished_tasks += 1; WH_Q.not_empty.notify()
def _rms(b):
    if audioop: return audioop.rms(b, 2)
    import array; a = array.array("h"); a.frombytes(b); return int((sum(x * x for x in a) / max(1, len(a))) ** 0.5)
# DIL-KILIT-BASLA
# Dil kilidi (12 Kasım): 5 Kasım toplantısında 111 kısa parça "en" işaretliydi ("Evet", "Hıhı", "Tamam"; Whisper kısa seste dili şaşırıyor, işçi de bir önceki
# yanlış kararı 60 sn "kanalın son dili" diye ileri taşıyordu). Kısa parça (≤ DK_KISA_SN) kanalın baskın diliyle çözülür, dil_son'a yazılmaz; uzun parçada
# dil serbest kalır (iki dilli toplantı). Baskın dil = son DK_PENCERE uzun parçadaki dillerin çoğunluğu (≥ DK_EN_AZ karar, DK_OMUR_SN içinde), yoksa ayarlı toplantı dili.
DK_KISA_SN = 2.5; DK_KELIME = 4; DK_PENCERE = 8; DK_EN_AZ = 3; DK_OMUR_SN = 120
KOMSU_ARA_SN = 30.0; KOMSU_ONC_SN = 6.0  # komşu ses: önceki parça en çok 30 sn önce bitmiş olmalı; son 6 sn sesi gider
def dk_kisa(sn, kelime=None): return sn <= DK_KISA_SN or (kelime is not None and kelime <= DK_KELIME)
def dk_not(gecmis, dil, sn, kelime, t):  # yalnız uzun parçadaki karar güvenli sayılır
    if dil in ("tr", "en") and not dk_kisa(sn, kelime): gecmis.append((t, dil)); del gecmis[:-DK_PENCERE]
def dk_baskin(gecmis, ayar_dil, t):
    son = [d for (x, d) in gecmis if t - x <= DK_OMUR_SN]
    if len(son) >= DK_EN_AZ:
        for d in ("tr", "en"):
            if son.count(d) * 2 > len(son): return d
    return ayar_dil if ayar_dil in ("tr", "en") else None
# Kilitli kısa parçada "Evet." çökmesi (12 Kasım ölçümü, 40 parça): Türkçeye kilitlenince gülme/öksürük/anlaşılmayan ses tek sözcüğe ("Evet.") çöküyor. Tek sözcüklük tipik
# çıktı + zayıf konuşma kanıtı (en düşük segment ort. logprob < DK_LP ya da en düşük sözcük olasılığı < DK_KP; whisper.cpp no_speech_prob'u bilgisiz, hep ~0) → metin boş, parça kilit_supheli.
DK_LP = -0.4; DK_KP = 0.3; DK_COKME = {"evet", "tamam", "hı", "hıhı", "hı-hı", "hmm", "mm", "ya", "yani", "peki", "he", "hee"}
def dk_cokme(metin, lp, kp):
    k = [x for x in re.sub(r"[^\w\- ]", " ", (metin or "").lower().replace("i̇", "i")).split() if x]
    if len(k) != 1 or k[0] not in DK_COKME or lp is None or kp is None: return False
    return lp < DK_LP or kp < DK_KP
# DIL-KILIT-BITIS
# YANKI-TANIMA-BASLA
# Ses düzeyinde parça başı yankı tanıma (14 Kasım; tasarım ve ölçüm: planlar/yanki-giderme-arastirma-20261113.md §2(f), §4.2, §7). Hoparlörlü toplantıda karşı
# tarafın sesi ham mikrofona girer; metin süzgeci (_yanki_mi) Whisper iki kanalı farklı yazınca kaçırıyor, çakışan kendi sözü de bütün atıyordu. Ben parçası
# Whisper kuyruğuna girmeden aynı aralıktaki karşı sesle tutarlılık (coherence: iki sesin frekans frekans aynı kaynaktan gelme ölçüsü, 0–1; 200–4000 Hz
# ortalaması, 64 ms Welch çerçeveleri) ölçülür; kayma ±YT_KAYMA_MS içinde ilintiyle aranır (gerçek kayıtta yankı karşı başvurudan 74–88 ms sonra, 10 dk'da ±7 ms).
# Üç bölge: ≥ üst → yankı (Whisper'a gitmez, yankı sayılır); < alt → yankısız (metin süzgeci ve 4 sn bekletme yok); arada → Whisper + yalnız karşı metinde
# sırayla geçen sözcükler çıkar (parça bütün atılmaz). Ölçüm: yalnız yankı medyan 0,67 (0,35–0,77), çift konuşma 0,11–0,65, yankısız 0,00–0,02; 13 Kasım
# gerçek kaydında 12 parçanın 12'si doğru. Ses değişmez, yalnız karar. Karşı ses yoksa/sessizse "yankısız"; tampon eksikse ya da hesap hata verirse None (eski yol).
YT_SR = 16000; YT_PAD_SN = 0.25; YT_KAYMA_MS = 400; YT_UST = 0.5; YT_ALT = 0.1; YT_NPERSEG = 1024
YT_SESSIZ_DB = -50.0  # karşı başvurunun ortalama düzeyi bunun altındaysa karşı sessiz sayılır (dBFS)
YT_KAPSAM = 0.6       # parçanın karşılık aralığında karşı paketlerin en az bu kadarı gelmiş olmalı; yoksa karar verilmez
YT_TAMPON_SN = 30.0   # karşı halka tamponu: son 30 sn (~1 MB)
YT_TOL = 1600         # paket zaman damgası titreşimi (~100 ms) düzeltilmez: tam ses kaydı (_tam_yaz, TAM_TOL) gibi akış örnek sayısıyla bitişik dizilir
class KarsiTampon:
    """Karşı kanalın son YT_TAMPON_SN saniyelik ham sesi (int16, 16 kHz). Paketler duvar saatine bağlanan bir örnek sayacıyla bitişik dizilir: damga beklenenden
    ≤ YT_TOL saparsa titreşim sayılır (yerleşim kaymaz — yoksa paket sınırlarında kopuk/üst üste ses tutarlılığı düşürür); daha ileri → boşluk (sıfır, kapsam dışı);
    daha geri ya da 30 sn'den uzun ara → yeniden bağlanır (kaynak değişti)."""
    def __init__(self, sn=YT_TAMPON_SN, en_cok=600):
        self.sn = sn; self.paket = collections.deque(maxlen=en_cok); self.son = 0.0; self.kilit = threading.Lock(); self.t_ilk = None; self.n = 0
    def ekle(self, t, pcm):
        b = bytes(pcm[:len(pcm) // 2 * 2]) if pcm else b""
        if not b: return
        with self.kilit:
            if self.t_ilk is None or t - self.son > self.sn: self.paket.clear(); self.t_ilk = t; self.n = 0
            d = int(round((t - self.t_ilk) * YT_SR)) - self.n
            if d > YT_TOL: self.n += d
            elif d < -YT_TOL: self.paket.clear(); self.t_ilk = t; self.n = 0
            t0 = self.t_ilk + self.n / YT_SR; self.n += len(b) // 2; t1 = self.t_ilk + self.n / YT_SR
            self.paket.append((t0, t1, b)); self.son = t1
            while self.paket and self.paket[0][1] < self.son - self.sn: self.paket.popleft()
    def al(self, a, b, np):  # [a, b) → (float32 ses, doluluk maskesi)
        n = max(0, int(round((b - a) * YT_SR))); x = np.zeros(n, np.float32); dolu = np.zeros(n, bool)
        with self.kilit: ps = list(self.paket)
        for t0, t1, pcm in ps:
            if t1 <= a or t0 >= b: continue
            i = int(round((t0 - a) * YT_SR)); v = np.frombuffer(pcm, np.int16)
            j0 = max(0, -i); j1 = min(len(v), n - i)
            if j1 > j0: x[i + j0:i + j1] = v[j0:j1].astype(np.float32) / 32768.0; dolu[i + j0:i + j1] = True
        return x, dolu
def yt_tutarlilik(m, r, np, sg=None):  # aynı boyda iki ses → 200–4000 Hz ortalama tutarlılık; sg: scipy.signal varsa (aktarıcının Python'unda yok, numpy yolu aynı hesap)
    if sg is not None: f, C = sg.coherence(m, r, fs=YT_SR, nperseg=YT_NPERSEG)
    else:
        n = YT_NPERSEG; h = n // 2
        if len(m) < n: return 0.0
        k = (len(m) - n) // h + 1; ix = np.arange(n)[None, :] + h * np.arange(k)[:, None]; pen = np.hanning(n + 1)[:-1]  # scipy varsayılanı: periyodik Hann, %50 örtüşme, sabit çıkarma
        X = np.fft.rfft((m[ix] - m[ix].mean(1, keepdims=True)) * pen, axis=1); Y = np.fft.rfft((r[ix] - r[ix].mean(1, keepdims=True)) * pen, axis=1)
        sxx = (np.abs(X) ** 2).mean(0); syy = (np.abs(Y) ** 2).mean(0); sxy = (X * np.conj(Y)).mean(0)
        C = np.abs(sxy) ** 2 / (sxx * syy + 1e-30); f = np.fft.rfftfreq(n, 1.0 / YT_SR)
    bant = (f > 200) & (f < 4000); return float(np.mean(C[bant]))
def yt_db(x, np): return float(10 * np.log10(np.mean(np.square(x, dtype=np.float64)) + 1e-12)) if len(x) else -120.0
def yt_olc(mic, ref_w, M, np, sg=None):
    """mic: ben parçası (float), ref_w: karşı ses [t0 − PAD − M, t1 + PAD + M]. Kayma ilintiyle (FFT), tutarlılık hizalı başvuruyla.
    → (tutarlılık, kayma ms (+: mikrofondaki kopya karşı başvurudan sonra), mikrofon dB, hizalı karşı dB)"""
    pad = int(YT_PAD_SN * YT_SR); m = np.pad(mic, (pad, pad)); n = len(m)
    if len(ref_w) < n + 2 * M: ref_w = np.pad(ref_w, (0, n + 2 * M - len(ref_w)))
    N = 1 << int(math.ceil(math.log2(n + len(ref_w))))
    c = np.fft.irfft(np.fft.rfft(ref_w, N) * np.conj(np.fft.rfft(m, N)), N)[:2 * M + 1]  # c[k] = Σ m[t]·ref_w[t+k]; kayma L = M − k
    k = int(np.argmax(np.abs(c))); r = ref_w[k:k + n]
    return yt_tutarlilik(m, r, np, sg), (M - k) * 1000.0 / YT_SR, yt_db(mic, np), yt_db(r[pad:pad + len(mic)], np)
def yt_bolge(coh, sn, fazla_db, ust=YT_UST, alt=YT_ALT, kisa_ust=None, enerji_db=None):
    # kisa_ust / enerji_db (§7(e) iki ayar) varsayılan kapalı: eldeki ölçümde ikisi de çift konuşmadaki kullanıcı sözünü yankıya iterdi (0 dB çift konuşmada
    # fazla enerji ≈ +3 dB, yankı penceresi −4,8…+5,3; kısa yankı 0,31 ↔ +6 dB çift konuşma 0,11–0,32); ara bölge zaten sözcük süzgecinden geçer.
    if coh >= ust: return "yanki"
    if coh < alt: return "yankisiz"
    if kisa_ust is not None and sn < 1.0 and coh >= kisa_ust: return "yanki"
    if enerji_db is not None and fazla_db is not None and abs(fazla_db) <= enerji_db: return "yanki"
    return "ara"
def yt_tani(pcm, t0, t1, tampon, np, sg=None, ust=YT_UST, alt=YT_ALT, kayma_ms=YT_KAYMA_MS, baglasim_db=None, kisa_ust=None, enerji_db=None):
    """Ben parçası (int16 bayt, duvar saati t0–t1) → {"bolge", "tutarlilik", "kayma_ms", "mik_db", "karsi_db", "fazla_db", "neden"} ya da None (karar yok: eski yol)."""
    if tampon is None or not pcm: return None
    M = int(kayma_ms * YT_SR / 1000); pad_sn = YT_PAD_SN + M / YT_SR
    ref_w, dolu = tampon.al(t0 - pad_sn, t1 + pad_sn, np)
    i0 = int(YT_PAD_SN * YT_SR); i1 = len(ref_w) - int(YT_PAD_SN * YT_SR) - M  # parçanın karşılığı: [t0 − M, t1] (yankı başvurudan sonra gelir)
    if i1 <= i0 or float(dolu[i0:i1].mean()) < YT_KAPSAM: return None
    kdb = yt_db(ref_w[i0:i1], np); sn = t1 - t0
    if kdb < YT_SESSIZ_DB: return {"bolge": "yankisiz", "neden": "karsi_sessiz", "karsi_db": round(kdb, 1)}
    mic = np.frombuffer(pcm[:len(pcm) // 2 * 2], np.int16).astype(np.float32) / 32768.0
    coh, kayma, mdb, rdb = yt_olc(mic, ref_w, M, np, sg)
    fazla = round(mdb - rdb - baglasim_db, 1) if baglasim_db is not None else None
    return {"bolge": yt_bolge(coh, sn, fazla, ust, alt, kisa_ust, enerji_db), "tutarlilik": round(coh, 3), "kayma_ms": round(kayma, 1),
            "mik_db": round(mdb, 1), "karsi_db": round(rdb, 1), **({"fazla_db": fazla} if fazla is not None else {})}
def yt_sozcuk_cikar(metin, karsi):
    """Ara bölge: ben metninden karşı metinde AYNI SIRAYLA geçen sözcük öbeklerini (en az 2 sözcük; tek sözcüklük metinde 1) çıkarır.
    karsi: sadeleştirilmiş sözcük listesi. → kalan metin ('' = anlamlı sözcük kalmadı, tamamı yankı)"""
    import difflib
    ts = (metin or "").split(); ns_ = [re.sub(r"\W+", "", sade(t)) for t in ts]
    sec = [i for i, x in enumerate(ns_) if x]; a = [ns_[i] for i in sec]
    if not a or not karsi: return metin
    sil = set()
    for bl in difflib.SequenceMatcher(None, a, list(karsi), autojunk=False).get_matching_blocks():
        if bl.size >= 2 or (bl.size == 1 and len(a) == 1): sil.update(sec[bl.a:bl.a + bl.size])
    if not sil: return metin
    kal = [t for i, t in enumerate(ts) if i not in sil]
    return " ".join(kal) if any(len(re.sub(r"\W+", "", sade(t))) > 2 for t in kal) else ""
# YANKI-TANIMA-BITIS
class Kanal:
    def __init__(self, ad): self.ad = ad; self.reset(); self.gurultu = 300.0; self.son_bitis = 0.0; self.onceki = ""; self.baslangic = time.time(); self.t_ses = 0.0; self.n_ses = 0; self.ses_t = collections.deque(maxlen=600); self.dipler = collections.deque(maxlen=WH_DIP_BLOK); self.dip_n = 0; self.dip_top = 0.0; self.dip = 0.0; self.sonuclar = collections.deque(maxlen=12)  # t_ses/n_ses: otonom söz sırası (v0.56.0); ses_t: sesli karelerin zamanı (son ~12 sn; otonomun yankı ayrımı, 19 Ekim); sonuclar: son parçaların (geliş, sonuç) — söz sırası sözsüz sesi ayırır (30 Ekim)
    def reset(self): self.parca = bytearray(); self.on = bytearray(); self.konusuyor = False; self.sessiz = 0; self.sesli = 0; self.ust = 0; self.t0 = 0.0; self.rmsler = []
    def besle(self, pcm, t_bas, baslik):
        if t_bas - self.son_bitis > 0.5 and self.konusuyor: self.kes(baslik)  # boşluk (mikrofon kapalıydı / parça kayıp)
        if time.time() - STATE["whisper"]["kanallar"].get(self.ad, 0) > WH_AKIS_SN: self.baslangic = time.time()
        STATE["whisper"]["kanallar"][self.ad] = time.time()
        for i in range(0, len(pcm) - WH_KARE * 2 + 1, WH_KARE * 2):
            kare = bytes(pcm[i:i + WH_KARE * 2]); t = t_bas + i / 2 / WH_SR; r = _rms(kare)
            esik = max(220.0, self.gurultu * 2.8)
            if r > esik: self.t_ses = t + WH_KARE / WH_SR; self.n_ses += 1; self.ses_t.append(t)
            self.taban_izle(r)  # taban konuşurken de izlenir (sürekli gürültü eşiği bir kez geçince kanal konuşuyorda kilitlenmesin; 3 Kasım)
            if not self.konusuyor:
                self.on += kare; self.on = self.on[-int(WH_SR * WH_ON_MS / 1000) * 2:]
                self.ust = self.ust + 1 if r > esik else 0
                if self.ust >= 3:
                    self.konusuyor = True; self.t0 = t - len(self.on) / 2 / WH_SR; self.parca = bytearray(self.on); self.sesli = 3; self.sessiz = 0
                    self.rmsler = [0] * (len(self.on) // (WH_KARE * 2))
            else:
                self.parca += kare; self.rmsler.append(r)
                if r > esik: self.sesli += 1; self.sessiz = 0
                else: self.sessiz += 1
                # 3 Kasım: "Bir dakika" konuşma bitişinden 2,0 sn sonra durdurdu (0,7 sessizlik + ~0,7 gönderim grubu + 0,6 Whisper); okuma sürerken ben kanalı 0,45 sn'de kapanır
                if self.sessiz * 20 >= WH_SESSIZ_OKUMA_MS and (self.sessiz * 20 >= WH_SESSIZ_MS or (self.ad == "ben" and "okuma_suruyor" in globals() and okuma_suruyor())): self.kes(baslik)
                elif len(self.parca) >= WH_MAX_SN * WH_SR * 2: self.bol(baslik)
        self.son_bitis = t_bas + len(pcm) / 2 / WH_SR
    def taban_izle(self, r):
        # aşağı: hızlı (r tabanın altındaysa, konuşurken de); yukarı: yalnız son 5 sn'nin en sessiz 100 ms'sinden (konuşma kareleri tabanı sürüklemez)
        self.dip_n += 1; self.dip_top += r
        if self.dip_n == 5:
            self.dipler.append(self.dip_top / 5); self.dip_n = 0; self.dip_top = 0.0
            if len(self.dipler) >= WH_DIP_BLOK // 2: self.dip = min(self.dipler)
        if r < self.gurultu: self.gurultu = self.gurultu * 0.98 + r * 0.02
        elif self.dip > self.gurultu: self.gurultu += (self.dip - self.gurultu) * 0.02
    def bol(self, baslik):
        # uzun kesintisiz konuşma: son 1,5 sn'nin en sessiz karesinden böl (kelime ortasından kesmemek için), kalan sürer
        son = self.rmsler[-75:]; j = len(self.rmsler) - len(son) + min(range(len(son)), key=son.__getitem__)
        kalan, kalan_r, t_kalan = self.parca[j * WH_KARE * 2:], self.rmsler[j:], self.t0 + j * WH_KARE / WH_SR
        self.parca = self.parca[:j * WH_KARE * 2]; self.sessiz = 0; self.kes(baslik)
        self.konusuyor = True; self.parca = bytearray(kalan); self.rmsler = kalan_r; self.t0 = t_kalan; self.sesli = sum(1 for x in kalan_r if x > 0)
    def kes(self, baslik):
        if self.konusuyor and self.sesli * 20 >= WH_MIN_KONUSMA_MS:
            fazla = max(0, self.sessiz - 10) * WH_KARE * 2  # sondaki sessizliğin 200 ms'i kalsın
            pcm = bytes(self.parca[:len(self.parca) - fazla] if fazla else self.parca)
            is_ = {"id": f"w-{self.ad}-{int(self.t0 * 1000)}", "kanal": self.ad, "t0": self.t0, "t1": self.t0 + len(pcm) / 2 / WH_SR,
                   "pcm": pcm, "baslik": baslik, "kuyruga": time.time()}
            if not (self.ad == "ben" and yt_kuyruga(is_)): WH_Q.put(is_)  # ben parçası karşı ses akarken önce yankı tanımadan geçer (ayrı iş parçacığı)
            STATE["whisper"]["kuyruk"] = WH_Q.qsize(); STATE["whisper"]["kanal_son_parca"][self.ad] = time.time()
            STATE["whisper"]["parca"][self.ad] = STATE["whisper"]["parca"].get(self.ad, 0) + 1
        self.reset()
KANALLAR = {}
def ses_al(p):
    # POST /ses: {"kanal": "ben"|"karsi", "t": ilk örneğin epoch ms'si, "pcm": base64 int16 16 kHz, "meeting": {"title"}}
    w = STATE["whisper"]
    kanal = "ben" if p.get("kanal") in BEN_ESKI else ("karsi" if p.get("kanal") == "karsi" else None)
    try: pcm = base64.b64decode(str(p.get("pcm") or ""), validate=True)
    except Exception: pcm = None
    if not kanal or pcm is None:
        return {"ok": False, "kapali": True, "err": w.get("hata")} if w["durum"] == "yok" else {"ok": False, "err": "kanal" if not kanal else "pcm"}
    # yerel ses yardımcısı karşı sesi veriyorsa eklentinin (popup, sekme sesi) karşı parçaları atılır — çift satır olmasın
    if kanal == "ben":  # masaüstü mikrofonu (v0.30.0): eklenti son 3 sn'de "ben" verdiyse menü uygulamasının parçası atılır — çift satır olmasın
        if p.get("kaynak") != "masaustu": STATE["_ben_eklenti"] = time.time()
        elif time.time() - (STATE.get("_ben_eklenti") or 0) < 3: return {"ok": True, "eklenti": True}
    if kanal == "karsi" and p.get("kaynak") != "yerel":
        y = STATE["yerel_ses"]; y["eklenti_karsi_son"] = simdi = time.time()
        if pcm and max(abs(min(memoryview(pcm[:len(pcm) // 2 * 2]).cast("h"), default=0)), max(memoryview(pcm[:len(pcm) // 2 * 2]).cast("h"), default=0)) > 500:
            if (y.get("eklenti_ilk_sesli") or 0) <= (y.get("sesli_parca_t") or 0): y["eklenti_ilk_sesli"] = simdi  # yardımcının son duyulur sesinden sonraki ilk
            y["eklenti_karsi_ses"] = simdi  # "izin" kuralının kanıtı + devir (yerel_devir)
        # yardımcı son 3 sn'de parça verdiyse eklentinin parçası atılır — yardımcı sessizken değil (v0.238.1: 12 Kasım'da sıfır ses karşı kanalı kapattı)
        if time.time() - (STATE["yerel_ses"].get("son") or 0) < 3 and not yerel_devir(): return {"ok": True, "yerel": True}
    if w["durum"] == "yok":  # Whisper yokken de tam ses kaydı sürer (kayıt Whisper'dan bağımsız); v0.238.1: atılan kaynak kayda da karışmaz
        try: tam_besle(kanal, (p.get("t") or time.time() * 1000) / 1000.0, pcm)
        except Exception: pass
        return {"ok": False, "kapali": True, "err": w.get("hata")}
    if len(pcm) > WH_SR * 2 * 10: return {"ok": False, "err": "parça çok büyük"}
    baslik = toplanti_anahtar()  # Faz B: parçanın toplantısı kaydın kimliği (küme/ad sıfırlama); hangi dosyaya yazılacağı satırın zamanından (toplanti_satir)
    t_sn = (p.get("t") or time.time() * 1000) / 1000.0
    with W_LOCK:
        k = KANALLAR.setdefault(kanal, Kanal(kanal)); k.besle(pcm, t_sn, baslik)
    if kanal == "karsi": yt_karsi_besle(t_sn, pcm)  # yankı tanımanın başvurusu: son 30 sn ham karşı ses
    tam_besle(kanal, t_sn, pcm)  # tam ses kaydı (geliştirici, ses_arsivi açıkken): kuyruğa koyar, ses yolunu yavaşlatmaz
    if "golge_besle" in globals(): golge_besle(kanal, t_sn, pcm)  # gölge kip (ayar golge_tstt): ekrana bir şey girmez, yalnız kayıt
    _isci_baslat()
    return {"ok": True, "durum": w["durum"]}
def whisper_akiyor(kanal):
    # bu kanal şu an Whisper'a akıyor ve işe yarıyor mu (altyazı satırları gölgeye alınsın mı)
    w = STATE["whisper"]; now = time.time()
    if w["durum"] not in ("hazir", "yukleniyor") or now - w["kanallar"].get(kanal, 0) > WH_AKIS_SN: return False
    k = KANALLAR.get(kanal); bas = k.baslangic if k else now
    # Whisper 47 sn tıkanınca "ben"in son satırı 100 sn önceydi, koruma düştü, altyazı satırları döküme sızdı (çift,
    # saatsiz). Son satır yerine son KUYRUĞA GİREN parçaya da bakılır: parça kuyruktaysa Whisper onu yazacak demektir.
    son = max(w["kanal_son_satir"].get(kanal, 0), w["kanal_son_parca"].get(kanal, 0))
    return now - bas < 60 or now - son < WH_GUVENCE_SN
_BELLEK = {"t": 0, "v": None, "en_cok": []}
BELLEK_AD = {"Google Chrome": "Chrome", "Microsoft Teams": "Teams", "Microsoft Edge": "Edge", "claude": "Claude Code", "Claude": ("Claude uygulaması", "Claude app"),
             "com.apple.WebKit.WebContent": ("Safari sekmeleri", "Safari tabs"), "Code Helper": "VS Code"}
def bellek_ad(k):  # ham ad → arayüz dilinde ad (önbellekte ham ad durur; dil sonradan değişebilir)
    if k.startswith("@"): return _t(f"diğer macOS hesabı ({k[1:]})", f"other macOS account ({k[1:]})")
    a = BELLEK_AD.get(k, k); return _t(*a) if isinstance(a, tuple) else a
def bellek_kullananlar(en_cok=3, esik_gb=0.3):
    # bellek az uyarısında neyi kapatacağını söyle — süreçler uygulama paketine (.app) göre
    # toplanır (Chrome'un yardımcı süreçleri tek "Chrome"); diğer macOS hesabının süreçleri tek kalem; sistem (root, _hesaplar) ve
    # Suflor'un kendi süreçleri (aktarıcı, Whisper işçisi, Suflor Ses) dışarıda. RSS paylaşılan belleği iki kez sayabilir: gösterge, ölçüm değil.
    import pwd
    try: ben = pwd.getpwuid(os.getuid()).pw_name
    except Exception: ben = os.environ.get("USER", "")
    kendi = {os.getpid()} | ({_ISCI["p"].pid} if _ISCI.get("p") else set())
    g = {}
    for l in subprocess.run(["ps", "-axo", "pid=,user=,rss=,comm="], capture_output=True, text=True, timeout=5).stdout.splitlines():
        try: pid, u, r, c = l.strip().split(None, 3); pid = int(pid); gb = int(r) / 2 ** 20
        except ValueError: continue
        if u == "root" or u.startswith("_") or pid in kendi: continue
        if u != ben: ad = "@" + u
        else:
            m = re.search(r"/([^/]+)\.app/", c); ad = m.group(1) if m else os.path.basename(c)
            if ad.startswith("Suflor") or "whisper-venv" in c: continue
        g[ad] = g.get(ad, 0) + gb
    return [(a, round(v, 1)) for a, v in sorted(g.items(), key=lambda kv: -kv[1]) if v >= esik_gb][:en_cok]
def bellek_view():
    # boş bellek panoda da uyarı (3 Ekim: saglik ~3,1 GB dedi, uyarı yalnız Claude sohbetinde kaldı). Ölçüm toplanti-claude.py
    # saglik ile aynı (vm_stat: free + inactive + speculative + purgeable), 60 sn'de bir. Modeller yüklenmeden ~2,5 GB gerekir
    # (Whisper ~2,4; v0.13.12: ses izi içinde); yüklendikten sonra yalnız 1,5 GB altı uyarılır (bellek takası, gecikme).
    if time.time() - _BELLEK["t"] > 60:
        _BELLEK["t"] = time.time()
        try:
            vm = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=5).stdout; sayfa = int(re.search(r"page size of (\d+)", vm).group(1))
            _BELLEK["v"] = round(sum(int(re.search(rf"{k}:\s+(\d+)", vm).group(1)) for k in ("Pages free", "Pages inactive", "Pages speculative", "Pages purgeable")) * sayfa / 2 ** 30, 1)
        except Exception: _BELLEK["v"] = None
        try: _BELLEK["en_cok"] = bellek_kullananlar()
        except Exception: _BELLEK["en_cok"] = []
    bos = _BELLEK["v"]
    if bos is None: return {"bos_gb": None, "uyari": ""}
    w = STATE["whisper"]; yuklu = w["durum"] in ("hazir", "yok")
    # gerek sayıları suflor-olcum ölçümünden (4 Ekim): Whisper ~2,4 GB; v0.13.12: ses izi Whisper işçisinde (~0,1 GB)
    gerek = 0 if yuklu else (1.5 if wh_cpp() else 2.0 if WH_MODEL == _WH_Q8 else 2.5)  # q8 ~1,8 GB, tam turbo ~2,4 GB, whisper.cpp ~1,3 GB
    az = bos < 1.5 or (gerek and bos < gerek + 0.5)
    sy = (lambda x: str(x)) if ARAYUZ_DILI == "en" else (lambda x: str(x).replace(".", ","))  # ondalık: en 3.1, tr 3,1
    ec = [(bellek_ad(a), v) for a, v in _BELLEK.get("en_cok") or []]
    adlar = ", ".join(f"{a} ~{sy(v)} GB" for a, v in ec)
    son = (_t(f" — en çok: {adlar}; kullanmadığını kapat", f" — biggest: {adlar}; close what you don't need") if adlar else
           _t(" — kullanmadığın uygulama ve sekmeleri kapat", " — close apps and tabs you aren't using"))
    return {"bos_gb": bos, "en_cok": [{"ad": a, "gb": v} for a, v in ec],
            "uyari": _t(f"Bellek az: ~{sy(bos)} GB boş", f"Low memory: ~{sy(bos)} GB free") + (_t(f" (Whisper ~{sy(round(gerek, 1))} GB ister)", f" (Whisper needs ~{sy(round(gerek, 1))} GB)") if gerek else "") + son if az else ""}
def ben_kod():
    # ben_neden'in dilden bağımsız kodu — pano yalnız hata/sorun'da uyarır (sessizde olmak sorun değil)
    m = STATE.get("mic") or {}
    if not m or time.time() - m.get("t", 0) > 60: return "yok"
    if m.get("hata"): return "hata"
    if not m.get("on"): return "kapali"
    if m.get("sessiz"): return "sessiz"
    # 28 Ekim: ses parçaları akıyorsa mikrofon çalışıyordur, yalnız konuşan yok ("sorun" yanlış alarm verdi); "sorun" = açık ama parça da gelmiyor
    return "akiyor" if time.time() - STATE["whisper"]["kanallar"].get("ben", 0) < WH_AKIS_SN else "sorun"
def ben_neden():
    # ben kanalı ✗ iken neden — eklentinin son nabzındaki mikrofon durumu (sessizlikte de ses akar; ✗ = ses gelmiyor)
    m = STATE.get("mic") or {}
    if not m or time.time() - m.get("t", 0) > 60: return _t("eklentiden mikrofon bilgisi yok", "no microphone info from the extension")
    if m.get("hata"): return _t("mikrofon açılamadı: ", "microphone could not be opened: ") + m["hata"]
    if not m.get("on"): return _t("mikrofon kanalı açılmadı (toplantıda değil ya da Whisper kapalı)", "microphone channel not open (not in a meeting, or Whisper is off)")
    if m.get("sessiz"): return _t("Teams'te mikrofonun kapalı (sessizde)", "your microphone is muted in the meeting")
    if ben_kod() == "akiyor": return _t("mikrofon çalışıyor, konuşan yok", "microphone is working, nobody is speaking")
    return _t("mikrofon açık ama ses gelmiyor", "microphone is on but no audio is coming in")
def whisper_view():
    w = STATE["whisper"]; now = time.time()
    return {"durum": w["durum"], "ben": now - w["kanallar"].get("ben", 0) < WH_AKIS_SN, "ben_neden": ben_neden(), "ben_kod": ben_kod(), "karsi": now - w["kanallar"].get("karsi", 0) < WH_AKIS_SN,
            "kuyruk": WH_Q.qsize(), "satir": w["satir"], "gecikme_sn": w["gecikme_sn"], "hata": w["hata"],
            "atlanan": w.get("atlanan", 0), "son_sn": w.get("son_sn"), "gecikme_max": w.get("gecikme_max"), "durgun_max": w.get("durgun_max"),
            "yavas": bool(w.get("yavas")), "parca": w.get("parca"), "eski_atlanan": w.get("eski_atlanan"), "birlesen": w.get("birlesen"),
            "motor": w.get("motor"), "istenen_motor": wh_motor(), "cpp": w.get("cpp"), **({"istem": w["istem_ozet"]} if w.get("istem_ozet") else {}),  # 4 Kasım: istem özeti {kip, terim, baglam, yasli} (istem kurulduysa)
            "ses_model": STATE["ses_model"]["durum"], "yanki": w.get("yanki", 0), **yanki_toplanti_view(), "yanki_tanima": w.get("yanki_tanima"), "yerel": yerel_ses_durum(), "yerel_akiyor": now - (STATE["yerel_ses"].get("son") or 0) < 5, "kumeler": {k: kume_adi(k) for k in sorted({k for _, _, k in KUME_BEKLEYEN} | set(KUME_AD))}}
# 3 Kasım (gerçek Teams denemesi: kullanıcı "Deniz T" + misafir hesabı "Deniz"): eski kural son altyazı konuşmacılarından ilk adı uyanı döndürüyordu; misafir son
# konuştuysa "ben" o oldu, misafirin soruları kullanıcı sorusu sayıldı (karşı taraf onay kapısı atlandı). Sıra: tam ad (sadeleştirilmiş) → ayardaki adın her sözcüğü
# altyazıdaki adın sözcüklerinin başı ("Deniz T" → "Deniz Txxx"; tek aday) → yalnız ilk ad (tek aday). İki aday kalırsa ayardaki ad. Whisper satırında kanal esastır (ben_satiri).
_BEN_ON = {"n": -1, "son": None, "ad": None}
def ben_adi():
    a = agenda().get("ben")
    if a: return a
    ad = AYAR["ad"]; o = _BEN_ON; son = ALTYAZI_SON[-1] if ALTYAZI_SON else None
    if o["n"] == len(ALTYAZI_SON) and o["son"] is son and o["ad"] == ad: return o["sonuc"]  # önbellek: altyazı listesi değişmediyse
    st = sade(ad).split(); adaylar = {k for _, k in ALTYAZI_SON if k and k != "?"}; r = None
    tam = [k for k in adaylar if sade(k).split() == st]
    bas = [k for k in adaylar if len(st) > 1 and len(sade(k).split()) >= len(st) and all(x.startswith(y) for x, y in zip(sade(k).split(), st))]
    ilk = [k for k in adaylar if st and sade(k).split()[:1] == st[:1]]
    if tam: r = tam[0]
    elif len(bas) == 1: r = bas[0]
    elif not bas and len(ilk) == 1: r = ilk[0]
    o.update(n=len(ALTYAZI_SON), son=son, ad=ad, sonuc=r or ad)
    return r or ad  # hesabın kullanıcı adı (ayar.json "ad")
def ben_satiri(e, kaynak=None):  # → True: satır kullanıcının kendi sözü. Whisper satırında kanal (ben/karşı) esastır, adı değil; altyazı/dökümde ad (ben_adi)
    k = e.get("kanal")
    if k in ("ben", "karsi") or (kaynak == "whisper" and k): return k in BEN_ESKI and (e.get("speaker") or "") != ODA_AD
    return (e.get("speaker") or "") == ben_adi()
# --- Whisper istemi: önem sırası (v0.162.4) -------------------------------------------------------------------------------
# İstem en çok ~215 belirteç (işçide istem_kur kırpar, sığmayanı bütün terim olarak atar: sondakiler). Eski sıra (gündemde geçen sözlük
# adı, kullanıcının eklediği, otomatik) bu toplantının kişilerini hiç koymuyor, asistanın hitap yazımlarını da yalnız ad olarak veriyordu;
# toplantı başı 32–44 terim düşüyor, proje kartı adları (kişi/proje) hep sondaydı. Yeni sıra, kategori etiketleriyle:
#   asistan (görünen ad + ad + en çok 2 hitap yazımı; uzun hitap listesi bozuk yazımları Whisper'a öğretir, belirteç de yer)
#   kişi    (bu toplantının katılımcıları: takvim olayı, masaüstü kişiler paneli, konuşan adları, kullanıcının adı)
#   gündem  (başlık/gündem/hazır kartlarda geçen sözlük adları + başlık/gündemdeki CamelCase/BÜYÜKHARF/rakamlı sözcükler)
#   sık     (sözlük adları: son 3 toplantı dökümünde geçme sayısına göre)   ayar (whisper_terimler + sabitler)
#   sözlük  (kalanı: kullanıcı eklediği önce; önce yanlış biçimi bilinenler — Whisper onları gerçekten yanlış yazdı —, sonra yanlışsızlar)
# Tümü küçük harfli terim girmez (Whisper genel sözcüğü zaten yazar). Büyük/küçük harf ve aksan farkıyla aynı terim bir kez gelir;
# çok sözcüklü bir terimde zaten geçen tek sözcük ayrıca yazılmaz.
_TRSD = str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc")
def _sd(t): return str(t).translate(_TRSD).lower()  # hızlı sadeleştirme (anahtar ve sayım için; sozluk.py sade() sözlük eşlemesi için kalır)
# 4 Kasım (sözlük 4. aşama, ayar istem_secim): kullanım kaydı (canli/sozluk-kullanim.json, sozluk-ogren.py so_kullanim_guncelle) varken "sık" ve "sözlük" yerine
# sözlük terimleri puanla sıralanır (ISTEM_PUAN): bu toplantıda geçti 8 (bir kez geçen terim istemde kalır) · proje dizininde bu toplantının başlık/gündem/kart sözcükleriyle
# aynı parçada 3 · yakınlık 0–2 (bugün 2, istem_yasi_gun gün önce 0) · sıklık 0–2 (log2(1 + toplantı sayısı) / 2) · ≤ 14 gün önce öğrenilen 2 · elle eklenen 1,5 · yanlış biçimi
# bilinen 0,5 (eşitlikte eski sıra). Bağlamlı olanlar "bağlam" kategorisinde ayarın önüne. istem_yasi_gun gündür geçmeyen terim istemden düşer (sözlükte kalır, düzeltme sürer);
# elle eklenen ve yeni öğrenilen yaşlanmaz. Kayıt yoksa (yeni kurulum, beta) ya da ayar kapalıysa (varsayılan, ISTEM_SECIM_VARSAYILAN) eski sıra aynen; kayıt her durumda tutulur.
# Sıra ters çevrilmez (en önemli en sonda): 4 Kasım ölçümünde tersi tekrar döngüsünü artırdı (arşiv: 2 terim kaybı, 3 boş satır).
_ISTEM_ZEL = {"t": 0, "metin": ""}; ISTEM_KAT_ADLARI = ("asistan", "kişi", "gündem", "bağlam", "sık", "ayar", "sözlük")
ISTEM_PUAN = {"canli": 8, "baglam": 3, "yakin": 2, "sik": 2, "yeni": 2, "elle": 1.5, "yanlisli": 0.5}; ISTEM_YASI_GUN = 60; ISTEM_YENI_GUN = 14
def istem_elle(t): k = str(t.get("kaynak") or ""); return k in BEN_ESKI or k.startswith(("sozluk-genisletme", "elle"))  # kullanıcı ya da geliştirme oturumunun elle eklediği
def _istem_gun(s, bugun):  # "YYYY-MM-DD" → bugünden kaç gün önce (okunamazsa None)
    try: return (bugun - datetime.date.fromisoformat(str(s)[:10])).days
    except (TypeError, ValueError): return None
def istem_puan(t, kul):  # → (puan, bağlamlı mı, yaşlı mı) — kul: {terimler, bugun, canli, baglam, yas_gun}
    d = str(t.get("dogru") or ""); k = _sd(d); r = (kul.get("terimler") or {}).get(d) or {}; P = ISTEM_PUAN; bugun = kul["bugun"]
    kay = str(t.get("kaynak") or ""); og = _istem_gun(f"{kay[8:12]}-{kay[12:14]}-{kay[14:16]}", bugun) if kay.startswith("ogrenme-") else None
    yeni = og is not None and og <= ISTEM_YENI_GUN; elle = istem_elle(t); canli = k in (kul.get("canli") or ()); bag = k in (kul.get("baglam") or ())
    g = _istem_gun(r.get("son"), bugun); yas = kul.get("yas_gun") or ISTEM_YASI_GUN
    p = P["canli"] * canli + P["baglam"] * bag + P["yeni"] * yeni + P["elle"] * elle + P["yanlisli"] * any(_sd(y) != k for y in t.get("yanlis") or [])
    if g is not None: p += P["yakin"] * max(0.0, 1 - g / yas) + min(P["sik"], math.log2(1 + (r.get("toplanti_sayisi") or 0)) / 2)
    ref = g if g is not None else _istem_gun(r.get("ilk"), bugun)  # hiç geçmediyse izlemin başladığı gün
    return p, canli or bag, not (elle or yeni or canli or bag) and ref is not None and ref > yas
def _istem_kisi(ad):  # katılımcı satırından yalın ad: parantez/köşeli parantez, e-posta ekleri atılır; en az 2 harf
    ad = re.sub(r"[\(\[][^)\]]*[\)\]]", " ", str(ad or "")); ad = re.sub(r"\S+@\S+", " ", ad); ad = " ".join(ad.replace("|", " ").split()).strip(" ,;-")
    return ad if len(re.sub(r"[^A-Za-zÇĞİÖŞÜçğıöşü]", "", ad)) >= 2 and len(ad) <= 40 else ""
def _istem_olay(ag):  # şu anki toplantının takvim olayı: başlığı gündem başlığıyla aynı olan, yoksa şimdi (−5 dk … bitiş) süren en yeni
    simdi = datetime.datetime.now().astimezone(); ad = _sd(ag.get("title") or "").strip(); en = None
    for e in list(TAKVIM_TAM.values()):
        if e.get("tum_gun") or e.get("reddettin"): continue
        try: b, s_ = _zaman(e["baslangic"]), _zaman(e["bitis"])
        except (KeyError, ValueError): continue
        if not (b - datetime.timedelta(minutes=5) <= simdi <= s_): continue
        if ad and _sd(e.get("baslik") or "").strip() == ad: return e
        if en is None or b > _zaman(en["baslangic"]): en = e
    return en
def _istem_dokumler():  # son 3 toplantı dökümünün sonu (sadeleştirilmiş), 5 dk önbellek: sözlük adlarının son toplantılardaki sıklığı için
    if time.time() - _ISTEM_ZEL["t"] < 300: return _ISTEM_ZEL["metin"]
    _ISTEM_ZEL["t"] = time.time(); m = ""
    try:
        for f in sorted((x for x in glob.glob(os.path.join(BASE, "20*.md")) if os.path.basename(x).count(".") == 1), key=os.path.getmtime)[-3:]:
            with open(f, "rb") as h:
                h.seek(0, 2); n = h.tell(); h.seek(max(0, n - 150000)); m += _sd(h.read().decode("utf-8", "ignore")) + "\n"
    except Exception: pass
    _ISTEM_ZEL["metin"] = m; return m
def _onceki_istem(s):  # isteme giden önceki metin kopyası: binlik ayraçlı sayı ayraçsız ("290.000" → "290000"); döküm satırı değişmez. Whisper "290.000" görünce "%83" yerine "%83.000" gibi sayı uyduruyordu (13:09 toplantısı, 3 Kasım)
    return re.sub(r"(?<![\d.])\d{1,3}(?:\.\d{3})+(?!\d)(?!\.\d)", lambda m: m.group(0).replace(".", ""), s or "")
# 5 Kasım (4 Kasım toplantısı, 21:55–00:33): istem 214 belirteçle dolunca asistan/kişi/gündem/sık 50 terimi yedi, sözlükten 46 terimin hiçbiri girmedi ("sözlük 0/46") — sık
# (son dökümlerde geçen) kategorisi 19 terimle sözlüğün önüne geçiyordu. Adil pay: sözlüğün ilk ISTEM_SOZLUK_TABAN terimi, sık (ya da seçim açıkken bağlam) grubunun ilk
# ISTEM_SIK_ONCE teriminden hemen sonra gelir; sık'ın kalanı sözlüğün arkasına kayar (sondakiler düşer). Hangi terimler: sık/bağlam zaten bu toplantıyla ilgili olanlar (önde kalır),
# taban sözlüğün kendi sırasıyla (kullanıcının eklediği, yanlış biçimi bilinen, sonra kullanım kaydında toplantı sayısı çok olan). istem_secim kapalıyken de geçerli.
# 18 Kasım: sözlük tabanı 6 → 12 ve sık en çok 20 terim (ISTEM_SIK_TAVAN; fazlası ayar/sözlük tabanının arkasına). Canlı toplantıda (~52 terim sığıyor) sık 33, sözlük 6'ya düşüyordu.
# Günlük de düzeltildi: kategori sayıları artık gerçek konuma göre (önceden kategori sırasıyla doldurulduğu varsayılıyordu, pay sonrası "sözlük 0/72" yanlış görünüyordu).
ISTEM_SOZLUK_TABAN = 12; ISTEM_SIK_ONCE = 6; ISTEM_SIK_TAVAN = 20
def _istem_pay(c):  # [(kategori, terim)] → sözlük tabanı öne alınmış liste (saf işlev)
    anc = "sık" if any(k == "sık" for k, _ in c) else "bağlam"; ai = [i for i, (k, _) in enumerate(c) if k == anc]
    si = [i for i, (k, _) in enumerate(c) if k == "sözlük"][:ISTEM_SOZLUK_TABAN]
    if len(ai) <= ISTEM_SIK_ONCE or not si: return c
    ek = set(si); yer = ai[ISTEM_SIK_ONCE - 1] + 1  # sık'ın ilk ISTEM_SIK_ONCE teriminden sonraki konum
    r = [x for i, x in enumerate(c[:yer]) if i not in ek] + [c[i] for i in si] + [x for i, x in enumerate(c[yer:], yer) if i not in ek]
    if anc != "sık": return r
    n = 0; ana, fazla = [], []  # sık tavanı: ISTEM_SIK_TAVAN'dan sonraki sık terimleri listenin sonuna (sığarsa yine girer)
    for x in r:
        if x[0] == "sık":
            n += 1
            if n > ISTEM_SIK_TAVAN: fazla.append(x); continue
        ana.append(x)
    return ana + fazla
def istem_siralama(ter, ag, hz, ks, kisiler, ayar_ek, dokum="", ben="", kul=None, kayit=None):
    # → [(kategori, terim)] önem sırasında (yukarıdaki kural). Saf işlev: dış durum almaz (test/istem-sira.py). ter: sözlük terimleri; ag: gündem sözlüğü;
    # hz: hazır kartlar; ks: kişilikler [{ad, gorunen_ad, hitap}]; kisiler: bu toplantının ad listesi (öncelik sırasıyla); ayar_ek: sabit + ayar terimleri.
    cikti, anahtar, sozcuk = [], set(), set()
    def ekle(kat, t):
        t = str(t or "").strip().replace(",", " "); k = _sd(t).strip()
        if not t or k in anahtar or (" " not in k and k in sozcuk): return False
        anahtar.add(k); cikti.append((kat, t))
        if " " in k: sozcuk.update(k.split())
        return True
    for k in ks:  # asistan: görünen ad, ad, sonra ilk 2 farklı hitap (aynı kökle başlayan yazım sayılmaz)
        for x in (k.get("gorunen_ad"), k.get("ad")): ekle("asistan", x)
    for k in ks:
        n = 0
        for x in k.get("hitap") or []:
            if n >= 2: break
            xs = _sd(x)
            if len(xs) < 3 or any(xs[:4] == a[:4] for a in anahtar): continue
            n += ekle("asistan", x)
    tam = [k for k in kisiler if k]
    for t in tam:  # kişi: ≤ 8 kişide tam ad, kalabalıkta yalnız ilk ad (kısa biçim)
        ek = _istem_kisi(t)
        if ek: ekle("kişi", ek if len(tam) <= 8 else ek.split(" ")[0])
    if ben: ekle("kişi", ben)
    bu = _sd(" ".join([str(ag.get("title") or "")] + [str(x) for x in ag.get("items") or []] + [str(k.get("metin") or "") for k in hz if isinstance(k, dict)]))
    adaylar = [(str(t.get("dogru") or "").strip(), t) for t in ter]
    adaylar = [(d, t) for d, t in adaylar if d and d != d.lower()]  # tümü küçük harf: Whisper zaten yazar
    kullanici = lambda t: t.get("kaynak") in BEN_ESKI
    for d, t in adaylar:
        if _sd(d) in bu: ekle("gündem", d)
    for m in re.findall(r"[A-ZÇĞİÖŞÜ][a-zçğıöşü]+[A-ZÇĞİÖŞÜ]\w*|[A-ZÇĞİÖŞÜ]{2,}\w*|\w*\d\w*[A-Za-zÇĞİÖŞÜçğıöşü]\w*", " ".join([str(ag.get("title") or "")] + [str(x) for x in ag.get("items") or []])):
        if len(m) >= 3 and not re.fullmatch(r"\d+[A-Za-z]{0,2}", m): ekle("gündem", m)
    yanlisli = lambda t: any(_sd(y) != _sd(t.get("dogru") or "") for y in t.get("yanlis") or [])  # yanlış biçimi yalnız harf/aksan farkı olan: Whisper aslında doğru yazıyor
    if kul is not None:  # 4 Kasım: kullanım kaydı var — puanlı seçim ve yaşlandırma (yukarıda); kul["yasli"] = yaşlandığı için dışarıda kalan terim sayısı
        pu = [(istem_puan(t, kul), i, d) for i, (d, t) in enumerate(adaylar)]; pu.sort(key=lambda x: (-x[0][0], not kullanici(adaylar[x[1]][1]), not yanlisli(adaylar[x[1]][1]), x[1]))
        kul["yasli"] = sum(1 for (p, b, y), _, d in pu if y and _sd(d) not in anahtar)
        for (p, b, y), _, d in pu:
            if b: ekle("bağlam", d)
        for d in ayar_ek: ekle("ayar", d)
        for (p, b, y), _, d in pu:
            if not y: ekle("sözlük", d)
        return _istem_pay(cikti)
    sayi = lambda d: dokum.count(_sd(d)) if dokum and len(d) >= 3 else 0
    for _, d, _t in sorted(((sayi(d), d, t) for d, t in adaylar if sayi(d) > 0), key=lambda x: (-x[0], not kullanici(x[2]))): ekle("sık", d)
    for d in ayar_ek: ekle("ayar", d)
    kt = (kayit or {}).get("terimler") or {}  # kullanım kaydı (istem_secim kapalıyken de yalnız eşitlik bozucu): toplantı sayısı çok olan önde
    for d, t in sorted(adaylar, key=lambda x: (not kullanici(x[1]), not yanlisli(x[1]), -((kt.get(x[0]) or {}).get("toplanti_sayisi") or 0))): ekle("sözlük", d)
    return _istem_pay(cikti)
def istem_kat_ozet(dusen, tok=None):  # günlük eki: " · 180 token · kişi 12/12 · asistan 6/6 · …" (düşenler sondan; kategoriler sırayla dolar)
    sq = STATE["whisper"].get("istem_sira") or []; ek = []
    if sq:  # gerçek konum: sığan = baştan len − dusen terim (pay sonrası sıra kategori sırası değildir)
        sg = collections.Counter(sq[:max(0, len(sq) - dusen)]); tp = collections.Counter(sq)
        ek = [f"{k} {sg[k]}/{tp[k]}" for k in ISTEM_KAT_ADLARI if tp.get(k)]
    else:
        kat = STATE["whisper"].get("istem_kat") or []; kalan = sum(n for _, n in kat) - dusen
        for k, n in kat:
            g = max(0, min(n, kalan)); kalan -= g; ek.append(f"{k} {g}/{n}")
    oz = STATE["whisper"].get("istem_ozet") or {}
    return (f" · {tok} token" if tok else "") + "".join(" · " + x for x in ek) + (f" · seçim: bağlam {oz.get('baglam', 0)}, yaşlı {oz.get('yasli', 0)} dışarıda" if oz.get("kip") == "secim" else "")
_KISALTMA = {"mtime": None, "liste": []}
def sozluk_kisaltmalari():
    # R17 (3 Kasım): işçi tamamı büyük harfli Türkçe çıktıyı küçültür ("BÜPÇE KAÇ LİRA?" → "Büpçe kaç lira?") ve yalnız istemde geçen büyük harfli kısaltmaları korur;
    # istem 215 belirteçle sınırlı, sözlüğün çoğu terimi istemde yok → "SKU KAÇ ADET" "Sku kaç adet" olurdu. Sözlüğün doğru biçimlerindeki tamamı büyük harfli sözcükler (≥ 2 harf)
    # istekle ayrıca gider (işçi dosyayı okumaz: BASE'i bilmez, istem yolunu aktarıcı kurar). Dosya değişince yenilenir.
    fp = os.path.join(BASE, "sozluk.json")
    try: m = os.path.getmtime(fp)
    except OSError: _KISALTMA.update(mtime=None, liste=[]); return []
    if m == _KISALTMA["mtime"]: return _KISALTMA["liste"]
    try: ter = json.load(open(fp, encoding="utf-8")).get("terimler", [])
    except Exception: return _KISALTMA["liste"]
    ks = {w.strip(".,:;!?…()\"'") for t in ter for w in str(t.get("dogru") or "").split()}
    _KISALTMA.update(mtime=m, liste=sorted(w for w in ks if len(w) >= 2 and w.isalpha() and w.isupper()))
    return _KISALTMA["liste"]
_ISTEM_KUL = {"mt": None, "kayit": None, "canli": (None, 0, frozenset()), "baglam": (None, frozenset())}
def _istem_kayit():  # canli/sozluk-kullanim.json (dosya değişince yeniden); yok ya da bozuksa None → eski sıra
    fp = os.path.join(BASE, "sozluk-kullanim.json")
    try: m = os.path.getmtime(fp)
    except OSError: _ISTEM_KUL.update(mt=None, kayit=None); return None
    if m != _ISTEM_KUL["mt"]:
        try: k = json.load(open(fp, encoding="utf-8")); k = k if isinstance(k, dict) and isinstance(k.get("terimler"), dict) else None
        except Exception: k = None
        _ISTEM_KUL.update(mt=m, kayit=k)
    return _ISTEM_KUL["kayit"]
def _istem_canli(ter):  # bu toplantıda şimdiye kadar geçen sözlük terimleri (sade): süren toplantının .jsonl metni, 30 sn önbellek (dosya değişmediyse yeniden okunmaz)
    ak = aktif_dosya() if "aktif_dosya" in globals() else None; o = _ISTEM_KUL["canli"]
    if not ak: return frozenset()
    fp = os.path.join(BASE, ak[:-3] + ".jsonl")
    try: m = os.path.getmtime(fp)
    except OSError: return frozenset()
    if o[0] == (ak, m) or (o[0] and o[0][0] == ak and time.time() - o[1] < 30): return o[2]
    try: metin = " " + " ".join(re.findall(r"[0-9a-z]+", _sd(" ".join(str(json.loads(l).get("text") or "") for l in open(fp, encoding="utf-8", errors="replace") if l.startswith("{"))))) + " "
    except Exception: metin = " "
    g = frozenset(_sd(t.get("dogru") or "") for t in ter if (lambda k: k and f" {k} " in metin)(" ".join(re.findall(r"[0-9a-z]+", _sd(t.get("dogru") or "")))))
    _ISTEM_KUL["canli"] = ((ak, m), time.time(), g); return g
def _istem_baglam(ter, ag, hz):  # proje dizininde (dökümler hariç) bu toplantının başlık/gündem/kart sözcükleriyle aynı parçada geçen sözlük terimleri; bağlam değişince bir sorgu (~50 ms)
    soz = sorted({w for w in re.findall(r"[0-9a-z]+", _sd(" ".join([str(ag.get("title") or "")] + [str(x) for x in ag.get("items") or []] + [str(k.get("metin") or "") for k in hz if isinstance(k, dict)])))
                  if len(w) >= 5 and not w.isdigit() and w not in ISTEM_BAGLAM_DISI})[:24]
    a = tuple(soz)
    if _ISTEM_KUL["baglam"][0] == a: return _ISTEM_KUL["baglam"][1]
    g = frozenset()
    if soz and "_so_dizin" in globals():
        c = _so_dizin()
        if c is not None:
            try:
                rows = c.execute("SELECT p.metin FROM ara JOIN parca p ON p.id = ara.rowid JOIN dosya d ON d.yol = p.yol WHERE ara MATCH ? AND coalesce(d.gizli, 0) = 0 AND d.tur NOT IN (?, ?, ?) ORDER BY rank LIMIT 60",
                                 ("n : (" + " OR ".join(f'"{w}"' for w in soz) + ")",) + SO_BELGE_DISI).fetchall()
                metin = " " + " ".join(re.findall(r"[0-9a-z]+", _sd(" ".join(r[0] or "" for r in rows)))) + " "
                g = frozenset(_sd(t.get("dogru") or "") for t in ter if (lambda k: k and f" {k} " in metin)(" ".join(re.findall(r"[0-9a-z]+", _sd(t.get("dogru") or "")))))
            except Exception: pass
            finally: c.close()
    _ISTEM_KUL["baglam"] = (a, g); return g
ISTEM_BAGLAM_DISI = set("toplanti toplantisi gundem deneme durum hafta haftalik gorusme bilgi konusu konular hakkinda genel yeniden guncel guncelleme".split())
def istem_kullanim(ter, ag, hz, kisiler):  # → istem_siralama'nın kul'u ya da None (ayar istem_secim kapalı ya da kayıt yok: eski sıra)
    if not AYAR.get("istem_secim", ISTEM_SECIM_VARSAYILAN): return None
    k = _istem_kayit()
    if k is None: return None
    ki = " " + " ".join(re.findall(r"[0-9a-z]+", _sd(" ".join(str(x) for x in kisiler if x)))) + " "  # katılımcı listesinde geçen sözlük terimi de bağlam
    try: bag = _istem_baglam(ter, ag, hz) | frozenset(_sd(t.get("dogru") or "") for t in ter if (lambda k: k and f" {k} " in ki)(" ".join(re.findall(r"[0-9a-z]+", _sd(t.get("dogru") or "")))))
    except Exception: bag = frozenset()
    try: cn = _istem_canli(ter)
    except Exception: cn = frozenset()
    return {"terimler": k["terimler"], "bugun": datetime.date.today(), "canli": cn, "baglam": bag, "yas_gun": int(AYAR.get("istem_yasi_gun") or ISTEM_YASI_GUN)}
ISTEM_SECIM_VARSAYILAN = False  # 4 Kasım ölçümü: geçmiş dökümde kapsama arttı (ilk geçiş %75 → %85) ama seste terim isabeti artmadı (sentetik 76/81 = 76/81, arşiv 62/62 = 62/62) → ayarla açılır
def istem_metni():
    # Whisper'a önceden verilen terimler (initial_prompt), önem sırasıyla (istem_siralama). Sınır belirteçle işçide (whisper-isci.py istem_kur):
    # Whisper 223 belirteci aşan istemin BAŞINI atıyordu — en önemli terimler düşüyordu (7 Ekim ölçümü: 176 + önceki ~45).
    # Kategori sayıları STATE["whisper"]["istem_kat"] = [(kategori, toplam)] — işçi kaç terimin sığmadığını söyleyince günlükte kategori başına sığan yazılır.
    try: ter = json.load(open(os.path.join(BASE, "sozluk.json"), encoding="utf-8")).get("terimler", [])
    except Exception: ter = []
    try: hz = json.load(open(os.path.join(BASE, "hazir.json"), encoding="utf-8")).get("kartlar", [])
    except Exception: hz = []
    ag = agenda(); kisiler = []
    try:
        ol = _istem_olay(ag); m = STATE.get("masaustu") or {}
        kisiler += list((ol or {}).get("katilimcilar") or [])
        if m.get("toplantida") and time.time() - m.get("t", 0) < 120: kisiler += list(m.get("katilimcilar") or [])
        kisiler += [kume_adi(k) for k in list(KUME_AD)] + [k for _, k in reversed(ALTYAZI_SON[-60:]) if k and k != "?"]
    except Exception: pass
    kul = istem_kullanim(ter, ag, hz, kisiler)
    sira = istem_siralama(ter, ag, hz, kisilikler(), kisiler, ["AWS", "IAM", "MFA", "Google Workspace"] + list(AYAR.get("whisper_terimler") or []), _istem_dokumler(), ben_adi(), kul, _istem_kayit())  # sabitler: alanın sık sistem adları
    sayac = collections.Counter(k for k, _ in sira)
    STATE["whisper"]["istem_kat"] = [(k, sayac[k]) for k in ISTEM_KAT_ADLARI if sayac.get(k)]; STATE["whisper"]["istem_sira"] = [k for k, _ in sira]
    STATE["whisper"]["istem_ozet"] = {"kip": "secim" if kul is not None else "eski", "terim": len(sira), "baglam": sayac.get("bağlam", 0), "yasli": (kul or {}).get("yasli", 0)}
    STATE["whisper"]["istem_kisi"] = [t for k, t in sira if k == "kişi"][:40]  # işçi: istemdeki kişi adı tek başına söylenince istem yankısı sayılmasın
    return (", ".join(t for _, t in sira))[:3000] + "."
_ISCI = {"p": None, "satirlar": None, "kilit": threading.Lock(), "thread": None, "baslik": None, "zs": 0, "yk": 0, "sonraki": 0.0}
# 28 Ekim (mimari plan C / K4): bir parçaya cevap gelmemesi (60 sn) işçiyi ÖLDÜRMEZ — 27 Ekim'de takasta her zaman aşımı işçiyi öldürüp yeniden yükledi,
# yük arttı, zaman aşımları üst üste bindi. Parça bırakılır, işçi yaşar; art arda WH_ZA_N zaman aşımında ya da işçi ölünce yeniden başlatılır ve
# yeniden başlatmalar arasına bekleme konur (ilk hemen/15 sn, sonra 15·2ⁿ, en çok 300 sn); bekleme sürerken gelen parçalar atlanır (kuyruk birikmesin).
WH_CEVAP_SN = 60; WH_ZA_N = 3; WH_GERI_CEKIL_MAX = 300; WH_YUKLE_SN = 180; WH_YUKLE_UZAT_SN = 300
def _isci_geri_cekil(neden, ilk_hemen=False):  # kapat + bir sonraki açılış için bekleme belirle; "sonraki" = en erken açılış zamanı
    n = _ISCI["yk"]; bek = 0 if (ilk_hemen and n == 0) else min(WH_GERI_CEKIL_MAX, 15 * 2 ** n); _ISCI["yk"] = n + 1; _ISCI["sonraki"] = time.time() + bek
    _isci_kapat(neden); print(f"WHISPER: işçi yeniden başlatılacak ({neden})" + (f" — en erken {bek} sn sonra" if bek else ""))
def _isci_zaman_asimi(is_):  # cevap gelmedi: işçi yaşıyorsa yaşat ve bildir; yalnız art arda WH_ZA_N olursa (ya da ölmüşse) yeniden başlat
    w = STATE["whisper"]; pr = _ISCI["p"]; _ISCI["zs"] += 1; yasiyor = bool(pr and pr.poll() is None)
    w["yavas"] = True; w["hata"] = f"yanıt vermiyor ({_ISCI['zs']}/{WH_ZA_N}): parça {WH_CEVAP_SN} sn'de çevrilemedi"
    ek = ""
    if "sistem_anlik" in globals():
        try: sa = sistem_anlik(); ek = f" · boş bellek %{sa.get('bos_yuzde')}, takas {sa.get('takas_mb')} MB, yük {sa.get('yuk')}"
        except Exception: pass
    print(f"WHISPER: parça {WH_CEVAP_SN} sn'de çevrilemedi ({is_.get('kanal')}) — işçi {'yaşıyor, öldürülmedi' if yasiyor else 'kapanmış'} ({_ISCI['zs']}/{WH_ZA_N}){ek}")
    if not yasiyor: _ISCI["zs"] = 0; _isci_geri_cekil("işçi kapanmış")
    elif _ISCI["zs"] >= WH_ZA_N: _ISCI["zs"] = 0; _isci_geri_cekil(f"art arda {WH_ZA_N} zaman aşımı")
def _isci_cevap(kim, sn=None):  # bu isteğin cevabı; öncekinin geç gelen cevabı (id farklı) atlanır. Zaman aşımı → {"zaman_asimi": True}; işçi kapandı → {"hata": "işçi kapandı"}
    son = time.time() + (WH_CEVAP_SN if sn is None else sn)
    while True:
        try: l = _ISCI["satirlar"].get(timeout=max(0.01, son - time.time()))
        except queue.Empty: return {"hata": "zaman_asimi", "zaman_asimi": True}
        if not l: return {"hata": "işçi kapandı"}
        try: j = json.loads(l)
        except ValueError: continue
        if j.get("id") in (kim, None): return j
        if time.time() >= son: return {"hata": "zaman_asimi", "zaman_asimi": True}
def _isci_baslat():
    with _ISCI["kilit"]:
        if _ISCI["thread"] and _ISCI["thread"].is_alive(): return
        _ISCI["thread"] = threading.Thread(target=_isci_dongu, daemon=True); _ISCI["thread"].start()
def _isci_ac():
    w = STATE["whisper"]
    if w["durum"] == "indiriliyor": return False  # yedek MLX modeli iniyor: bitince açılır
    if not WH_MODEL and not wh_cpp() and wh_cpp_yedek() and os.path.exists(WH_PY): wh_mlx_indir(); return False  # bugün cpp açılamamıştı (aktarıcı yeniden açıldı), MLX modeli hâlâ yok
    if not (os.path.exists(WH_PY) and os.path.exists(WH_ISCI)):
        w.update(durum="yok", hata=f"whisper-venv ya da whisper-isci.py yok ({WH_PY})"); print(f"WHISPER: kullanılamıyor — {w['hata']}"); return False
    w.update(durum="yukleniyor", hata=None); t = time.time()
    kilit = agir_kilit_al("whisper", 90, print)  # öteki hesap/model yüklüyorsa en çok 90 sn bekler (toplantıdaki işçi aç kalmasın), sonra kilitsiz yükler
    t = time.time()  # yükleme süresi kilit beklemesini saymaz
    env = dict(os.environ, HF_HOME=WH_MODELLER, HF_HUB_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONUNBUFFERED="1", **({"SUFLOR_WHISPER_MODEL": WH_MODEL} if WH_MODEL else {}),
               **({"SUFLOR_ECAPA": ECAPA} if os.path.exists(ECAPA) else {}), **({"SUFLOR_WHISPER_CPP": WH_CPP} if wh_cpp() else {}))
    try: pr = subprocess.Popen([WH_PY, "-u", WH_ISCI], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", env=env)
    except Exception:
        agir_kilit_birak(kilit); raise
    q = queue.Queue()
    def oku():
        for l in pr.stdout: q.put(l)
        q.put(None)
    threading.Thread(target=oku, daemon=True).start()
    try: ilk = q.get(timeout=WH_YUKLE_SN)
    except queue.Empty:
        ilk = None
        if pr.poll() is None:  # yavaş yükleme (takas): öldürüp baştan yüklemek yükü artırır — işçi yaşıyorsa bir süre daha beklenir
            w["yavas"] = True; print(f"WHISPER: yükleme {WH_YUKLE_SN} sn'yi geçti (yavaş), {WH_YUKLE_UZAT_SN} sn daha bekleniyor")
            try: ilk = q.get(timeout=WH_YUKLE_UZAT_SN)
            except queue.Empty: ilk = None
    agir_kilit_birak(kilit)  # model yüklendi (ya da vazgeçildi): sıradaki yükleme başlayabilir
    try: j = json.loads(ilk) if ilk else {}
    except ValueError: j = {}
    if j.get("cpp"): wh_cpp_kaydet(j["cpp"])  # whisper.cpp denendi: sonuç (başarılı / MLX yedeği) kayda ve günlüğe
    if not j.get("hazir"):
        pr.kill()
        if j.get("mlx_yok"): wh_mlx_indir(); return False  # cpp açılamadı, yedek MLX modeli diskte yok: iner, sonra MLX'le açılır
        w.update(durum="hata", hata=j.get("hata") or "işçi başlamadı"); print(f"WHISPER: {w['hata']}"); return False
    _ISCI.update(p=pr, satirlar=q, baslik=None, zs=0); w.update(yavas=False, durum="hazir", model=j.get("model"), motor=j.get("motor") or "mlx"); kume_sifirla()
    STATE["ses_model"].update(durum="hazir" if j.get("ecapa") else "yok", hata=None if j.get("ecapa") else f"ses izi ağırlıkları yok ({ECAPA})", sn=j.get("sn"))
    sn_ = time.time() - t; yavas = ""
    if sn_ > 15 and "sistem_anlik" in globals():  # v0.131.0 (24 Ekim: 29 sn, olağanı 4–6 sn): yavaş yüklemede bellek durumu — sıkışma mı, ayırmak için
        try: sa = sistem_anlik(); yavas = f" · YAVAŞ: boş bellek %{sa.get('bos_yuzde')}, takas {sa.get('takas_mb')} MB, yük {sa.get('yuk')}"
        except Exception: pass
    print(f"WHISPER: hazır ({j.get('model')}, {sn_:.1f} sn{', ses izi (ECAPA, MLX)' if j.get('ecapa') else ', ses izi yok'}{yavas})")
    return True
def _isci_kapat(neden):
    pr = _ISCI["p"]; _ISCI.update(p=None, satirlar=None)
    if pr:
        try: pr.stdin.close(); pr.wait(timeout=5)
        except Exception: pr.kill()
    if STATE["whisper"]["durum"] == "hazir": STATE["whisper"]["durum"] = "kapali"
    if STATE["ses_model"]["durum"] == "hazir": STATE["ses_model"]["durum"] = "kapali"
    print(f"WHISPER: işçi kapatıldı ({neden})")
def _birlestir(is_):
    # is_ kuyruktan alındı; kuyrukta bekleyen aynı kanal/başlık parçaları (sırayla, toplam ≤ WH_BIRLES_MAX_SN) ona eklenir, diğerleri yerinde kalır
    if is_.get("isinma") or is_.get("bas") or WH_Q.qsize() < WH_BIRLES_ESIK: return is_
    if is_["kanal"] == "ben" and time.time() - STATE["whisper"]["kanallar"].get("karsi", 0) < WH_AKIS_SN: return is_
    ek = []; sure = is_["t1"] - is_["t0"]
    with WH_Q.mutex:
        for x in list(WH_Q.queue):
            if x.get("isinma") or x["kanal"] != is_["kanal"] or x["baslik"] != is_["baslik"]: continue
            if sure + 0.25 + (x["t1"] - x["t0"]) > WH_BIRLES_MAX_SN: break
            WH_Q.queue.remove(x); ek.append(x); sure += 0.25 + (x["t1"] - x["t0"])
    if not ek: return is_
    b = STATE["whisper"]["birlesen"]; b[is_["kanal"]] = b.get(is_["kanal"], 0) + len(ek)
    pcm = bytearray(is_["pcm"])
    for x in ek: pcm += WH_BIRLES_ARA + x["pcm"]
    r = dict(is_, pcm=bytes(pcm), t1=ek[-1]["t1"], birlesik=1 + len(ek))
    if len({x.get("yt_bolge") for x in [is_] + ek}) > 1: r.pop("yt_bolge", None); r.pop("yt", None)  # yankı tanıma bölgeleri farklı: birleşik parça eski yoldan
    return r
# İşçinin her işi (satır bırakmayanlar dahil: boş, uydurma, yankı, eski, hata) canli/whisper-isler.jsonl'e: kuyruk gecikmesinin
# nereden geldiği satır kaydından görünmüyordu (9 Ekim). olcum.py toplanti özetler. Uzun beklemede günlüğe ayrıca bir satır.
WH_UZUN_BEKLEME_SN = 8
def is_kaydet(is_, sonuc, bit, q_n, isci_sn=None, acildi=False, j=None):  # j: işçi yanıtı (coz_n/coz_ms çözüm sayacı, kapi_ms; 5 Aralık)
    al = is_.get("t_al") or bit
    r = {"t": round(bit, 2), "kanal": is_.get("kanal"), "sonuc": sonuc, "parca_sn": round(is_["t1"] - is_["t0"], 2), "q": q_n,
         "bekleme": round(al - is_["kuyruga"], 2), "is_sn": round(bit - al, 2), **({"isci_sn": isci_sn} if isci_sn is not None else {}),
         **({"birlesik": is_["birlesik"]} if is_.get("birlesik") else {}), **({"acildi": True} if acildi else {}),
         **{k: (j or {})[k] for k in ("coz_n", "coz_ms", "kapi_ms") if (j or {}).get(k) is not None}}
    _ISCI["son_is"] = {"kanal": r["kanal"], "sonuc": sonuc, "sure": r["is_sn"], "bit": bit}
    try: _log("whisper-isler.jsonl", r)
    except Exception: pass
def wh_bos_sn():  # → boşta kapanma süresi (sn); 0 = hiç kapanmaz
    if "whisper_bos_dk" in AYAR:
        try: d = float(AYAR["whisper_bos_dk"]); return d * 60 if d > 0 else 0
        except (TypeError, ValueError): pass
    return bos_tut_sn(WH_BOSTA_KAPAT_SN) if "bos_tut_sn" in globals() else WH_BOSTA_KAPAT_SN
def _isci_dongu():
    w = STATE["whisper"]; hata_say = 0; t_bos = time.time()
    while True:
        # v0.251.1 (ses denetimi Ö6): boşta kalma süresi bellek rahatken 10 → 45 dk (kaynak.py bos_tut_sn; ayar whisper_bos_dk yazılıysa o, 0 = hiç kapanmaz);
        # süre her dakika yeniden hesaplanır — bellek daralırsa işçi en geç 1 dk sonra 10 dk kuralına döner
        try: is_ = WH_Q.get(timeout=min(60, WH_BOSTA_KAPAT_SN))
        except queue.Empty:
            if toplanti_var(): t_bos = time.time(); continue  # toplantı içinde uzun sessizlikte (ekran paylaşımı) kapanıp 5 sn yeniden yüklenmesin
            lim = wh_bos_sn()
            if not lim or time.time() - t_bos < lim: continue
            if _ISCI["p"]: _isci_kapat(f"{lim // 60:.0f} dk ses yok, bellek boşaltıldı")
            return
        t_bos = time.time()
        w["kuyruk"] = WH_Q.qsize()
        if "gizli_acik" in globals() and gizli_acik(): continue  # v0.89.1: gizli toplantı — parça işlenmeden atılır, işçi açılmaz
        if is_.get("isinma"):  # toplantıdan önce modeli belleğe al (ilk cümle beklemesin)
            if not _ISCI["p"] or _ISCI["p"].poll() is not None: _isci_ac()
            if "yt_isit" in globals(): yt_isit()  # yankı tanımanın numpy/scipy'si de toplantıdan önce (ilk ben parçası beklemesin)
            continue
        # eşik 45 → 120 sn — altyazı gölgedeyken atlanan parça dökümden tamamen kayboluyordu (6 Ekim: en kötü 45,6 sn)
        if time.time() - is_["kuyruga"] > WH_ATLA_SN:
            w["atlanan"] += 1; w["eski_atlanan"][is_["kanal"]] = w["eski_atlanan"].get(is_["kanal"], 0) + 1
            if not is_.get("bas"): is_kaydet(is_, "eski", time.time(), WH_Q.qsize())
            continue
        q_n = WH_Q.qsize(); is_ = _birlestir(is_)
        is_["t_al"] = time.time(); is_["q_n"] = q_n  # gecikme bileşenleri
        bek = is_["t_al"] - is_["kuyruga"]; o = _ISCI.get("son_is")
        if bek > WH_UZUN_BEKLEME_SN and not is_.get("bas"):  # 9 Ekim: önünde 0–1 iş varken 14–20 sn bekleme — işçi nerede kaldı
            print(f"WHISPER: parça {bek:.1f} sn bekledi ({is_['kanal']}, sırada {q_n})" + (f" · önceki iş {o['kanal']} {o['sonuc']} {o['sure']:.1f} sn, "
                  f"{is_['t_al'] - o['bit']:.1f} sn önce bitti" if o else " · önceki iş yok"))
        acildi = False
        if not _ISCI["p"] or _ISCI["p"].poll() is not None:
            if _ISCI["p"]: _isci_geri_cekil("işçi beklenmedik kapandı", ilk_hemen=True)  # ölmüş işçi: ilk seferde hemen, art arda ölürse bekleme katlanır
            bek = _ISCI["sonraki"] - time.time()
            if bek > 0:  # art arda yeniden başlatma: bekleme sürerken parça atlanır (kuyruk birikmesin, yük artmasın); bas-konuşa cevap verilir
                if is_.get("bas"): threading.Thread(target=is_["geri"], args=("", f"işçi yeniden başlatma beklemesi ({bek:.0f} sn)"), daemon=True).start()
                else: w["atlanan"] += 1; is_kaydet(is_, "bekleme", time.time(), q_n)
                continue
            acildi = True
            if w["durum"] == "indiriliyor":  # yedek MLX modeli iniyor: parça atlanır (altyazı sürer), kuyruk birikmez, bekleme katlanmaz
                if is_.get("bas"): threading.Thread(target=is_["geri"], args=("", "Whisper modeli iniyor"), daemon=True).start()
                else: w["atlanan"] += 1; is_kaydet(is_, "indiriliyor", time.time(), q_n)
                continue
            if not _isci_ac():
                if w["durum"] == "yok": return
                if w["durum"] == "indiriliyor": continue
                hata_say += 1; time.sleep(min(300, 10 * 2 ** (hata_say - 1))); continue
        dil = {"tr": "tr", "en": "en"}.get(agenda().get("dil") or "tr")  # karisik → None: Whisper dili kendisi seçer
        if is_.get("bas"): dil = is_.get("dil") or dil  # bas-konuş: arayüz dili (toplantı dışı, gündem eski olabilir)
        k = KANALLAR.get(is_["kanal"])
        if is_.get("bas"): is_["baslik"] = _ISCI["baslik"]  # bas-konuş parçası küme/ad sıfırlamasın
        if _ISCI["baslik"] != is_["baslik"]:  # yeni toplantı: karşı kanal kümeleri ve adları sıfırlanır (işçi de başlık değişince sıfırlar)
            if _ISCI["baslik"] is not None: kume_sifirla()
            _ISCI["baslik"] = is_["baslik"]
        # "yazayım mı?" sorusuna bas-konuş cevabı istemsiz: whisper.cpp ad/terim listeli istemle kısa "Evet."i "Evit." yazıyordu, ayırıcı tanımıyordu
        # (20 Ekim, test34; istemsiz doğru). Cevap sözcüklerini isteme koymak olmaz: işçi istemde geçen tek sözü "istemi geri okuma" diye atar.
        istem = "" if is_.get("bas") and (SORU.get("aktif") or is_.get("istemsiz")) else istem_metni()  # istemsiz: Konuş araya girmesinin 0,6 sn'lik parçası (sohbet.py _ag_whisper) — ad listesi kısa sesi ada çekmesin
        istek = {"id": is_["id"], "pcm": base64.b64encode(is_["pcm"]).decode(), "dil": dil, "istem": istem, "onceki": _onceki_istem((k.onceki if k else "")[-150:]),
                 "kanal": is_["kanal"], "baslik": is_["baslik"]}
        if is_["kanal"] != "karsi": istek["hitap"] = _hitap_adlari() or ["Suflor", "Suflör", "Süflör"]  # v0.140.0: yalnız asistan adı olan parça istem yankısı sayılmaz
        istek["kisaltma"] = sozluk_kisaltmalari()  # R17: sözlükteki büyük harfli terimler istemde olmasa da "tamamı büyük harf" küçültmesinden korunur (işçi: buyuk_harf_duzelt)
        if istem: istek["kisiler"] = STATE["whisper"].get("istem_kisi") or []  # 1 Kasım: kişi adları istemde; tek başına "Ayşe." konuşma sesiyle gelirse atılmaz
        if not dil: istek.update(diller=["tr", "en"], dil_yedek=getattr(k, "dil_son", None))  # karışık: yalnız tr/en
        elif dil in ("tr", "en"):
            # dil geçişi (v0.29.2, S36): dayatılan dil boş çıkarsa işçi öbür dile bakar (olasılık ≥ %80); kanal son 60 sn'de öbür dilde satır
            # verdiyse önce o dil denenir (karşı taraf İngilizce konuşurken her parça önce Türkçe çözülmesin), boş çıkarsa toplantı diline döner
            istek["dil_algila"] = True; istek["ana_dil"] = dil
            if k and getattr(k, "dil_son", None) in ("tr", "en") and k.dil_son != dil and time.time() - getattr(k, "dil_son_t", 0) < 60: istek["dil"] = k.dil_son
        if not is_.get("bas") and k is not None and AYAR.get("dil_kilit", True) is not False:  # dil kilidi: kısa parça kanalın baskın diliyle (uzun parça serbest)
            sn_ = len(is_["pcm"]) / 32000; bd = dk_baskin(getattr(k, "dil_gecmis", []), dil, time.time())
            if dk_kisa(sn_) and bd:
                istek["dil"] = bd; istek["dil_kilit"] = True; is_["dil_kilit"] = True
                for x_ in ("diller", "dil_yedek", "dil_algila"): istek.pop(x_, None)
                # komşu ses (v0.240.0, S307): karşı kanalın kilitli kısa parçasına aynı kanalın önceki parçasının son 6 sn sesi + metni eklenir (işçi birlikte çözer)
                ko = getattr(k, "komsu", None)
                if is_["kanal"] == "karsi" and ko and AYAR.get("komsu_ses", True) is not False and ko[3] == is_["baslik"] and -1 <= is_["t0"] - ko[0] <= KOMSU_ARA_SN:
                    istek["komsu_pcm"] = base64.b64encode(ko[1]).decode(); istek["komsu_metin"] = ko[2][-300:]
        # kullanıcı kanalında ses izi: oda açıksa ad için, değilse yalnız ses kilidi için ("Claude:" komutu kullanıcının sesi mi; ayar ses_kilidi)
        if is_["kanal"] == "ben" and not is_.get("bas") and (oda_acik() or AYAR.get("ses_kilidi", True) is not False): istek["oda"] = is_["oda"] = True
        if is_.get("bas") and is_.get("oto_dil"): istek["oto_dil"] = True  # v0.101.4: Konuş sorusunun ilk parçası — dil Whisper'dan (yalnız tr/en)
        if is_["kanal"] == "ben" and not is_.get("bas") and kapi_acik():  # gölge kip: profil varsa işçi pencere benzerliklerini de döndürür
            try: kp = kapi_profil_b64()
            except Exception: kp = None
            is_["kapi_istendi"] = True
            if kp: istek["kapi_profil"] = kp; is_["kapi_profil_var"] = True
        if is_.get("iz_iste"): istek["iz_iste"] = True  # sohbet sorusu: ses izi süzgeci (aktarici/sohbet.py sohbet_ses_izi_red)
        try:
            _ISCI["p"].stdin.write(json.dumps(istek) + "\n"); _ISCI["p"].stdin.flush()
            j = _isci_cevap(istek["id"])
        except Exception as e: j = {"hata": f"{e.__class__.__name__}"}
        if j.get("zaman_asimi"): _isci_zaman_asimi(is_)  # işçi öldürülmez (yalnız art arda WH_ZA_N ya da ölmüşse yeniden başlar)
        elif not j.get("hata"):
            _ISCI["zs"] = 0; _ISCI["yk"] = 0
            if w.get("yavas"): w["yavas"] = False; w["hata"] = None if str(w.get("hata") or "").startswith("yanıt vermiyor") else w.get("hata")
        if is_.get("bas"):  # bas-konuş: metin dökümüne değil, soruya (konus_metin)
            if AYAR.get("ses_arsivi"): ses_arsivi_yaz(is_, istek, j, "bas-hata" if j.get("hata") else "bas", " ".join(str(j.get("text") or "").split()))
            if is_.get("iz_iste"): is_["iz"] = j.get("iz")
            if is_.get("oto_dil") and j.get("dil") in ("tr", "en") and "konus_dil_kaydet" in globals(): konus_dil_kaydet(j["dil"], is_.get("akis_nesil"))
            threading.Thread(target=is_["geri"], args=(" ".join(str(j.get("text") or "").split()), j.get("hata")), daemon=True).start()
            if j.get("ses") and not j.get("hata") and "duygu_ses" in globals():  # 9 Kasım: sesli sorunun ses ölçüsü kullanıcının olağanıyla kıyaslanır (aktarici/duygu.py; yalnız sayı, bellekte)
                try: duygu_ses(dict(j["ses"], kelime=len(str(j.get("text") or "").split())))
                except Exception as e: print(f"DUYGU: ses ölçüsü alınamadı ({e.__class__.__name__})")
            if j.get("hata") and not j.get("zaman_asimi"): _isci_geri_cekil("hata", ilk_hemen=True)
            continue
        if j.get("hata"):
            if j.get("zaman_asimi"): is_kaydet(is_, "zaman_asimi", time.time(), q_n, acildi=acildi); continue
            print(f"WHISPER: parça çevrilemedi ({j['hata']})"); w["hata"] = j["hata"]; _isci_geri_cekil("hata", ilk_hemen=True)
            is_kaydet(is_, "hata", time.time(), q_n, acildi=acildi); continue
        hata_say = 0; metin = " ".join(str(j.get("text") or "").split()); is_["t_wh"] = time.time(); is_["isci_sn"] = j.get("sn")
        gec = round(time.time() - is_["t1"], 1)
        w.update(son_sn=j.get("sn"), gecikme_sn=gec, gecikme_max=max(w.get("gecikme_max") or 0, gec)); w["atlanan"] += j.get("atlanan", 0)
        # sığmayan terim sayısı önceki metnin uzunluğuyla her parçada oynuyor: günlüğe yarım saatte bir ya da 10'dan fazla artınca (22 Ekim: toplantıda 50 satır)
        il = w.get("istem_log") or (0, 0)
        if j.get("istem_dusen") and (j["istem_dusen"] > il[1] + 10 or time.time() - il[0] > 1800):
            print(f"WHISPER: istem sınırı — {j['istem_dusen']} terim sığmadı (önem sırasında sondakiler){istem_kat_ozet(j['istem_dusen'], j.get('istem_tok'))}"); w["istem_log"] = (time.time(), j["istem_dusen"])
        w["istem_dusen"] = j.get("istem_dusen", 0)
        w["durgun_max"] = max(w.get("durgun_max") or 0, round(is_["t_wh"] - is_["t_al"], 1))  # tek parçanın en uzun işçi süresi (6 Ekim: 47 sn tıkanma)
        sonuc = "uydurma" if j.get("atlanan") else "bos"
        if metin and is_.get("dil_kilit") and dk_cokme(metin, j.get("lp"), j.get("kp")): is_["kilit_supheli"] = True; print(f"WHISPER: dil kilidi şüphesi ({is_.get('kanal')} kanalı, '{metin}' lp {j.get('lp')} kp {j.get('kp')} süre {round(is_.get('t1', 0) - is_.get('t0', 0), 2)} sn) — yalnız ölçüm, metin korundu")  # 27 Kasım'dan beri yalnız ölçüm: metin silinmez (silme kapalı; 16 Aralık: mesaj "boş bırakıldı" diyordu, beta raporunda gerçek "Evet"ler silinmiş sanıldı — 14 Aralık'ta üç vakanın biri açıkça kullanıcının kendi sözüydü, silme açılmamalı)
        if j.get("atilan"):  # süzgecin attığı metin (v0.32.12): uydurma listesini kendi kayıtlarımızdan büyütmek için; yalnız bu Mac'te, döndürülür
            try: _log("uydurma-adaylari.jsonl", {"t": round(time.time(), 1), "kanal": is_.get("kanal"), "atilan": j["atilan"], "satir": bool(metin)})
            except Exception: pass
        if metin and j.get("dil") in ("tr", "en") and KANALLAR.get(is_["kanal"]) and not is_.get("dil_kilit") and not dk_kisa(len(is_["pcm"]) / 32000, len(metin.split())):
            kn_ = KANALLAR[is_["kanal"]]; kn_.dil_son = j["dil"]; kn_.dil_son_t = time.time()  # kısa/kilitli parça dil belleğini kirletmez
            if not hasattr(kn_, "dil_gecmis"): kn_.dil_gecmis = []
            dk_not(kn_.dil_gecmis, j["dil"], len(is_["pcm"]) / 32000, len(metin.split()), time.time())
        if metin and j.get("sayi_suphe"): print(f"WHISPER: sayı şüphesi ({is_.get('kanal')} kanalı) — satır işaretlendi, atılmadı")
        if metin and j.get("dil_gecis"): print(f"WHISPER: {is_['kanal']} kanalı {j.get('dil')} ({j['dil_gecis']}) — toplantı dili dışında konuşma")
        if metin:
            if j.get("kume_hata"): STATE["ses_model"]["hata"] = j["kume_hata"]
            if j.get("kume"): STATE["ses_model"]["parca"] += 1
            is_["t_ses"] = time.time(); sonuc = whisper_yaz(is_, metin, j.get("ses"), {k: j[k] for k in ("kume", "iz", "bol", "sayi_suphe") if j.get(k)} or None) or "satir"
        if j.get("komsu"): is_["komsu"] = True
        if is_["kanal"] == "karsi" and k is not None: k.komsu = (is_["t1"], bytes(is_["pcm"][-int(KOMSU_ONC_SN * 32000):]), metin, is_["baslik"])  # sonraki kısa parçanın komşusu
        is_kaydet(is_, sonuc, time.time(), q_n, isci_sn=j.get("sn"), acildi=acildi, j=j)
        kapi_kaydet(is_, sonuc, metin, j)
        if KANALLAR.get(is_["kanal"]) is not None: KANALLAR[is_["kanal"]].sonuclar.append((time.time(), sonuc))  # otonom: kanal sözsüz ses mi (kanal_sozsuz)
        if AYAR.get("parca_kaydet"): parca_kaydet(is_, istek, j, sonuc)
        if AYAR.get("ses_arsivi"): ses_arsivi_yaz(is_, istek, j, sonuc, metin)
# Teşhis (v0.29.2, 12 Ekim: İngilizce YouTube denemesinde karşı kanalın 62 parçası "uydurma"; ses saklanmadığı için neden bilinemedi): ayar
# parca_kaydet: true iken her kanalın son PARCA_KAYIT_EN_COK parçası 16 kHz WAV + sonucu (dil, metin, atlanan) canli/teshis-parcalar/'a yazılır.
# Varsayılan kapalı; ses yalnız bu Mac'te kalır, eskiler silinir. Kapatınca klasörü elle sil.
PARCA_KAYIT_EN_COK = 20
def parca_kaydet(is_, istek, j, sonuc):
    try:
        import wave
        kl = os.path.join(BASE, "teshis-parcalar"); os.makedirs(kl, exist_ok=True)
        ad = f"{is_['kanal']}-{datetime.datetime.now().strftime('%H%M%S')}-{str(is_.get('id'))[-6:]}"
        with wave.open(os.path.join(kl, ad + ".wav"), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(is_["pcm"])
        write([(os.path.join(kl, "sonuclar.jsonl"), json.dumps({"dosya": ad + ".wav", "sonuc": sonuc, "dil_istek": istek.get("dil"), "dil": j.get("dil"),
                "atlanan": j.get("atlanan"), "metin": j.get("text"), "sn": round(len(is_["pcm"]) / 32000, 2)}, ensure_ascii=False) + "\n")])
        es = sorted(f for f in os.listdir(kl) if f.startswith(is_["kanal"] + "-") and f.endswith(".wav"))
        for f in es[:-PARCA_KAYIT_EN_COK]: os.remove(os.path.join(kl, f))
    except Exception as e: print(f"TEŞHİS: parça yazılamadı ({e.__class__.__name__})")
# 12 Aralık: tam kayıt artık ayar toplanti_sesi'ne bağlı (ses arşivinden bağımsız; yoksa geliştiricide açık, beta'da kapalı) ve dosyalar canli/toplantilar/<toplantı>/ altına yazılır;
# kapanışta iki kanal tek stereo toplanti.m4a'ya karışır (aktarici/toplantilar.py tam_karistir), başarılıysa kanal wav'ları silinir (stereo sol = ben, sağ = karşı; zarf.json karışımla
# birlikte çıkar, yeniden karışım gerekmez). Saklama: toplanti_sesi_gun (60) ve toplanti_sesi_gb (15), günlük temizlik toplantilar.py ses_saklama_temizle. Eski ses-arsivi/ klasörleri göç etmez.
# (Aşağıdaki eski açıklama: ses_arsivi koşulu ve klasör yeri için geçerli değil.)
# Tam ses kaydı (6 Kasım): ses arşivi açıkken (ayar ses_arsivi) YALNIZ geliştiricinin kurulumunda (gelistirici_mi) ve ayar ses_arsivi_tam kapatılmamışken aktarıcıya giren HAM ses
# (ben = mikrofon, karsi = karşı taraf/yerel ses yardımcısı; sessizlik ve Whisper'ın kesmediği yerler dahil) toplantı klasörüne tam-ben.wav / tam-karsi.wav olarak kesintisiz yazılır:
# ses gelmeyen aralıklar sıfırla dolar, iki dosya duvar saatiyle hizalıdır (tam.json: t0 epoch, ornek_hizi, kanallar). Toplantı sonunda (klasör değişir ya da 60 sn ses gelmez)
# dosyalar kapanır; ayar ses_arsivi_tam_m4a kapatılmadıkça tam-<kanal>.m4a'ya (AAC 32 kb/sn, afconvert) çevrilip wav silinir. Yazma ayrı iş parçacığında (ses yolu yalnız kuyruğa koyar).
# Gizli toplantıda kayıt yok; toplantı dışında (toplanti-disi-*) kayıt yok. ÇIKMAZ: ses arşivi kuralı aynen — teşhis/beta paketi, geri bildirim, arşiv araması, ağ bu dosyalara bakmaz; temizlik klasörle birlikte.
TAM_SR = 16000; TAM_BOSTA_SN = 60; TAM_TOL = 1600  # 100 ms'den küçük kayma düzeltilmez (zaman damgası titreşimi)
_TAM = {"q": queue.Queue(maxsize=4000), "th": None, "gel": (0.0, False), "uyari": False}
def _tam_kok(): return os.path.join(BASE, "toplantilar")
def _tam_acik():
    a = AYAR.get("toplanti_sesi")
    if a is not None: return bool(a)  # açıkça ayarlandıysa gelistirici ya da beta fark etmez
    now = time.time()
    if now - _TAM["gel"][0] > 60:
        try: g = bool(gelistirici_mi())
        except Exception: g = False
        _TAM["gel"] = (now, g)
    return _TAM["gel"][1]
def tam_besle(kanal, t_sn, pcm):  # ses_al'dan: yalnız denetim + kuyruğa koyma (yazma iş parçacığında)
    try:
        if not pcm or kanal not in ("ben", "karsi") or not _tam_acik() or gizli_acik(): return
        kl = ses_arsivi_klasor()
        if os.path.basename(kl).startswith("toplanti-disi-"): return
        kl = os.path.join(_tam_kok(), os.path.basename(kl))
        try: _TAM["q"].put_nowait((kl, kanal, float(t_sn), bytes(pcm)))
        except queue.Full:
            if not _TAM["uyari"]: _TAM["uyari"] = True; print("TAM SES: yazma kuyruğu doldu, parçalar atılıyor")
        if not _TAM["th"] or not _TAM["th"].is_alive(): _TAM["th"] = threading.Thread(target=_tam_dongu, daemon=True, name="tam-ses"); _TAM["th"].start()
    except Exception: pass
def _tam_baslik_bytes(n): d = n * 2; return struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", 36 + d, b"WAVE", b"fmt ", 16, 1, 1, TAM_SR, TAM_SR * 2, 2, 16, b"data", d)
def _tam_baslik(s):
    s["hdr"] = time.time()
    for c in s["k"].values():
        c["f"].flush(); c["f"].seek(0); c["f"].write(_tam_baslik_bytes(c["n"])); c["f"].flush(); c["f"].seek(0, 2)
def _tam_ac(kl, t):
    os.makedirs(kl, exist_ok=True)
    var = lambda ad: os.path.exists(os.path.join(kl, ad))  # var olan dosyanın üzerine asla yazılmaz: yeniden açılan klasörde bölüm numaralanır (tam-2-ben.wav, tam-2.json …)
    n = 1
    while any(var(f"{o}-{k}.{u}") for o in [("tam" if n == 1 else f"tam-{n}")] for k in ("ben", "karsi") for u in ("wav", "m4a")) or var(("tam" if n == 1 else f"tam-{n}") + ".json"): n += 1
    on = "tam" if n == 1 else f"tam-{n}"
    s = {"kl": kl, "t0": t, "k": {}, "son": time.time(), "hdr": time.time(), "hata": False, "on": on}
    for ad in ("ben", "karsi"):
        f = open(os.path.join(kl, f"{on}-{ad}.wav"), "xb"); f.write(_tam_baslik_bytes(0)); s["k"][ad] = {"f": f, "n": 0}
        threading.Thread(target=_sa_tmutil, args=(f.name,), daemon=True).start()  # kanal dosyası Time Machine'e girmesin (dosya bazında; klasörde rapor/döküm yedeğe girer; tmutil yavaş olabilir)
    with open(os.path.join(kl, on + ".json"), "x", encoding="utf-8") as f: json.dump({"t0": round(t, 3), "ornek_hizi": TAM_SR, "kanallar": ["ben", "karsi"]}, f)
    return s
def _tam_sifir(c, n):  # n örnek sıfır
    while n > 0:
        m = min(n, 1 << 18); c["f"].write(b"\x00" * (m * 2)); c["n"] += m; n -= m
def _tam_yaz(s, kanal, t, pcm):
    c = s["k"][kanal]; pcm = pcm[:len(pcm) // 2 * 2]; d = int(round((t - s["t0"]) * TAM_SR)) - c["n"]
    if d > TAM_TOL: _tam_sifir(c, d)
    elif d < -TAM_TOL: pcm = pcm[min(-d, len(pcm) // 2) * 2:]
    c["f"].write(pcm); c["n"] += len(pcm) // 2; s["son"] = time.time()
def _tam_kapat(s, donustur=True):
    try:
        m = max(c["n"] for c in s["k"].values())
        for c in s["k"].values(): _tam_sifir(c, m - c["n"])
        _tam_baslik(s)
        for c in s["k"].values(): c["f"].close()
        j = os.path.join(s["kl"], s["on"] + ".json")
        with open(j, "w", encoding="utf-8") as f: json.dump({"t0": round(s["t0"], 3), "ornek_hizi": TAM_SR, "kanallar": ["ben", "karsi"], "sn": round(m / TAM_SR, 2), "bitis": round(s["t0"] + m / TAM_SR, 2)}, f)
        if donustur and s["on"] == "tam" and "tam_karistir" in globals(): threading.Thread(target=_tam_karistir_sil, args=(s["kl"],), daemon=True, name="tam-karistir").start()
        elif donustur and AYAR.get("ses_arsivi_tam_m4a") is not False: threading.Thread(target=_tam_m4a, args=(s["kl"], s["on"]), daemon=True, name="tam-m4a").start()
    except Exception as e: print(f"TAM SES: kapatılamadı ({e.__class__.__name__})")
def _tam_karistir_sil(kl):  # ilk bölüm: stereo toplanti.m4a üretilirse kanal wav'ları silinir (m4a yoksa/başarısızsa wav kalır; temizlik süresi gelince gider)
    try:
        h = tam_karistir(kl)
        if h and os.path.isfile(h) and os.path.getsize(h) > 0:
            threading.Thread(target=_sa_tmutil, args=(h,), daemon=True).start()
            for k in ("ben", "karsi"):
                try: os.remove(os.path.join(kl, f"tam-{k}.wav"))
                except OSError: pass
    except Exception as e: print(f"TAM SES: karıştırılamadı ({e.__class__.__name__}) — wav kaldı")
def _tam_m4a(kl, on="tam"):  # yalnız bu bölümün dosyaları
    for ad in ("ben", "karsi"):
        w = os.path.join(kl, f"{on}-{ad}.wav"); m = os.path.join(kl, f"{on}-{ad}.m4a")
        try:
            r = subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "32000", w, m], capture_output=True, timeout=1800)
            if r.returncode == 0 and os.path.getsize(m) > 0: os.remove(w)
            else: print(f"TAM SES: m4a çevrilemedi ({ad}, çıkış {r.returncode}) — wav kaldı")
        except Exception as e: print(f"TAM SES: m4a çevrilemedi ({ad}, {e.__class__.__name__}) — wav kaldı")
def _tam_dongu():
    s = None; bos = 0
    while True:
        try: oge = _TAM["q"].get(timeout=5)
        except queue.Empty: oge = None
        try:
            if oge is None:
                if s and time.time() - s["son"] > TAM_BOSTA_SN: _tam_kapat(s); s = None
                elif s and time.time() - s["hdr"] > 10: _tam_baslik(s)
                bos = 0 if s else bos + 1
                if not s and bos >= 120: return  # 10 dk boşta iş parçacığı çıkar; yeni ses gelince tam_besle yeniden açar
                continue
            bos = 0; kl, kanal, t, pcm = oge
            if s and s["kl"] != kl: _tam_kapat(s); s = None
            if not s: s = _tam_ac(kl, t)
            if s["hata"]: continue
            _tam_yaz(s, kanal, t, pcm)
            if time.time() - s["hdr"] > 10: _tam_baslik(s)
        except Exception as e:
            if s: s["hata"] = True
            if not _TAM.get("hata_yaz") or time.time() - _TAM["hata_yaz"] > 600:  # disk dolu gibi sürekli hata günlüğü doldurmasın
                _TAM["hata_yaz"] = time.time(); print(f"TAM SES: yazılamadı ({e.__class__.__name__}) — tam kayıt bırakıldı")
# Süreli ses arşivi (2 Kasım): ayar ses_arsivi: true iken Whisper'a giden HER parça (ben, karsi, bas-konuş) sonucuyla canli/ses-arsivi/<toplantı>/ altına
# WAV + parcalar.jsonl olarak yazılır (eşik, mikrofon profili, VAD ve uydurma kurallarını gerçek veriyle ayarlamak için). Varsayılan KAPALI. SES VE METİN MAC'TEN
# ÇIKMAZ: teshis/beta paketi, geri bildirim, toplantı listesi ve kayit_dondur bu klasöre bakmaz. Süre ses_arsivi_gun (14), toplam SES_ARSIVI_GB (5) aşılırsa en eski silinir.
# Eğitim havuzu (S186): ayar ses_arsivi_egitim: true iken atılacak klasör silinmez, canli/egitim-havuzu/ altına TAŞINIR (Kaggle ince ayarı için yerel biriktirme; ağa hiçbir şey gitmez).
# Havuz ses_arsivi_egitim_gb (50) aşılacaksa taşınmaz, klasör silinir (günlüğe bir kez); havuzdakini yalnız insan temizler. Havuz da teşhis/beta/arşiv/kayit_dondur'a girmez.
SES_ARSIVI_GB = 5; _SA = {"son": 0.0, "tm": False, "havuz_uyari": False}
def _sa_kok(): return os.path.join(BASE, "ses-arsivi")
def _sa_havuz(): return os.path.join(BASE, "egitim-havuzu")
def _sa_boy(y):
    t = 0
    for d, _, fs in os.walk(y):
        for f in fs:
            try: t += os.path.getsize(os.path.join(d, f))
            except OSError: pass
    return t
def _sa_havuza_tasi(y, boy):  # → True: taşındı; False: sığmadı/başarısız (çağıran siler)
    try:
        hk = _sa_havuz(); os.makedirs(hk, exist_ok=True)
        if not _SA.get("havuz_tm"): _SA["havuz_tm"] = True; _sa_tmutil(hk)
        sinir = float(AYAR.get("ses_arsivi_egitim_gb") or 50) * 1024 ** 3
        if _sa_boy(hk) + boy > sinir:
            if not _SA["havuz_uyari"]: _SA["havuz_uyari"] = True; print("SES ARŞİVİ: eğitim havuzu sınırda, klasörler taşınmayıp silinecek")
            return False
        ad = os.path.basename(y); hedef = os.path.join(hk, ad); k = 2
        while os.path.lexists(hedef): hedef = os.path.join(hk, f"{ad}-{k}"); k += 1
        os.rename(y, hedef); return True
    except Exception as e: print(f"SES ARŞİVİ: havuza taşınamadı ({e.__class__.__name__})"); return False
def ses_arsivi_klasor():  # toplantı sürüyorsa dosya kökü (aktif_dosya, toplanti.py), değilse toplanti-disi-YYYYMMDD
    try: d = aktif_dosya() if "aktif_dosya" in globals() else None
    except Exception: d = None
    ad = os.path.basename(d)[:-3] if d and d.endswith(".md") else "toplanti-disi-" + datetime.datetime.now().strftime("%Y%m%d")
    return os.path.join(_sa_kok(), ad)
def ses_arsivi_temizle(gun=None, sinir_bayt=None, kok=None):  # → silinen klasör sayısı; yalnız kok altındaki gerçek klasörler
    try:
        kok = os.path.realpath(kok or _sa_kok()); gun = float(gun if gun is not None else AYAR.get("ses_arsivi_gun") or 14)
        sinir = sinir_bayt if sinir_bayt is not None else SES_ARSIVI_GB * 1024 ** 3
        if not os.path.isdir(kok): return 0
        ds = []
        for ad in os.listdir(kok):
            y = os.path.join(kok, ad)
            if os.path.islink(y) or not os.path.isdir(y) or os.path.dirname(os.path.realpath(y)) != kok: continue
            boy = sum(os.path.getsize(os.path.join(y, f)) for f in os.listdir(y) if os.path.isfile(os.path.join(y, f)))
            ds.append((os.path.getmtime(y), y, boy))
        ds.sort(); n = 0; simdi = time.time()
        egitim = bool(AYAR.get("ses_arsivi_egitim")); tasinan = 0
        def sil(y, boy=0):
            nonlocal n, tasinan
            if os.path.dirname(os.path.realpath(y)) != kok: return
            if egitim and _sa_havuza_tasi(y, boy): tasinan += 1; n += 1; return
            shutil.rmtree(y, ignore_errors=True); n += 1
        for t, y, boy in list(ds):
            if simdi - t > gun * 86400: sil(y, boy); ds.remove((t, y, boy))
        top = sum(x[2] for x in ds)
        while top > sinir and len(ds) > 1: t, y, boy = ds.pop(0); sil(y, boy); top -= boy  # en yeni klasör (süren toplantı) kalır
        if n: print(f"SES ARŞİVİ: {n - tasinan} eski klasör silindi" + (f", {tasinan} klasör eğitim havuzuna taşındı" if tasinan else ""))
        return n
    except Exception as e: print(f"SES ARŞİVİ: temizlenemedi ({e.__class__.__name__})"); return 0
def _sa_tmutil(y):  # Time Machine'e girmesin (sudo'suz yapışkan öznitelik); bir kez, hata günlüğe
    try:
        r = subprocess.run(["tmutil", "addexclusion", y], capture_output=True, timeout=10)
        if r.returncode: print(f"SES ARŞİVİ: tmutil addexclusion çıkış {r.returncode}")
    except Exception as e: print(f"SES ARŞİVİ: tmutil çalışmadı ({e.__class__.__name__})")
def ses_arsivi_yaz(is_, istek, j, sonuc, metin):
    try:
        import wave
        kl = ses_arsivi_klasor(); yeni = not os.path.isdir(kl); os.makedirs(kl, exist_ok=True)
        if yeni and not _SA["tm"]: _SA["tm"] = True; _sa_tmutil(_sa_kok())
        t0 = float(is_.get("t0") or time.time()); sn = round(len(is_["pcm"]) / 32000, 2); t1 = float(is_.get("t1") or (t0 + sn))
        ad = f"{is_['kanal']}-{datetime.datetime.fromtimestamp(t0).strftime('%H%M%S')}-{str(is_.get('id'))[-6:]}.wav"
        with wave.open(os.path.join(kl, ad), "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(is_["pcm"])
        pen = j.get("kapi")
        r = {"dosya": ad, "kanal": is_["kanal"], "bas": bool(is_.get("bas")), "t0": round(t0, 2), "t1": round(t1, 2), "sn": sn, "sonuc": sonuc, "metin": metin, "dil_istek": istek.get("dil"),
             **({"dil_kilit": True} if istek.get("dil_kilit") else {}), **({"kilit_supheli": True} if is_.get("kilit_supheli") else {}), **({"komsu": True} if is_.get("komsu") else {}), "dil": j.get("dil"), "atlanan": j.get("atlanan"), "mikrofon": _kapi_mikrofon(), "bitti": round(time.time(), 2), **({"kapi": [round(x, 3) for x in pen]} if pen else {}), **({"yanki": is_["yt"]} if is_.get("yt") else {})}
        write([(os.path.join(kl, "parcalar.jsonl"), json.dumps(r, ensure_ascii=False) + "\n")])
        if time.time() - _SA["son"] > 3600: _SA["son"] = time.time(); ses_arsivi_temizle()
    except Exception as e: print(f"SES ARŞİVİ: parça yazılamadı ({e.__class__.__name__})")
try: _sa_t = threading.Timer(30, lambda: (_SA.update(son=time.time()), ses_arsivi_temizle())); _sa_t.daemon = True; _sa_t.start()  # açılışta bir denetim (ayar kapalıyken de: eski kayıt kalmasın)
except Exception: pass
# --- Konuşmacı ses izi (v0.8.4 ses işçisi → v0.13.12 Whisper işçisinin içinde) ------------------------------------------------
# ECAPA (SpeechBrain VoxCeleb ağırlıkları, MLX) karşı kanal parçalarını kümeler: k1, k2… Kümenin adı altyazıdan oylanır: altyazı satırı
# konuşmadan 3–6 sn sonra geldiği için o anda bekleyen parçalar geriye dönük oy alır. Ad yoksa tek kümede "Karşı taraf", çok kümede
# "Karşı taraf 2". v0.13.12 (Faz 1, G4): ayrı ses işçisi (ses-venv: PyTorch, ~370 MB, 2,7 sn yükleme) ve duygu modeli (emotion2vec+)
# kalktı; ağırlık dosyası (ecapa-mlx.npz, modeller-kur dönüştürür) yoksa durum "yok", Whisper aynen çalışır. STATE["ses_model"] adı
# pano/teşhis/olcum uyumu için kaldı: ses izinin durumu.
ECAPA = _ilk(*(os.path.join(d, "ses-modeller", "spkrec-ecapa-voxceleb", "ecapa-mlx.npz") for d in (_ORT, _UYG, _APP)),
             os.path.expanduser("~/Library/Caches/Suflor/ecapa-mlx.npz"))  # ortak klasör yazılamıyorsa hesabın önbelleği (aktarici-kur)
STATE["ses_model"] = {"durum": "kapali", "hata": None, "sn": None, "parca": 0}
KUME_AD = {}; KUME_BEKLEYEN = []  # küme → {ad: oy}; (t0, t1, küme) son parçalar (altyazı oyu için)
CAP_OY = []  # (an, ad, taslak mı) son altyazı/taslak işaretleri
def _oy_uyar(c, taslak, t0, t1):
    # taslak konuşurken gelir (≤ ~1 sn gecikme): parçanın içinde; sabit altyazı satırı konuşma bittikten 3–6 sn sonra
    return (t0 + 0.3 <= c <= t1 + 1.5) if taslak else (t1 + 1.0 <= c <= t1 + 9.0)
def kume_oyla(kim, taslak=False):
    # altyazı/taslak geldi (kim konuşuyor): zamanı uyan karşı parçaların kümesine oy (taslak 2, sabit satır 1)
    if not kim or kim in ("?", ben_adi()): return
    now = time.time(); CAP_OY.append((now, kim, taslak)); del CAP_OY[:-200]
    for t0, t1, k in KUME_BEKLEYEN:
        if _oy_uyar(now, taslak, t0, t1): KUME_AD.setdefault(k, {}); KUME_AD[k][kim] = KUME_AD[k].get(kim, 0) + (2 if taslak else 1)
def kume_parca(t0, t1, k):
    # yeni parça yazılırken: konuşma sırasında gelmiş taslaklar geriye dönük oy verir
    KUME_BEKLEYEN.append((t0, t1, k)); del KUME_BEKLEYEN[:-30]
    for c, kim, taslak in CAP_OY:
        if _oy_uyar(c, taslak, t0, t1): KUME_AD.setdefault(k, {}); KUME_AD[k][kim] = KUME_AD[k].get(kim, 0) + (2 if taslak else 1)
def kume_adi(kume):
    oy = KUME_AD.get(kume)
    if oy and max(oy.values()) >= 2: return max(oy, key=oy.get)
    return KUME_HAFIZA[kume][0] if kume in KUME_HAFIZA else None
# --- Ses izi hafızası canlıda (v0.27.0) ---------------------------------------------------------------------------------
# Toplantı sonu (toplanti-claude.py hafiza_*) altyazının ad verdiği kişilerin ortalama izini canli/ses-izi-hafiza.json'a yazar. Canlıda
# altyazı oyu olmayan küme, biriken izi (süre ağırlıklı ortalama) hafızadaki kişiye toplantı sonundaki eşikle benziyorsa onun adını alır;
# altyazı oyu gelince oy önce gelir, toplantı sonu etiketleme son sözü söyler. Hafızaya canlıdan yazılmaz. Eşikler toplanti-claude.py ile aynı.
HAFIZA_ESIK, HAFIZA_FARK, HAFIZA_EN_AZ_SN = 0.6, 0.1, 8.0
KUME_IZ = {}; KUME_HAFIZA = {}; _HAF = {"mt": None, "kisi": {}}  # küme → [toplam vektör, sn]; küme → (ad, benzerlik)
def _iz_coz(b):
    r = base64.b64decode(b); v = struct.unpack(f"<{len(r) // 2}e", r); n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]
def _hafiza_kisi():
    if AYAR.get("ses_izi_hafiza", True) is False: return {}
    yol = os.path.join(BASE, "ses-izi-hafiza.json")
    try: mt = os.path.getmtime(yol)
    except OSError: return {}
    if mt != _HAF["mt"]:
        try: h = json.load(open(yol, encoding="utf-8")); _HAF.update(mt=mt, kisi={a: _iz_coz(x["iz"]) for a, x in h.items() if isinstance(x, dict) and x.get("iz")})
        except (OSError, ValueError, KeyError, TypeError, struct.error): _HAF.update(mt=mt, kisi={})
    return _HAF["kisi"]
def kume_iz_ekle(kume, iz, sn):
    if not kume or not iz or sn <= 0: return
    try: v = _iz_coz(iz)
    except Exception: return
    t = KUME_IZ.setdefault(kume, [[0.0] * len(v), 0.0])
    if len(t[0]) != len(v): return
    t[0] = [a + sn * b for a, b in zip(t[0], v)]; t[1] += sn
    oy = KUME_AD.get(kume)
    if (oy and max(oy.values()) >= 2) or t[1] < HAFIZA_EN_AZ_SN: KUME_HAFIZA.pop(kume, None); return
    kisi = _hafiza_kisi()
    if not kisi: return
    n = math.sqrt(sum(x * x for x in t[0])) or 1.0; m = [x / n for x in t[0]]
    kullanilan = {kume_adi(k) for k in set(KUME_AD) | set(KUME_HAFIZA) if k != kume}
    s = sorted(((sum(a * b for a, b in zip(m, x)), ad) for ad, x in kisi.items()), reverse=True)
    b, ad = s[0]; iki = s[1][0] if len(s) > 1 else 0.0
    if ad not in kullanilan and b >= HAFIZA_ESIK and b - iki >= HAFIZA_FARK:
        if KUME_HAFIZA.get(kume, (None,))[0] != ad: print(f"SES İZİ: {kume} → {ad} (hafızadan, benzerlik {b:.2f})")
        KUME_HAFIZA[kume] = (ad, round(b, 2))
    else: KUME_HAFIZA.pop(kume, None)
HAFIZA_TEK_SN = 3.0
def hafiza_tek(iz, sn):
    # kümesiz karşı parça (küme sınırı dolu / kısa ilk söz): ≥ 3 sn'lik parçanın kendi izi hafızadaki kişiye aynı eşikle benziyorsa onun adı.
    # Altyazının "son konuşan" tahmininden önce gelir (13 Kasım: kümesiz 45 satır altyazıdan yanlış kişiye yazıldı; izleri doğru kişiye 0,73–0,87).
    if not iz or sn < HAFIZA_TEK_SN: return None
    kisi = _hafiza_kisi()
    if not kisi: return None
    try: v = _iz_coz(iz)
    except Exception: return None
    s = sorted(((sum(a * b for a, b in zip(v, x)), ad) for ad, x in kisi.items() if len(x) == len(v)), reverse=True)
    if not s: return None
    b, ad = s[0]; iki = s[1][0] if len(s) > 1 else 0.0
    return ad if b >= HAFIZA_ESIK and b - iki >= HAFIZA_FARK and ad != ben_adi() else None
# --- Aynı mikrofonda ikinci kişi (v0.27.0; ayar oda: true ya da agenda.json "oda": true, varsayılan kapalı) -----------------------------
# Kullanıcı kanalındaki parçanın izi kullanıcının profiline (canli/ses-izi-ben.json, 0600, yalnız bu Mac) benzemiyorsa satır "Odadaki kişi".
# Profil yoksa ilk ≥ 30 sn'lik (≥ 1,5 sn'lik parçalar) konuşmadan kurulur: ortalamaya ≥ 0,5 benzeyen parçalar ≥ 24 sn tutarsa (biri baştan
# konuştuysa profil kurulmaz, sürer). Sonra ≥ 0,5 benzeyen parçalar profili yavaşça günceller (ağırlık en çok 600 sn). Ölçüm (11 Ekim,
# gercek-ses/oda-olc.py, kullanıcının 3 dk kaydı): kendi parçaları profile 0,36–0,78, başka sesler ≤ 0,33 → eşik 0,35; belirsizlik
# kullanıcıda kalır (kendi sözü başkasına yazılmasın). < 1,5 sn parça hep kullanıcı. Aynı mikrofondaki başka ses gerçekte daha yakın olabilir.
ODA_AD = "Odadaki kişi"; ODA_ESIK, ODA_GUNCELLE, ODA_EN_KISA, ODA_PROFIL_SN, ODA_AGIRLIK_SN = 0.35, 0.5, 1.5, 30.0, 600.0
ODA = {"profil": None, "sn": 0.0, "ogren": [], "yuklendi": False, "yazildi": 0.0, "say": 0}
def oda_acik(): return AYAR.get("oda") is True or agenda().get("oda") is True
def _oda_yol(): return os.path.join(BASE, "ses-izi-ben.json")
def _oda_kaydet():
    try:
        n = math.sqrt(sum(x * x for x in ODA["profil"])) or 1.0
        v = {"iz": base64.b64encode(struct.pack(f"<{len(ODA['profil'])}e", *(x / n for x in ODA["profil"]))).decode(), "sn": round(ODA["sn"], 1),
             "son": datetime.datetime.now().strftime("%Y-%m-%d")}
        fd = os.open(_oda_yol() + ".gecici", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(v, f)
        os.replace(_oda_yol() + ".gecici", _oda_yol()); ODA["yazildi"] = time.time()
    except OSError as e: print(f"ODA: profil yazılamadı ({e})")
def oda_kim(iz, sn, metin="", ad_ver=True):
    # kullanıcı kanalının satırı: ben_adi() ya da ODA_AD (ad_ver=False: oda kapalı — profil yine öğrenilir/güncellenir, ad hep kullanıcı;
    # benzerlik ODA["son_b"]'de, ses kilidi için). < 2 sözcüklü satır ("!", "Evet") karar vermez: sessizlik/gürültü parçasının izi
    # profilden uzak düşüyor (test/oda.py: Whisper'ın "!" satırı)
    ben = ben_adi(); ODA["son_b"] = None
    if not iz or len(re.findall(r"\w{2,}", metin or "")) < 2: return ben
    try: v = _iz_coz(iz)
    except Exception: return ben
    if not ODA["yuklendi"]:
        ODA["yuklendi"] = True
        try: x = json.load(open(_oda_yol(), encoding="utf-8")); ODA.update(profil=_iz_coz(x["iz"]), sn=float(x.get("sn") or 0))
        except (OSError, ValueError, KeyError, TypeError, struct.error): pass
    if ODA["profil"] is None:
        if sn >= ODA_EN_KISA: ODA["ogren"].append((sn, v)); del ODA["ogren"][:-40]
        top = sum(s_ for s_, _ in ODA["ogren"])
        if top >= ODA_PROFIL_SN:
            # baskın ses: diğerlerine benzerlik toplamı en yüksek parça (medoid) ve ona ≥ ODA_ESIK benzeyenler; konuşmanın ≥ %75'i olmalı
            # (ölçüm: kullanıcı tek başına %87; araya başka ses karışınca %35–55 → kurulmaz, öğrenme sürer)
            og = ODA["ogren"]; S = [[sum(a * b for a, b in zip(x, y)) for _, y in og] for _, x in og]
            md = max(range(len(og)), key=lambda i: sum(S[i])); tut = [og[j] for j in range(len(og)) if S[md][j] >= ODA_ESIK]
            if sum(s_ for s_, _ in tut) >= 0.75 * top:
                ODA.update(profil=[sum(s_ * x[i] for s_, x in tut) for i in range(len(v))], sn=sum(s_ for s_, _ in tut)); ODA["ogren"] = []
                print(f"ODA: kullanıcı ses profili kuruldu ({ODA['sn']:.0f} sn)"); _oda_kaydet()
        return ben
    n = math.sqrt(sum(x * x for x in ODA["profil"])) or 1.0; b = sum(a * x / n for a, x in zip(v, ODA["profil"]))
    if sn >= ODA_EN_KISA: ODA["son_b"] = round(b, 2)
    if sn >= ODA_EN_KISA and b < ODA_ESIK and ad_ver:
        ODA["say"] += 1
        if ODA["say"] == 1: print(f"ODA: {ODA_AD} (benzerlik {b:.2f})")
        return ODA_AD
    if sn >= ODA_EN_KISA and b >= ODA_GUNCELLE:
        w0 = min(ODA["sn"], ODA_AGIRLIK_SN); ODA["profil"] = [w0 * x / n + sn * a for x, a in zip(ODA["profil"], v)]; ODA["sn"] += sn
        if time.time() - ODA["yazildi"] > 60: _oda_kaydet()
    return ben
def kullanici_benzer(iz):  # parçanın ses izi ile kullanıcı profilinin (ses-izi-ben.json, toplantılarda öğrenilir) benzerliği; profil/iz yoksa None
    if not ODA["yuklendi"]:
        ODA["yuklendi"] = True
        try: x = json.load(open(_oda_yol(), encoding="utf-8")); ODA.update(profil=_iz_coz(x["iz"]), sn=float(x.get("sn") or 0))
        except (OSError, ValueError, KeyError, TypeError, struct.error): pass
    if not iz or ODA["profil"] is None: return None
    try: v = _iz_coz(iz)
    except Exception: return None
    n = math.sqrt(sum(x * x for x in ODA["profil"])) or 1.0
    return sum(a * x / n for a, x in zip(v, ODA["profil"]))
# --- Ses izi kapısı, gölge kip (2 Kasım; çevrimdışı deneme: _yedek/test-araclari/kalabalik/SONUC.md, "C-kırp") -----------------------------------------
# "ben" kanalı parçasını işçi 1,5 sn / 0,5 sn pencerelerle tarar (whisper-isci.py kapi_benzerlik) ve pencere benzerliklerini döndürür; burada eşik başına karar
# hesaplanıp yalnız canli/ses-izi-kapi.jsonl'e yazılır (metin yok, yalnız sayı). Whisper'a giden ses, satırlar, whisper-isler.jsonl DEĞİŞMEZ.
# Profil: ses-izi-ben.json (oda_kim, toplantıdaki "ben" parçalarından kurar; mikrofona özgü değil). Yoksa istekte profil yok, işçi hesaplamaz. Ayar ses_izi_kapi: false kapatır.
KAPI_ESIKLER = [0.15, 0.20, 0.25, 0.30]; SES_KAPI = {"pb": None, "anahtar": None, "mik": (0.0, "?")}
def kapi_acik(): return AYAR.get("ses_izi_kapi", True) is not False
def kapi_esikler():
    e = AYAR.get("ses_izi_kapi_esikler")
    try:
        l = sorted({float(x) for x in e}) if isinstance(e, (list, tuple)) and e else []
        if l and all(-1.0 <= x <= 1.0 for x in l): return l
    except (TypeError, ValueError): pass
    return list(KAPI_ESIKLER)
def kapi_profil_b64():  # kullanıcı profili (birim vektör, float16 base64); yoksa None. Profil güncellendikçe (ODA["sn"]) yeniden kodlanır
    if not ODA["yuklendi"]:
        ODA["yuklendi"] = True
        try: x = json.load(open(_oda_yol(), encoding="utf-8")); ODA.update(profil=_iz_coz(x["iz"]), sn=float(x.get("sn") or 0))
        except (OSError, ValueError, KeyError, TypeError, struct.error): pass
    pr = ODA["profil"]
    if not pr: return None
    k = (len(pr), round(ODA["sn"], 1))
    if SES_KAPI["anahtar"] != k:
        n = math.sqrt(sum(x * x for x in pr)) or 1.0
        SES_KAPI["pb"] = base64.b64encode(struct.pack(f"<{len(pr)}e", *(x / n for x in pr))).decode(); SES_KAPI["anahtar"] = k
    return SES_KAPI["pb"]
def kapi_karar(pencere, esikler):  # → ({eşik: gecir|kirp|at}, {eşik: kırpılan pencere payı}); eşik anahtarı "0.15"
    karar, pay = {}, {}
    for e in esikler:
        ust = sum(1 for x in pencere if x >= e); n = len(pencere); a = f"{e:.2f}"
        karar[a] = "gecir" if ust == n else ("at" if ust == 0 else "kirp"); pay[a] = round(1 - ust / n, 2)
    return karar, pay
def _kapi_mikrofon():  # girişin bağlantı türü (sohbet.py _giris_turu); 60 sn önbellekli
    t, v = SES_KAPI["mik"]
    if time.time() - t > 60:
        try: v = _giris_turu() if "_giris_turu" in globals() else "?"
        except Exception: v = "?"
        SES_KAPI["mik"] = (time.time(), v)
    return v
def kapi_kaydet(is_, sonuc, metin, j):  # kayıt satırı; metnin kendisi yazılmaz
    if not kapi_acik() or not is_.get("kapi_istendi"): return
    pen = j.get("kapi")
    r = {"t": round(time.time(), 2), "kanal": "ben", "parca_sn": round(is_["t1"] - is_["t0"], 2), "profil": bool(is_.get("kapi_profil_var")), "sonuc": sonuc, "harf": sum(1 for c in (metin or "") if c.isalpha()),
         "mikrofon": _kapi_mikrofon(), **({"birlesik": is_["birlesik"]} if is_.get("birlesik") else {})}
    if pen:
        karar, pay = kapi_karar(pen, kapi_esikler())
        r.update(pencere=pen, karar=karar, kirp_pay=pay, atilan_harf=int(j.get("atilan_harf") or 0), ek_ms=j.get("kapi_ms"))
    try: _log("ses-izi-kapi.jsonl", r)
    except Exception: pass
def kume_sifirla(): KUME_AD.clear(); del KUME_BEKLEYEN[:]; del CAP_OY[:]; KUME_IZ.clear(); KUME_HAFIZA.clear()
def konusmaci_karsi(t0, t1, kume=None):
    ben = ben_adi(); now = time.time()
    son = [(t, k) for t, k in ALTYAZI_SON if k and k != ben and k != "?" and now - t < 600]
    tas = [k for c, k, ts in CAP_OY if ts and _oy_uyar(c, True, t0, t1)]  # konuşma sırasında gelen taslağın adı en güvenilir
    if tas: return max(set(tas), key=tas.count)
    ayni = [k for t, k in son if t0 - 2 <= t <= t1 + 10]
    if ayni: return max(set(ayni), key=ayni.count)
    farkli = {k for _, k in son}; n_kume = len({k for _, _, k in KUME_BEKLEYEN} | set(KUME_AD))
    if kume and n_kume > 1: return f"Karşı taraf {kume[1:]}"  # ses izinden ayrılmış, adı henüz öğrenilmedi
    if len(farkli) == 1: return next(iter(farkli))
    if not farkli and not (kume and n_kume > 1):  # masaüstü (v0.31.0): altyazı yok, Kişiler panelinde kullanıcıdan başka tek kişi
        d = masaustu_diger_katilimci()
        if d: return d
    return f"Karşı taraf {kume[1:]}" if kume else "Karşı taraf"  # küme varsa hep numaralı: kişi başına ses tabanı tutarlı kalsın
# --- Taslak + kesin metin ----------------------------------------------------------------------------------------
# Whisper satırı ancak konuşma parçası bitince gelir (sessizlikten ~1,5 sn sonra; uzun cümlede başlangıçtan ≤ ~14 sn).
# Bu arada Teams altyazısının/dökümünün henüz sabitlenmemiş hâli eklentiden POST /taslak ile her saniye gelir; pano onu
# soluk "taslak" satırı olarak gösterir, SORU/ÖZET İSTEĞİ bağlamı da görür (izle GET /taslak). Taslak dosyaya yazılmaz.
# Silinme: aynı kimlik normal satır olarak yazılınca (Whisper o kanalda akmıyorsa), ya da o kanaldan Whisper satırı
# gelince — parçanın bitişinden önce görünmüş taslakların o anki kelimeleri "tüketilir"; aynı altyazı düğümü büyümeye
# devam ederse yalnız yeni kelimeleri taslak kalır. Hiçbiri olmazsa son güncellemeden TASLAK_OMUR_SN sonra düşer.
T_LOCK = threading.Lock(); TASLAK = {}; TASLAK_BITEN = {}; TASLAK_OMUR_SN = 20
def _taslak_kanal(kim): return "ben" if kim and kim == ben_adi() else "karsi"
def _taslak_temizle(now):
    for i in [i for i, d in TASLAK.items() if now - d["son"] > (d.get("omur") or TASLAK_OMUR_SN)]: del TASLAK[i]
    if len(TASLAK_BITEN) > 600:
        for i in list(TASLAK_BITEN)[:-400]: del TASLAK_BITEN[i]
def taslak_al(p):
    # POST /taslak: {"meeting": {"title"}, "source": "captions"|"transcript", "entries": [{"id", "speaker", "text"}]}
    now = time.time(); baslik = (p.get("meeting") or {}).get("title") or STATE.get("meeting") or "Toplantı"; n = 0; dur_bak = []
    gelen = [(str(e.get("id") or "")[:160], " ".join(str(e.get("text") or "").replace("|", "¦").split())[:2000], str(e.get("speaker") or "?")[:80])
             for e in (p.get("entries") or [])[:20] if isinstance(e, dict)]
    gelen = [(i, t, k, _taslak_kanal(k)) for i, t, k in gelen if i and t]
    for k in {k for _, _, k, kanal in gelen if kanal == "karsi"}: kume_oyla(k, taslak=True)  # konuşmacı ayırma için ad oyu
    with T_LOCK:
        for i, t, kim, kanal in gelen:
            if TASLAK_BITEN.get(i) == t: continue  # bu hâli zaten satır olarak yazıldı (geç kalan taslak)
            d = TASLAK.get(i)
            if d is None: d = TASLAK[i] = {"id": i, "ilk": now, "tuketilen": 0, "sabit": False}
            if d.get("text") != t: d["sabit"] = False
            if d.get("text") != t: d["degisti"] = now; d["dur_bakildi"] = False
            d.update(speaker=kim, text=t, son=now, kanal=kanal, src=p.get("source"), baslik=baslik); n += 1
            if kanal == "ben" and not d.get("dur_bakildi") and now - d.get("degisti", now) >= TASLAK_DUR_SN: dur_bak.append(d)
        _taslak_temizle(now)
    for d in dur_bak: d["dur_bakildi"] = True; _taslak_dur_bak(d)
    return {"ok": True, "n": n}
# 3 Kasım: durdurma sözü Whisper satırını (parça kapanışı + işçi + gönderim grubu, ~2 sn) beklemeden altyazı taslağından yakalanır: okuma sürerken kullanıcının (ben)
# taslağı TASLAK_DUR_SN değişmeden duruyorsa ve metni kısa durdurma sözüyse (okuma_dur_soz: ASISTAN_DUR_RX, okunan metinde geçiyorsa yankı) okuma kesilir. "Peki"/"hı hı" kalıpta yok.
TASLAK_DUR_SN = 0.6
def _taslak_dur_bak(d):
    try:
        if "okuma_dur_soz" not in globals() or ("oda_acik" in globals() and oda_acik()) or not okuma_dur_soz(d["text"], d["ilk"]): return
        print(f"ASİSTAN: okurken kullanıcı '{d['text'][:30]}' dedi (taslak, {time.time() - d['ilk']:.1f} sn) — okuma durdu"); threading.Thread(target=asistan_dur, daemon=True).start()
    except Exception as e: print(f"ASİSTAN: taslak durdurma bakışı hata — {e}")
def taslak_sabit(e, src, golgede):
    # ingest'ten: eklentinin sabitlenmiş satırı. Gölgeye gittiyse (Whisper akıyor) Whisper'ı bekleyen taslak olarak kalır.
    i = str(e.get("id") or ""); t = " ".join(str(e.get("text") or "").split())
    if not i: return
    with T_LOCK:
        if not golgede: TASLAK.pop(i, None); TASLAK_BITEN[i] = t; return
        d = TASLAK.get(i); now = time.time()
        if d is None: d = TASLAK[i] = {"id": i, "ilk": now, "tuketilen": 0}
        d.update(speaker=e.get("speaker") or "?", text=t, son=now, kanal=_taslak_kanal(e.get("speaker")), src=src, sabit=True)
# 3 Kasım (S191): turkish-stt anlık ilk yazı. Gölge işçi (golge-tstt.py) ara metin değişimini taslak_tstt'ye verir; Teams altyazısı yoksa (ya da 3 sn'den eskiyse) ekranda soluk taslak olur,
# Whisper satırı gelince taslak_tuket ile yerine geçer. Yalnız ekran: /taslak (izle → Claude bağlamı), hitap, kart, döküm, defter tstt taslağını GÖRMEZ (taslak_view tstt=False).
# Söz bitince (soz) taslak TASLAK_TSTT_OMUR_SN'de düşer (Whisper yankı süzgeciyle satırı atarsa ekranda kalmasın); yeni söz yeni kimlik alır. Durdurma sözü: okuma sürerken ben taslağı kısa durdurma sözüyse 0,6 sn sonra okuma kesilir.
TASLAK_TSTT_OMUR_SN = 8; TASLAK_ALTYAZI_SN = 3.0; _TSTT = {}
def taslak_tstt(kanal, metin, t=None):
    if AYAR.get("tstt_taslak") is False or gizli_acik() or kanal not in ("ben", "karsi"): return
    metin = " ".join(str(metin or "").replace("|", "¦").split())[:2000]
    if not metin: return
    now = time.time(); zamanla = None
    with T_LOCK:
        s = _TSTT.get(kanal); d = TASLAK.get(s["id"]) if s else None
        if s is None or s.get("bitti") or (d and d["tuketilen"] > len(metin.split())):  # yeni söz (soz geldi ya da metin tüketilenden kısa: sözün sonu kaçırıldı)
            s = _TSTT[kanal] = {"n": (s["n"] + 1) if s else 1}; s["id"] = f"tstt-{kanal}-{s['n']}"; d = None
        if d is None: d = TASLAK[s["id"]] = {"id": s["id"], "ilk": now, "tuketilen": 0, "sabit": False}
        if d.get("text") != metin:
            d["degisti"] = now; d["dur_bakildi"] = False
            if kanal == "ben" and "okuma_suruyor" in globals() and okuma_suruyor(): zamanla = (d, metin)
        ad = (ben_adi() or "Ben") if kanal == "ben" else (_t("Karşı taraf", "Other side") if "_t" in globals() else "Karşı taraf")
        d.update(speaker=ad, text=metin, son=now, kanal=kanal, src="tstt", baslik=STATE.get("meeting") or "Toplantı", omur=None)
    if zamanla:
        tm = threading.Timer(TASLAK_DUR_SN + 0.05, _tstt_dur_kontrol, zamanla); tm.daemon = True; tm.start()
def _tstt_dur_kontrol(d, metin):
    with T_LOCK:
        if d.get("text") != metin or d.get("dur_bakildi") or TASLAK.get(d["id"]) is not d: return
        d["dur_bakildi"] = True
    _taslak_dur_bak(d)
def taslak_tstt_bitti(kanal):
    with T_LOCK:
        s = _TSTT.get(kanal); d = TASLAK.get(s["id"]) if s else None
        if s: s["bitti"] = True
        if d: d["omur"] = TASLAK_TSTT_OMUR_SN; d["son"] = time.time()
def _tk_soz(w): return re.sub(r"[^\w]", "", w.replace("İ", "i").replace("I", "ı").lower())
def _tstt_tuketim(d, metin):
    # 3 Kasım ölçümü: tstt taslağı satır yazılırken parçanın bitişinden SONRA söylenen sözcükleri de taşıyor (ortanca 4–7); hepsi tüketilince bir sonraki
    # satıra (~5 sn) kadar ekrandan gidiyordu. Yalnız satırın son iki sözcüğüne (ya da 4+ harfli son sözcüğüne) kadar tüketilir; arama, satırın sözcük sayısından
    # en çok 6 sözcük ötesine kadar (yinelenen öbek ileride yanlış eşleşmesin); bulunamazsa satırın sözcük sayısı kadar.
    w = [_tk_soz(x) for x in d["text"].split()]; n = len(w); s = [x for x in (_tk_soz(x) for x in (metin or "").split()) if x]
    if not s: return n
    ust = min(n, d["tuketilen"] + len(s) + 6)
    for k in (2, 1):
        if len(s) < k or (k == 1 and len(s[-1]) < 4): continue
        for p in range(ust, d["tuketilen"] + k - 1, -1):
            if w[p - k:p] == s[-k:]: return p
    return min(n, d["tuketilen"] + len(s))
def taslak_tuket(kanal, t1, metin=None):
    # Whisper satırı yazılmadan önce: bu kanalda parçanın bitişinden (t1) önce görünmüş taslakların kelimeleri tüketilir (tstt taslağında satırın bittiği sözcüğe kadar).
    # Döner: tüketilen en eski taslağın ilk görülme anı (epoch) — "taslak öne alma" ölçümü için; yoksa None.
    ilk = None
    with T_LOCK:
        for d in TASLAK.values():
            n = len(d["text"].split())
            if d["kanal"] != kanal or d["ilk"] > t1 + (0.5 if d.get("src") == "tstt" else 1.0) or d["tuketilen"] >= n: continue
            ilk = d["ilk"] if ilk is None else min(ilk, d["ilk"]); d["tuketilen"] = max(d["tuketilen"], _tstt_tuketim(d, metin)) if d.get("src") == "tstt" and metin else n
    return ilk
def taslak_view(baslik=None, tstt=False):
    # tstt=True yalnız panonun gösterimi (/status, /taslak?pano=1); izle'ye giden /taslak tstt taslağını içermez
    now = time.time(); out = []
    with T_LOCK:
        _taslak_temizle(now)
        altyazili = {d["kanal"] for d in TASLAK.values() if d.get("src") != "tstt" and now - d["son"] <= TASLAK_ALTYAZI_SN and len(d["text"].split()) > d["tuketilen"]}  # altyazı zaten anlık taslak veriyor
        for d in sorted(TASLAK.values(), key=lambda d: d["ilk"]):
            if baslik and d.get("baslik") != baslik: continue
            if d.get("src") == "tstt" and (not tstt or d["kanal"] in altyazili or AYAR.get("tstt_taslak") is False): continue
            w = d["text"].split()[d["tuketilen"]:]
            if w: out.append({"id": d["id"], "speaker": d["speaker"], "text": " ".join(w), "kanal": d["kanal"], "sabit": bool(d.get("sabit")),
                              "yas_sn": round(now - d["son"], 1), "ilk": datetime.datetime.fromtimestamp(d["ilk"]).isoformat(timespec="milliseconds")})
    return out[-6:]
# --- Yankı ayıklama ------------------------------------------------------------------------------------------------
# Hoparlörden çıkan karşı taraf sesi kullanıcının mikrofonuna da girerse aynı sözler iki kanalda (ben + karsi) yazılır, kullanıcının
# adıyla ikinci kez. ben kanalının parçası, zamanı karşı kanalın bir parçasıyla ≥ 0,5 sn çakışıp sözcüklerinin ≥ %60'ı karşı metinde AYNI
# SIRAYLA geçiyorsa (en az 2 sözcük; tek sözcüklük parçada 1) yazılmaz (sayılır: whisper.yanki). Karşı parça henüz çevrilmediyse (kuyrukta /
# sürüyor) kullanıcı satırı en çok 4 sn bekletilir. Eski kural (kümelerin küçüğünün %50'si, sırasız) aynı konudaki kendi sözü atıyordu: 9 Ekim
# kulaklıkla bir kişi adı ve "yetki" geçen kendi sorusu (karşı aynı anda aynı kişiden söz ediyordu; sırayla 2/4), 6 Ekim kendi sayımı + sorusu
# (karşının saydığı üç ad içinde; 3/9). Gerçek yankı 7 Ekim "Merhabalar herkese" (2/2) yine tutulur. test/yanki.py (adlar değiştirildi).
YANKI_LOCK = threading.Lock(); YANKI_KARSI = []; YANKI_BEKLEYEN = []; STATE["whisper"]["yanki"] = 0
YANKI_KAPSAM = 0.6
def _yk(t): return [w for w in re.findall(r"\w+", sade(t or "")) if len(w) > 2]
def _yanki_mi(a, b):  # a: ben, b: karşı — (t0, t1, sözcükler sırayla)
    if min(a[1], b[1]) - max(a[0], b[0]) < 0.5 or not a[2] or not b[2]: return False
    import difflib
    ortak = sum(m.size for m in difflib.SequenceMatcher(None, a[2], b[2], autojunk=False).get_matching_blocks())
    return ortak >= min(2, len(a[2])) and ortak / len(a[2]) >= YANKI_KAPSAM
def _karsi_bekleniyor(t0, t1):
    k = KANALLAR.get("karsi")
    if k and k.konusuyor and k.t0 < t1: return True
    with WH_Q.mutex: q = list(WH_Q.queue)
    # beta #78: kuyrukta iki tür öğe var (ses parçası ve {"isinma": True, ...} ısınma öğesi); ısınma öğesinde kanal/t0/t1 yok
    return any(x.get("kanal") == "karsi" and not x.get("isinma") and min(x.get("t1", 0), t1) - max(x.get("t0", 0), t0) >= 0.5 for x in q)
# Toplantıya özgü yankı sayacı (16 Aralık): whisper.yanki aktarıcı açık kaldıkça toplantılar boyu birikiyordu, her yeni izle ilk turda önceki toplantıların
# sayısıyla YANKI kartı veriyordu. YANKI_TP kayıt kimliğine bağlı: yeni kayıt açılınca (toplanti.py _kayit_ac → yanki_toplanti_sifirla) ve kimlik değişince
# sıfırlanır. /status whisper.yanki_toplanti (metin + ses düzeyi) ve whisper.yanki_ses_toplanti (yalnız ses düzeyinde tanınan); whisper.yanki eskisi gibi toplam.
YANKI_TP = {"kayit": None, "n": 0, "ses": 0}
def _yanki_kayit():
    try: return ((globals().get("TOPLANTI") or {}).get("aktif") or {}).get("id")
    except Exception: return None
def yanki_toplanti_sifirla(kayit=None): YANKI_TP.update(kayit=kayit if kayit is not None else _yanki_kayit(), n=0, ses=0)
def yanki_toplanti_view():
    if YANKI_TP["kayit"] != _yanki_kayit(): return {"yanki_toplanti": 0, "yanki_ses_toplanti": 0}  # sayaç başka (önceki) kaydın: bu toplantıda henüz yankı yok
    return {"yanki_toplanti": YANKI_TP["n"], "yanki_ses_toplanti": YANKI_TP["ses"]}
def _yanki_say(metin, ses=False):
    STATE["whisper"]["yanki"] += 1; n = STATE["whisper"]["yanki"]
    k = _yanki_kayit()
    if YANKI_TP["kayit"] != k: YANKI_TP.update(kayit=k, n=0, ses=0)
    YANKI_TP["n"] += 1; YANKI_TP["ses"] += bool(ses)
    if "beta_olay" in globals(): beta_olay("yanki")  # v0.238.3: toplantı başına yankı sayısı (beta_kalite; kulaklıksız toplantı işareti) — yalnız sayaç, metin yok
    if n == 1 or n % 10 == 0: print(f"YANKI: ben kanalında karşı tarafın sözleri ({n}. kez, yazılmadı) — " + ("ses düzeyinde tanındı, Whisper'a gitmedi" if ses else f"\"{metin[:60]}\""))
# Metin kuralı hangi parçada uygulanır (16 Aralık). Ses düzeyi parçaya "yankisiz" dediyse metin kuralı uygulanmaz: kulaklıkla toplantıda (2–16 Aralık, 588 parçada
# ses düzeyinde 0 yankı) kullanıcının tek sözcüklük "Evet."leri, karşının aynı anda süren cümlesinde "evet" geçince _yanki_mi'den (tek sözcükte 1 ortak sözcük
# yeter) atılıyor, sayaç da şişiyordu. "ara" bölgenin kendi süzgeci var (_yt_ara_suz). "yanki" bölgesi Whisper'a hiç gitmez (yt_yanki_at). Bölge yoksa (None:
# numpy yok, ayar kapalı, karşı tampon eksik ya da parça karşı akmazken kesildi) eski metin kuralı aynen: ses kanıtı olmadan hoparlörlü toplantıdaki tek
# güvence o; tek sözcüklük yankı ("Evet." ↔ "Evet.") hoparlörde gerçekten çift satır yapıyor. Bu yolun yanlış pozitifi artık kart üretmez: kart kulaklık
# algılanınca ses düzeyinde yankı ister (toplanti-claude.py yanki_kart_mi).
def yanki_metin_kurali(bolge): return bolge not in ("yankisiz", "ara")
def _yanki_bosalt(zorla=False):
    now = time.time(); yaz = []
    with YANKI_LOCK:
        for b in list(YANKI_BEKLEYEN):
            m = (b[0]["t0"], b[0]["t1"], _yk(b[1]))
            if yanki_metin_kurali(b[0].get("yt_bolge")) and any(_yanki_mi(m, k) for k in YANKI_KARSI): YANKI_BEKLEYEN.remove(b); _yanki_say(b[1])
            elif zorla or now >= b[4] or not _karsi_bekleniyor(b[0]["t0"], b[0]["t1"]): YANKI_BEKLEYEN.remove(b); yaz.append(b)
    for b in yaz:
        metin = _yt_ara_suz(b[0], b[1]) if b[0].get("yt_bolge") == "ara" else b[1]  # ara bölge: parça bütün atılmaz, yalnız karşı metinde sırayla geçen sözcükler çıkar
        if metin: _whisper_yaz(b[0], metin, b[2], b[3])
        else: _yanki_say(b[1])
# Ses düzeyinde yankı tanımanın aktarıcı tarafı (saf hesap YANKI-TANIMA bloğunda). Karşı kanal akarken ben parçası WH_Q yerine _YT["q"]'ya girer; ayrı iş
# parçacığı karşı sesin parçanın sonuna kadar gelmesini en çok YT_BEKLE_SN bekler (paketler 0,5–1 sn), tutarlılığı ölçer (~30 ms), sonra parçayı ya atar
# (yankı) ya da bölgesiyle (is_["yt_bolge"]) Whisper kuyruğuna koyar. numpy yoksa, ayar kapalıysa, tampon eksikse ya da hesap hata verirse parça
# işaretsiz gider: metin süzgeci eskisi gibi. Ayarlar: yanki_tanima (varsayılan açık), yanki_tanima_ust (0,5), yanki_tanima_alt (0,1),
# yanki_tanima_kayma_ms (400), yanki_tanima_kisa_ust / yanki_tanima_enerji_db (varsayılan kapalı). Görünürlük: STATE whisper.yanki_tanima,
# ses arşivinin parcalar.jsonl'i ("yanki": tutarlılık, kayma, bölge), whisper-isler.jsonl (sonuc "yanki_ses"); beta'ya yalnız bölge sayıları.
YT_BEKLE_SN = 1.5
# 25 Kasım (93 dk Meet, bellek dar: takas 2,5 GB, yük 7,4): numpy + scipy ilk ben parçasında, yankı tanıma iş parçacığının içinde yüklendi ve ~100 sn sürdü;
# o sürede gelen 7 ben parçası _YT["q"]'da bekledi (102, 64, 62 … sn; Whisper işçisi boştu, karşı parçalar 0 sn bekledi — sorun kuyruk sırası değildi).
# v0.255.2: yükleme parçanın yolundan çıktı — ısınmada ayrı iş parçacığında başlar; bitmeden gelen ben parçası yankı tanımaya girmez, doğrudan Whisper'a
# (metin süzgeci eskisi gibi). Her ihtimale karşı: yankı tanıma kuyruğunda YT_BAYAT_SN'den uzun kalmış parça hesapsız Whisper'a gider ("geri" sayılır).
YT_BAYAT_SN = 5.0
KARSI_TAMPON = KarsiTampon()
_YT = {"q": queue.Queue(maxsize=200), "th": None, "np": None, "sg": None, "denendi": False, "hazir": False, "kilit": threading.Lock(), "bayat_t": 0.0,
       "hata_t": 0.0, "kayma": None, "baglasim": None, "n_yanki": 0}
STATE["whisper"]["yanki_tanima"] = {"yanki": 0, "ara": 0, "yankisiz": 0, "geri": 0, "atlanan_whisper": 0, "kirpilan": 0, "kayma_ms": None, "baglasim_db": None, "ms": None}
def _yt_np():  # numpy (aktarıcının sistem Python'unda kullanıcı paketlerinde olabilir); yoksa ortak smart-turn ortamının aynı sürüm numpy'si; ikisi de yoksa None
    with _YT["kilit"]:
        if _YT["denendi"]: return _YT["np"]  # yükleme sürüyorsa None: çağıran eski yola düşer, beklemez
        _YT["denendi"] = True
    import sys as _s; t_bas = time.time()
    try: import numpy as _n
    except Exception:
        _n = None; y = os.path.join(_ORT, "smart-turn-venv", "lib", "python%d.%d" % _s.version_info[:2], "site-packages")
        if os.path.isdir(os.path.join(y, "numpy")):
            _s.path.append(y)
            try: import numpy as _n; import numpy.fft  # noqa: F401 (alt modül yol kalkmadan yüklensin)
            except Exception: _n = None
            finally:
                try: _s.path.remove(y)
                except ValueError: pass
    try: import scipy.signal as _sg
    except Exception: _sg = None
    _YT["np"], _YT["sg"] = _n, _sg; _YT["hazir"] = True
    print("YANKI TANIMA: " + ("hazır (numpy " + _n.__version__ + (", scipy" if _sg else "") + f", {time.time() - t_bas:.1f} sn)" if _n is not None else "numpy yok — yalnız metin süzgeci"))
    return _n
def yt_isit():  # numpy/scipy yüklemesini ayrı iş parçacığında başlatır (bir kez); ben parçası onu beklemez
    if _YT["hazir"] or _YT["denendi"] or not yt_acik(): return
    threading.Thread(target=_yt_np, daemon=True, name="yanki-tanima-isit").start()
def yt_acik(): return AYAR.get("yanki_tanima", True) is not False
def _yt_sayi(ad, vars_):
    try: v = AYAR.get(ad); return float(v) if v is not None and v is not False else vars_
    except (TypeError, ValueError): return vars_
def yt_karsi_besle(t, pcm):
    if yt_acik():
        try: KARSI_TAMPON.ekle(t, pcm)
        except Exception: pass
def yt_kuyruga(is_):  # → True: parça yankı tanımaya alındı (WH_Q'ya o koyacak)
    if not yt_acik() or time.time() - STATE["whisper"]["kanallar"].get("karsi", 0) > WH_AKIS_SN or not KARSI_TAMPON.paket: return False
    if "gizli_acik" in globals() and gizli_acik(): return False
    if not _YT["hazir"]: yt_isit(); return False  # numpy/scipy henüz yüklenmedi: parça beklemez, eski yoldan (metin süzgeci) gider
    is_["yt_kuyruk"] = time.time()
    try: _YT["q"].put_nowait(is_)
    except queue.Full: return False
    if not _YT["th"] or not _YT["th"].is_alive(): _YT["th"] = threading.Thread(target=_yt_dongu, daemon=True, name="yanki-tanima"); _YT["th"].start()
    return True
def yt_parca(is_):  # tek parça → karar sözlüğü ya da None (eski yol); hata günlüğe en çok 10 dk'da bir
    np_ = _yt_np()
    if np_ is None: return None
    t = time.time()
    try:
        r = yt_tani(is_["pcm"], is_["t0"], is_["t1"], KARSI_TAMPON, np_, _YT["sg"], ust=_yt_sayi("yanki_tanima_ust", YT_UST), alt=_yt_sayi("yanki_tanima_alt", YT_ALT),
                    kayma_ms=int(_yt_sayi("yanki_tanima_kayma_ms", YT_KAYMA_MS)), baglasim_db=_YT["baglasim"] if _YT["n_yanki"] >= 2 else None,
                    kisa_ust=_yt_sayi("yanki_tanima_kisa_ust", None), enerji_db=_yt_sayi("yanki_tanima_enerji_db", None))
    except Exception as e:
        if time.time() - _YT["hata_t"] > 600: _YT["hata_t"] = time.time(); print(f"YANKI TANIMA: hesap hata verdi ({e.__class__.__name__}: {str(e)[:80]}) — metin süzgeciyle sürüyor")
        return None
    yt = STATE["whisper"]["yanki_tanima"]; yt["ms"] = round((time.time() - t) * 1000, 1)
    if r and r["bolge"] == "yanki" and r.get("tutarlilik") is not None:  # kayma ve hoparlör→mikrofon bağlaşımı: yalnız güvenli yankıdan, yavaş
        a = 0.2 if _YT["n_yanki"] else 1.0; _YT["n_yanki"] += 1
        _YT["kayma"] = r["kayma_ms"] if _YT["kayma"] is None else round(_YT["kayma"] * (1 - a) + r["kayma_ms"] * a, 1)
        g = round(r["mik_db"] - r["karsi_db"], 1); _YT["baglasim"] = g if _YT["baglasim"] is None else round(_YT["baglasim"] * (1 - a) + g * a, 1)
        yt["kayma_ms"], yt["baglasim_db"] = _YT["kayma"], _YT["baglasim"]
    return r
def _yt_dongu():
    while True:
        is_ = _YT["q"].get()
        try:
            if time.time() - is_.get("yt_kuyruk", time.time()) > YT_BAYAT_SN:  # yankı tanıma bir yerde takıldı: parça daha fazla beklemesin
                STATE["whisper"]["yanki_tanima"]["geri"] += 1; WH_Q.put(is_)
                if time.time() - _YT["bayat_t"] > 600: _YT["bayat_t"] = time.time(); print(f"YANKI TANIMA: ben parçası {time.time() - is_['yt_kuyruk']:.1f} sn kuyrukta kaldı — hesapsız Whisper'a")
                continue
            son = is_.get("yt_kuyruk", time.time()) + YT_BEKLE_SN
            while KARSI_TAMPON.son < is_["t1"] + 0.15 and time.time() < son: time.sleep(0.05)  # karşı paketleri parçanın sonuna kadar gelsin
            r = None if ("gizli_acik" in globals() and gizli_acik()) else yt_parca(is_)
            yt = STATE["whisper"]["yanki_tanima"]
            if r is None: yt["geri"] += 1; WH_Q.put(is_); continue
            yt[r["bolge"]] += 1; is_["yt"] = r; is_["yt_bolge"] = r["bolge"]
            if "beta_olay" in globals(): beta_olay("yanki_tanima_" + r["bolge"])  # yalnız sayaç
            if r["bolge"] == "yanki": yt_yanki_at(is_)
            else: WH_Q.put(is_)
        except Exception as e:
            print(f"YANKI TANIMA: parça işlenemedi ({e.__class__.__name__}) — Whisper'a gidiyor"); is_.pop("yt_bolge", None); WH_Q.put(is_)
        finally: STATE["whisper"]["kuyruk"] = WH_Q.qsize()
def yt_yanki_at(is_):  # ses düzeyinde yankı: Whisper'a gitmez; metin süzgecinin attığı gibi sayılır
    STATE["whisper"]["yanki_tanima"]["atlanan_whisper"] += 1; _yanki_say("", ses=True)
    k = KANALLAR.get("ben")
    if k is not None: k.sonuclar.append((time.time(), "yanki"))  # otonom: sözsüz ses
    try: _log("whisper-isler.jsonl", {"t": round(time.time(), 2), "kanal": "ben", "sonuc": "yanki_ses", "parca_sn": round(is_["t1"] - is_["t0"], 2), "bekleme": round(time.time() - is_["kuyruga"], 2)})
    except Exception: pass
    if AYAR.get("ses_arsivi"): ses_arsivi_yaz(is_, {}, {}, "yanki_ses", "")
def _yt_karsi_sozcuk(t0, t1):  # ara bölge: zamanı ben parçasıyla çakışan karşı satırlarının bütün sözcükleri, sırayla
    with YANKI_LOCK: ks = [k for k in YANKI_KARSI if len(k) > 3 and min(k[1], t1) - max(k[0], t0) > 0]
    return [w for k in sorted(ks) for w in k[3]]
def _yt_ara_suz(is_, metin):  # → kalan metin ('' = tamamı yankı)
    yeni = yt_sozcuk_cikar(metin, _yt_karsi_sozcuk(is_["t0"], is_["t1"]))
    if yeni != metin and yeni: STATE["whisper"]["yanki_tanima"]["kirpilan"] += 1
    return yeni
# Suflor'un kendi sesi (v0.30.2, deneme 6): hoparlörden okunan sesli çeviri özü / fısıltı mikrofona girip kullanıcının adıyla satır oluyordu
# ("Eğlenceli değilse sadece bir serseri" ×3; konuşma payı, söz kesme ve DİNLE yanlış). Okuma aralığı ve sözcükleri kaydedilir; ben kanalında
# o aralıkla çakışan ve sözcükleri sırayla eşleşen satır (yankı kuralı) yazılmaz. Kulaklıkta zaten girmez.
KENDI_SES = []
# 19 Ekim test toplantısı: okunan "Ses kesikliğinin kaynağını şu an bilmiyorum" mikrofondan "<kişilik adı> sesin kesikliğinin kaynağını şu an bilin" yazıldı —
# Whisper yankıyı bozuk yazıyor (ek değişiyor, sözcük kısalıyor) ve istemdeki kişilik adını başa ekliyor; birebir eşleşme 2/5 kaldı. Yalnız kendi sesimiz için
# sözcükler kök benzerliğiyle karşılaştırılır (ortak önek ≥ 3 ve kısa olanın en çok 2 harf eksiği) ve kişilik adları sayılmaz; karşı tarafın yankı kuralı aynı.
def _kok_ayni(x, y):
    n = 0
    for a, b in zip(x, y):
        if a != b: break
        n += 1
    return n >= 3 and n >= min(len(x), len(y)) - 2
def _kendi_mi(a, b):  # a: ben satırı, b: Suflor'un okuduğu — (t0, t1, sözcükler)
    if min(a[1], b[1]) - max(a[0], b[0]) < 0.5: return False
    try: adlar = {sade(x) for k in kisilikler() for x in k.get("hitap") or []}
    except Exception: adlar = set()
    s = [w for w in a[2] if w not in adlar]; o = b[2]
    if not s or not o: return False
    d = [[0] * (len(o) + 1) for _ in range(len(s) + 1)]  # sıralı eşleşme (en uzun ortak alt dizi, kök benzerliğiyle)
    for i in range(len(s)):
        for j in range(len(o)): d[i + 1][j + 1] = d[i][j] + 1 if _kok_ayni(s[i], o[j]) else max(d[i][j + 1], d[i + 1][j])
    ortak = d[len(s)][len(o)]
    return ortak >= min(2, len(s)) and ortak / len(s) >= YANKI_KAPSAM
def kendi_ses_kaydet(metin, t0, t1):
    with YANKI_LOCK: KENDI_SES.append((t0, t1 + 1.5, _yk(metin))); del KENDI_SES[:-10]
def whisper_yaz(is_, metin, ses=None, model=None):
    kanal = is_["kanal"]; now = time.time()
    if kanal == "ben":
        m = (is_["t0"], is_["t1"], _yk(metin))
        with YANKI_LOCK: kendi = any(_kendi_mi(m, k) for k in KENDI_SES)
        if kendi:
            STATE["whisper"]["kendi_ses"] = STATE["whisper"].get("kendi_ses", 0) + 1
            if STATE["whisper"]["kendi_ses"] in (1, 10, 50): print(f"YANKI: Suflor'un okuduğu ses mikrofona girdi ({STATE['whisper']['kendi_ses']}. kez, yazılmadı) — \"{metin[:60]}\"")
            return "yanki"
    # 3 Kasım: ses kilidi (varsayılan açık) her ben parçasına "oda" işareti koyuyor, bu denetim hiç çalışmıyordu ("Bir dakika..." okumayı durdurmadı); yalnız oda kipinde atlanır
    if kanal == "ben" and not (is_.get("oda") and oda_acik()) and "okuma_dur_soz" in globals() and okuma_dur_soz(metin, is_["t0"]):  # okuma sürerken kısa durdurma sözü: hemen sus
        print(f"ASİSTAN: okurken kullanıcı '{metin[:30]}' dedi — okuma durdu"); threading.Thread(target=asistan_dur, daemon=True).start()
    karsi_akiyor = now - STATE["whisper"]["kanallar"].get("karsi", 0) < WH_AKIS_SN
    if kanal == "karsi":
        with YANKI_LOCK: YANKI_KARSI.append((is_["t0"], is_["t1"], _yk(metin), [x for x in (re.sub(r"\W+", "", sade(t)) for t in metin.split()) if x])); del YANKI_KARSI[:-20]
        _whisper_yaz(is_, metin, ses, model); _yanki_bosalt(); return "satir"
    bolge = is_.get("yt_bolge") if kanal == "ben" else None
    if bolge == "ara":  # ses düzeyinde ara bölge (çift konuşma olabilir): yalnız karşı metinde sırayla geçen sözcükler çıkar, kalan yazılır
        kalan = _yt_ara_suz(is_, metin)
        if not kalan: _yanki_say(metin); return "yanki"
        metin = kalan
    # 14 Kasım: yalnız karşı sessizken metin süzgeci ve bekletme atlanıyordu; tutarlılığı düşük ama karşı konuşurken eski metin süzgeci "artık yankıya güvence"
    # kalmıştı (artık yankı ölçülmemişti). 16 Aralık: o güvence kulaklıkta kullanıcının kısa sözlerini atıyordu → ses düzeyi "yankisiz" dediğinde (karşı sessiz
    # ya da tutarlılık düşük) metin süzgeci de bekletme de yok; "ara" bölge bekletilir, kendi süzgeciyle; bölge yoksa eski yol (yanki_metin_kurali)
    if kanal == "ben" and karsi_akiyor and bolge != "yankisiz":
        m = (is_["t0"], is_["t1"], _yk(metin))
        with YANKI_LOCK:
            if yanki_metin_kurali(bolge) and any(_yanki_mi(m, k) for k in YANKI_KARSI): _yanki_say(metin); return "yanki"
            # 28 Ekim (kullanıcı isteği): asistana seslenilen satır yankı için 4 sn bekletilmez (gecikmenin en büyük kalemiydi); gelmiş karşı satırıyla yankı denetimi yine yapılır
            hitapli = "_hitap_alt" in globals() and re.search(r"(?<!\w)" + _hitap_alt() + r"(?!\w)", metin, re.I)
            if not hitapli and _karsi_bekleniyor(is_["t0"], is_["t1"]):
                YANKI_BEKLEYEN.append((is_, metin, ses, model, now + 4.0)); threading.Timer(4.1, _yanki_bosalt).start(); return "bekletildi"
    _whisper_yaz(is_, metin, ses, model); return "satir"
def _whisper_yaz(is_, metin, ses=None, model=None):
    if "gizli_acik" in globals() and gizli_acik(): return  # v0.89.1: gizli toplantıda satır yazılmaz (kuyrukta kalmış parça dahil)
    kanal = is_["kanal"]; k = KANALLAR.get(kanal)
    if k: k.onceki = (k.onceki + " " + metin)[-300:]
    STATE["whisper"]["satir"] += 1; STATE["whisper"]["kanal_son_satir"][kanal] = time.time()
    kume = (model or {}).get("kume") if kanal == "karsi" else None
    if kume: kume_parca(is_["t0"], is_["t1"], kume); kume_iz_ekle(kume, (model or {}).get("iz"), max(0.0, is_["t1"] - is_["t0"]))
    kim = (oda_kim((model or {}).get("iz"), max(0.0, is_["t1"] - is_["t0"]), metin, oda_acik()) if is_.get("oda") else ben_adi()) if kanal == "ben" else \
        (kume_adi(kume) if kume else hafiza_tek((model or {}).get("iz"), max(0.0, is_["t1"] - is_["t0"]))) or konusmaci_karsi(is_["t0"], is_["t1"], kume)
    # ses kilidi (11 Ekim): kullanıcı kanalındaki "Claude:" komutu sesi kullanıcının profiline benzemiyorsa (yanındaki biri) işaretlenir;
    # izle satırı "⚠ses" ile verir, toplantı oturumu komut saymaz. "Odadaki kişi" satırı zaten kullanıcının değildir.
    komut_ses = None
    if kanal == "ben" and (HITAP_RX.search(metin) or re.search(r"(^|[.!?…]\s+)claude\b", metin, re.I)):
        b = ODA.get("son_b") if is_.get("oda") else None
        if kim == ODA_AD or (b is not None and b < ODA_ESIK):
            komut_ses = "uymuyor"; print(f"SES KİLİDİ: 'Claude:' komutu kullanıcının sesine benzemiyor (benzerlik {b if b is not None else '-'}) — komut sayılmaz")
        elif b is not None: komut_ses = "uyuyor"
    ta = taslak_tuket(kanal, is_["t1"], metin)
    # satır başına gecikme bileşenleri (sn) — kuyruk bekleme, işçiye gidiş-dönüş, işçinin kendi süresi, ses işçisi
    # bekleme, yankı bekletmesi, toplam (parça sonu → yazım). olcum.py toplanti bunları ayrı ayrı özetler.
    t_now = time.time(); g = lambda a, b: round(is_[b] - is_[a], 2) if is_.get(a) and is_.get(b) else None
    gec = {"kuyruk": g("kuyruga", "t_al"), "whisper": g("t_al", "t_wh"), "isci": is_.get("isci_sn"), "ses": g("t_wh", "t_ses"),
           "yanki": round(t_now - is_["t_ses"], 2) if is_.get("t_ses") else None, "toplam": round(t_now - is_["t1"], 2), "q": is_.get("q_n"), **({"birlesik": is_["birlesik"]} if is_.get("birlesik") else {})}
    ingest({"meeting": {"title": is_["baslik"]}, "source": "whisper", "capturedAt": datetime.datetime.utcnow().isoformat(timespec="milliseconds") + "Z",
            "entries": [{"id": is_["id"], "speaker": kim, "time": datetime.datetime.fromtimestamp(is_["t0"]).strftime("%H:%M:%S"), "text": metin,
                         "seen": datetime.datetime.utcfromtimestamp(is_["t1"]).isoformat(timespec="milliseconds") + "Z", "kanal": kanal,
                         "t0": round(is_["t0"], 2), "t1": round(is_["t1"], 2), **({"komut_ses": komut_ses} if komut_ses else {}), **({"sayi_suphe": True} if (model or {}).get("sayi_suphe") else {}),
                         **({"_benzerlik": ODA["son_b"]} if kanal == "ben" and is_.get("oda") and ODA.get("son_b") is not None else {}),  # 3 Kasım: okuma_ustune_soz (dosyaya yazılmaz)
                         **({"kume": kume} if kume else {}), **({k: model[k] for k in ("iz", "bol") if model.get(k)} if kanal == "karsi" and model else {}),  # # v0.8.3: parça sınırları (epoch) — cevap gecikmesi, söz kesme
                         **({"taslak": datetime.datetime.utcfromtimestamp(ta).isoformat(timespec="milliseconds") + "Z"} if ta else {}), "gec": gec,
                         **({"ses": dict(ses, hiz=round(len(metin.split()) / max(0.5, ses.get("sure") or 0) * 60),
                                                  **({"benzer": ODA["son_b"]} if kanal == "ben" and is_.get("oda") and ODA.get("son_b") is not None else {}))} if ses else {})}]})
    # ses sinyalleri + hız (kelime/dk); benzer = kullanıcı kanalında parçanın kullanıcı profiline benzerliği (oda kapalıyken de; ODA_ESIK'i gerçek
    # toplantıda ölçmek için — Deneme 9'da odadaki ses −35…−42 dB, perde 220–290 Hz; kullanıcı −12…−20 dB, 125–150 Hz; profil benzerliği kayıtta yoktu)
