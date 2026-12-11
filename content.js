// Suflor.me — içerik betiği (content script)
// Toplantı sayfasındaki transkript ve canlı altyazı panelini izler, yeni satırları yerel aktarıcıya gönderir.
// platformdan bağımsız çekirdek. Sayfaya özgü seçiciler ve metinler platform dosyasında (platform-teams.js …),
// manifest onu bu dosyadan önce yükler ve globalThis.SuflorPlatform olarak verir; arayüz platform-teams.js başında.
(() => {
  // v0.255.1 (beta #89/#90): eklenti yeniden yüklenince/güncellenince açık sekmedeki eski betik "yetim" kalır: chrome.runtime bağlamı geçersiz,
  // arka planın "nabiz" mesajı "Receiving end does not exist" döner, ama zamanlayıcıları ve fetch'i sürer. Arka plan betiği o sekmeye yeniden
  // yükler (background.js betikYenidenYukle). Çift yükleme koruması: önceki örnek yaşıyorsa (bağlamı geçerli) ikinci örnek kurulmaz; ölüyse
  // yeni örnek kurulur, eski örneğin şeridi kaldırılır. Eski sürümün bayrağı (true) yaşadığını söyleyemez: yalnız arka planın yeniden yükleme
  // işareti varsa ölü sayılır. Yetim örnek kendini susturur: zamanlayıcıları ve aktarıcı isteği bağlam geçersizken çalışmaz (aşağıda oldu()).
  const onceki = window.__ohCanliLoaded, zorla = !!window.__suflorYenidenYukle; delete window.__suflorYenidenYukle;
  if (onceki) {
    let yasiyor; try { yasiyor = typeof onceki === "function" ? onceki() : !zorla; } catch (e) { yasiyor = false; }
    if (yasiyor) return;
    for (const id of ["suflor-serit", "suflor-toast"]) { const e = document.getElementById(id); if (e) e.remove(); }
  }
  const oldu = () => { try { return !chrome.runtime || !chrome.runtime.id; } catch (e) { return true; } };
  window.__ohCanliLoaded = () => !oldu();
  const setInterval = (f, ms, ...a) => window.setInterval(() => { if (!oldu()) f(...a); }, ms);  // yetim örneğin döngüleri durur
  const setTimeout = (f, ms, ...a) => window.setTimeout(() => { if (!oldu()) f(...a); }, ms);
  const P = globalThis.SuflorPlatform; if (!P) return;  // platform dosyası yüklenmedi: bu sayfada Suflor.me çalışmaz
  const TIME_RE = /^\d{1,2}:\d{2}(:\d{2})?$/;
  const SKIP_RE = P.SKIP_RE || /^$/;
  // (güvenlik denetimi O3) aktarıcı adresi yalnız bu Mac (127.0.0.1/localhost, port 1024–65535) — döküm başka yere gitmesin
  const RELAY_VARSAYILAN = "http://127.0.0.1:8765";
  function relayGecerli(a) { const m = /^http:\/\/(127\.0\.0\.1|localhost):(\d{4,5})\/?$/.exec(String(a || "").trim()); return m && +m[2] >= 1024 && +m[2] <= 65535 ? `http://${m[1]}:${m[2]}` : null; }
  let cfg = { relay: RELAY_VARSAYILAN, enabled: true, stableMs: 3000, autoCaptions: true, whisper: true };
  let sentKeys = new Set(); const pending = new Map(); const sentById = new Map(); let lastPanelSig = ""; let meeting = null; let lastOk = 0; let failCount = 0;
  const MAX_QUEUE = 500; let queue = []; // aktarıcıya ulaşamayınca bekleyen gönderim paketleri
  // kuyruk chrome.storage.local'da da tutulur — Teams sekmesi yenilenir/kapanırsa bekleyen satırlar kaybolmaz.
  // Her betik örneği kendi anahtarına yazar (ohQ:<örnek>); sahibi 25 sn'dir yenilemediği anahtarı (sekme yenilendi,
  // kapandı) başka bir örnek devralır. Aynı kimlikli satır iki kez giderse aktarıcı ayıklar (SEEN).
  const QKEY = "ohQ:" + Math.random().toString(36).slice(2, 10); let qSaved = false;
  function saveQueue() {
    try {
      if (queue.length) { chrome.storage.local.set({ [QKEY]: { t: Date.now(), q: queue } }); qSaved = true; }
      else if (qSaved) { chrome.storage.local.remove(QKEY); qSaved = false; }
    } catch (e) { /* eklenti yeniden yüklendi: bağlam geçersiz */ }
  }
  function adoptQueues() {
    try {
      chrome.storage.local.get(null, all => {
        const old = Object.keys(all || {}).filter(k => k.startsWith("ohQ:") && k !== QKEY && all[k] && Date.now() - (all[k].t || 0) > 25000);
        if (!old.length) return;
        let n = 0; old.forEach(k => { const q = all[k].q || []; n += q.length; queue = q.concat(queue); });
        chrome.storage.local.remove(old); if (queue.length > MAX_QUEUE) queue.splice(0, queue.length - MAX_QUEUE);
        log("önceki sekmeden kalan", n, "paket devralındı"); saveQueue(); drainQueue().then(saveQueue);
      });
    } catch (e) {}
  }
  const log = (...a) => console.debug("[Suflor.me]", ...a);
  // arayüz dili (tr/en) — şerit, toast'lar, kart düğmeleri. Kaynak aktarıcının /status "arayuz_dili" alanı (dakikada bir
  // okunur), chrome.storage.local "dil"de saklanır; yoksa "tr". Anahtar Türkçe metnin kendisi, terimler panoyla aynı.
  // Aktarıcıya giden metinler (/olay, /komut) ve Claude'un kart metinleri çevrilmez.
  let DIL = "tr";
  const EN = globalThis.SUFLOR_EN || {};
  let AS = "Suflor";  // S133: tek muhatap — asistanın adı (/status asistan; kişiliksiz "Suflor"), metinlerde {asistan}
  const L = (s, v) => { let t = DIL === "en" && EN[s] || s; if (v) for (const k in v) t = t.split("{" + k + "}").join(v[k]); return t.split("{asistan}").join(AS); };
  function dilAyarla(d) { DIL = d === "en" ? "en" : "tr"; P.dil = DIL; }
  try { chrome.storage.local.get({ dil: "tr", asistan: "Suflor" }, v => { dilAyarla(v.dil); AS = v.asistan || "Suflor"; }); } catch (e) {}

  // aktarıcı adresi yalnız bu tarayıcıda (storage.local) — iki macOS hesabının Chrome'u aynı Google hesabıyla eşitlenirse
  // adres karşı hesaba geçmesin (iki aktarıcı aynı anda açık, ikisine de 127.0.0.1'den ulaşılır). Eski sync değeri yalnız yedek.
  // Seçim yoksa bu Mac'teki aktarıcılar yoklanır (8765–8768). Birden fazlaysa seçim yapılana kadar HİÇBİR ŞEY gönderilmez (satırlar
  // kuyrukta bekler) ve bir kez uyarılır. v0.13.5: tek aktarıcı varsa o "kendiliğinden" (relayOto) kaydedilir — önceden kaydedilmiyordu ve
  // aynı Mac'e ikinci hesap kurulunca ilk hesabın Chrome'u sessizce göndermeyi bırakıyordu (5 Ekim). Sonradan ikinci alan belirirse
  // gönderim sürer, bir kez "bu Chrome X alanına yazıyor; değiştirmek için simgeye tıkla" denir.
  let alanBekliyor = false, alanSecili = false, alanUyarildi = false, sonHata = "";
  async function alanKesfet() {  // 401 de aktarıcıdır (v0.14 anahtar ister) — background.js relayAdr ile aynı
    if (alanSecili) return;
    const bul = (await Promise.all([8765, 8766, 8767, 8768].map(async p => { try { const c = new AbortController(); setTimeout(() => c.abort(), 800); const r = await fetch(`http://127.0.0.1:${p}/status`, { signal: c.signal }); return r.ok || r.status === 401 ? `http://127.0.0.1:${p}` : null; } catch (e) { return null; } }))).filter(Boolean);
    alanBekliyor = bul.length > 1;
    if (bul.length === 1) { cfg.relay = bul[0]; alanSecili = true; chrome.storage.local.set({ relay: bul[0], relayOto: true }); }
    if (alanBekliyor && !alanUyarildi && window.top === window) { alanUyarildi = true; toast(L("Çalışma alanını seç: Suflor.me simgesi"), "dikkat", 15000); }
  }
  // v0.14.0: yerel anahtar yardımcısı varsa bu kullanıcının aktarıcısı odur — yoklama ve alan seçimi gerekmez. Adres belli olana
  // kadar istekler bekler (en çok 3 sn): ilk satırlar varsayılan porttaki başka hesabın aktarıcısına gitmesin.
  let hazirCoz; const hazir = new Promise(r => { hazirCoz = r; setTimeout(r, 3000); });
  chrome.storage.sync.get(cfg, v => { cfg = Object.assign(cfg, v); globalThis.SuflorAnahtar.al().then(k => {
    if (k) { cfg.relay = `http://127.0.0.1:${k.port}`; alanSecili = true; alanBekliyor = false; return hazirCoz(); }
    chrome.storage.local.get({ relay: null, relayOto: false }, l => { if (l.relay) { cfg.relay = l.relay; alanSecili = true; hazirCoz(); if (l.relayOto) otoDenetle(); } else alanKesfet().finally(hazirCoz); }); }); });
  async function otoDenetle() {  // kendiliğinden seçilmiş alan + bu Mac'te başka alan var → bir kez bilgi (gönderim durmaz)
    if (window.top !== window) return;
    const bul = (await Promise.all([8765, 8766, 8767, 8768].map(async p => { try { const c = new AbortController(); setTimeout(() => c.abort(), 800); const r = await fetch(`http://127.0.0.1:${p}/status`, { signal: c.signal }); return r.ok || r.status === 401 ? Object.assign({ port: p }, await r.json().catch(() => ({}))) : null; } catch (e) { return null; } }))).filter(Boolean);
    if (bul.length < 2) return;
    const { relayOtoUyari } = await chrome.storage.local.get({ relayOtoUyari: false }); if (relayOtoUyari) return;
    const su = bul.find(s => cfg.relay && cfg.relay.endsWith(":" + s.port)); chrome.storage.local.set({ relayOtoUyari: true });
    toast(L("Bu Chrome \"{a}\" alanına yazıyor", { a: (su && su.alan) || cfg.relay }), "dikkat", 8000);
  }
  setInterval(alanKesfet, 30000);
  chrome.storage.onChanged.addListener((ch, alan) => {
    for (const k in ch) if (!(k === "relay" && alan === "sync")) cfg[k] = ch[k].newValue;
    if (alan === "local" && ch.relay && ch.relay.newValue) { alanSecili = true; alanBekliyor = false; }
    if (alan === "local" && ch.dil) dilAyarla(ch.dil.newValue);  // popup ya da başka sekme dili güncelledi
  });
  // her istek en çok 8 sn bekler — 3 Ekim denemesinde nabız ~7 dk kesildi, mikrofon sesi akmaya devam etti; zaman aşımı
  // olmayan bir istek takılırsa onu bekleyen her şey (nabız → kuyruk boşaltma) de takılıyordu
  const rf = (yol, o) => oldu() ? Promise.reject(new Error("eklenti bağlamı koptu")) : hazir.then(() => alanBekliyor ? Promise.reject(new Error("çalışma alanı seçilmedi")) : fetch((relayGecerli(cfg.relay) || RELAY_VARSAYILAN) + yol, Object.assign({ signal: AbortSignal.timeout(8000) }, o)));
  // arayüz dilini aktarıcıdan oku (yalnız üst çerçeve, dakikada bir); değişince storage.local "dil" — diğer sekmeler ve
  // popup onChanged ile alır. Alan yoksa (eski aktarıcı) "tr".
  async function dilOku() {
    if (window.top !== window) return;
    try { const j = await (await rf("/status")).json(); if (j.asistan) { AS = j.asistan; chrome.storage.local.set({ asistan: AS }); } const d = j.arayuz_dili === "en" ? "en" : "tr"; if (d !== DIL) { dilAyarla(d); chrome.storage.local.set({ dil: d }); } } catch (e) {}
  }
  setTimeout(dilOku, 2000); setInterval(dilOku, 60000);

  let SEKME = ""; chrome.runtime.sendMessage({ type: "sekme" }).then(r => { if (r && r.id != null) SEKME = "t" + r.id; }).catch(() => {});  // Faz B: aktarıcıda sekme başına durum
  function meetingInfo() {
    const title = P.toplantiAdi();
    if (!meeting || meeting.title !== title) { meeting = { title, startedAt: new Date().toISOString(), url: location.origin, platform: P.ad }; capWords = []; capEn = []; capLang = null; } // yeni toplantıda dil yeniden ölçülür
    return meeting;
  }
  function leaves(root) {
    const out = []; const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let n = root; 
    while (n) {
      if (n.childElementCount === 0) { const t = (n.innerText || n.textContent || "").trim(); if (t) out.push({ el: n, t }); }
      n = walker.nextNode();
    }
    return out;
  }
  const findTranscriptPanel = () => P.dokumPaneli(), findCaptions = () => P.altyaziKutusu();
  function parsePanel(panel) {
    const t = P.dokumOku(panel); if (t) return t;  // null: platform tanımadı → genel okuyucu (yaprak düğümler)
    const L = leaves(panel).filter(x => !SKIP_RE.test(x.t));
    const entries = []; let speaker = "?", time = "";
    for (let i = 0; i < L.length; i++) {
      const cur = L[i].t, nxt = L[i + 1] ? L[i + 1].t : null;
      if (nxt && TIME_RE.test(nxt) && cur.length < 60 && !/[.!?]$/.test(cur)) { speaker = cur; time = nxt; i++; continue; }
      if (TIME_RE.test(cur)) { time = cur; continue; }
      entries.push({ speaker, time, text: cur });
    }
    return entries;
  }
  // altyazı birinci sınıf mod (kullanıcı, 30 Eylül: döküm yetkisi olmayan toplantıda altyazıyı kendisi açabiliyor).
  // Altyazı satırının Teams'te kimliği yok; eskiden cümlenin her büyüyen hâli ayrı satır gidiyordu (~50 satır/dk).
  // Artık her altyazı düğümüne yapay kimlik (cap-<oturum>/<n>) verilir, transkriptle aynı sabitleme kullanılır:
  // son (hâlâ konuşulan) satır 2×stableMs, üstündekiler stableMs değişmezse gider. Düğüm başka bir cümleye yeniden
  // kullanılırsa (baş kısım tutmuyorsa) yeni kimlik alır.
  const capIds = new WeakMap(); const CAP_SES = Math.random().toString(36).slice(2, 8); let capN = 0;
  const norm = t => t.toLowerCase().replace(/[^\p{L}\p{N} ]/gu, "").replace(/\s+/g, " ").trim();
  function capId(el, text) {
    const c = capIds.get(el), n = norm(text), k = c ? Math.min(8, n.length, c.head.length) : 0;
    if (c && c.head.slice(0, k) === n.slice(0, k)) { c.head = n.length > c.head.length ? n : c.head; return c.id; }
    const id = `cap-${CAP_SES}/${++capN}`; capIds.set(el, { id, head: n }); return id;
  }
  const parseCaptions = box => P.altyaziOku(box);
  P.kur({ leaves, capId });
  // Konuşma dili (v0.4.8 altyazı; v0.6.1 transkript de): konuşma dili yanlış ayarlıysa Teams metni ayarlı dilde ama
  // anlamsız döker (30 Eylül: Türkçe konuşma → İngilizce altyazı). Son gönderilen satırlarda İngilizce/Türkçe sık kelime
  // sayılır (v0.6.2: Türkçe harf oranı, aşağıda). Beklenen dille karşılaştırma aktarıcıda (agenda.json "dil"); uyarı oradan gelir.
  // sık kelime sayımı anlamsız İngilizce'yi yakalamadı (1 Ekim gerçek testi: ~2 dk "karışık"). Yeni ölçüt: son
  // 60 kelimede Türkçe harf (ç ğ ı ş ö ü) içeren kelime oranı. Gerçek veride Türkçe pencereler 0,25–0,55, anlamsız
  // İngilizce 0,00–0,08 → ≥ 0,15 tr, ≤ 0,05 en, arası karisik; karar 30 kelimede (o veride uyarı ~4 satırda çıkardı).
  // Türkçe ayarla dökülen İngilizce konuşma yarı Türkçe yarı İngilizce bozuk çıkıyor (gerçek
  // örnek: bir dökümün 12 dakikası telefonda İngilizce) — Türkçe harf oranı 0,03–0,27 dolaştı, eski ölçüt %57 "karisik",
  // %15 "en" dedi → İngilizce toplantıda uyarı hiç çıkmazdı. İkinci ölçüt: İngilizce sık kelime (the, and, you…) oranı.
  // 20 dökümde gerçek İngilizce en az 0,28 (ortanca 0,48), bozuk döküm en çok 0,12, gerçek Türkçe en çok 0,10.
  // Kural: İng. sık kelime ≥ 0,20 → en; değilse Türkçe harf ≥ 0,15 → tr; ikisi de değilse karisik (İngilizce toplantıda uyarır).
  const EN_SIK = new Set("the a an and or but to of in on at for with from by is are was were be been it its this that these those you your we our they their he she his her i me my not no yes do does did have has had will would can could should what which who when where how if so as just like about there here".split(" "));
  let capWords = []; let capEn = []; let capLang = null; let dilUyari = "";
  let langSrc = null;
  function trackLang(text, src) {
    if (src !== langSrc) { capWords = []; capEn = []; langSrc = src; } // transkript ↔ altyazı geçişinde pencere sıfırlanır
    for (const w of text.toLowerCase().split(/[^\p{L}]+/u)) if (w) { capWords.push(/[çğışöü]/.test(w)); capEn.push(EN_SIK.has(w)); }
    if (capWords.length > 60) { capWords = capWords.slice(-60); capEn = capEn.slice(-60); }
    if (capWords.length < 30) return;
    const f = capWords.filter(Boolean).length / capWords.length, e = capEn.filter(Boolean).length / capEn.length;
    capLang = e >= 0.20 ? "en" : f >= 0.15 ? "tr" : "karisik";
  }
  async function sendBatch(payload) {
    try {
      const r = await rf("/ingest", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!r.ok) throw new Error("HTTP " + r.status);
      lastOk = Date.now(); failCount = 0; return true;
    } catch (e) { failCount++; sonHata = String(e && e.message || e).slice(0, 120); return false; }
  }
  // Aktarıcı kapalıyken satırlar kuyrukta bekler (bellek içi; sekme kapanırsa kaybolur); geri gelince sırayla boşalır.
  // Aynı anda tek boşaltma (v0.3.5): send() ile ping() eşzamanlı boşaltınca aynı paket iki kez gidiyor, sonra
  // iki shift() gönderilmemiş bir paketi de siliyordu (29 Eylül gerçek testinde 48 satırdan 4'ü çift yazıldı)
  let draining = null;
  function drainQueue() {
    if (draining) return draining;
    draining = (async () => {
      let n = 0;
      while (queue.length && n < 20) { if (!(await sendBatch(queue[0]))) break; queue.shift(); n++; }
    })().finally(() => { draining = null; saveQueue(); });
    return draining;
  }
  async function send(entries, source) {
    const m = meetingInfo();
    const payload = { meeting: m, source, capturedAt: new Date().toISOString(), entries };
    queue.push(payload);
    if (queue.length > MAX_QUEUE) queue.splice(0, queue.length - MAX_QUEUE);
    await drainQueue();
    chrome.runtime.sendMessage({ type: "status", ok: failCount === 0, n: entries.length, meeting: m.title, at: lastOk, failCount, queued: queue.length }).catch(() => {});
  }
  // v0.99.2 (sistem analizi §3.6): bildirim sağ altta, sayfa yüzeyi renginde, solda ince renk şeridi; bilgi en çok 4 sn, işlem isteyen uyarı 8 sn
  // (önceden üst ortada doygun renkli hap, 15 sn'ye kadar — toplantıda göz kaydırıyordu). Tıklayınca kapanır; ekran okuyucu okur (role=status).
  // v0.194.1: toast renkleri Bugün belirteçlerinden (kaynak: pano/renk.css --b-*; Teams sayfasında CSS değişkeni yok, değerler burada) — ton adı ("dikkat" kiremit,
  // "vurgu" sahne yeşili, "notr" gri) ya da eski altıgen (background.js'ten gelen) → [açık, koyu]
  const TON = { dikkat: ["#B3202C", "#FF7A82"], vurgu: ["#BC2A15", "#FF7459"], notr: ["#666D77", "#838A95"] };
  const TON_ESKI = { "#b26a00": "dikkat", "#b4690e": "dikkat", "#b00020": "dikkat", "#c0503b": "dikkat", "#b3412e": "dikkat", "#c0392b": "dikkat", "#1b8a3a": "vurgu", "#0a8f5a": "vurgu", "#1b6ef3": "vurgu", "#646c66": "notr" };
  function toast(msg, renk, ms) {
    let t = document.getElementById("suflor-toast");
    if (!t) {
      t = document.createElement("div"); t.id = "suflor-toast"; t.setAttribute("role", "status"); t.setAttribute("aria-live", "polite");
      Object.assign(t.style, { position: "fixed", right: "16px", bottom: "16px", zIndex: 999999, padding: "8px 12px 8px 12px", borderRadius: "8px", cursor: "pointer",
        font: "13px/1.4 -apple-system,BlinkMacSystemFont,system-ui,sans-serif", boxShadow: "0 1px 2px rgba(15,18,22,.06),0 12px 32px -8px rgba(15,18,22,.18)", maxWidth: "min(360px,70vw)", boxSizing: "border-box" });
      t.onclick = () => { t.style.display = "none"; }; document.body.appendChild(t);
    }
    const koyu = matchMedia("(prefers-color-scheme: dark)").matches, ton = TON[renk] ? renk : TON_ESKI[String(renk || "").toLowerCase()] || (renk ? "" : "dikkat"), r = ton ? TON[ton][koyu ? 1 : 0] : renk;
    Object.assign(t.style, { background: koyu ? "#16191E" : "#FFFFFF", color: koyu ? "#ECEEF1" : "#0F1216", border: `1px solid ${koyu ? "#383E47" : "#C5C9D0"}`, borderLeft: `3px solid ${r}` });
    t.textContent = msg; t.style.display = "block"; clearTimeout(t._h);
    t._h = setTimeout(() => t.style.display = "none", Math.min(ms || 8000, ton === "dikkat" ? 8000 : 4000));
  }
  // toplantıda mı (çağrı denetimleri görünüyor) — döküm/altyazı kapalıyken satır kaçırmamak için uyarı.
  // Seçiciler gerçek Teams'te doğrulanmadı (ayrıl düğmesi); bulunamazsa uyarı hiç çıkmaz, başka bir şey bozulmaz.
  const inCall = () => P.cagrida();
  let callSince = 0, callWarned = "";
  // altyazıyı eklenti kendisi açar. Teams menüsünün data-tid'leri bilinmiyor; iki yol:
  // (1) öğrenilmiş yol — kullanıcı altyazıyı bir kez elle açınca son tıklamalar (≤ 4, 20 sn içinde, sonuncusu "altyazı"
  //     sözlü) chrome.storage.local ohCapPath'e yazılır; sonraki toplantılarda aynı adımlar aynı sırayla bulunup tıklanır.
  // (2) metinle — Diğer/More → Dil ve konuşma → Canlı altyazıyı aç. Yalnız metni bu kalıplara uyan öğeye tıklanır.
  // Güvenlik: TEHLIKE kalıbına uyan öğeye (ayrıl, sessiz, kamera, kapat, kayıt, döküm…) asla tıklanmaz; adım bulunamazsa
  // Escape ile menü kapatılır, toplantı başına tek deneme. Popup'ta kapatılabilir (cfg.autoCaptions).
  const TEHLIKE_RE = /ayrıl|leave|hang ?up|sonlandır|end (call|meeting)|sessiz|mute|mikrofon|microphone|kamera|camera|kapat|turn off|stop|durdur|kayıt|record|döküm|transcri|paylaş|share|el kaldır|raise|tepki|react|sohbet|chat|kişiler|people|participants/i;
  const ALTYAZI_RE = /altyazı|caption/i;
  const ADIMLAR = P.altyaziAdimlari || [];  // (2) metinle bulma: [seçici, metin/aria kalıbı] — platform dosyasında
  const capSiki = () => P.altyaziVar();
  const etiket = el => ((el.getAttribute("aria-label") || el.innerText || el.textContent || "").trim().replace(/\s+/g, " ")).slice(0, 80);
  const gorunur = el => { const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== "hidden"; };
  function tanim(el) { return { tid: el.getAttribute("data-tid") || "", id: el.id || "", role: el.getAttribute("role") || el.tagName.toLowerCase(), text: etiket(el) }; }
  let tiklar = [], capAuto = "", capTried = "", capWas = false, capBusy = false;
  document.addEventListener("click", ev => {  // öğrenme: yalnız toplantıdayken, döküm/altyazı kapalıyken
    if (window.top !== window || !inCall() || findTranscriptPanel() || capSiki()) return;
    const el = ev.target.closest && ev.target.closest('button, [role="menuitem"], [role="menuitemcheckbox"], [role="menuitemradio"], [role="button"]');
    if (!el || el.closest("#suflor-serit")) return;
    tiklar.push({ t: Date.now(), d: tanim(el) }); tiklar = tiklar.slice(-6);
  }, true);
  function ogren() {  // altyazı yeni göründü: son tıklamalar onu açtıysa yolu kaydet
    const now = Date.now(), son = tiklar.filter(k => now - k.t < 20000).slice(-4); tiklar = [];
    // öğrenemezse nedeni capAuto'ya (1 Ekim 22:42 gerçek Teams: kullanıcı Tümü → Dil ve konuşma → Canlı altyazıları aç
    // tıkladı, yol kaydolmadı, neden görünmüyordu)
    const neden = !son.length ? "tık kaydı yok" : !ALTYAZI_RE.test(son[son.length - 1].d.text) ? "son tık altyazı değil"
      : son.some(k => TEHLIKE_RE.test(k.d.text) && !ALTYAZI_RE.test(k.d.text)) ? "tehlikeli öğe" : "";
    if (neden) { if (!capAuto.startsWith("acildi")) capAuto = (capAuto.split(" · öğrenme")[0] + ` · öğrenme yok: ${neden}` +
      (son.length ? ` (${son.map(k => `${k.d.role}:${k.d.text || "?"}`).join(" → ")})` : "")).slice(0, 400); return; }
    const yol = son.map(k => k.d); chrome.storage.local.set({ ohCapPath: yol }); if (!capAuto.startsWith("acildi")) capAuto = "ogrenildi " + yol.map(d => d.text).join(" → ");
    console.log("Suflor.me: altyazı yolu öğrenildi", yol);
  }
  // aria-labelledby ile adlanan öğe (Teams açılır listesi: görünen metni seçili değer, adı ayrı etikette)
  const etiketBag = el => (el.getAttribute("aria-labelledby") || "").split(/\s+/).filter(Boolean).map(i => { const e = document.getElementById(i); return e ? (e.textContent || "").trim() : ""; }).join(" ");
  function bul(adim, kok) {
    let aday;
    if (adim.tid) aday = [...document.querySelectorAll(`[data-tid="${CSS.escape(adim.tid)}"]`)];
    else if (adim.id) aday = [document.getElementById(adim.id)].filter(Boolean);
    else aday = [...(kok || document).querySelectorAll(adim.sec || 'button, [role="menuitem"], [role="menuitemcheckbox"]')];
    return aday.find(el => gorunur(el) && (adim.re ? adim.re.test(etiket(el)) || adim.re.test(etiketBag(el)) : etiket(el) === adim.text) && !(TEHLIKE_RE.test(etiket(el)) && !ALTYAZI_RE.test(etiket(el)))
      && !/kapat|turn off|hide|gizle/i.test(etiket(el)));
  }
  const bekle = ms => new Promise(r => setTimeout(r, ms));
  // adım {istege} bulunamazsa atlanır; {zaten} seçili değer hedefse "zaten" döner (menü kapatılır); {kap} öğenin
  // panelini hatırlar, {icinde} sonraki adımı yalnız o panelde arar. bitti: son denetim (altyazı için görünür mü; dil için yok)
  async function oynat(adimlar, bitti = capSiki) {
    let kap = null;
    for (let i = 0; i < adimlar.length; i++) {
      const a = adimlar[i], kok = a.icinde ? kap : null;
      if (a.icinde && !kap) return `adım ${i + 1}: panel bulunamadı`;
      let el = null; for (let t = 0; t < (a.istege ? 8 : 20) && !(el = bul(a, kok)); t++) await bekle(150);
      if (!el && a.istege) continue;
      if (!el) {  // görünen menü öğelerini de yaz — gerçek Teams'te adın/rolün ne olduğu görülsün
        const gor = [...document.querySelectorAll('[role="menuitem"], [role="menuitemcheckbox"], [role="menuitemradio"], [role="menu"] button, [role="option"], [role="combobox"], [role="dialog"] button')]
          .filter(gorunur).map(e => `${e.getAttribute("role") || e.tagName.toLowerCase()}:${etiket(e)}`).slice(0, 10);
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
        return `adım ${i + 1} bulunamadı (menüde: ${gor.length ? gor.join(" | ") : "öğe yok"})`.slice(0, 400);
      }
      if (a.kap) kap = el.closest('[role="dialog"], [role="complementary"], aside, [data-tid*="panel" i], [data-tid*="settings" i]') || el.parentElement;
      if (a.zaten && a.zaten.test(((el.value || el.innerText || el.textContent) || "").trim())) {
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true })); return "zaten";
      }
      el.click(); await bekle(350);
    }
    if (!bitti) return "";
    for (let t = 0; t < 20; t++) { if (bitti()) return ""; await bekle(250); }
    return "tıklandı ama altyazı görünmedi";
  }
  async function altyaziAc(m) {
    if (capBusy || capTried === m || !cfg.autoCaptions) return; capBusy = true; capTried = m;
    const { ohCapPath } = await chrome.storage.local.get({ ohCapPath: null });
    let hata = ohCapPath && ohCapPath.length ? await oynat(ohCapPath) : "öğrenilmiş yol yok", yol = "öğrenilmiş";
    if (hata) { const h2 = await oynat(ADIMLAR.map(([sec, re]) => ({ sec, re }))); yol = "metinle"; hata = h2 ? `${hata}; metinle: ${h2}` : ""; }
    capAuto = hata ? "basarisiz: " + hata : "acildi (" + yol + ")"; capBusy = false;
    if (!hata) toast(L("Suflor.me: canlı altyazı açıldı"), "vurgu", 4000);
    else callWarned = m, toast(L("Suflor.me: altyazıyı açamadım — bir kez elle aç ({y}), yolu öğrenirim", { y: P.yonerge.altyazi }), "dikkat", 12000);
  }

  // altyazının konuşma dili — aktarıcı "hedef" verirse (gündemde dil açıkça yazılı, agenda.json taze) altyazı
  // göründükten 4 sn sonra Teams'in dil ayarına bakılır; farklıysa hedef seçilip Güncelle'ye basılır. Toplantı başına bir
  // deneme; sonuç capAuto'ya ("dil: …") eklenir. Başarısızsa eskisi gibi dil uyarısı (dil_view) devrede kalır.
  let dilHedef = null, dilTried = "", capGorundu = 0;
  // (6 Ekim ilk gerçek iki kişilik deneme, kullanıcı kararı) Teams menüsüne tıklayan otomasyonlar kapalı. Dil yolu dişliyi bulamadı,
  // yedek yol katılımcı menüsünü açtı; altyazı açma gerçek Teams'te hiç çalışmadı. Kod kalır; altyazı açmayı OTO_ALTYAZI, dil ayarını
  // aktarıcının "altyazi_dili_ayarla" ayarı açar (dilHedef ancak o zaman gelir). Yerine 45 sn'de tek satır "altyazıyı aç" uyarısı.
  const OTO_ALTYAZI = false;
  async function altyaziDili(m) {
    if (capBusy || dilTried === m || !cfg.autoCaptions || !P.dilYollari) return;
    const yollar = P.dilYollari(dilHedef); if (!yollar.length) return;
    capBusy = true; dilTried = m; const hata = [];
    let sonuc = "";
    for (const y of yollar) { const h = await oynat(y, null); if (!h || h === "zaten") { sonuc = h ? "zaten " + dilHedef : "ayarlandi " + dilHedef; break; } hata.push(h); }
    capBusy = false;
    capAuto = (capAuto.split(" · dil:")[0] + " · dil: " + (sonuc || "basarisiz: " + hata.join("; "))).slice(0, 600);
    if (sonuc.startsWith("ayarlandi")) toast(L("Suflor.me: altyazı konuşma dili {d} yapıldı (gündem dili)", { d: dilHedef === "en" ? L("İngilizce") : L("Türkçe") }), "vurgu", 5000);
  }
  function dilBak() {
    if (window.top !== window || !inCall() || !capSiki()) { capGorundu = 0; return; }
    if (!dilHedef) return;
    capGorundu = capGorundu || Date.now();
    if (Date.now() - capGorundu > 4000) altyaziDili(meetingInfo().title);
  }

  // Whisper: kullanıcının mikrofonu → aktarıcı (/ses, kanal "ben"; aktarıcı sessizliğe göre böler, Whisper metne çevirir).
  // Teams sayfasının mikrofon izni kullanılır (ayrı izin sorulmaz). Teams'te mikrofon kapalıyken ("Sesi aç" görünüyorsa)
  // gönderilmez. Ses diske yazılmaz; yalnız 127.0.0.1'e gider. Karşı tarafın sesi ayrı: yerel ses yardımcısı ya da popup → arka plan + offscreen.
  let ks = null;  // şeritteki Konuş (basılı tut) kaydı
  const mic = { on: false, busy: false, buf: [], n: 0, t0: 0, kapaliTil: 0, hata: "", gonderilen: 0, kisaTil: 0 };
  let whisperView = null, karsiIpucu = "", callOnce = false;
  function olay(tur, metin) { rf("/olay", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tur, metin }) }).catch(() => {}); }
  const micDugme = () => P.micDugme(), teamsSessiz = () => P.sessizMi();  // platformun mikrofon düğmesi "Sesi aç" gösteriyor mu
  function b64(i16) { const u8 = new Uint8Array(i16.buffer, i16.byteOffset, i16.byteLength); let s = ""; for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode.apply(null, u8.subarray(i, i + 0x8000)); return btoa(s); }
  async function micGonder() {
    const n = mic.n, parcalar = mic.buf, t0 = mic.t0; mic.buf = []; mic.n = 0; if (!n) return;
    const a = new Int16Array(n); let o = 0; parcalar.forEach(p => { a.set(p, o); o += p.length; });
    try {
      const r = await rf("/ses", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ kanal: "ben", t: t0, pcm: b64(a), meeting: meetingInfo() }) });
      const j = await r.json().catch(() => ({})); mic.gonderilen += n; mic.kisaTil = j.kisa ? Date.now() + 4000 : 0;  // aktarıcı okuma sürüyor derse ben sesi 0,5 sn'lik gruplarla gider (durdurma sözü çabuk yakalansın)
      if (j.kapali) { mic.kapaliTil = Date.now() + 600000; mic.hata = "aktarıcıda Whisper yok"; micDurdur(); }
    } catch (e) { /* aktarıcı kapalı: bu parça gider, akış sürer */ }
  }
  // Yakalama mic-main.js'te (sayfa bağlamı); burada yalnız komut, Teams sessiz denetimi ve aktarıcıya gönderim
  window.addEventListener("message", e => {
    if (e.source !== window || !e.data || window.top !== window || oldu()) return;  // yetim örnek mikrofon sesini göndermez (yeni örnekle çift olmasın)
    if (e.data.__suflor === "micPcm" && mic.on) {
      if (ks && e.data.pcm) { const k = new Int16Array(e.data.pcm.slice(0)); ks.buf.push(k); ks.n += k.length; }  // şeritteki Konuş basılıyken ses ona da gider
      if (teamsSessiz()) { if (mic.n) micGonder(); return; }  // Teams'te mikrofon kapalı: kullanıcının odadaki sesi yazılmaz
      const i16 = new Int16Array(e.data.pcm); if (!mic.n) mic.t0 = e.data.t;
      mic.buf.push(i16); mic.n += i16.length; if (mic.n >= (Date.now() < mic.kisaTil ? 8000 : 16000)) micGonder();
    }
    if (e.data.__suflor === "micDurum") {
      mic.busy = false;
      if (e.data.on) { mic.on = true; mic.hata = ""; const d = micDugme(); olay("whisper-mic", `açıldı (bağlam ${e.data.state}; mikrofon düğmesi: ${d ? (d.getAttribute("aria-label") || d.getAttribute("data-tid") || "?") : "bulunamadı"})`); }
      else if (e.data.hata) { mic.hata = e.data.hata; mic.kapaliTil = Date.now() + 60000; olay("whisper-mic", "açılamadı: " + mic.hata); }
    }
  });
  function micBaslat() {
    if (mic.on || mic.busy || Date.now() < mic.kapaliTil) return;
    mic.busy = true; setTimeout(() => { mic.busy = false; }, 15000);  // izin penceresi/yanıt gelmezse yeniden denensin
    window.postMessage({ __suflor: "mic", komut: "basla" }, "*");
  }
  function micDurdur(sessiz) {
    if (mic.on) window.postMessage({ __suflor: "mic", komut: "dur" }, "*");
    if (mic.on && !sessiz) olay("whisper-mic", "kapandı");
    Object.assign(mic, { on: false, buf: [], n: 0 });
  }
  function whisperTick() {
    if (window.top !== window) return;
    const call = inCall();
    if (cfg.enabled && cfg.whisper && call && !(whisperView && whisperView.durum === "yok")) micBaslat(); else if (mic.on) micDurdur();
    if (callOnce && !call) chrome.runtime.sendMessage({ type: "whisperKarsiDur" }).catch(() => {});  // toplantıdan çıkınca karşı kanal da kapansın
    callOnce = call;
    dilBak();
  }
  setInterval(whisperTick, 2000);
  function captureHint(panel, caps) {
    if (window.top !== window) return;
    const siki = capSiki(); if (siki && !capWas) ogren(); capWas = siki;
    if (!inCall() && !capBusy) capTried = dilTried = "";  // toplantıdan çıkıp yeniden girince yeniden dener
    if (!inCall() || panel || siki) { callSince = 0; return; }  // gevşek findCaptions menüdeki "altyazı" öğesini de sayar
    callSince = callSince || Date.now(); const m = meetingInfo().title;
    if (OTO_ALTYAZI && Date.now() - callSince > 12000) altyaziAc(m);
    // Whisper yazıyorsa satırlar kaydediliyor; altyazı yalnız karşı tarafın adı için gerekir — uyarı buna göre, tek satır
    const whAkiyor = whisperView && whisperView.durum !== "yok" && (whisperView.ben || whisperView.karsi);
    // gevşek findCaptions menüdeki "altyazıyı aç" öğesini de altyazı sanıyordu (uyarıyı otomasyonun hata tostu taşıyordu);
    // buraya ancak sıkı seçici (capSiki) altyazı görmediyse gelinir, ek koşul yok
    if (Date.now() - callSince > 45000 && callWarned !== m) { callWarned = m;
      toast(whAkiyor ? L("Ad için altyazıyı aç: {y}", { y: P.yonerge.altyazi }) : L("Altyazı kapalı: {y}", { y: P.yonerge.altyazi }), "dikkat", 12000); }
  }
  const sayfaUygun = () => !P.toplantiSayfasi || P.toplantiSayfasi();  // platform "toplantı değil" diyorsa (Meet ana/bağlantı sayfası) susar
  // Faz A (S162): çağrı düğmesi var ama yol tanınmadı (Meet adres biçimi değişti) → sekme başına bir kez aktarıcı günlüğüne yalnız yol (sorgu ve içerik yok); /olay çağrısı arka plan vekilinden gider
  let yolBildirildi = false;
  function yolBildir() {
    if (yolBildirildi || window.top !== window || sayfaUygun()) return;
    try { if (!(P.cagrida && P.cagrida())) return; } catch (e) { return; }
    yolBildirildi = true; olay("sayfa-tanınmadı", `${P.ad} · sayfa tanınmadı (${location.pathname.slice(0, 120)})`);
  }
  function tick() {
    if (cfg.enabled) yolBildir();
    if (!cfg.enabled || !sayfaUygun()) return;
    let entries = [], source = "";
    const panel = findTranscriptPanel();
    if (panel) { entries = parsePanel(panel); source = "transcript"; }
    if (!panel) { const cap = findCaptions(); if (cap) { entries = parseCaptions(cap); source = "captions"; } }
    // panel/altyazı kapanınca (ya da kaynak değişince) sabitlenmeyi bekleyen son satırlar kaybolmasın —
    // 1 Ekim testi: Teams dökümünün son satırı ("Bitiriyorum görüşmek üzere.") Suflor'da yoktu.
    if (lastSrc && source !== lastSrc) {
      const kalan = [], now = Date.now();
      pending.forEach((v, id) => { if (v.e && v.src === lastSrc && now - v.since < 120000 && sentById.get(id) !== v.text) {
        const e = Object.assign({}, v.e); if (sentById.has(id)) e.revised = true; delete e.last;
        e.seen = new Date(v.seen).toISOString(); e.chg = new Date(v.since).toISOString(); e.stableMs = 0; e.flush = true;
        sentById.set(id, v.text); kalan.push(e); } });
      if (kalan.length) send(kalan, lastSrc);
    }
    lastSrc = source;
    if (!entries.length) return;
    const fresh = [], taslak = [];
    entries.forEach((e, idx) => {
      if (e.id) {
        const need = source === "captions" && e.last ? 2 * (+cfg.stableMs || 3000) : (+cfg.stableMs || 3000);
        // Teams canlı dökümde son cümle konuşurken değişir: metin stableMs boyunca değişmediyse gönder (v0.4.6:
        // eskiden 3 sn'lik iki tur aynı olmalıydı → 3–6 sn; şimdi 1 sn'de bir bakılıyor → stableMs + ≤1 sn).
        // seen/chg: ilk görülme ve son değişme anı — gecikme ölçümü için dosyaya yazılır
        const now = Date.now(), prev = pending.get(e.id);
        if (!prev || prev.text !== e.text) { pending.set(e.id, { text: e.text, since: now, seen: prev ? prev.seen : now, e, src: source }); taslak.push({ id: e.id, speaker: e.speaker, text: e.text, idx, n: entries.length }); return; }
        if (now - prev.since < need) { taslak.push({ id: e.id, speaker: e.speaker, text: e.text, idx, n: entries.length }); return; }
        const sentText = sentById.get(e.id);
        if (sentText === e.text) return;
        if (sentText !== undefined) e.revised = true;
        // altyazıda saat yok: ilk görülme anı yerel HH:MM:SS olarak yazılır (jsonl "time" boş kalıyordu; Claude okuyucusu ve defter ona bakar)
        if (!e.time && source === "captions") { const d = new Date(prev.seen), z = n => String(n).padStart(2, "0"); e.time = z(d.getHours()) + ":" + z(d.getMinutes()) + ":" + z(d.getSeconds()); }
        e.seen = new Date(prev.seen).toISOString(); e.chg = new Date(prev.since).toISOString(); e.stableMs = need; delete e.last;
        sentById.set(e.id, e.text); fresh.push(e); trackLang(e.text, source); return;
      }
      const key = e.time + "|" + e.speaker + "|" + e.text + "|" + (entries.slice(0, idx).filter(x => x.time === e.time && x.text === e.text).length);
      if (!sentKeys.has(key)) { sentKeys.add(key); fresh.push(e); }
    });
    taslakGonder(taslak, source);
    if (pending.size > 3000) { const old = Date.now() - 600000; pending.forEach((v, k) => { if (v.since < old) pending.delete(k); }); }
    if (!fresh.length) return;
    send(fresh, source);
  }
  // taslak — sabitlenmeyi bekleyen (hâlâ konuşulan) satırın o anki hâli /taslak'a gider; pano soluk gösterir,
  // kesin satır (sabitlenmiş Teams satırı ya da Whisper) gelince aktarıcı siler. Kuyruğa girmez: kaybolursa önemsiz.
  let taslakSig = "";
  function taslakGonder(list, source) {
    // yalnız son 3 satır: panel ilk açıldığında görünen eski satırların hepsi "yeni" sayılır, taslak olmamalı
    const ents = list.filter(e => e.text && e.idx >= e.n - 3 && sentById.get(e.id) !== e.text).map(e => ({ id: e.id, speaker: e.speaker || "?", text: e.text }));
    const sig = JSON.stringify(ents); if (!ents.length || sig === taslakSig) return; taslakSig = sig;
    rf("/taslak", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ meeting: meetingInfo(), source, entries: ents }) }).catch(() => {});
  }
  let lastSrc = "";
  setInterval(tick, 1000); // 3 sn → 1 sn (sabitleme süresi ayrı: cfg.stableMs)
  // nabız kuyruğu beklemez (boşaltma takılırsa nabız da susuyordu); arka plan servis çalışanı da 30 sn'de bir
  // "nabiz" mesajıyla ping() çağırır — Chrome arka plandaki sekmenin zamanlayıcılarını kısarsa mesaj yine işlenir.
  // Gövdede kim (zamanlayici|arka-plan) ve sekme görünürlüğü: aktarıcı 30 sn'yi aşan boşlukları bununla günlüğe yazar.
  let pingSon = 0, kisiEtiketSon = "";
  async function ping(kim = "zamanlayici") {
    if (!cfg.enabled || !sayfaUygun()) return;
    if (kim !== "zamanlayici" && Date.now() - pingSon < 8000) return;  // zamanlayıcı yeni attıysa tekrar etme
    pingSon = Date.now();
    if (queue.length) drainQueue(); // yeni satır gelmese de kuyruğu boşaltmayı dene
    const panel = findTranscriptPanel();
    const caps = !!findCaptions(); captureHint(panel, caps); if (queue.length) saveQueue(); else adoptQueues();
    const body = { ver: chrome.runtime.getManifest().version, meeting: meetingInfo(), panel: !!panel, rows: panel ? P.dokumSatirSayisi(panel) : 0, platform: P.ad, yonerge: P.yonerge, captions: caps, call: window.top === window ? inCall() : false, ...(SEKME ? { sekme: SEKME } : {}), ...(window.top === window && P.toplantiSayfasi ? { sayfa: !!P.toplantiSayfasi() } : {}), lang: capLang, langSrc, capAuto, sent: sentById.size + sentKeys.size, at: new Date().toISOString(), kim, vis: document.visibilityState, ...(window.top === window ? { paylasim: paylasimDurum(), ...(paylas.deger && paylas.neden ? { paylasim_neden: paylas.neden } : {}) } : {}), mic: window.top === window ? { on: mic.on, sessiz: mic.on && teamsSessiz(), hata: mic.hata || "" } : null };
    if (window.top === window && P.kisiSayisi && body.call) {  // v0.84.1: katılımcı sayısı (Kişiler düğmesi); etiket yalnız değişince (teşhis)
      try { const k = P.kisiSayisi(); if (k.n) body.kisi_sayisi = k.n; if (k.etiket !== kisiEtiketSon) { kisiEtiketSon = k.etiket; body.kisiler_etiket = k.etiket; } } catch (e) {}
    }
    try { const r = await rf("/ping", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }); if (r.ok) { lastOk = Date.now(); failCount = 0; } }
    catch (e) { failCount++; }
    chrome.runtime.sendMessage({ type: "status", ok: failCount === 0, panel: !!panel, call: body.call, meeting: body.meeting.title, at: lastOk, failCount, queued: queue.length }).catch(() => {});
  }
  setInterval(() => ping(), 10000); setTimeout(() => ping(), 1500);
  // Popup'tan gelen "not" ve "durum" istekleri
  // Kanıt anında paylaşılan ekranın ölçeği (9 Ekim: karşı tarafın ekranı küçük gösterilince kanıttaki yazı okunmadı). Görünür alanın ≥ %25'ini
