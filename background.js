// Servis çalışanı: rozet (badge), bildirim, v0.7.0 kanıt ekran görüntüsü
let state = { ok: null, at: 0, meeting: "", failCount: 0, queued: 0 };
// arayüz dili (tr/en) — bildirim ve şerit toast metinleri. İçerik betiği ve popup aktarıcının /status "arayuz_dili"
// alanını chrome.storage.local "dil"e yazar; burada yalnız okunur (yoksa "tr"). Aktarıcıya giden metinler (/olay) çevrilmez.
let DIL = "tr";
chrome.storage.local.get({ dil: "tr" }, v => { DIL = v.dil === "en" ? "en" : "tr"; });
chrome.storage.onChanged.addListener((ch, alan) => { if (alan === "local" && ch.dil) DIL = ch.dil.newValue === "en" ? "en" : "tr"; });
importScripts("pano/dil.js");  // arayüz metinlerinin İngilizcesi (tek kaynak)
importScripts("yerel-anahtar.js");  // v0.14.0 yerel anahtar: aktarıcıya giden fetch'e başlık
const EN = globalThis.SUFLOR_EN || {};
function L(s, v) { let t = DIL === "en" && EN[s] || s; if (v) for (const k in v) t = t.split("{" + k + "}").join(v[k]); return t; }
// toplantı sekmesi adresleri manifest'ten — platform dosyası (platform-*.js) yükleyen içerik betiği girdileri.
// Yeni platform yalnız manifest'e eklenir. tabs.query kalıbında port olmaz (test sayfası 127.0.0.1:8797 → 127.0.0.1).
const TOPLANTI_URL = [...new Set(chrome.runtime.getManifest().content_scripts
  .filter(cs => (cs.js || []).some(j => j.startsWith("platform-"))).flatMap(cs => cs.matches).map(m => m.replace(/:\d+\//, "/")))];
// Faz B (v0.149.0): içerik betiği sekme kimliğini sorar — aktarıcı eklenti durumunu sekme başına tutar (Teams ana sayfası çağrıdaki Meet'i ezmesin);
// aynı sekmenin bütün çerçeveleri aynı kimliği gönderir
chrome.runtime.onMessage.addListener((msg, sender, reply) => { if (msg.type === "sekme") reply({ id: sender.tab ? sender.tab.id : null }); });
chrome.runtime.onMessage.addListener((msg, sender) => {
  if (msg.type === "status") {
    state = Object.assign(state, msg);
    if (sender.tab && msg.call) { callTab = sender.tab.id; callAt = Date.now(); }  // toplantıdaki sekme
    const queued = msg.queued || 0;
    // rozet yalnız eylem gerektiğinde: bekleyen satır sayısı ya da "!" (aktarıcıya ulaşılamıyor); her şey yolundayken boş
    chrome.action.setBadgeText({ text: queued ? String(Math.min(queued, 99)) : (msg.ok ? "" : "!") });
    chrome.action.setBadgeBackgroundColor({ color: "#b3412e" });
  }
  if (msg.type === "kanit") kanit(sender.tab, msg.kaynak, msg.istek, msg.not);
  if (msg.type === "otoKare") otoKare(sender.tab, msg.maske, msg.bolge);
  if (msg.type === "otoKareArka") otoKareArka(sender.tab, msg.g);
  if (msg.type === "whisperKarsi") karsiBaslat(null, "popup");       // popup düğmesi (eklenti çağrıldı: izin var)
  if (msg.type === "whisperKarsiDur") offDur();                       // toplantıdan çıkıldı
  if (msg.type === "offBitti") karsiTab = null;
});
// Üç kısayol (manifest "commands"): Option + Shift + K kanıt — hangi pencere önde olursa olsun Teams sekmesini çeker, pano öndeyken
// de çalışır; Option + Shift + O "Ne diyeyim?" (tek cümlelik replik); Option + Shift + M sessiz (10 dk kart yok, tekrar basınca kapanır). ⭐ önemli an
// panoda düğme; karşı tarafın sesi yerel ses yardımcısında (yedek: popup).
chrome.commands.onCommand.addListener(cmd => { if (cmd === "kanit") kanit(null, "kisayol"); if (cmd === "ozet" || cmd === "sessiz") komut(cmd); });
// "Ne diyeyim?" ve sessiz (kısayol) — "Suflor, …" sesli komutlarının yerine.
// Onay şeritte aktarıcının "komut" alanından gelir (Teams'te yeşil toast); aktarıcıya ulaşılamazsa bildirim.
async function komut(tur) {
  try {  // toplantı adı gönderilmez: aktarıcı süren toplantıya yazar (sekme başlığı "Calendar" olabiliyor)
    const r = await fetch((await relayAdr()) + "/komut", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tur }) });
    if (!r.ok) throw new Error("aktarıcı HTTP " + r.status);
  } catch (e) {
    chrome.notifications.create({ type: "basic", iconUrl: "icons/128.png", title: "Suflor.me", message: L(tur === "onemli" ? "Önemli an işaretlenemedi: " : tur === "sessiz" ? "Sessiz açılamadı: " : "Ne diyeyim? istenemedi: ") + (/Failed to fetch/i.test(String(e)) ? L("aktarıcıya ulaşılamadı (127.0.0.1:8765)") : L(String(e.message || e))) });
  }
}

// Whisper karşı kanal: Teams sekmesinin sesi (diğer katılımcılar). chrome.tabCapture yalnız kullanıcı eklentiyi
// çağırınca (popup düğmesi) izin verir; akış offscreen belgesinde işlenir (servis çalışanında ses yok).
let karsiTab = null, callTab = null, callAt = 0;
async function offscreenAc() {
  const var_ = await chrome.runtime.getContexts({ contextTypes: ["OFFSCREEN_DOCUMENT"] });
  if (var_.length) return;
  await chrome.offscreen.createDocument({ url: "offscreen.html", reasons: ["USER_MEDIA"], justification: "Teams toplantı sesini yerel Whisper aktarıcısına (127.0.0.1) vermek" });
}
function bilgi(tab, text, renk, ms) { if (tab) chrome.tabs.sendMessage(tab.id, { type: "bilgi", text, renk, ms }, { frameId: 0 }).catch(() => {}); }
// adres önce bu tarayıcının yerel ayarından (çalışma alanı seçimi), yoksa eski eşitlenen ayardan
// Seçim yoksa aktarıcılar yoklanır: tek aktarıcı → o; birden fazla → hata (yanlış alana kanıt yazılmasın); hiç yok → eski ayar.
// (güvenlik denetimi O3) aktarıcı adresi yalnız bu Mac (127.0.0.1/localhost, port 1024–65535) — döküm başka yere gitmesin
const RELAY_VARSAYILAN = "http://127.0.0.1:8765";
function relayGecerli(a) { const m = /^http:\/\/(127\.0\.0\.1|localhost):(\d{4,5})\/?$/.exec(String(a || "").trim()); return m && +m[2] >= 1024 && +m[2] <= 65535 ? `http://${m[1]}:${m[2]}` : null; }
// anahtar alınamadıysa nedeni (Chrome'un hata metni + eklenti kimliği) aktarıcı günlüğüne 10 dk'da bir — kimlik yardımcı tanımındakiyle
// tutmuyorsa ayara "eklenti_kimlik" eklenir. Kimlik gizli değil; anahtar gönderilmez.
let anahtarOlay = 0;
// yoklamada 401 de "aktarıcı burada" sayılır (v0.14: anahtarsız okuma 401) — yoksa yardımcısız eklenti kendi aktarıcısını görmez,
// aynı Mac'teki diğer hesabın eski aktarıcısını tek aday sanıp ona yazar
async function relayAdr() {
  const k = await SuflorAnahtar.al(); if (k) return `http://127.0.0.1:${k.port}`;  // v0.14.0: yardımcı bu kullanıcının aktarıcısını söyler
  if (Date.now() - anahtarOlay > 600000) { anahtarOlay = Date.now(); setTimeout(() => relayAdr().then(r => fetch(r + "/olay", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tur: "anahtar", metin: `yerel anahtar alınamadı: ${SuflorAnahtar.hata() || "?"} · eklenti ${chrome.runtime.id}` }) })).catch(() => {}), 0); }
  const l = relayGecerli((await chrome.storage.local.get({ relay: null })).relay); if (l) return l;
  const bul = (await Promise.all([8765, 8766, 8767, 8768].map(async p => { try { const c = new AbortController(); setTimeout(() => c.abort(), 800); const r = await fetch(`http://127.0.0.1:${p}/status`, { signal: c.signal }); return r.ok || r.status === 401 ? `http://127.0.0.1:${p}` : null; } catch (e) { return null; } }))).filter(Boolean);
  if (bul.length > 1) throw new Error("Çalışma alanı seçilmedi — Suflor.me simgesine tıklayıp seç.");
  if (bul.length === 1) chrome.storage.local.set({ relay: bul[0], relayOto: true });  // tek aktarıcı kendiliğinden kaydedilir (content.js ile aynı)
  return bul[0] || relayGecerli((await chrome.storage.sync.get({ relay: RELAY_VARSAYILAN })).relay) || RELAY_VARSAYILAN;
}
async function karsiBaslat(hint, kaynak) {
  const tab = await toplantiSekmesi(hint);
  if (!tab) return chrome.notifications.create({ type: "basic", iconUrl: "icons/128.png", title: "Suflor.me Whisper", message: L("Açık toplantı sekmesi yok (Teams).") });
  let relay; try { relay = await relayAdr(); } catch (e) { return bilgi(tab, L(e.message), "#b26a00", 10000); }  // alan seçilmedi
  const olay = metin => fetch(relay + "/olay", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tur: "whisper-karsi", metin }) }).catch(() => {});
  // (2 Ekim denemesi) ikinci basış "Cannot capture a tab with an active stream" kırmızısı veriyordu — zaten açık
  if (karsiTab === tab.id) return bilgi(tab, L("Karşı tarafın sesi zaten yazılıyor"), "#1b8a3a", 3000);
  try {
    let id;
    try { id = await chrome.tabCapture.getMediaStreamId({ targetTabId: tab.id }); }
    catch (e) {
      // Chrome yalnız eklentinin çağrıldığı (öndeki) sekmeyi verir. Teams sekmesi arkadaysa öne getir, bir kez daha bastır.
      if (/active stream/i.test(String(e))) { karsiTab = tab.id; return bilgi(tab, L("Karşı tarafın sesi zaten yazılıyor"), "#1b8a3a", 3000); }
      if (tab.active) throw e;
      await chrome.tabs.update(tab.id, { active: true }); await chrome.windows.update(tab.windowId, { focused: true }).catch(() => {});
      bilgi(tab, L("Toplantı sekmesini öne getirdim — karşı tarafın sesi için Suflor.me simgesi → Karşı taraf → Aç'a bir kez daha bas"), "#1b6ef3", 10000);
      return olay(`öne getirildi (${kaynak}): Teams sekmesi arkadaydı, ikinci basış bekleniyor`);
    }
    await offscreenAc();
    const title = (tab.title || "").replace(/^\(\d+\)\s*/, "").split("|").map(x => x.trim()).filter(Boolean).slice(-2, -1)[0] || "Toplantı";
    chrome.runtime.sendMessage({ type: "offBasla", id, relay, title }).catch(() => {});
    karsiTab = tab.id; bilgi(tab, L("Whisper: karşı tarafın sesi de yazılıyor"), "#1b8a3a", 4000);
  } catch (e) {
    const err = String(e.message || e).slice(0, 160);
    bilgi(tab, L("Whisper karşı taraf açılamadı: ") + err, "#b00020", 8000);
    olay(`açılamadı (${kaynak}): ${err}`);
  }
}
function offDur() { if (karsiTab == null) return; karsiTab = null; chrome.runtime.sendMessage({ type: "offDur" }).catch(() => {}); }
chrome.tabs.onRemoved.addListener(id => { if (id === karsiTab) offDur(); });