// kaplayan en büyük video ya da tuval (canvas; paylaşım tuvale çizilebilir) = sahnedeki paylaşım (galerideki küçük kamera karoları sayılmaz);
// ölçek = ekrandaki cihaz pikseli / gerçek piksel (object-fit: contain). Ekran boyunda çizilen tuvalin ölçeği ~1: uyarı vermez. Teams seçicisi gerekmez.
// Karşı tarafın ekran paylaşımı sürüyor mu (v0.28.0, S33): sürüyorsa aktarıcı ekran kaydını kendiliğinden açar, bitince kapatır.
// Önce kendi paylaşımı ("Paylaşmayı durdur" / "Sunuyorsunuz" görünür → hayır; Teams sekmesi kullanıcının kendi ekranını göstermez), sonra
// platform (Teams: data-tid); emin değilse genel yol: paylaşımı anlatan erişilebilirlik etiketi, ya da görünür alanın ≥ %40'ını kaplayan,
// ekran boyutlu (≥ 1280 genişlik) ve kamera oranında olmayan (16:9, 4:3) video/tuval. Seçiciler gerçek paylaşımda doğrulanmadı.
const PAYLAS_KENDI = /paylaşmayı durdur|sunmayı durdur|sunuyu durdur|paylaşımı durdur|sunuyorsunuz|ekranınızı paylaşıyorsunuz|stop sharing|stop presenting|stop share|you('| a)re (presenting|sharing)/i;
const PAYLAS_ETIKET = /(ekran(ı|ını)?|içeri(k|ği)) paylaşıyor|ekranı paylaşılıyor|sunuyor\b|is (sharing|presenting)|shared (screen|content)|paylaşılan (ekran|içerik)|you are viewing .+ screen|ekranını görüntülüyorsunuz/i;  // son ikisi Zoom web
function paylasimHam() {
  // önce kendi paylaşımı (platformdan da önce): 12 Ekim gerçek Teams — kullanıcının kendi paylaşımı Teams öğesiyle "karşı taraf" sayıldı
  const gor = e => e.getClientRects().length > 0;
  for (const b of document.querySelectorAll("button, [role=button], [role=status], [aria-live]"))
    if (PAYLAS_KENDI.test((b.getAttribute("aria-label") || "") + " " + (b.textContent || "").slice(0, 80)) && gor(b)) return false;
  // v0.88.1 (19 Ekim 17.34 ve 18.13 denemeleri): kullanıcı toplantıda tek başınayken "etiket div" yolu paylaşım dedi — tek kişide karşı taraf paylaşamaz
  try { if (P.kisiSayisi && P.kisiSayisi().n === 1) return false; } catch (e) {}
  const p = P.paylasimVar ? P.paylasimVar() : null;
  if (p === true || p === false) { paylas.neden = p ? "platform" : ""; return p; }
  // nedende eşleşen ifade de (yalnız kalıbın eşleşen kısmı, ad yok): yanlış alarmda hangi Teams öğesi olduğu günlükten görülsün
  for (const e of document.querySelectorAll("[aria-label]")) { const m = gor(e) && (e.getAttribute("aria-label") || "").match(PAYLAS_ETIKET); if (m) { paylas.neden = "etiket " + (e.tagName || "").toLowerCase() + " «" + m[0].slice(0, 40) + "»"; return true; } }
  for (const v of document.querySelectorAll("video, canvas")) {
    const gw = v.tagName === "CANVAS" ? v.width : v.videoWidth, gh = v.tagName === "CANVAS" ? v.height : v.videoHeight;
    if (!gw || !gh || gw < 1280) continue;
    const r = v.getBoundingClientRect(), alan = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) * Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
    const oran = gw / gh;
    if (alan >= innerWidth * innerHeight * 0.4 && Math.abs(oran - 16 / 9) > 0.04 && Math.abs(oran - 4 / 3) > 0.03) { paylas.neden = `${v.tagName.toLowerCase()} ${gw}x${gh} %${Math.round(alan * 100 / (innerWidth * innerHeight))}`; return true; }
  }
  return false;
}
// iki ardışık nabızda (≥ 10 sn) aynı sonuç gelince değişir: kısa görünüp kaybolan öğe kaydı açıp kapatmasın.
// neden: hangi yol "var" dedi (platform | etiket <öğe> | video/canvas <boyut> %<alan>) — ad/metin yok; aktarıcı günlüğe yazar (deneme 7:
// paylaşım yokken açıldı, yolu bilinmiyordu)
// Bitiş için ek bekleme (18 Kasım 21:03–21:30, Teams web): tek kesintisiz paylaşımda "Paylaşılan içerik" etiketli öğe her ~30 sn'de birkaç sn kayboluyor
// (yeniden çizim); 2 nabızlık süzgeç yetmedi, kayıt açılıp kapandı, her açılışta kanıt görüntüsü alındı. Artık "var → yok" ancak yok sonucu
// PAYLAS_BITIS_MS boyunca kesintisiz sürerse geçerli; "yok → var" hızlı kalır.
const PAYLAS_BITIS_MS = 15000;  // gözlenen kesinti ~4 sn; gerçek bitişte kayıt en çok 15 sn fazla sürer
const paylas = { deger: false, aday: false, neden: "", yokTan: 0 };
function paylasimDurum() {
  let h = false; try { h = (inMeeting() || inCall()) && paylasimHam(); } catch (e) {}
  const t = Date.now();
  if (h) paylas.yokTan = 0; else if (!paylas.yokTan) paylas.yokTan = t;
  if (h === paylas.aday) { if (h || !paylas.deger || t - paylas.yokTan >= PAYLAS_BITIS_MS) paylas.deger = h; }
  paylas.aday = h; return paylas.deger;
}
function paylasimOlcek() {
  let en = null;
  for (const v of document.querySelectorAll("video, canvas")) {
    const gw = v.tagName === "CANVAS" ? v.width : v.videoWidth, gh = v.tagName === "CANVAS" ? v.height : v.videoHeight;
    if (!gw || !gh) continue;
    const r = v.getBoundingClientRect(), alan = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0)) * Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
    if (alan < innerWidth * innerHeight * 0.25 || (en && alan <= en.alan)) continue;
    en = { alan, olcek: Math.round(Math.min(r.width / gw, r.height / gh) * devicePixelRatio * 100) / 100, vw: gw, vh: gh };
  }
  const b = paylasimBolge();
  return en && { olcek: en.olcek, vw: en.vw, vh: en.vh, ...(b ? { bolge: b } : {}) };
}
// Paylaşılan içeriğin sekmedeki yeri (5 Kasım, v0.187.0): en büyük video/tuvalin (görünen alanın ≥ %15'i) içinde gerçek görüntünün
// kapladığı dikdörtgen (sığdırma: kenar boşlukları atılır), görünen alana oranla {x,y,w,h}. Kendiliğinden kanıtın karşılaştırması ve kanıttaki
// yazı yalnız bu bölgeye bakar: 4 Kasım toplantısında sekmenin geri kalanı (canlı altyazı, kameralar) her an değişiyordu. Bulunamazsa null.
function paylasimBolge() {
  const en = paylasimOge(); if (!en) return null;
  const k = n => Math.round(n * 10000) / 10000;
  return { x: k(en.x), y: k(en.y), w: k(en.w), h: k(en.h) };
}
// paylasimBolge'nin öğesi (10 Aralık: sekme arkadayken kare doğrudan bu öğeden alınır — aynı ölçüt): { el, alan, x, y, w, h } | null
function paylasimOge() {
  let en = null; const W = innerWidth, H = innerHeight;
  for (const v of document.querySelectorAll("video, canvas")) {
    const gw = v.tagName === "CANVAS" ? v.width : v.videoWidth, gh = v.tagName === "CANVAS" ? v.height : v.videoHeight;
    if (!gw || !gh) continue;
    const r = v.getBoundingClientRect(); if (!r.width || !r.height) continue;
    const s = Math.min(r.width / gw, r.height / gh), cw = gw * s, ch = gh * s;
    const x0 = Math.max(0, r.left + (r.width - cw) / 2), y0 = Math.max(0, r.top + (r.height - ch) / 2);
    const x1 = Math.min(W, r.left + (r.width + cw) / 2), y1 = Math.min(H, r.top + (r.height + ch) / 2);
    const alan = Math.max(0, x1 - x0) * Math.max(0, y1 - y0);
    if (alan < W * H * 0.15 || (en && alan <= en.alan)) continue;
    en = { el: v, alan, x: x0 / W, y: y0 / H, w: (x1 - x0) / W, h: (y1 - y0) / H };
  }
  return en;
}
chrome.runtime.onMessage.addListener((msg, _s, reply) => {
    if (msg.type === "nabiz") { ping("arka-plan"); reply({ ok: true, vis: document.visibilityState }); return; }
    if (msg.type === "note") { rf("/note", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ meeting: meetingInfo(), text: msg.text, at: new Date().toISOString() }) }).then(() => reply({ ok: true })).catch(e => reply({ ok: false, err: String(e) })); return true; }
    // kanıt: arka plan betiği çekmeden önce şeridi/uyarıyı gizletir (görüntüye girmesin), sonra geri açtırır
    if (msg.type === "kanitHazirla") {
      if (window.top !== window) return;
      document.querySelectorAll("#suflor-serit, #suflor-toast").forEach(e => { e.dataset.sfDisp = e.style.display; e.style.display = "none"; });
      requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(() => reply({ meeting: meetingInfo(), w: innerWidth, h: innerHeight, paylasim: paylasimOlcek() }), 30))); return true;
    }
    if (msg.type === "bilgi") { if (window.top === window) toast(msg.text, msg.renk || "vurgu", msg.ms || 5000); return; }
    if (msg.type === "kanitBitti") {
      if (window.top !== window) return;
      document.querySelectorAll("#suflor-serit, #suflor-toast").forEach(e => { e.style.display = e.dataset.sfDisp || ""; });
      if (msg.ok && msg.kucuk) toast(L("Kanıt {n} kaydedildi — paylaşılan ekran küçük gösteriliyor (%{p}), yazı okunmayabilir: ekranı büyütüp yeniden al", { n: msg.n || "", p: msg.kucuk }), "dikkat", 7000);
      else if (msg.ok) toast(L("Kanıt {n} kaydedildi", { n: msg.n || "" }), "vurgu", 2000); else if (msg.ok === false) toast(L("Kanıt kaydedilemedi: ") + (msg.err || L("bilinmiyor"))); // null: yalnız şeridi geri aç
      return;
    }
    if (msg.type === "getStatus") { reply({ alan: { bekliyor: alanBekliyor, secili: alanSecili, relay: cfg.relay, sonHata }, meeting: meetingInfo().title, lastOk, failCount, sent: sentById.size + sentKeys.size, queued: queue.length, panel: !!findTranscriptPanel(), captions: !!findCaptions(), lang: capLang, langSrc, dilUyari,
      whisper: { mic: mic.on, sessiz: mic.on && teamsSessiz(), hata: mic.hata, durum: whisperView && whisperView.durum, karsi: !!(whisperView && whisperView.karsi), satir: whisperView && whisperView.satir } }); }
  });
  // --- Claude şeridi -----------------------------------------------------------------------------------------
  // Toplantı sayfasının sol altında küçük hap: renkli nokta + açık kart sayısı (metin yok; paylaşımda görünse de anlamsız).
  // Hapa tıklayınca kartların listesi hapın üstünde açılır. Kartın kendisine dokunmak kapatır (okundu); ✓ yaptım, ✕ gerek yok ikincil.
  // Şeritte SÖYLE, DUR ve CEVAP; NOT yalnız panoda. Gizli DUR'un metni şeritte yok, yalnız panoda. Mac kart katmanı kartları gösteriyorsa
  // (kart_katmani) şerit kartları göstermez; hap ve kart dışı satırlar (sessiz, uyarı, süre) kalır.
  if (window.top === window) {
    const KL = { soyle: "Söyle", dur: "Dur", cevap: "Cevap" };  // gösterirken L()
    const COL = { dur: "var(--dikkat)", soyle: "var(--ac)", cevap: "var(--t3)", not: "var(--t3)" }; // iki sınıf: Yap (Söyle sahne yeşili, Dur kiremit) · Bil (Cevap gri) — değerler gölge DOM'daki .w'den
    const PRI = ["dur", "soyle", "cevap"];
    // 19 Kasım (K1): kart önceliği — pano/pano.html kartOncelik/kartSirala ile aynı (test/kart-oncelik.py ikisini karşılaştırır).
    // 0 DUR · 1 karşı tarafın sorusu (süreli onay) · 2 senden şimdi iş bekleyen (onay, Ne diyeyim, Söyle) · 3 Cevap · 4 Not; aynı öncelikte en yeni önce.
    function kartOncelik(c) { c = c || {}; return c.kind === "dur" ? 0 : c.onay && c.eylem && c.izin === "karsi_cevap" ? 1 : (c.onay || c.replik || c.kind === "soyle") ? 2 : c.kind === "cevap" ? 3 : 4; }
    function kartSirala(cs) { return (cs || []).map((c, i) => [c, i]).sort((a, b) => kartOncelik(a[0]) - kartOncelik(b[0]) || String(b[0].geri || b[0].at || "").localeCompare(String(a[0].geri || a[0].at || "")) || b[1] - a[1]).map(x => x[0]); }
    let host = null, root = null, sig = "", first = true, acik = false, dahaAcik = false, satirAcik = false; const seen = new Set();
    function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
    // v0.57.9: panodaki ince çizgi simgeler (renkli emoji yerine); Teams sayfası innerHTML'e izin vermeyebilir — DOM ile çizilir
    const IKON = { mute: ["M6.5 16v-4.5a5.5 5.5 0 0 1 8.6-4.5M17.5 11.5V16l1.5 2H8", "M10 20.5a2 2 0 0 0 4 0", "M4 4l16 16"],
      check: ["M5 12.5l4.5 4.5L19 7.5"], x: ["M6 6l12 12M18 6L6 18"], pause: ["M9 6v12M15 6v12"], zil: ["M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z", "M10 20.5a2 2 0 0 0 4 0"], uyari: ["M12 4l9 15.5H3z", "M12 10v4M12 17v.01"],
      saat: ["M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18z", "M12 7v5l3 2"],
      mic: ["M12 2.5a3 3 0 0 1 3 3v6a3 3 0 0 1-6 0v-6a3 3 0 0 1 3-3z", "M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21"],
      replik: ["M4 5h16v11H9l-5 4z", "M10 8.6a2 2 0 1 1 2.6 1.9c-.4.2-.6.5-.6.9v.4", "M12 13.6v.1"],
      star: ["M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.8l-5.2 2.8 1-5.8-4.3-4.1 5.9-.9z"],
      cam: ["M4 8h3l2-2.5h6L17 8h3v11H4z", "M12 9.5a3.5 3.5 0 1 1 0 7a3.5 3.5 0 1 1 0-7z"],
      kulak: ["M4 15v-3a8 8 0 0 1 16 0v3", "M5 14h2.5v6H6a1.5 1.5 0 0 1-1.5-1.5V15z", "M19 14h-2.5v6H18a1.5 1.5 0 0 0 1.5-1.5V15z"],
      kilit: ["M7 10.5h10a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2z", "M8.5 10.5V7.5a3.5 3.5 0 0 1 7 0v3"],
      disli: ["M12 9a3 3 0 1 1 0 6a3 3 0 1 1 0-6z", "M12 3.5v2.2M12 18.3v2.2M3.5 12h2.2M18.3 12h2.2M6 6l1.6 1.6M16.4 16.4L18 18M18 6l-1.6 1.6M7.6 16.4L6 18"],
      pin: ["M9 4h6l-1 5.5 3 3H7l3-3z", "M12 12.5V20"],
      sohbet: ["M20.5 12a8.5 8.5 0 0 1-12.4 7.6L3.5 20.5l1-4.2A8.5 8.5 0 1 1 20.5 12z", "M9 10.5v3M12 9v6M15 10.5v3"],
      liste: ["M7 4.5h10a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-12a2 2 0 0 1 2-2z", "M9 4.5V3h6v1.5M8.5 10h7M8.5 13.5h7M8.5 17h4"],
      dahasi: ["M5.5 11.1a.9.9 0 1 1 0 1.8a.9.9 0 1 1 0-1.8z", "M12 11.1a.9.9 0 1 1 0 1.8a.9.9 0 1 1 0-1.8z", "M18.5 11.1a.9.9 0 1 1 0 1.8a.9.9 0 1 1 0-1.8z"] };
    const KI = { soyle: "sohbet", dur: "uyari", cevap: "check", not: "liste", onay: "zil", replik: "replik" };  // pano/pano.html KI ile aynı: tür simgeyle de ayrılır (v0.194.0)
    function ikon(d, ad) {
      const NS = "http://www.w3.org/2000/svg", s = d.createElementNS(NS, "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("class", "i"); s.setAttribute("aria-hidden", "true");
      for (const yol of IKON[ad] || []) { const p = d.createElementNS(NS, "path"); p.setAttribute("d", yol); s.append(p); }
      return s;
    }
    const CSS = `
        :host,:root{--yz-1:11px;--yz-2:12px;--yz-3:13px;--yz-4:14px;--yz-5:16px;--kose-s:6px;--kose:6px;--kose-l:12px;--kose-tam:999px}  /* yazı boyu ve köşe ölçeği pano/renk.css'ten (gölge DOM ve kart penceresi; test/renk.py denetler) */
        .w{font:var(--yz-3)/1.45 -apple-system,BlinkMacSystemFont,"Helvetica Neue",system-ui,sans-serif;
          --s1:#FFFFFF;--s2:#F1F2F4;--tx:#0F1216;--t2:#414852;--t3:#666D77;--bd:#E1E3E7;--bd2:#C5C9D0;--hov:rgba(15,18,22,.045);--ac:#BC2A15;--ac-yazi:#FBFBFC;--dikkat:#B3202C;color:var(--tx)}  /* kaynak: pano/renk.css --b-* (yüzey, yüzey2, mürekkep, m2, m3, çizgi, çizgi2, üzerinde, vurgu, ana-yazı, geç); test/renk.py denetler */
        @media (prefers-color-scheme:dark){.w{--s1:#16191E;--s2:#1C2026;--tx:#ECEEF1;--t2:#AEB4BD;--t3:#838A95;--bd:#22262C;--bd2:#383E47;--hov:rgba(236,238,241,.06);--ac:#FF7459;--ac-yazi:#0D0F12;--dikkat:#FF7A82}}
        .pill{display:inline-flex;align-items:center;gap:6px;background:var(--s1);color:var(--tx);border:1px solid var(--bd2);border-radius:var(--kose-tam);padding:5px 10px;min-height:28px;box-sizing:border-box;
          box-shadow:0 1px 2px rgba(15,18,22,.06),0 12px 32px -8px rgba(15,18,22,.18);cursor:pointer;user-select:none;font-size:var(--yz-2);font-weight:600;white-space:nowrap}
        .pill i{width:8px;height:8px;border-radius:50%;background:var(--pc,var(--t3));flex:none}.pill:empty{display:none}
        .w{position:relative}.pill{touch-action:none}
        .list{display:none;position:absolute;left:0;bottom:calc(100% + 8px);width:320px;max-height:58vh;overflow:auto;background:var(--s2);border:1px solid var(--bd2);border-radius:var(--kose);box-shadow:0 1px 2px rgba(15,18,22,.06),0 12px 32px -8px rgba(15,18,22,.18);padding:8px;box-sizing:border-box;max-width:calc(100vw - 24px)}
        .w.acik .list{display:block}.w.sag .list{left:auto;right:0}.w.alt .list{bottom:auto;top:calc(100% + 8px)}
        .row{display:none;position:absolute;top:50%;left:calc(100% + 6px);transform:translateY(-50%);align-items:center;gap:4px;padding:2px;touch-action:none;cursor:grab;flex-direction:row}
        .w.acik .row,.w.sabit .row{display:flex}.w.sag .row{left:auto;right:calc(100% + 6px);flex-direction:row-reverse}
        .w.suruk,.w.suruk .pill,.w.suruk .row{cursor:grabbing}
        .row button.rb{width:28px;height:28px;padding:0;display:inline-flex;align-items:center;justify-content:center;border-radius:50%;background:var(--s1);color:var(--t2);border:1px solid var(--bd2);box-shadow:0 1px 2px rgba(15,18,22,.06),0 12px 32px -8px rgba(15,18,22,.18);cursor:pointer;flex:none}
        .row button.rb:hover{color:var(--tx);background:var(--s2)}.row button.rb svg.i{width:15px;height:15px}
        .row button.rb.on{color:var(--ac);background:color-mix(in srgb,var(--ac) 14%,transparent);border-color:var(--ac)}
        .row button.rb.bas{color:var(--ac-yazi);background:var(--ac);border-color:var(--ac)}.row button.rb.tmm{animation:tm .9s}
        @keyframes tm{0%{background:color-mix(in srgb,var(--ac) 45%,transparent)}100%{background:var(--s1)}}
        .row .ay{width:1px;height:16px;background:var(--bd2);margin:0 2px;flex:none}
        .k{position:relative;background:var(--s1);border:1px solid var(--bd);border-radius:var(--kose-l);padding:12px;margin:0 0 8px;overflow:hidden;color:var(--tx);cursor:pointer;display:flex;gap:8px;align-items:flex-start}  /* pano/pano.html .k: ayrı yuvarlak kart, renk çubuğu yok */
        .k:hover{background:var(--hov)}.k .m{flex:1;min-width:0;overflow-wrap:anywhere}.k[data-onay]{cursor:default}
        .k b{display:flex;align-items:center;gap:4px;font-size:var(--yz-2);font-weight:600;letter-spacing:.03em;color:var(--kc,var(--t3));margin-bottom:4px}.k b svg.i{width:13px;height:13px;stroke-width:1.9}
        .kw{font-size:var(--yz-2);color:var(--t2);margin-top:4px}
        .a{display:flex;gap:4px;flex:none}
        button{font:var(--yz-2)/1 -apple-system,BlinkMacSystemFont,system-ui,sans-serif;color:var(--t3);background:transparent;border:1px solid transparent;border-radius:var(--kose-s);padding:4px 6px;cursor:pointer}
        button:hover{background:var(--hov);color:var(--tx)}button:disabled{opacity:.6}
        .q{font-size:var(--yz-2);color:var(--t2);padding:4px 2px}.top{font-size:var(--yz-2);color:var(--t2);margin:0 2px 6px;display:flex;align-items:center;gap:5px}svg.i{width:13px;height:13px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;flex:none;vertical-align:-2px}button svg.i{width:14px;height:14px}.top:empty{display:none}.uy{color:var(--dikkat)}
        .bos{font-size:var(--yz-2);color:var(--t3);padding:6px 2px}
        .kd{font-size:var(--yz-2);color:var(--t3);margin-top:4px}.rp{font-weight:600}
        .k-dur{background:color-mix(in srgb,var(--dikkat) 10%,var(--s1));border-color:color-mix(in srgb,var(--dikkat) 45%,var(--bd));box-shadow:inset 3px 0 0 var(--dikkat)}.k-dur b{font-size:var(--yz-3);text-transform:uppercase;letter-spacing:.06em}  /* 19 Kasım (K1): DUR ilk bakışta ayrılır */
        .daha{display:block;width:100%;text-align:left;margin:0 0 8px;padding:6px 8px;border:1px dashed var(--bd2);border-radius:var(--kose);color:var(--t2)}
        .dahasi{max-height:0;overflow:hidden}.list.hepsi .dahasi{max-height:none;overflow:visible}  /* K2: tek kart + sayaç; öbürleri sayaca dokununca */
        .row button.rb.etk{width:auto;padding:0 10px 0 8px;gap:5px;border-radius:var(--kose-tam);font-size:var(--yz-2);font-weight:600}
        .row button.rb.ek,.row .ay{display:none}.row.ekler button.rb.ek,.row.ekler .ay{display:inline-flex}.row .ay{align-self:center}  /* K2: üç etiketli kısayol + ⋯ */
        .row button.rb.dh.on{color:var(--ac);border-color:var(--ac)}
        .yeni{animation:p 1s 3}@keyframes p{0%{box-shadow:0 0 0 0 color-mix(in srgb,var(--ac) 75%,transparent)}100%{box-shadow:0 0 0 12px transparent}}
        @media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}`;
    function ensure() {
      if (host && host.isConnected) return;
      host = el("div"); host.id = "suflor-serit";
      Object.assign(host.style, { position: "fixed", left: "12px", top: "auto", bottom: "12px", zIndex: 999998, width: "max-content" });
      root = host.attachShadow({ mode: "open" });
      const st = el("style"); st.textContent = CSS;
      const w = el("div", "w"), satir = el("div", "row"); satir.setAttribute("role", "toolbar");
      for (const [k, ic, ad] of KISAYOL) { const b = el("button", "rb" + (ANA_KS.includes(k) ? " etk" : " ek")); b.type = "button"; b.dataset.ks = k; b.append(ikon(document, ic)); if (ANA_KS.includes(k)) b.append(el("span", "ad")); satir.append(b); if (k === "gizli") satir.append(el("span", "ay")); }
      const dh = el("button", "rb dh"); dh.type = "button"; dh.dataset.rdaha = "1"; dh.append(ikon(document, "dahasi")); satir.append(dh); satir.classList.toggle("ekler", satirAcik);  // ⋯: öbür kısayollar satırda açılır
      w.append(el("div", "list"), el("div", "pill"), satir); satirDil();
      root.append(st, w); document.body.appendChild(host);
      root.addEventListener("click", tikla); root.addEventListener("pointerdown", ptrAsagi); root.addEventListener("pointermove", ptrTasi);
      root.addEventListener("pointerup", ptrYukari); root.addEventListener("pointercancel", ptrYukari);
      try { chrome.storage.local.get({ ["seritKonum_" + P.ad]: null, seritSabit: false }, v => { konum = v["seritKonum_" + P.ad]; sabit = !!v.seritSabit; w.classList.toggle("sabit", sabit); satirDil(); konumUygula(); }); } catch (e) {}
      addEventListener("resize", konumUygula);
    }
    // kısayol satırı: panodaki kısayollar (aynı aktarıcı uçları, anahtarlı rf); Konuş basılı tutulur (aktarıcı /bas-konus: basla + ses)
    const KISAYOL = [["konus", "mic", "Konuş"], ["ne", "replik", "Ne diyeyim?"], ["onemli", "star", "Önemli an"], ["kanit", "cam", "Kanıt"], ["sessiz", "mute", "Sessiz"], ["ceviri", "kulak", "Sesli çeviri"], ["gizli", "kilit", "Gizli toplantı"], ["ayar", "disli", "Ayarlar"], ["sabit", "pin", ""]];
    const KS_IPUCU = { konus: "Konuş — basılı tut, bırakınca sorar", sabit: sb => sb ? "Şeridi sabitlemeyi bırak" : "Şeridi açık tut" };
    const ANA_KS = ["konus", "ne", "kanit"];  // 19 Kasım (K2): satırda etiketli üç kısayol; öbürleri ⋯ ile (açık olan varsa ⋯ vurgulu)
    let konum = null, sabit = false, ksDurum = {};
    function satirDil() {
      if (!root) return;
      const dh = root.querySelector("button[data-rdaha]");
      if (dh) { const t = L("Diğer"); dh.title = t; dh.setAttribute("aria-label", t); dh.setAttribute("aria-expanded", String(satirAcik)); dh.classList.toggle("on", KISAYOL.some(([k]) => !ANA_KS.includes(k) && (k === "sabit" ? sabit : !!ksDurum[k]))); }
      root.querySelectorAll("button[data-ks] .ad").forEach(s => { s.textContent = L(KISAYOL.find(x => x[0] === s.parentNode.dataset.ks)[2]); });
      root.querySelectorAll("button[data-ks]").forEach(b => { const k = b.dataset.ks, a = KISAYOL.find(x => x[0] === k)[2];
        const t = L(k === "sabit" ? KS_IPUCU.sabit(sabit) : KS_IPUCU[k] || a); b.title = t; b.setAttribute("aria-label", t); b.classList.toggle("on", k === "sabit" ? sabit : !!ksDurum[k]); b.setAttribute("aria-pressed", k === "sabit" ? String(sabit) : ksDurum[k] != null ? String(!!ksDurum[k]) : "false"); });
    }
    // konum: kaydı pil (0–1) olarak tutulur, pencere değişince ekranda kalır; varsayılan sol alt
    function konumUygula() {
      if (!host || !host.isConnected) return;
      const w = host.offsetWidth || 80, h = host.offsetHeight || 28, mx = Math.max(0, innerWidth - w), my = Math.max(0, innerHeight - h);
      let x = 12, y = innerHeight - 12 - h; if (konum && isFinite(konum.fx) && isFinite(konum.fy)) { x = konum.fx * mx; y = konum.fy * my; }
      x = Math.min(Math.max(0, x), mx); y = Math.min(Math.max(0, y), my); host.style.left = x + "px"; host.style.top = y + "px"; host.style.bottom = "auto"; yonSec(x, y, w, h);
    }
    function yonSec(x, y, w, h) {
      const satirG = 276, sag0 = x + w / 2 > innerWidth / 2, bosSag = innerWidth - (x + w), bosSol = x; let sag = sag0;
      if (sag && bosSol < satirG && bosSag >= satirG) sag = false; else if (!sag && bosSag < satirG && bosSol >= satirG) sag = true;
      const alt = y + h / 2 < innerHeight / 2, w0 = root.querySelector(".w"), list = root.querySelector(".list");
      w0.classList.toggle("sag", sag); w0.classList.toggle("alt", alt);
      const bos = alt ? innerHeight - (y + h) - 16 : y - 16; list.style.maxHeight = Math.max(120, Math.min(innerHeight * 0.58, bos)) + "px";
    }
    let sur = null, surSon = 0;
    function ptrAsagi(ev) {
      if (ev.button > 0) return;
      const kb = ev.target.closest("button[data-ks=konus]");
      if (kb) { try { kb.setPointerCapture(ev.pointerId); } catch (e) {} return konusAsagi(kb); }
      if (ev.target.closest("button")) return;
      const t = ev.target.closest(".pill, .row"); if (!t) return;
      const r = host.getBoundingClientRect(); sur = { id: ev.pointerId, sx: ev.clientX, sy: ev.clientY, x0: r.left, y0: r.top, w: r.width, h: r.height, tasindi: false, t };
      try { t.setPointerCapture(ev.pointerId); } catch (e) {}
    }
    function ptrTasi(ev) {
      if (!sur || ev.pointerId !== sur.id) return;
      const dx = ev.clientX - sur.sx, dy = ev.clientY - sur.sy;
      if (!sur.tasindi) { if (Math.hypot(dx, dy) < 4) return; sur.tasindi = true; root.querySelector(".w").classList.add("suruk"); }
      const x = Math.min(Math.max(0, sur.x0 + dx), Math.max(0, innerWidth - sur.w)), y = Math.min(Math.max(0, sur.y0 + dy), Math.max(0, innerHeight - sur.h));
      host.style.left = x + "px"; host.style.top = y + "px"; host.style.bottom = "auto"; yonSec(x, y, sur.w, sur.h);
      sur.x = x; sur.y = y;
    }
    function ptrYukari(ev) {
      if (ks && !sur && ev.target.closest && ev.target.closest("button[data-ks=konus]")) return konusYukari();
      if (!sur || ev.pointerId !== sur.id) return;
      const s = sur; sur = null; try { s.t.releasePointerCapture(ev.pointerId); } catch (e) {}
      root.querySelector(".w").classList.remove("suruk");
      if (!s.tasindi) return;
      surSon = Date.now();  // sürüklemenin ardından gelen tıklama sayılmaz
      konum = { fx: s.x / Math.max(1, innerWidth - s.w), fy: s.y / Math.max(1, innerHeight - s.h) };
      try { chrome.storage.local.set({ ["seritKonum_" + P.ad]: konum }); } catch (e) {}
    }
    // Konuş (basılı tut): ≥ 0,3 sn basılınca aktarıcıya basla, bırakınca mikrofon sesi (16 kHz, mic-main.js akışı) gider
    function konusAsagi(b) {
      if (ks) return;
      if (!mic.on) return toast(L("Mikrofon hazır değil — toplantıda mikrofon açıkken dene"), "dikkat", 3500);
      const k = ks = { buf: [], n: 0, hazir: false, doldu: false, birak: false, b }; b.classList.add("bas");
      k.zaman = setTimeout(async () => {
        k.doldu = true;
        try {
          const r = await ksIstek("/bas-konus", { komut: "basla" });
          if (ks !== k) return;
          if (!r.ok) { toast("⚠ " + String(r.err || L("Konuş başlamadı")).slice(0, 160), "dikkat", 5000); konusIptal(); return; }
          k.hazir = true; if (k.birak) gonderKonus(k);
        } catch (e) { if (ks === k) { toast(L("Suflor.me'ye ulaşılamadı"), "dikkat", 3500); konusIptal(); } }
      }, 300);
      k.sinir = setTimeout(() => { if (ks === k) { k.birak = true; if (k.hazir) gonderKonus(k); } }, 60000);
    }
    function konusIptal() { const k = ks; if (!k) return; clearTimeout(k.zaman); clearTimeout(k.sinir); k.b.classList.remove("bas"); ks = null; }
    function konusYukari() {
      const k = ks; if (!k) return;
      if (k.hazir) return gonderKonus(k);
      if (k.doldu) { k.birak = true; return; }  // basla yanıtı bekleniyor
      toast(L("Konuş: basılı tut, bırakınca sorar"), "notr", 2500); konusIptal();  // kısa dokunuş
    }
    async function gonderKonus(k) {
      ks = null; clearTimeout(k.zaman); clearTimeout(k.sinir); k.b.classList.remove("bas");
      if (k.n < 3200) return toast(L("Ses alınamadı — biraz daha uzun konuş"), "dikkat", 3000);  // < 0,2 sn
      const a = new Int16Array(k.n); let o = 0; k.buf.forEach(p => { a.set(p, o); o += p.length; });
      try { const r = await (await rf("/bas-konus", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ pcm: b64(a) }) })).json();
        if (r && r.ok === false) toast("⚠ " + String(r.err || "").slice(0, 160), "dikkat", 5000); } catch (e) { toast(L("Suflor.me'ye ulaşılamadı"), "dikkat", 3500); }
    }
    async function ksIstek(yol, govde) { return (await rf(yol, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(govde) })).json().catch(() => ({})); }
    async function ksTikla(b) {
      const k = b.dataset.ks;
      if (k === "ayar") {  // ⚙ Ayarlar: pano yalnız-Ayarlar görünümünde (?gorunum=ayarlar) yeni sekmede; yerel anahtar ?k= ile (pano kendi deposuna alıp adresten siler)
        try { // önce menü uygulamasının Ayarlar penceresi (/pano-ac gorunum: ayarlar); pencere: false ya da hata → yeni sekme
          const pr = await ksIstek("/pano-ac", { gorunum: "ayarlar" }); if (pr && pr.pencere) return;
        } catch (e) {}
        try { const kk = await globalThis.SuflorAnahtar.al(), kok = (relayGecerli(cfg.relay) || RELAY_VARSAYILAN).replace(/\/$/, "") + "/";
          window.open(kok + "?gorunum=ayarlar" + (kk && kok.startsWith(`http://127.0.0.1:${kk.port}/`) ? "&k=" + kk.anahtar : ""), "_blank", "noopener"); }
        catch (e) { toast(L("Suflor.me'ye ulaşılamadı"), "dikkat", 3500); }
        return; }
      if (k === "sabit") { sabit = !sabit; root.querySelector(".w").classList.toggle("sabit", sabit); satirDil(); try { chrome.storage.local.set({ seritSabit: sabit }); } catch (e) {} return; }
      const tur = { ne: "ozet", onemli: "onemli", sessiz: "sessiz", ceviri: "sesli_ceviri", gizli: "gizli" }[k]; b.disabled = true;
      try {
        if (k === "kanit") await rf("/kanit-iste", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ not: "", kaynak: "serit" }) });
        else await rf("/komut", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tur }) });
        b.classList.remove("tmm"); void b.offsetWidth; b.classList.add("tmm"); pollCards();
      } catch (e) { toast(L("Suflor.me'ye ulaşılamadı"), "dikkat", 3500); }
      setTimeout(() => { b.disabled = false; }, 600);
    }
    // hap: kartların listesini hapın üstünde aç/kapat
    function hapTik() { acik = !acik; if (!acik) dahaAcik = false; root.querySelector(".w").classList.toggle("acik", acik); dahaCiz(root.querySelector(".list")); konumUygula(); }
    // K2: listede tek kart (en önemlisi) + "+N kart" sayacı; öbürleri sayaca dokununca açılır (DOM'da durur: ✓/✕ ve sesli komut aynı)
    function dahaCiz(list) { if (!list) return; list.classList.toggle("hepsi", dahaAcik); const b = list.querySelector("button.daha"), ds = list.querySelector(".dahasi");
      if (b) { b.textContent = dahaAcik ? L("Daha az göster") : L("+{n} kart", { n: ds ? ds.children.length : 0 }); b.setAttribute("aria-expanded", String(dahaAcik)); }
      if (ds) { if (dahaAcik) ds.removeAttribute("aria-hidden"); else ds.setAttribute("aria-hidden", "true"); } }  // açık: kısayol düğmeleri yana, kart listesi alta/üste
    function tikla(ev) {
      if (ev.target.closest("button[data-rdaha]")) { satirAcik = !satirAcik; root.querySelector(".row").classList.toggle("ekler", satirAcik); satirDil(); konumUygula(); return; }
      const db = ev.target.closest("button.daha"); if (db) { dahaAcik = !dahaAcik; dahaCiz(root.querySelector(".list")); return; }
      const kb = ev.target.closest("button[data-ks]"); if (kb) { if (kb.dataset.ks !== "konus") ksTikla(kb); return; }
      if (Date.now() - surSon < 350) return;  // sürükleme bırakılırken tıklama sayılmaz
      if (ev.target.closest(".pill")) return hapTik();
      const b = ev.target.closest("button[data-ack]"), k = ev.target.closest(".k[data-id]");
      if (!b && (!k || k.dataset.onay)) return;  // onay kartına dokunmak onay değil (#76)
      const id = b ? b.dataset.id : k.dataset.id, st = b ? b.dataset.ack : "okundu";  // karta dokunmak = okundu
      if (k) k.style.opacity = ".45";
      rf("/card-ack", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id, status: st }) }).then(pollCards).catch(() => {});
    }
    // toplantıdayken (transkript paneli ya da altyazı açık) kart olmasa da hap görünür (nokta yeşil). Toplantı dışındaki
    // sayfalarda yalnız kart/uyarı varken.
    function inMeeting() { return !!(findTranscriptPanel() || capSiki()); }
    let kanitSon = null, komutSon, anlikSon, soyleSon, soyleDur = null;  // sesli komut onayı, anlık uyarı, toplantıya söyle (ilk yoklamada eskisi alınmaz)
    // toplantıya söyle, web sürümü (v0.50.0): aktarıcının WAV'ı alınır, sayfa bağlamındaki soyle-main.js toplantı bağlantısına okur; sonucu aktarıcıya
    // v0.51.5: bağlantı iç çerçevede olabilir — komut bütün çerçevelere gider; cevaplar 1,5 sn toplanır, en anlamlısı bildirilir
    // (bir çerçeve okuyorsa ötekilerin "baglanti-yok"u uyarı olmaz). "bitti/durdu" sonradan gelir, ayrıca bildirilir.
    const cerceveler = (w, d = 0) => { const l = [w]; try { if (d < 4) for (let i = 0; i < w.frames.length; i++) l.push(...cerceveler(w.frames[i], d + 1)); } catch (e) {} return l; };
    // 13 Kasım 2026, güvenlik denetimi G5: ses "*" ile her çerçeveye gitmiyordu; her çerçeveye yalnız bilinen toplantı kökenleriyle gönderilir
    // (tarayıcı eşleşmeyeni düşürür; soyle-main.js alıcısı zaten e.source'u denetler). Kendi kökenimiz + desteklenen platformlar (manifest matches).
    const SOYLE_KOKEN = [...new Set([location.origin, "https://teams.microsoft.com", "https://teams.cloud.microsoft", "https://teams.live.com", "https://meet.google.com", "https://app.zoom.us", "https://zoom.us"])].filter(k => k && k !== "null");
    const soyleYolla = m => { for (const f of cerceveler(window)) for (const k of SOYLE_KOKEN) { try { f.postMessage(m, k); } catch (e) {} } };
    const SOYLE_SIRA = ["caliyor", "sessiz", "hata", "baglanti-yok"]; let soyleTop = null;
    window.addEventListener("message", e => {
      if (!e.data || e.data.__suflor !== "soyleDurum" || window.top !== window) return;
      const d = String(e.data.durum || "");
      if (soyleTop && soyleTop.id === e.data.id) { soyleTop.cevap.push(d); return; }
      if (d === "bitti" || d === "durdu") olay("soyle-web", d);
    });
    async function soyleCal(w) {
      if (teamsSessiz()) return olay("soyle-web", "sessiz");  // toplantıda mikrofon kapalı: karşı taraf duymasın
      try {
        const r = await rf("/soyle-ses?id=" + encodeURIComponent(w.id));
        if (!r.ok) return olay("soyle-web", "hata:ses " + r.status);
        const ses = await r.arrayBuffer(); soyleTop = { id: w.id, cevap: [] };
        soyleYolla({ __suflor: "soyle", komut: "cal", id: w.id, ses });
        setTimeout(() => {
          const c = soyleTop && soyleTop.id === w.id ? soyleTop.cevap : []; soyleTop = null;
          const en = SOYLE_SIRA.map(k => c.find(x => x === k || x.startsWith(k + ":"))).find(Boolean) || "baglanti-yok";
          olay("soyle-web", en); c.filter(x => x === "bitti" || x === "durdu").forEach(x => olay("soyle-web", x));
        }, 1500);
      } catch (e) { olay("soyle-web", "hata:ses " + String(e && (e.message || e.name) || "?").slice(0, 60)); }
    }
    function listeCiz(list, v, cards, qs, warn, dil) {
      const d = list.ownerDocument, e = (t, c, x) => { const n = d.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; };
      const sv = v.sure, kal = sv ? sv.kalan_dk : null;
      const top = e("div", "top", sv ? (kal > 0 ? L("{n} dk kaldı", { n: kal }) : kal === 0 ? L("süre doldu") : L("+{n} dk", { n: -kal })) + (sv.kayma >= 2 ? L(" · {n} madde geride", { n: sv.kayma }) : "") : "");
      list.replaceChildren(top);
      const ss = v.sessiz, sn = (ss && ss.tutulan || []).length, ust = (ad, x, c) => { const n = e("div", c || "top"); n.append(ikon(d, ad), e("span", null, x)); return n; };
      if (ss && ss.acik) list.append(ust("mute", L("Sessiz · {n} dk", { n: Math.max(1, Math.ceil(ss.kalan_sn / 60)) }) + (sn ? L(" · {n} kart bekliyor", { n: sn }) : "")));
      else if (sn) list.append(ust("zil", L("Sessiz bitti — {asistan} özetliyor ({n} kart)", { n: sn })));
      if (v.ertelenen) list.append(ust("pause", L("{n} kart sonraya bırakıldı", { n: v.ertelenen })));
      if (dil) list.append(ust("uyari", L("Döküm dili yanlış — panoya bak"), "top uy"));
      if (warn) list.append(ust("uyari", warn, "top uy"));
      let ds = null;
      cards.forEach((c, i) => {
        if (i === 1) { list.append(e("button", "daha")); ds = e("div", "dahasi"); list.append(ds); }
        const k = e("div", "k k-" + c.kind); k.dataset.id = c.id; k.style.setProperty("--kc", COL[c.kind]);
        if (c.onay) k.dataset.onay = "1"; else k.title = L("Dokun: kapat");
        const m = e("div", "m"); const bb = e("b"); if (c.geri) bb.append(d.createTextNode("↩ ")); bb.append(ikon(d, KI[c.onay ? "onay" : c.replik ? "replik" : c.kind] || "liste"), d.createTextNode(L(c.onay ? "Onay bekliyor" : c.replik ? "Ne diyeyim" : KL[c.kind] || "Not"))); m.append(bb);
        if (!c.gizli && c.q) m.append(e("div", "kw", "↳ " + c.q));  // panodaki gibi: kartı doğuran soru
        if (!c.gizli) m.append(c.replik ? e("span", "rp", c.text) : d.createTextNode(c.text));
        if (c.durum && !c.gizli) m.append(e("div", "kd", c.durum));  // Ne diyeyim?: şu an ne konuşuluyor
        if (typeof c.why === "string" && c.why && !/^\s*[\[{]/.test(c.why) && !c.gizli) m.append(e("div", "kw", c.why));  // kaynak/neden satırı (gri)
        const a = e("div", "a");
        // onay kartı (#76): Claude'un yapacağı iç işi yazılı onayla — yalnız anahtarlı eklentiden geçer
        (c.onay ? [["onaylandi", ["check", L("Onayla")], "Onayla"], ["reddedildi", ["x", L("Reddet")], "Reddet"]] :
        [["yapildi", ["check"], "Yaptım"], ["ertele", ["pause"], "Sonra: gündemde sıradaki maddede (gündem yoksa 5 dk sonra) yeniden göster"], ["gecildi", ["x"], "Gerek yok — bir daha önerilmesin"]].filter(([st]) => st !== "yapildi" || !["cevap", "not"].includes(c.kind)))
          .forEach(([st, lbl, tip]) => { const x = e("button"); x.append(ikon(d, lbl[0])); if (lbl[1]) x.append(e("span", null, lbl[1])); x.dataset.ack = st; x.dataset.id = c.id; x.title = L(tip); a.append(x); });
        k.append(m, a); (ds || list).append(k);
      });
      dahaCiz(list);
      qs.forEach(q => { const x = e("div", "q", " " + (q.tur === "ozet" ? L("Ne diyeyim? — replik hazırlanıyor…") : L(q.tur === "girdi" ? "İletildi: " : "Soruldu: ") + q.text)); x.prepend(ikon(d, "saat")); list.append(x); });
      if (!cards.length && !qs.length && !dil && !warn) list.append(e("div", "bos", L("Şimdilik kart yok")));
    }
    // Ekran paylaşımı kaydı (eski "yaparken kaydet"; aktarıcı paylaşım sürerken açar): toplantı sekmesi 1,5 sn'de bir arka plana "kare" der;
    // karşılaştırma ve kendiliğinden kanıt background.js'te.
    // Şerit ve uyarı alanı maskelenir (kart gelince "ekran değişti" sayılmasın).
    // Sekme arkadayken (10 Aralık): captureVisibleTab çalışmaz; kare doğrudan paylaşılan video öğesinin akışından alınır (otoArkaKare).
    let otoZaman = null, otoArkaT = 0, otoArkaOk = false, otoArkaNeden = "", otoArkaSuruyor = false, otoArkaSon = null;
    // arka sekmede görüntü akışından hiç kare alınamadıysa boşluk (≥ 5 sn) sekme görününce ya da kayıt kapanınca aktarıcıya bildirilir;
    // en az bir kare karara girdiyse bildirilmez. Neden (öğe yok / srcObject yok / hata adı) yalnız kısa etiket — içerik ya da ad yok.
    const otoSaat = t => new Date(t).toTimeString().slice(0, 8);
    function otoArkaKapat() {
      const t0 = otoArkaT; otoArkaT = 0; if (!t0) return;
      const sn = Math.round((Date.now() - t0) / 1000);
      if (sn >= 5 && !otoArkaOk) olay("ekran-arka", `${otoSaat(t0)}|${otoSaat(Date.now())}|${sn}` + (otoArkaNeden ? "|" + otoArkaNeden : ""));
      otoArkaOk = false; otoArkaNeden = "";
      if (otoArkaSon) { try { otoArkaSon.bmp.close(); } catch (e) {} otoArkaSon = null; }
    }
    function otoArkaBak() {
      if (document.visibilityState !== "visible") { if (!otoArkaT) { otoArkaT = Date.now(); otoArkaOk = false; otoArkaNeden = ""; } }
      else if (otoArkaT) otoArkaKapat();
    }
    document.addEventListener("visibilitychange", () => { if (otoZaman) otoArkaBak(); });  // zamanlayıcı arka sekmede kısılır; geçişin anı buradan
    // Izgara boyutu ve gri formülü background.js otoKare ile birebir aynı olmalı (OTO_W/OTO_H, (r·77 + g·150 + b·29) >> 8);
    // test/ekran-oto.py ikisini karşılaştırır.
    const OTO_W = 128, OTO_H = 72;
    const otoSure = (p, ms) => Promise.race([p, new Promise((_, r) => setTimeout(() => r(new Error("Timeout")), ms))]);
    // Paylaşılan öğeden tam çözünürlüklü kare → ImageBitmap. Öncelik: video.srcObject (MediaStream, WebRTC) canlı izinden ImageCapture.grabFrame
    // (sayfa çizimi arka sekmede durmuş olsa da iz akar); olmazsa drawImage(video). Tuval (canvas) öğesi doğrudan çizilir — sayfa arka sekmede
    // tuvali güncellemiyorsa kare bayattır (değişim görülmez, yanlış kayıt da üretmez). Hata atarsa neden kısa etiket (Error.name / durum).
    async function otoArkaKare() {
      const o = paylasimOge(); if (!o) throw Object.assign(new Error(), { name: "oge-yok" });
      const v = o.el;
      if (v.tagName === "VIDEO") {
        const ms = v.srcObject;
        const iz = ms && typeof ms.getVideoTracks === "function" ? ms.getVideoTracks().find(t => t.readyState === "live" && t.enabled) : null;
        if (iz && typeof ImageCapture === "function") {
          try { return await otoSure(new ImageCapture(iz).grabFrame(), 2000); } catch (e) { if (v.readyState < 2) throw e; }  // drawImage'a düş
        } else if (!ms && v.readyState < 2) throw Object.assign(new Error(), { name: "srcobject-yok" });
        if (!v.videoWidth || v.readyState < 2) throw Object.assign(new Error(), { name: "video-hazir-degil" });
        return await createImageBitmap(v);
      }
      if (!v.width || !v.height) throw Object.assign(new Error(), { name: "tuval-bos" });
      return await createImageBitmap(v);
    }
    async function otoArkaTur() {
      if (otoArkaSuruyor) return; otoArkaSuruyor = true;
      try {
        const bmp = await otoArkaKare();
        if (!bmp.width || !bmp.height) { bmp.close(); throw Object.assign(new Error(), { name: "bos-kare" }); }
        const c = new OffscreenCanvas(OTO_W, OTO_H), x = c.getContext("2d", { willReadFrequently: true });
        x.drawImage(bmp, 0, 0, OTO_W, OTO_H);
        let d; try { d = x.getImageData(0, 0, OTO_W, OTO_H).data; } catch (e) { bmp.close(); throw e; }  // SecurityError: kirli (taint) kaynak
        const g = new Array(OTO_W * OTO_H);
        for (let i = 0; i < g.length; i++) g[i] = (d[i * 4] * 77 + d[i * 4 + 1] * 150 + d[i * 4 + 2] * 29) >> 8;
        if (otoArkaSon) try { otoArkaSon.bmp.close(); } catch (e) {}
        otoArkaSon = { bmp, w: bmp.width, h: bmp.height };  // kayıt kararı çıkarsa arka plan PNG'yi bundan ister (otoArkaPng)
        otoArkaOk = true;
        chrome.runtime.sendMessage({ type: "otoKareArka", g }).catch(() => {});
      } catch (e) {
        if (!otoArkaOk && !otoArkaNeden) otoArkaNeden = String(e && e.name || "hata").replace(/[^\w-]/g, "").slice(0, 30) || "hata";
      } finally { otoArkaSuruyor = false; }
    }
    async function otoArkaPng() {
      const s = otoArkaSon; if (!s) return null;
      const c = new OffscreenCanvas(s.w, s.h); c.getContext("2d").drawImage(s.bmp, 0, 0);
      const blob = await c.convertToBlob({ type: "image/png" });
      const png = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(r.error); r.readAsDataURL(blob); });
      return { png, w: s.w, h: s.h };
    }
    chrome.runtime.onMessage.addListener((msg, _s, reply) => {
      if (msg.type !== "otoArkaPng") return;
      otoArkaPng().then(r => reply(Object.assign({ meeting: meetingInfo() }, r || {})), () => reply({ meeting: meetingInfo() })); return true;
    });
    function otoAyarla(acik) {
      if (acik && !otoZaman && window.top === window) otoZaman = setInterval(() => {
        otoArkaBak();
        if (!(inMeeting() || inCall())) return;
        if (document.visibilityState !== "visible") { otoArkaTur(); return; }  // arkada: görüntü akışından
        const maske = [...document.querySelectorAll("#suflor-serit, #suflor-toast")].map(e => e.getBoundingClientRect()).filter(r => r.width && r.height)
          .map(r => ({ x: r.left / innerWidth, y: r.top / innerHeight, w: r.width / innerWidth, h: r.height / innerHeight }));
        let bolge = null; try { bolge = paylasimBolge(); } catch (e) {}
        chrome.runtime.sendMessage({ type: "otoKare", maske, bolge }).catch(() => {});
      }, 1500);  // 5 Kasım: 3 sn → 1,5 sn (kararlılık ~1,5 sn; kısa açılır pencere de görülsün)
      else if (!acik && otoZaman) { clearInterval(otoZaman); otoZaman = null; otoArkaKapat(); }
    }
    // sesli çeviri okunurken toplantı sesi kısılır (v0.29.3): sayfadaki ses/video öğeleri %30'a, okuma bitince (ya da süre dolunca) eski düzeye.
    // Teams sesi Web Audio ile çalıyorsa öğe sesi etkisizdir — gerçek toplantıda doğrulanmadı.
    let kisSon = null, kisZaman = null;
    function kisAyarla(k) {
      if (window.top !== window) return;
      const geri = () => { for (const e of document.querySelectorAll("audio, video")) if (e.dataset.sfSes) { e.volume = +e.dataset.sfSes; delete e.dataset.sfSes; } clearTimeout(kisZaman); kisZaman = null; kisSon = null; };
      if (!k) { if (kisSon) geri(); return; }
      if (k.id === kisSon) return;
      kisSon = k.id;
      for (const e of document.querySelectorAll("audio, video")) { if (!e.dataset.sfSes) e.dataset.sfSes = String(e.volume); e.volume = Math.min(e.volume, +e.dataset.sfSes * 0.3); }
      clearTimeout(kisZaman); kisZaman = setTimeout(geri, Math.min(15000, k.kalan_ms + 300));
    }
    function paint(v) {
      otoAyarla(!!v.yaparken); kisAyarla((v.sesli_ceviri || {}).kis);
      // panodan/mini panodan kanıt istendi — toplantıdaki sekme çeker (çift isteği aktarıcı ayıklar). Arkadaysa da ister;
      // arka plan sekmeyi bir an öne getirip çeker (2 Ekim: pano aynı penceredeyken kanıt düşüyordu). Sesli "ekran görüntüsü al" (hedef ekran)
      // o an bakılan pencereyi ister — onu menü uygulaması çeker, sekme değil
      if (v.kanit_iste && v.kanit_iste.id !== kanitSon) { kanitSon = v.kanit_iste.id; if (window.top === window && v.kanit_iste.hedef !== "ekran" && (inMeeting() || inCall())) chrome.runtime.sendMessage({ type: "kanit", kaynak: v.kanit_iste.kaynak || "pano", istek: v.kanit_iste.id, not: v.kanit_iste.not }).catch(() => {}); }
      const sw = v.soyle_web;
      if (sw && sw.id !== soyleSon) { if (soyleSon !== undefined && !sw.dur && window.top === window && inCall()) soyleCal(sw); soyleSon = sw.id; }
      else if (!sw && soyleSon === undefined) soyleSon = null;
      if (sw && sw.dur && soyleDur !== sw.id && window.top === window) { soyleDur = sw.id; soyleYolla({ __suflor: "soyle", komut: "dur" }); }
      if (v.komut && v.komut.id !== komutSon) { if (komutSon !== undefined && window.top === window) toast(v.komut.metin, "vurgu", 3500); komutSon = v.komut.id; }
      else if (!v.komut && komutSon === undefined) komutSon = null;
      // anlık uyarı (adın geçti / uzun konuşma) — yalnız toplantı sekmesinde kısa bildirim; ilk yoklamada eskisi gösterilmez
      if (v.anlik && v.anlik.id !== anlikSon) { if (anlikSon !== undefined && window.top === window) toast(v.anlik.metin + (v.anlik.ayrinti ? " · " + v.anlik.ayrinti : ""), "dikkat", v.anlik.tur === "uzun" ? 15000 : 7000); anlikSon = v.anlik.id; }
      else if (!v.anlik && anlikSon === undefined) anlikSon = null;
      // Whisper durumu; karşı tarafın sesi henüz verilmediyse toplantı başına bir kez hatırlatma
      whisperView = v.whisper || null;
      // yerel ses yardımcısı açıksa (bekliyor/dinliyor) karşı sesi o alır — hatırlatma yok
      if (whisperView && cfg.whisper && whisperView.durum !== "yok" && inCall() && !whisperView.karsi && !["bekliyor", "dinliyor"].includes(whisperView.yerel) && karsiIpucu !== meetingInfo().title) {
        karsiIpucu = meetingInfo().title; toast(L("Karşı tarafın sesi için: simge → Karşı taraf → Aç"), "vurgu", 10000);
      }
      // Mac kart katmanı kartları ekranın alt ortasında gösteriyorsa (aktarıcı kart_katmani: true) şerit kartları yinelemez; alan yoksa eski aktarıcı = false
      const katman = v.kart_katmani === true;
      const cards = katman ? [] : kartSirala((v.cards || []).filter(c => KL[c.kind])), qs = v.questions || [], live = inMeeting();  // NOT kartı şeritte değil
      const warn = v.uyari || ""; // disk dolu / az yer — kart olmasa da şerit görünür
      const dil = (v.dil && v.dil.uyari) || ""; // konuşma dili beklenenden farklı (ayrıntı panoda)
      dilHedef = (v.dil && v.dil.hedef) || null;
      if (dil && dil !== dilUyari) toast(L("Döküm dili yanlış — panoya bak")); dilUyari = dil;
      if (!document.body || (!cards.length && !qs.length && !warn && !dil && !live)) { if (host) host.style.display = "none"; return; }
      ensure(); host.style.display = "block"; konumUygula();
      const ss = v.sessiz;
      ksDurum = { sessiz: !!(ss && ss.acik), ceviri: !!v.sesli_ceviri, gizli: !!v.gizli }; satirDil();  // sessiz: hapta 🔇; ertelenip geri gelen kart yeni sayılır (hap yeniden parlar)
      const s = JSON.stringify([cards.map(c => c.id + (c.geri || "")), qs.map(q => q.id), warn, dil, v.sure && [v.sure.kalan_dk, v.sure.kayma], live, DIL, katman,
        ss && [ss.acik, Math.ceil(ss.kalan_sn / 60), (ss.tutulan || []).length], v.ertelenen]); if (s === sig) return; sig = s;
      const top = PRI.find(k => cards.some(c => c.kind === k)) || "cevap";
      const pill = root.querySelector(".pill");
      // hap = nokta (en önemli kartın sınıf rengi; uyarıda kırmızı; kartsız toplantıda yeşil) + açık kart sayısı
      const pc = (warn || dil) ? COL.dur : cards.length ? COL[top] : (live ? "var(--ac)" : "var(--t3)");
      pill.style.setProperty("--pc", pc); pill.replaceChildren(el("i")); if (cards.length) pill.append(el("span", null, String(cards.length)));
      if (ss && ss.acik) pill.append(ikon(document, "mute"));
      pill.title = ss && ss.acik ? L("Suflor.me — sessiz; kartlar bekliyor") : L("Suflor.me — kısayollar ve kartlar için tıkla; sürükleyerek taşı");
      const fresh = cards.some(c => !seen.has(c.id + (c.geri || ""))); cards.forEach(c => seen.add(c.id + (c.geri || "")));
      if (fresh && !first) { pill.classList.remove("yeni"); void pill.offsetWidth; pill.classList.add("yeni"); }
      first = false;
      listeCiz(root.querySelector(".list"), v, cards, qs, warn, dil);
    }
    // toplantıdaki sekmede uzun yoklama — aktarıcı kart/✓/kanıt isteği değişince hemen döner (önce 3 sn yoklama,
    // kart → şerit ortanca 2,1 sn). Yanıtta "imza" yoksa (eski aktarıcı) ya da hata olursa 3 sn'lik yoklamaya döner.
    let imza = "", uzunAcik = false;
    async function pollCards(uzun) {
      if (!cfg.enabled) { if (host) host.style.display = "none"; return false; }
      try {
        const r = uzun === true ? await rf("/cards?bekle=25&imza=" + encodeURIComponent(imza), { signal: AbortSignal.timeout(35000) }) : await rf("/cards");
        if (r.ok) { const v = await r.json(); imza = v.imza || ""; paint(v); return !!v.imza; }
      } catch (e) { /* aktarıcı kapalı: şerit değişmez */ }
      return false;
    }
    async function uzunDongu() {
      if (uzunAcik) return; uzunAcik = true;
      try {
        while (cfg.enabled && (inMeeting() || inCall())) {
          const t = Date.now(); if (!(await pollCards(true))) break;
          if (Date.now() - t < 200) await new Promise(r => setTimeout(r, 200));  // aynı anda çok değişiklikte dönmesin
        }
      } finally { uzunAcik = false; }
    }
    setInterval(() => { if (uzunAcik) return; pollCards(); if (cfg.enabled && (inMeeting() || inCall())) uzunDongu(); }, 3000); setTimeout(pollCards, 1000);
  }
  setTimeout(adoptQueues, 3000); // önceki sekmeden kalan bekleyen satırlar
  log("yüklendi");
})();