// Kanıt: Teams sekmesinin görünen alanı PNG olarak aktarıcıya gider (kanit/<toplantı>/…png). Akış durmaz:
// diyalog yok; şerit ve uyarı çekim anında gizlenir, sonra 2 sn'lik yeşil onay. Çekim yalnız sekme penceresinde öndeyse
// mümkün (Chrome kısıtı); değilse kırmızı uyarı + bildirim.
let busy = false;
async function toplantiSekmesi(hint) {
  if (hint && hint.id != null) return hint;
  const tabs = await chrome.tabs.query({ url: TOPLANTI_URL });
  if (!tabs.length) return null;
  const [focused] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
  if (focused && tabs.some(t => t.id === focused.id)) return focused;
  // toplantıdaki sekme (son 30 sn'de "call" bildirdi) — takvim/sohbet sekmesi ondan sonra gelir
  const call = Date.now() - callAt < 30000 && tabs.find(t => t.id === callTab);
  if (call) return call;
  const act = tabs.filter(t => t.active); // penceresinde önde olan Teams sekmeleri; en son kullanılan
  return (act.length ? act : tabs).sort((a, b) => (b.lastAccessed || 0) - (a.lastAccessed || 0))[0];
}
function hata(tab, err) {
  kanitOlay("hata: " + err);  // aktarıcı günlüğüne Türkçe; kullanıcıya gösterilen hâli L() ile
  chrome.notifications.create({ type: "basic", iconUrl: "icons/128.png", title: L("Suflor.me — kanıt kaydedilemedi"), message: L(err) });
  if (tab) chrome.tabs.sendMessage(tab.id, { type: "kanitBitti", ok: false, err: L(err) }, { frameId: 0 }).catch(() => {});
}
// 1 Ekim 22:5x şerit 📷 kanıtı aktarıcıya hiç ulaşmadı (günlükte iz yok) — olası neden: yanıtlanmayan bir mesaj
// "busy"yi kilitli bıraktı. Artık 15 sn'de kilit açılır, şeridin hazırlık yanıtı 1,5 sn beklenir, her hata günlüğe gider.
let busyAt = 0;
function kanitOlay(metin) { relayAdr().then(r => fetch(r + "/olay", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tur: "kanit", metin }) })).catch(() => {}); }
async function kanit(hint, kaynak, istek, not) {
  if (busy && Date.now() - busyAt < 15000) return kanitOlay(`${kaynak}: önceki çekim sürüyor, atlandı`);
  busy = true; busyAt = Date.now();
  let tab = null;
  try {
    tab = await toplantiSekmesi(hint);
    if (!tab) return hata(null, "Açık toplantı sekmesi yok (Teams).");
    // Teams sekmesi penceresinde arkadaysa (pano/başka sekme önde) bir an öne getir, çek, eski sekmeye dön
    let geri = null;
    if (!tab.active) {
      const w = await chrome.windows.get(tab.windowId).catch(() => null);
      if (w && w.state === "minimized") return hata(tab, "Toplantı penceresi simge durumunda — pencereyi açıp tekrar dene.");
      [geri] = await chrome.tabs.query({ active: true, windowId: tab.windowId });
      await chrome.tabs.update(tab.id, { active: true });
      await new Promise(r => setTimeout(r, 700));  // sayfa yeniden çizilsin
    }
    let info = {};
    try { info = await Promise.race([chrome.tabs.sendMessage(tab.id, { type: "kanitHazirla" }, { frameId: 0 }), new Promise(r => setTimeout(() => r(null), 1500))]) || {}; } catch (e) { /* betik yok: şerit de yok, doğrudan çek */ }
    let png;
    try { png = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "png" }); }
    finally {
      chrome.tabs.sendMessage(tab.id, { type: "kanitBitti", ok: null }, { frameId: 0 }).catch(() => {});
      if (geri) chrome.tabs.update(geri.id, { active: true }).catch(() => {});
    }
    const relay = await relayAdr();
    const r = await fetch(relay + "/kanit", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ png, meeting: info.meeting || { title: (tab.title || "").split("|").slice(-2, -1)[0]?.trim() || "Toplantı" }, kaynak, istek, not, w: info.w, h: info.h, paylasim: info.paylasim || null }) });
    const j = await r.json().catch(() => ({}));
    if (kaynak === "oto") {  // kendiliğinden kanıt: toast ve bildirim yok, yalnız günlük
      if (j.sinir && !OTO.sinir) { OTO.sinir = true; kanitOlay("oto: toplantı sınırı doldu, kendiliğinden kanıt durdu"); }
      else if (!j.ok) kanitOlay("oto: " + (j.err || "aktarıcı HTTP " + r.status));
      return;
    }
    if (!r.ok || !j.ok) return hata(tab, j.err || ("aktarıcı HTTP " + r.status));
    if (!j.dup) chrome.tabs.sendMessage(tab.id, { type: "kanitBitti", ok: true, n: j.n, kucuk: j.kucuk || null }, { frameId: 0 }).catch(() => {});
  } catch (e) {
    if (kaynak === "oto") return kanitOlay("oto: " + String(e.message || e).slice(0, 160));
    hata(tab, /Failed to fetch/i.test(String(e)) ? "Aktarıcıya ulaşılamadı (çalışma alanının aktarıcısı kapalı)." : String(e.message || e).slice(0, 160));
  } finally { busy = false; }
}
// Ekran paylaşımı kaydı (eski "yaparken kaydet"; aktarıcı paylaşım sürerken açar): içerik betiği 1,5 sn'de bir çağırır. Sekme penceresinde
// öndeyse küçük JPEG çekilir, 64×36 gri ızgaraya indirilir. Sekme arkadaysa hiç çekilmez (kendiliğinden kanıt için sekme öne getirilmez).
// 5 Kasım (v0.187.0) yeni kural — 4 Kasım gerçek toplantısında açılır pencere kapanınca dönüş kaydedilmedi, aynı ekran da tekrar tekrar
// kaydedildi. İki kök neden: (1) karşılaştırma bütün sekmedeydi; canlı altyazı ve kameralar her an değiştiği için "durgun" anı rastgele
// geliyor, paylaşılan alandaki küçük değişim (sekmenin %35'i içinde açılır pencere) %6 eşiğine yetmiyordu. (2) "Değişti" yalnız bir önceki
// kareye göreydi, kaydedilenlerle hiç karşılaştırılmıyordu. Şimdi:
//  · Izgara yalnız paylaşılan içeriğin bölgesinden (içerik betiğinin `bolge`si; yoksa eski gibi bütün sekme, şerit/uyarı maskeli).
//  · Ekran durumu = iki ardışık karede (≥ 1,5 sn) hücrelerin < %1,5'i değişen görüntü (kararlı).
//  · Kararlı durum SON kaydedilenden belirgin farklıysa (hücrelerin ≥ %6'sı) kaydedilir; son kaydedilenle aynıysa kaydedilmez (aynı ekran
//    tekrar tekrar kaydedilmez — kare sayısından bağımsız). Açılır pencere kapanıp önceki ekrana dönünce son kaydedilen açılır pencere olduğu
//    için dönüş de kaydedilir.
//  · Dönüş = son 8 kaydın birine (sonuncusu dışında) eş durum. Dönüşler 2 dk'da en çok 3 (iki ekran arasında gidip gelme görüntü sayısını
//    patlatmasın); aşılırsa dönüş kaydedilmez, bir sonraki gerçekten yeni ekran yine kaydedilir.
//  · Bölge yoksa ayrıca iki kare arasında belirgin sıçrama (≥ %6) gerekir: altyazının yavaş birikimi kayıt üretmesin.
//  · Güvenlik ağı (10 Aralık): kararlı ekran son kaydedilenden ≥ %3,5 ama < %6 farklıysa ve son kayıttan ≥ 45 sn geçmişse yine kaydedilir
//    (kaydın `yedek` alanı true; dönüş sayılmaz). Bölgesizde (altyazı birikimi) çalışmaz.
//  · Izgara 64×36 → 128×72, durgunluk eşiği %1,5 → %2 (10 Aralık): 9 Aralık gerçek toplantısında koyu temalı yönetim sayfasında sayfa içi sekme
//    değişimi 64×36'da %3,4–7,8 farklı çıktı (çoğu %6'nın altı) ve 69 sn hiç görüntü alınmadı. Gerçek görüntülerle ölçüm: 128×72'de aynı değişimler
//    %8,2–17; aynı ekranın iki anı (imleç/satır vurgusu) %4,2, birebir aynı %0 — %6 eşiği ayırıyor, %4,2'lik oynama yedek eşiğine (%3,5) takılabilir
//    ama 45 sn aralıkla en çok kayıt başına bir görüntü üretir.
//  · İki kayıt arası en az 10 sn (bekleyen durum kaybolmaz: süre dolunca hâlâ farklıysa kaydedilir); toplantı başına 200 sınırı aktarıcıda.
// 15 sn kare gelmezse (sekme arkada) yalnız kare karşılaştırması baştan başlar, kayıt geçmişi kalır (geri gelince aynı ekran yeniden
// kaydedilmez); 30 dk kare gelmezse (yeni toplantı) geçmiş ve sınır işareti de sıfırlanır.
const OTO_W = 128, OTO_H = 72, OTO_FARK = 24, OTO_DEGISIM = 0.06, OTO_DURGUN = 0.02, OTO_ARA = 10000, OTO_YEDEK_FARK = 0.035, OTO_YEDEK_ARA = 45000,
  OTO_GECMIS = 8, OTO_DONUS_PENCERE = 120000, OTO_DONUS_EN_COK = 3, OTO_BOS = 15000, OTO_SIFIR = 30 * 60000;
// OTO-KARAR-BAS (saf karar; test/ekran-oto.py bu bloğu headless Chrome'da sınar)
function otoYeni() { return { kare: null, bolgeli: null, kayit: [], son: 0, donus: [], t: 0, sinir: false, degisti: true }; }
function otoOran(a, b) { let n = 0; for (let i = 0; i < a.length; i++) if (Math.abs(a[i] - b[i]) > OTO_FARK) n++; return n / a.length; }
// D: durum, g: ızgara (Uint8Array), bolgeli: ızgara paylaşılan bölgeden mi, simdi: ms → null | { donus: bool, kayit: n } (kaydet)
function otoKarar(D, g, bolgeli, simdi) {
  if (simdi - D.t > OTO_SIFIR) Object.assign(D, otoYeni());
  else if (simdi - D.t > OTO_BOS) { D.kare = null; D.degisti = true; }
  D.t = simdi;
  const once = D.kare && D.bolgeli === bolgeli ? D.kare : null; D.kare = g; D.bolgeli = bolgeli;
  if (!once) { D.degisti = true; return null; }  // ilk kare
  const oynak = otoOran(g, once);
  if (oynak >= OTO_DEGISIM) D.degisti = true;
  if (oynak >= OTO_DURGUN || D.sinir) return null;  // ekran hâlâ değişiyor
  // bölgesiz (bütün sekme): altyazı/kamera yavaş yavaş birikip "son kayıttan farklı" olmasın — iki kare arasında belirgin bir sıçrama da gerekir
  if (!bolgeli && !D.degisti) return null;
  const es = D.kayit.filter(k => k.bolgeli === bolgeli);
  const son = es[es.length - 1];
  let yedek = false;
  if (son) {
    const fark = otoOran(g, son.g);
    if (fark < OTO_DEGISIM) {
      // güvenlik ağı: küçük ama kalıcı değişim (koyu tema, sayfa içi sekme) uzun süre kaydedilmezse bir kez al; bölgesizde altyazı birikimi sayılır, çalışmaz
      if (!(bolgeli && fark >= OTO_YEDEK_FARK && simdi - D.son >= OTO_YEDEK_ARA)) { D.degisti = false; return null; }
      yedek = true;
    }
  }
  if (simdi - D.son < OTO_ARA) return null;  // çok erken: durum bekler, süre dolunca yeniden bakılır
  const donus = !yedek && es.slice(0, -1).some(k => otoOran(g, k.g) < OTO_DEGISIM);
  if (donus) {
    D.donus = D.donus.filter(t => simdi - t < OTO_DONUS_PENCERE);
    if (D.donus.length >= OTO_DONUS_EN_COK) return null;
    D.donus.push(simdi);
  }
  D.kayit.push({ g, bolgeli, t: simdi }); if (D.kayit.length > OTO_GECMIS) D.kayit.shift();
  D.son = simdi; D.degisti = false; return { donus, yedek, kayit: D.kayit.length };
}
// OTO-KARAR-SON
const OTO = otoYeni();
async function otoKare(tab, maske, bolge) {
  if (!tab || !tab.active || busy) return;
  const b = bolge && bolge.w > 0.05 && bolge.h > 0.05 ? bolge : null;
  let g;
  try {
    const jpg = await chrome.tabs.captureVisibleTab(tab.windowId, { format: "jpeg", quality: 40 });
    const bmp = await createImageBitmap(await (await fetch(jpg)).blob());
    const c = new OffscreenCanvas(OTO_W, OTO_H), x = c.getContext("2d", { willReadFrequently: true });
    if (b) x.drawImage(bmp, b.x * bmp.width, b.y * bmp.height, b.w * bmp.width, b.h * bmp.height, 0, 0, OTO_W, OTO_H);
    else x.drawImage(bmp, 0, 0, OTO_W, OTO_H);
    bmp.close();
    const d = x.getImageData(0, 0, OTO_W, OTO_H).data; g = new Uint8Array(OTO_W * OTO_H);
    for (let i = 0; i < g.length; i++) g[i] = (d[i * 4] * 77 + d[i * 4 + 1] * 150 + d[i * 4 + 2] * 29) >> 8;
    for (const m0 of maske || []) {  // şerit/uyarı: bölge varsa bölgeye göre koordinat
      const m = b ? { x: (m0.x - b.x) / b.w, y: (m0.y - b.y) / b.h, w: m0.w / b.w, h: m0.h / b.h } : m0;
      const x0 = Math.max(0, Math.floor(m.x * OTO_W)), x1 = Math.min(OTO_W, Math.ceil((m.x + m.w) * OTO_W));
      const y0 = Math.max(0, Math.floor(m.y * OTO_H)), y1 = Math.min(OTO_H, Math.ceil((m.y + m.h) * OTO_H));
      for (let y = y0; y < y1; y++) if (x1 > x0) g.fill(0, y * OTO_W + x0, y * OTO_W + x1);
    }
  } catch (e) { return; }  // sekme o an çekilemiyor (pencere simge durumunda ya da sayfa değişiyor): sonraki karede
  const k = otoKarar(OTO, g, !!b, Date.now());
  if (k) return kanit(tab, "oto", null, k.donus ? "dönüş: önceki ekrana dönüldü" : k.yedek ? "küçük değişim (yedek)" : null);
}
// Sekme arkadayken (10 Aralık): içerik betiği kareyi paylaşılan video öğesinin akışından alır, 128×72 gri ızgarayı (aynı formül) yollar;
// karar aynı durumla (OTO) verilir — önde/arkada geçişte bir fazla kayıt olabilir. Kayıt çıkarsa tam çözünürlüklü PNG içerik betiğinden
// istenir ve kanıt ucuna "oto" olarak gider. Görüntünün tamamı paylaşılan içerik: bölge {0,0,1,1}. Şerit gizleme, toast, bildirim yok;
// sekme öne getirilmez. Gizli toplantı, ekran_oto ve 200 sınırı aktarıcının /kanit kuralında.
let arkaBusy = false;
async function otoKareArka(tab, g0) {
  if (!tab || busy || arkaBusy || !Array.isArray(g0) || g0.length !== OTO_W * OTO_H) return;
  const k = otoKarar(OTO, Uint8Array.from(g0), true, Date.now());
  if (!k) return;
  arkaBusy = true;
  try {
    const not = ["sekme arkadayken (görüntü akışından)", k.donus ? "dönüş: önceki ekrana dönüldü" : k.yedek ? "küçük değişim (yedek)" : ""].filter(Boolean).join(" · ");
    const r0 = await Promise.race([chrome.tabs.sendMessage(tab.id, { type: "otoArkaPng" }, { frameId: 0 }), new Promise(r => setTimeout(() => r(null), 5000))]).catch(() => null);
    if (!r0 || !r0.png) return kanitOlay("oto: arka sekme görüntüsü alınamadı");
    const r = await fetch((await relayAdr()) + "/kanit", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ png: r0.png, meeting: r0.meeting || { title: "Toplantı" }, kaynak: "oto", istek: null, not, w: r0.w, h: r0.h, paylasim: { olcek: 1, bolge: { x: 0, y: 0, w: 1, h: 1 } } }) });
    const j = await r.json().catch(() => ({}));
    if (j.sinir && !OTO.sinir) { OTO.sinir = true; kanitOlay("oto: toplantı sınırı doldu, kendiliğinden kanıt durdu"); }
    else if (!j.ok) kanitOlay("oto: " + (j.err || "aktarıcı HTTP " + r.status));
  } catch (e) { kanitOlay("oto: " + String(e.message || e).slice(0, 160)); }
  finally { arkaBusy = false; }
}
// toplantı hatırlatması: dakikada bir aktarıcının takvimine bakar (Mac Takvim, Suflor Takvim yardımcısı). Bir toplantı
// ≤ 5 dk sonra başlıyorsa ve Claude bu alanda izlemiyorsa bildirim: "Suflor'u başlat" (Terminal'de /toplanti) · "Panoyu aç".
// Her toplantı için bir kez. Çalışma alanı seçilmemişse (iki aktarıcı) bildirim yok.
chrome.alarms.create("takvim", { periodInMinutes: 1 });
const bildirilen = new Set();
chrome.alarms.onAlarm.addListener(a => { if (a.name === "takvim") takvimBak(); if (a.name === "nabiz") nabizYokla(); });
// yüklenince ve Chrome açılınca hemen bir kez (sihirbazın eklenti adımı dakikayı beklemesin)
// "Aktarım açık" anahtarı popup'tan kalktı (v0.13.28): kapalı kalmışsa bir kez açılır, yoksa geri açmanın yolu olmaz
chrome.runtime.onInstalled.addListener(() => chrome.storage.sync.set({ enabled: true }));
chrome.runtime.onInstalled.addListener(() => takvimBak()); chrome.runtime.onStartup.addListener(() => takvimBak());
// nabız yedeği: 3 Ekim denemesinde Teams sekmesinin nabzı ~7 dk kesildi (mikrofon sesi akarken). 30 sn'de bir her
// toplantı sekmesinin üst çerçevesine "nabiz" mesajı; içerik betiği ping() atar (mesaj, kısılan zamanlayıcıyı beklemez).
// Yanıt yoksa (betik yüklü değil / bağlam koptu) aktarıcı günlüğüne bir kez yazılır; sekme yeniden yanıt verince yine.
// v0.255.1 (beta #89/#90): yüklenmekte olan sekme atlanır (25 Kasım 23:40: yeni açılan Meet sayfasında betik document_idle'ı beklerken
// "Receiving end does not exist" yanlış alarmdı). Yüklenmiş sekme art arda iki yoklamada (≥30 sn) yanıt vermezse içerik betiği ve platform
// dosyası manifest sırasıyla o sekmeye yeniden yüklenir (eklenti güncellendi/yeniden yüklendi, sekme eskisinden kaldı). Sekme yenilenmez
// (toplantı bölünür); yükleme tutmazsa günlük + panodaki "Mikrofonun yazılmıyor" uyarısı (aktarici/saglik.py ben_kopuk).
chrome.alarms.create("nabiz", { periodInMinutes: 0.5 });
const sessizSekme = new Set(), nabizHata = new Map(), yuklemeDenendi = new Map();
const YUKLEME_ARA_MS = 5 * 60 * 1000;  // aynı sekmeye en çok 5 dk'da bir yeniden yükleme
function kalipUyar(kalip, url) {  // manifest eşleme kalıbı → bu adres uyar mı (kalıpta port varsa o port; test sayfası 127.0.0.1:8797, pano 8799 değil)
  if (kalip === "<all_urls>") return /^(https?|file):/.test(url);
  const m = /^(\*|https?|file):\/\/([^/]*)(\/.*)$/.exec(kalip); if (!m) return false;
  const rx = s => s.replace(/[.+?^${}()|[\]\\]/g, "\\$&").replace(/\*/g, ".*");
  const host = m[2], hostRx = host === "*" ? "[^/]*" : host.startsWith("*.") ? "([^/]*\\.)?" + rx(host.slice(2)) : rx(host);
  return new RegExp("^" + (m[1] === "*" ? "https?" : m[1]) + "://" + hostRx + (/:\d+$/.test(host) ? "" : "(:\\d+)?") + rx(m[3]) + "$").test(url);
}
async function betikYenidenYukle(t) {  // → yüklenen dosya sayısı; hata atarsa çağıran günlüğe yazar
  const girdiler = chrome.runtime.getManifest().content_scripts.filter(cs => (cs.matches || []).some(k => kalipUyar(k, t.url || "")));
  if (!girdiler.some(cs => (cs.js || []).some(j => j.startsWith("platform-")))) return 0;
  // içerik betiğine "arka plan yeniden yüklüyor" işareti (yalıtılmış dünya): eski sürümün bayrağı ölü betikte de kalır; işaret yeni örneği kurdurur
  await chrome.scripting.executeScript({ target: { tabId: t.id, allFrames: true }, func: () => { window.__suflorYenidenYukle = Date.now(); } }).catch(() => {});
  let n = 0;
  for (const cs of girdiler) {  // manifest sırası: dil.js → yerel-anahtar.js → platform-<ad>.js → content.js; sayfa bağlamındakiler (mic-main, soyle-main) kendi korumalı
    await chrome.scripting.executeScript({ target: { tabId: t.id, allFrames: !!cs.all_frames }, files: cs.js, world: cs.world === "MAIN" ? "MAIN" : "ISOLATED", injectImmediately: true });
    n += cs.js.length;
  }
  return n;
}
async function nabizOlay(tur, metin) { try { await fetch((await relayAdr()) + "/olay", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tur, metin }) }); } catch (e) {} }
async function nabizYokla() {
  for (const t of await chrome.tabs.query({ url: TOPLANTI_URL })) {
    if (t.discarded || t.status !== "complete") continue;  // yüklenen sekmede betik henüz yok: yanlış alarm olmasın
    const r = await chrome.tabs.sendMessage(t.id, { type: "nabiz" }, { frameId: 0 }).catch(e => ({ err: String(e && e.message || e) }));
    let ok = !!(r && r.ok);
    if (ok) nabizHata.delete(t.id); else nabizHata.set(t.id, (nabizHata.get(t.id) || 0) + 1);
    if (!ok && nabizHata.get(t.id) >= 2 && Date.now() - (yuklemeDenendi.get(t.id) || 0) > YUKLEME_ARA_MS) {
      yuklemeDenendi.set(t.id, Date.now());
      try {
        const n = await betikYenidenYukle(t);
        if (n) {
          const r2 = await chrome.tabs.sendMessage(t.id, { type: "nabiz" }, { frameId: 0 }).catch(() => null);
          ok = !!(r2 && r2.ok); if (ok) nabizHata.delete(t.id);
          await nabizOlay("nabiz", ok ? `betik yeniden yüklendi — toplantı sekmesi yanıt veriyor (${n} dosya)` : `betik yeniden yüklendi ama sekme yanıt vermiyor (${n} dosya)`);
        }
      } catch (e) { await nabizOlay("nabiz", `betik yeniden yüklenemedi (${String(e && e.message || e).slice(0, 160)})`); }
    }
    const onceki = sessizSekme.has(t.id);
    if (ok === !onceki || (!ok && t.id !== callTab)) continue;  // durum değişmedi; yalnız toplantıdaki sekme günlüğe yazılır
    if (ok) sessizSekme.delete(t.id); else sessizSekme.add(t.id);
    await nabizOlay("nabiz", ok ? "toplantı sekmesi yeniden yanıt veriyor" : `toplantı sekmesi yanıt vermiyor (${(r && r.err) || "yanıt yok"}) — sekmeyi yenile`);
  }
}
chrome.tabs.onRemoved.addListener(id => { nabizHata.delete(id); yuklemeDenendi.delete(id); sessizSekme.delete(id); });
function surumBuyuk(a, b) { const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number); for (let i = 0; i < 3; i++) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); } return false; }
async function takvimBak() {
  try {
    const relay = await relayAdr(); const t = await (await fetch(relay + "/takvim?v=" + chrome.runtime.getManifest().version)).json();  // ?v= — sihirbaz eklentiyi Teams açık olmadan da görür
    // panodan güncellemeden sonra aktarıcı yeni sürümdeyse eklenti kendini diskten yeniler (Chrome'da elle ↻ gerekmez).
    // Toplantı sürerken yenilenmez (Teams sekmesindeki betik kopar); her aktarıcı sürümü için en çok bir kez (klasör güncellenmediyse döngü olmasın).
    if (t.surum && t.surum !== chrome.runtime.getManifest().version && !t.toplanti && surumBuyuk(t.surum, chrome.runtime.getManifest().version)) {
      const { yenilenen } = await chrome.storage.local.get({ yenilenen: null });
      if (yenilenen !== t.surum) { await chrome.storage.local.set({ yenilenen: t.surum }); chrome.runtime.reload(); return; }
    }
    if (t.claude_age_s != null && t.claude_age_s < 120) return;
    for (const o of t.olaylar || []) {
      if (o.dk > 5 || o.dk < -2 || bildirilen.has(o.id)) continue;
      bildirilen.add(o.id);
      chrome.notifications.create("tk:" + o.id, { type: "basic", iconUrl: "icons/128.png", requireInteraction: true, priority: 2,
        title: `${o.saat} · ${o.baslik}`.slice(0, 80), message: (o.dk > 0 ? L("{n} dk sonra başlıyor", { n: o.dk }) : L("Başlıyor")) + (o.platform ? ` (${({ teams: "Teams", meet: "Google Meet", zoom: "Zoom" })[o.platform] || o.platform})` : "") + L(". Suflor.me'yi başlatayım mı?"),
        buttons: [{ title: L("Suflor.me'yi başlat") }, { title: L("Panoyu aç") }] });
    }
  } catch (e) { /* aktarıcı kapalı ya da alan seçilmedi */ }
}
// pano zaten açıksa o sekmeye geç (her pano sekmesi aktarıcıyı saniyede bir yokluyor; ikincisi gereksiz). Yeni sekme anahtarla
// açılır (?k=; pano kendi deposuna alıp adres çubuğundan siler) — açık sekme de odaklanınca anahtarı bir kez daha alır.
const anahtarli = async (url) => { const k = await SuflorAnahtar.al(); return k && url.startsWith(`http://127.0.0.1:${k.port}/`) ? url + (url.includes("?") ? "&" : "?") + "k=" + k.anahtar : url; };
async function panoAc(relay) {
  const kok = relay.replace(/\/$/, "") + "/";
  const [t] = (await chrome.tabs.query({ url: kok + "*" })).filter(t => t.url === kok || t.url.startsWith(kok + "?") || t.url.startsWith(kok + "#"));
  if (t) { await chrome.tabs.update(t.id, Object.assign({ active: true }, /^🔑|anahtar gerekli|key required/.test(t.title || "") ? { url: await anahtarli(kok) } : {})); await chrome.windows.update(t.windowId, { focused: true }); }  // başlık "anahtar gerekli" (eski pano: 🔑): pano anahtarsız
  else await chrome.tabs.create({ url: await anahtarli(kok) });
}
chrome.notifications.onButtonClicked.addListener(async (id, i) => {
  if (!id.startsWith("tk:")) return;
  chrome.notifications.clear(id);
  try {
    const relay = await relayAdr();
    if (i === 1) return panoAc(relay);
    const r = await (await fetch(relay + "/baslat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ olay: id.slice(3) }) })).json();
    // toplantı hemen açılır (21 Ekim: hazırlık sekmesi kalktı; Claude dökümü baştan okur). Bağlantıyı aktarıcı süzer (bilinen toplantı adresi)
    if (r.ok && r.baglanti) chrome.tabs.create({ url: r.baglanti });
    if (!r.ok) chrome.notifications.create({ type: "basic", iconUrl: "icons/128.png", title: L("Suflor.me başlatılamadı"), message: r.err || L("bilinmiyor") });
  } catch (e) { chrome.notifications.create({ type: "basic", iconUrl: "icons/128.png", title: L("Suflor.me başlatılamadı"), message: L(String(e.message || e).slice(0, 160)) }); }
});
