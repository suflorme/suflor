// Suflor.me menü çubuğu uygulaması (v0.27.0, Faz 5 çekirdek sürüm) — "~/Applications/Suflor.me.app" (v0.119.0'a kadar "Suflor Menü.app",
// uygulama klasöründe). Aktarıcı açar (ayar menu_cubugu: true): --port <aktarıcı portu> --anahtar <canli/kart-anahtari.txt>
// Kullanıcı Uygulamalar'dan, Launchpad'den ya da Spotlight'tan açınca argüman gelmez: aktarıcının son açışta yazdığı argümanlar
// (Application Support/Suflor/menu-argumanlar.json) kullanılır ve pano penceresi açılır; açıkken simgeye tıklamak pencereyi öne getirir.
// - Menü çubuğunda Replik işareti; biçim durumu söyler: boş (bekliyor), dolu (dinliyor: Whisper kanalı akıyor), nokta (açık kart),
//   turuncu nokta (onay bekleyen iş). Durum aktarıcının şerit uzun yoklamasından (GET /cards?bekle=25).
// - Tıkla: buzlu cam (NSVisualEffectView) panelde mini pano — panonun ?gorunum=panel görünümü (WKWebView, saydam). Panel ekran
//   paylaşımında görünmez (sharingType none), odak çalmaz (nonactivating). Sağ tık: Panoyu aç · kısayol · Çık.
// - Kart katmanı (30 Ekim, KartKatmani; v2 aynı gün): önemli kart alt ortada tek tek, bilgi satırları sağ altta, yan şerit sağ kenarda (aktarıcı `kart_katmani: true` verirken).
// - Pano penceresi (v0.104.0): "Panoyu aç" ve bildirim tam panoyu bu uygulamanın Mac penceresinde açar (PanoPencere); "Panoyu tarayıcıda aç" eski yol.
// - Mac geneli bas-konuş: Option + Shift + Boşluk basılı tut → mikrofon (16 kHz) → bırakınca POST /bas-konus (anahtar + pano kökeni).
//   Carbon sıcak tuşu basma/bırakmayı ayrı verir; Erişilebilirlik izni gerekmez, mikrofon izni bu uygulamaya sorulur.
// Ağ: yalnız 127.0.0.1. Ses yalnız aktarıcıya gider (Mac'ten çıkmaz).
import Cocoa
import WebKit
import AVFoundation
import Carbon.HIToolbox
import ApplicationServices
import ScreenCaptureKit
import UserNotifications

setvbuf(stdout, nil, _IOLBF, 0)  // günlük dosyasına satır satır (open --stdout)
let hamArg = CommandLine.arguments
let ELLE = !hamArg.dropFirst().contains { $0.hasPrefix("--") }  // kullanıcı açtı (aktarıcı her zaman --port verir)
// 5 Kasım (kullanıcı): ayar `ekran_paylasimda_goster: true` iken Suflor pencereleri (pano, mini panel, kartlar) ekran paylaşımında ve
// ekran görüntüsünde görünür (tanıtım/demo için); varsayılan kapalı = gizli. Açık pencerelere 2 sn'de bir uygulanır.
func paylasimTuru() -> NSWindow.SharingType {
    let yol = NSHomeDirectory() + "/Library/Application Support/Suflor/ayar.json"
    let ay = FileManager.default.contents(atPath: yol).flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] } ?? [:]
    return (ay["ekran_paylasimda_goster"] as? Bool) == true ? .readOnly : .none
}
let args: [String] = ELLE ? [hamArg[0]] + {
    let dz = NSHomeDirectory() + "/Library/Application Support/Suflor/"
    if let d = FileManager.default.contents(atPath: dz + "menu-argumanlar.json"), let a = try? JSONSerialization.jsonObject(with: d) as? [String], a.contains("--port") { return a }
    // aktarıcı henüz yazmadıysa ayar dosyasından port ve anahtar (kurulumdaki varsayılanlarla)
    let ay = FileManager.default.contents(atPath: dz + "ayar.json").flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] } ?? [:]
    let uy = ((ay["uygulama"] as? String) ?? "~/Library/Application Support/Suflor") as NSString
    return ["--port", "\((ay["port"] as? Int) ?? 8765)", "--anahtar", uy.expandingTildeInPath + "/canli/kart-anahtari.txt"]
}() : hamArg
// günlük satırları saatli (13 Ekim deneme 8: "bildirim izni yok" satırının ne zaman yazıldığı bilinemedi); teşhis kiplerinin çıktısı saatsiz
let TANI = args.contains { ["--ax-dokum", "--ax-altyazi", "--kanit-dene", "--ekran-dene", "--ekran-izni", "--simge-yaz", "--izin-durum", "--kart-dene"].contains($0) }
let saatBicim: DateFormatter = { let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.dateFormat = "yyyy-MM-dd HH:mm:ss"; return f }()
func print(_ items: Any..., separator: String = " ", terminator: String = "\n") {
    let s = items.map { "\($0)" }.joined(separator: separator)
    Swift.print(TANI ? s : "\(saatBicim.string(from: Date())) \(s)", terminator: terminator)
}
func arg(_ ad: String) -> String? { if let i = args.firstIndex(of: ad), i + 1 < args.count { return args[i + 1] }; return nil }
let PORT = Int(arg("--port") ?? "8765") ?? 8765
let ANAHTAR_YOL = arg("--anahtar") ?? ""
let KOK = "http://127.0.0.1:\(PORT)"
var bildirimIzni = false  // izin yoksa aktarıcı bildirimi eski yolla (osascript) gösterir
func anahtar() -> String { (try? String(contentsOfFile: ANAHTAR_YOL, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) ?? "" }
func istek(_ yol: String, _ govde: [String: Any]? = nil, sure: TimeInterval = 10, _ bitti: @escaping ([String: Any]?) -> Void) {
    guard let u = URL(string: KOK + yol) else { bitti(nil); return }
    var q = URLRequest(url: u, timeoutInterval: sure)
    q.setValue(anahtar(), forHTTPHeaderField: "X-Suflor-Anahtar"); q.setValue(bildirimIzni ? "menu" : "menu-izinsiz", forHTTPHeaderField: "X-Suflor-Istemci")
    if let g = govde {
        q.httpMethod = "POST"; q.httpBody = try? JSONSerialization.data(withJSONObject: g)
        q.setValue(KOK, forHTTPHeaderField: "Origin")  // bas-konuş yalnız pano kökeniyle + anahtarla kabul edilir
        q.setValue("application/json", forHTTPHeaderField: "Content-Type")
    }
    URLSession.shared.dataTask(with: q) { d, _, _ in
        bitti(d.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] })
    }.resume()
}

// --- Replik işareti (marka/suflor-isaret.svg'nin iki tırnağı), 18 pt şablon görüntü ------------------------------------------
enum Durum { case bekliyor, dinliyor, kart, eylem, kayit }
func isaret(_ d: Durum) -> NSImage {
    let boy = NSSize(width: 22, height: 18)
    let img = NSImage(size: boy, flipped: true) { _ in
        let s: CGFloat = 18.0 / 64.0
        func tirnak(_ dx: CGFloat) -> NSBezierPath {
            let p = NSBezierPath(); let cx = (23.5 + dx) * s, cy = (37.6 - 3.3) * s, r = 7.6 * s
            p.appendArc(withCenter: NSPoint(x: cx, y: cy), radius: r, startAngle: 0, endAngle: 360)
            p.move(to: NSPoint(x: (31.1 + dx) * s, y: (30.38 - 3.3) * s))
            p.curve(to: NSPoint(x: (18.56 + dx) * s, y: (48.24 - 3.3) * s), controlPoint1: NSPoint(x: (31.48 + dx) * s, y: (39.5 - 3.3) * s),
                    controlPoint2: NSPoint(x: (26.16 + dx) * s, y: (45.58 - 3.3) * s))
            p.curve(to: NSPoint(x: (23.5 + dx) * s, y: (37.6 - 3.3) * s), controlPoint1: NSPoint(x: (23.65 + dx) * s, y: (44.44 - 3.3) * s),
                    controlPoint2: NSPoint(x: (25.17 + dx) * s, y: (40.79 - 3.3) * s))
            return p
        }
        // renkli noktalı durumlarda görüntü şablon değil: tırnaklar menü çubuğunun yazı rengiyle (koyu çubukta siyah görünmüyordu, yalnız turuncu nokta kalıyordu)
        (d == .eylem || d == .kayit ? NSColor.labelColor : NSColor.black).set()
        for dx: CGFloat in [0, 19] {
            let p = tirnak(dx)
            if d == .dinliyor || d == .kayit { p.fill() } else { p.lineWidth = 1.2; p.stroke() }
        }
        if d == .kart || d == .eylem || d == .kayit {
            (d == .eylem ? NSColor.systemOrange : d == .kayit ? NSColor.systemRed : NSColor.black).set()
            NSBezierPath(ovalIn: NSRect(x: 16.5, y: 1, width: 5, height: 5)).fill()
        }
        return true
    }
    img.isTemplate = (d == .bekliyor || d == .dinliyor || d == .kart)
    return img
}

// --- Panel: odak çalmayan, paylaşımda görünmeyen, buzlu cam ------------------------------------------------------------
final class Panel: NSPanel {
    override var canBecomeKey: Bool { true }  // not/soru kutusuna yazılabilsin
}
final class Uygulama: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate, UNUserNotificationCenterDelegate {
    func applicationWillTerminate(_ n: Notification) { print("MENÜ: kapanıyor (pid \(getpid()))") }  // v0.255.8: yeniden başlamada kapanış saati günlükte
    var oge: NSStatusItem!; var panel: Panel!; var web: WKWebView!; var pano: PanoPencere?
    var durum: Durum = .bekliyor; var imza = ""; var gorulenKart = Set<String>(); var acikKart = Set<String>()
    var kayitci: Kayitci?; var sicakTus: EventHotKeyRef?; let masaustu = Masaustu(); var masaustuMic: MasaustuMic?; var masaustuKanit: MasaustuKanit?; var masaustuAltyazi: MasaustuAltyazi?
    var digerTuslar: [EventHotKeyRef?] = []; var sonBildirim = ""; var sonPanoAc = ""; var ortakMik: OrtakMik?; var akisZaman: Timer?; var sonDurum: [String: Any]?
    var kartKatmani: KartKatmani?  // v0.159.0: kart katmanı (mini panonun yerine); 30 Ekim v2: önemli kart + bilgi akışı + yan şerit
    func applicationDidFinishLaunching(_ n: Notification) {
        Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { _ in  // ekran_paylasimda_goster değişince açık pencerelere uygula
            let t = paylasimTuru(); for w in NSApp.windows where w.sharingType != t { w.sharingType = t }
        }
        oge = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        oge.button?.image = isaret(.bekliyor); oge.button?.toolTip = "Suflor.me"
        oge.button?.target = self; oge.button?.action = #selector(tiklandi(_:)); oge.button?.sendAction(on: [.leftMouseUp, .rightMouseUp])
        panelKur(); sicakTusKur()
        kartKatmani = KartKatmani(ack: { id, durum, bitti in istek("/card-ack", ["id": id, "status": durum]) { v in bitti((v?["ok"] as? Bool) == true) } },
                                  eylemKarar: { id, durum, bitti in istek("/eylem-karar", ["id": id, "durum": durum]) { v in bitti((v?["ok"] as? Bool) == true) } },
                                  panoAc: { [weak self] in self?.panoPencere() }, panelAc: { [weak self] in self?.yanPanelAc() })
        yoklamaDongusu()
        istek("/status") { v in let dg = (v?["ayarlar"] as? [String: Any])?["deger"] as? [String: Any]; DispatchQueue.main.async { dilAyarla(dg?["dil"] as? String); if !args.contains("--koyu") { temaAyarla(dg?["tema"] as? String) } } }
        if args.contains("--ortak-mik") { let o = OrtakMik(); ortakMik = o; o.dongu() }  // toplantıya sesli söyle (v0.38.0)
        // bildirimler bu uygulamadan (v0.31.3): tıklayınca özet açılır — osascript bildirimi Betik Düzenleyici'yi açıyordu
        let nc = UNUserNotificationCenter.current(); nc.delegate = self
        nc.requestAuthorization(options: [.alert, .sound]) { izin, _ in bildirimIzni = izin; if !izin { print("BİLDİRİM: izin yok (Sistem Ayarları → Bildirimler → Suflor.me)") } }
        Timer.scheduledTimer(withTimeInterval: 60, repeats: true) { _ in  // izin sonradan Sistem Ayarları'ndan verilebilir
            UNUserNotificationCenter.current().getNotificationSettings { a in bildirimIzni = a.authorizationStatus == .authorized || a.authorizationStatus == .provisional }
        }
        if !args.contains("--masaustu-kapali") {
            masaustu.dongu()
            if !args.contains("--masaustu-mic-kapali") { let m = MasaustuMic(masaustu) { [weak self] in self?.kayitci != nil }; masaustuMic = m; m.dongu() }
            let k = MasaustuKanit(masaustu); masaustuKanit = k; k.dongu()
            if !args.contains("--masaustu-altyazi-kapali") { let a = MasaustuAltyazi(masaustu); masaustuAltyazi = a; a.dongu() }  // masaüstü Teams canlı altyazısı (13 Kasım)
        }
        // panel Esc ile kapanır (12 Ekim: açık kalan panel kapatılamıyordu)
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] e in
            if e.keyCode == 53, let p = self?.panel, p.isVisible { p.orderOut(nil); return nil }
            return e
        }
        if ELLE { panoPencere() }  // Uygulamalar'dan açıldı: kullanıcı pencere bekliyor
    }
    // açıkken Dock, Launchpad, Spotlight ya da Finder'dan yeniden açılınca pano penceresi öne gelir
    func applicationShouldHandleReopen(_ s: NSApplication, hasVisibleWindows v: Bool) -> Bool { panoPencere(); return false }
    func panelKur() {
        panel = Panel(contentRect: NSRect(x: 0, y: 0, width: 360, height: 500), styleMask: [.nonactivatingPanel, .borderless, .resizable], backing: .buffered, defer: true)
        panel.isFloatingPanel = true; panel.level = .statusBar; panel.hidesOnDeactivate = false; panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        panel.sharingType = paylasimTuru()  // ekran paylaşımında görünmesin (ayarla açılabilir) (kartlar karşı tarafa gitmesin)
        panel.isOpaque = false; panel.backgroundColor = .clear; panel.hasShadow = true; panel.isMovableByWindowBackground = true
        let ve = NSVisualEffectView(frame: panel.contentView!.bounds); ve.autoresizingMask = [.width, .height]
        ve.material = .popover; ve.blendingMode = .behindWindow; ve.state = .active; ve.wantsLayer = true; ve.layer?.cornerRadius = 12; ve.layer?.masksToBounds = true
        let c = WKWebViewConfiguration(); c.websiteDataStore = .default()
        web = WKWebView(frame: ve.bounds, configuration: c); web.autoresizingMask = [.width, .height]; web.navigationDelegate = self; web.uiDelegate = self
        web.setValue(false, forKey: "drawsBackground")  // saydam: buzlu cam görünsün
        ve.addSubview(web); panel.contentView = ve
        // sağ üst köşede büyüt: tam pano Mac penceresinde (panel kapanır)
        let b = NSButton(image: NSImage(systemSymbolName: "arrow.up.left.and.arrow.down.right", accessibilityDescription: T("Panoyu aç"))!, target: self, action: #selector(panelBuyut))
        b.isBordered = false; b.bezelStyle = .regularSquare; b.contentTintColor = .secondaryLabelColor; b.toolTip = T("Panoyu aç (tam pencere)")
        b.frame = NSRect(x: ve.bounds.width - 26, y: ve.bounds.height - 24, width: 18, height: 18); b.autoresizingMask = [.minXMargin, .minYMargin]
        ve.addSubview(b)
    }
    func panelYukle() {
        let k = anahtar().addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? ""
        if let u = URL(string: "\(KOK)/?gorunum=panel&k=\(k)") { web.load(URLRequest(url: u)) }
    }
    // bağlantılar (kart içi) varsayılan tarayıcıda
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if a.navigationType == .linkActivated, let u = a.request.url, !(u.absoluteString.hasPrefix(KOK + "/?gorunum")) { NSWorkspace.shared.open(u); decisionHandler(.cancel); return }
        decisionHandler(.allow)
    }
    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url { NSWorkspace.shared.open(u) }; return nil
    }
    @available(macOS 12.0, *)
    func webView(_ w: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type t: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(yerelKoken(o) && t == .microphone ? .grant : .deny)
    }
    @objc func tiklandi(_ s: NSStatusBarButton) {
        if NSApp.currentEvent?.type == .rightMouseUp { menuGoster(); return }
        if panel.isVisible { panel.orderOut(nil); return }
        if web.url == nil { panelYukle() }
        if let b = oge.button, let w = b.window {
            let r = w.convertToScreen(b.convert(b.bounds, to: nil)); let ekran = w.screen?.visibleFrame ?? NSScreen.main!.visibleFrame
            var x = r.midX - panel.frame.width / 2; x = max(ekran.minX + 8, min(x, ekran.maxX - panel.frame.width - 8))
            panel.setFrameOrigin(NSPoint(x: x, y: r.minY - panel.frame.height - 6))
        }
        panel.makeKeyAndOrderFront(nil); gorulenKart = acikKart; simgeGuncelle()
        if let v = sonDurum { kartKatmani?.isle(v, panelAcik: true) }  // yan şeridin rozeti hemen sıfırlansın
    }
    func menuGoster() {
        let m = NSMenu()
        m.addItem(withTitle: T("Panoyu aç"), action: #selector(panoAc), keyEquivalent: "").target = self
        m.addItem(withTitle: T("Panoyu tarayıcıda aç"), action: #selector(panoTarayici), keyEquivalent: "").target = self
        m.addItem(withTitle: T("Paneli yenile"), action: #selector(panelYenile), keyEquivalent: "").target = self
        if panel.isVisible { m.addItem(withTitle: T("Paneli kapat (Esc)"), action: #selector(panelKapat), keyEquivalent: "").target = self }
        m.addItem(.separator())
        for t in ["Bas-konuş: Option + Shift + Boşluk basılı tut", "Kanıt: Option + Shift + K", "Ne diyeyim?: Option + Shift + O", "Sessiz (10 dk kart yok): Option + Shift + M"] + (args.contains("--ortak-mik") ? ["Asistan sussun: Option + Shift + S"] : []) {
            let b = m.addItem(withTitle: T(t), action: nil, keyEquivalent: ""); b.isEnabled = false
        }
        m.addItem(.separator())
        m.addItem(withTitle: T("Suflor.me menüsünden çık"), action: #selector(cik), keyEquivalent: "").target = self
        oge.menu = m; oge.button?.performClick(nil); oge.menu = nil
    }
    @objc func panoAc() { panoPencere() }
    @objc func panelBuyut() { panel.orderOut(nil); panoPencere() }
    @objc func panoTarayici() { let k = anahtar().addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? ""; if let u = URL(string: "\(KOK)/?k=\(k)") { NSWorkspace.shared.open(u) } }
    @objc func panoPencere() { panoBolumAc("") }
    func panoBolumAc(_ bolum: String) { if pano == nil { pano = PanoPencere { [weak self] in self?.panelGoster() } }; pano?.goster(bolum: bolum) }
    func panelGoster() { if !panel.isVisible { tiklandi(oge.button!) } }
    // kart katmanının yan şeridi ya da bilgi satırı: panel ekranın sağ kenarında, dikeyde ortada (bütün kartlar tam metinle); açıksa kapanır
    func yanPanelAc() {
        if panel.isVisible { panel.orderOut(nil); return }
        if web.url == nil { panelYukle() }
        let e = (NSScreen.screens.first ?? NSScreen.main)?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 875)
        let h = min(e.height - 40, max(panel.frame.height, 620)), w = panel.frame.width
        panel.setFrame(NSRect(x: e.maxX - w - 14, y: round(e.midY - h / 2), width: w, height: h), display: true)
        panel.makeKeyAndOrderFront(nil); gorulenKart = acikKart; simgeGuncelle()
        if let v = sonDurum { kartKatmani?.isle(v, panelAcik: true) }  // rozet hemen sıfırlansın
    }  // panodaki "mini pano" düğmesi: menüdeki panel
    @objc func panelYenile() { panelYukle() }
    @objc func panelKapat() { panel.orderOut(nil) }
    @objc func cik() { NSApp.terminate(nil) }
    // --- durum: şeridin uzun yoklaması ---
    func yoklamaDongusu() {
        let im = imza.addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? ""
        istek("/cards?bekle=25&imza=\(im)", sure: 35) { [weak self] v in
            DispatchQueue.main.async {
                guard let self = self else { return }
                if let v = v { self.isle(v) }
                DispatchQueue.main.asyncAfter(deadline: .now() + (v == nil ? 5 : 0.2)) { self.yoklamaDongusu() }
            }
        }
    }
    func isle(_ v: [String: Any]) {
        imza = v["imza"] as? String ?? ""; sonDurum = v
        dilAyarla(v["arayuz_dili"] as? String)  // açılışta /status tek denemeydi; aktarıcı geç açılırsa ya da dil Ayarlar'dan değişirse menü de değişir
        masaustuKanit?.iste(v["kanit_iste"] as? [String: Any])  // masaüstü toplantıdayken kanıtı toplantı penceresinden al
        if let pa = v["pano_ac"] as? [String: Any], let id = pa["id"] as? String, id != sonPanoAc { sonPanoAc = id; if pa["gorunum"] as? String == "ayarlar" { if pano == nil { pano = PanoPencere { [weak self] in self?.panelGoster() } }; pano?.ayarPenceresi("") } else { panoBolumAc(pa["bolum"] as? String ?? "") } }  // /pano-ac (kurulum, eklenti, sesle pano; bolum = pano.html panoBolum)
        if let b = v["bildirim"] as? [String: Any], let id = b["id"] as? String, id != sonBildirim {
            let ilk = sonBildirim.isEmpty; sonBildirim = id
            if !ilk || ((b["t"] as? Double).map { Date().timeIntervalSince1970 - $0 < 30 } ?? false) { bildir(b) }  // açılışta eski bildirim yinelenmesin
        }
        kartKatmani?.isle(v, panelAcik: panel.isVisible)
        let kartlar = (v["cards"] as? [[String: Any]] ?? []).filter { ($0["status"] as? String) == "acik" && ($0["sessiz"] == nil) }
        acikKart = Set(kartlar.compactMap { $0["id"] as? String })
        let eylem = ((v["eylem"] as? [String: Any])?["liste"] as? [[String: Any]] ?? []).contains { ($0["durum"] as? String) == "bekliyor" && ($0["sunuldu"] != nil) }
        let wh = v["whisper"] as? [String: Any] ?? [:]
        let dinliyor = (wh["ben"] as? Bool ?? false) || (wh["karsi"] as? Bool ?? false)
        durum = eylem ? .eylem : !acikKart.subtracting(gorulenKart).isEmpty && !panel.isVisible ? .kart : dinliyor ? .dinliyor : .bekliyor
        if panel.isVisible { gorulenKart = acikKart }
        simgeGuncelle()
    }
    func bildir(_ b: [String: Any]) {
        let c = UNMutableNotificationContent()
        c.title = b["baslik"] as? String ?? "Suflor.me"; c.subtitle = b["alt"] as? String ?? ""; c.body = b["metin"] as? String ?? ""; c.sound = .default
        if let s = b["son"] as? String { c.userInfo = ["son": s] }
        if let h = b["hatirlat"] as? String, let ak = b["aksiyon"] as? [String], ak.contains("hazirlik") {  // toplantı hatırlatması: Hazırlık / Katıl düğmeleri (düğme dışı tıklama eskisi gibi panoyu açar)
            let ikili = ak.contains("katil")
            var eylemler = [UNNotificationAction(identifier: "hazirlik", title: T("Hazırlık"), options: [])]
            if ikili { eylemler.append(UNNotificationAction(identifier: "katil", title: T("Katıl"), options: [])) }
            let kat = ikili ? "suflor-hatirlat-ikili" : "suflor-hatirlat-hazirlik"
            UNUserNotificationCenter.current().setNotificationCategories([UNNotificationCategory(identifier: kat, actions: eylemler, intentIdentifiers: [], options: [])])
            c.categoryIdentifier = kat; c.userInfo = ["hatirlat": h]
        }
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: b["id"] as? String ?? UUID().uuidString, content: c, trigger: nil)) { h in
            if let h = h { print("BİLDİRİM: gösterilemedi (\(h.localizedDescription))") }
        }
    }
    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification, withCompletionHandler t: @escaping (UNNotificationPresentationOptions) -> Void) { t([.banner, .list, .sound]) }
    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive y: UNNotificationResponse, withCompletionHandler t: @escaping () -> Void) {
        if let h = y.notification.request.content.userInfo["hatirlat"] as? String, ["hazirlik", "katil"].contains(y.actionIdentifier) {  // düğme: aktarıcıya (pano kökeni + anahtar, istek() ile); başarısızsa pano
            istek("/toplanti-hatirlat", ["islem": y.actionIdentifier == "katil" ? "ac" : "hazirlik", "id": h]) { [weak self] v in if (v?["ok"] as? Bool) != true { DispatchQueue.main.async { self?.panoAc() } } }
        } else if let s = y.notification.request.content.userInfo["son"] as? String {   // özet: aktarıcı varsayılan uygulamayla açar; açamazsa pano
            istek("/son-ac", ["id": s]) { [weak self] v in if (v?["ok"] as? Bool) != true { DispatchQueue.main.async { self?.panoAc() } } }
        } else { panoAc() }
        t()
    }
    func simgeGuncelle() { oge.button?.image = isaret(kayitci != nil ? .kayit : durum) }
    // --- Mac geneli bas-konuş (Carbon sıcak tuş: basma + bırakma) ---
    func sicakTusKur() {
        var tur = [EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed)),
                   EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyReleased))]
        let ben = Unmanaged.passUnretained(self).toOpaque()
        InstallEventHandler(GetApplicationEventTarget(), { _, olay, veri in
            let u = Unmanaged<Uygulama>.fromOpaque(veri!).takeUnretainedValue()
            var hk = EventHotKeyID()
            GetEventParameter(olay, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID), nil, MemoryLayout<EventHotKeyID>.size, nil, &hk)
            let basildi = GetEventKind(olay) == UInt32(kEventHotKeyPressed)
            switch hk.id {
            case 1: if basildi { u.basBasla() } else { u.basBitir() }
            case 2: if basildi { u.kisayol("kanit") }
            case 3: if basildi { u.kisayol("ozet") }
            case 4: if basildi { u.kisayol("sessiz") }
            case 5: if basildi { u.kisayol("soyle") }
            default: break
            }
            return noErr
        }, 2, &tur, ben, nil)
        let id = EventHotKeyID(signature: OSType(0x53464C52), id: 1)  // 'SFLR'
        let r = RegisterEventHotKey(UInt32(kVK_Space), UInt32(optionKey | shiftKey), id, GetApplicationEventTarget(), 0, &sicakTus)
        if r != noErr { oge.button?.toolTip = "Suflor.me — " + TE("Option + Shift + Boşluk başka uygulamada kullanılıyor", "Option + Shift + Space is used by another app") }
        // v0.31.0: eklentinin kısayolları Mac genelinde (masaüstü Teams/Zoom'da da). Chrome'daki aynı kısayolu bu uygulama yakalar; iş aynı kalır:
        // kanıt isteği aktarıcıya gider, tarayıcıdaki toplantıda eklenti, masaüstünde bu uygulama çeker. Ayar `kisayollar: false` kapatır.
        if !args.contains("--kisayol-kapali") {
            for (i, tus) in [(UInt32(2), kVK_ANSI_K), (UInt32(3), kVK_ANSI_O), (UInt32(4), kVK_ANSI_M)] + (args.contains("--ortak-mik") ? [(UInt32(5), kVK_ANSI_S)] : [] as [(UInt32, Int)]) {
                var ref: EventHotKeyRef?
                if RegisterEventHotKey(UInt32(tus), UInt32(optionKey | shiftKey), EventHotKeyID(signature: OSType(0x53464C52), id: i), GetApplicationEventTarget(), 0, &ref) == noErr { digerTuslar.append(ref) }
                else { print("KISAYOL: Option + Shift + \(["", "", "K", "O", "M", "S"][Int(i)]) başka uygulamada kullanılıyor") }
            }
        }
    }
    func kisayol(_ tur: String) {
        NSSound(named: "Tink")?.play()
        let (yol, govde): (String, [String: Any]) = tur == "kanit" ? ("/kanit-iste", ["kaynak": "kisayol"]) : ("/komut", ["tur": tur])
        istek(yol, govde) { [weak self] v in DispatchQueue.main.async {
            if v == nil { self?.uyar(TE("Aktarıcıya ulaşılamadı", "Cannot reach the local service")) }
            else if tur == "soyle", let m = v?["metin"] as? String, let r = m.range(of: "⚠ ") { self?.uyar(String(m[r.upperBound...])) }  // ör. BlackHole yok, cevap yok
        } }
    }
    func basBasla() {
        guard kayitci == nil else { return }
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .notDetermined: AVCaptureDevice.requestAccess(for: .audio) { _ in }; uyar(TE("Mikrofon izni soruldu — izin verip yeniden bas", "Microphone permission requested — allow it, then press again")); return
        case .denied, .restricted: uyar(TE("Mikrofon izni yok: Sistem Ayarları → Gizlilik ve Güvenlik → Mikrofon → Suflor.me", "No microphone permission: System Settings → Privacy & Security → Microphone → Suflor.me")); return
        default: break
        }
        let k = Kayitci(); guard k.basla() else { uyar(TE("Mikrofon açılamadı", "Could not open the microphone")); return }
        kayitci = k; simgeGuncelle(); NSSound(named: "Pop")?.play()
        akisZaman = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in  // konuşurken 0,5 sn'de bir parça (aktarıcı duraksamada döker, "hı hı" bakar)
            guard let d = self?.kayitci?.yeni(), !d.isEmpty else { return }
            istek("/bas-konus", ["komut": "parca", "pcm": d.base64EncodedString()]) { _ in }
        }
        istek("/bas-konus", ["komut": "basla"]) { [weak self] v in
            if let v = v, (v["ok"] as? Bool) == false { DispatchQueue.main.async { _ = self?.kayitci?.durdur(); self?.kayitci = nil; self?.simgeGuncelle(); self?.uyar(v["err"] as? String ?? TE("Bas-konuş başlamadı", "Push-to-talk did not start")) } }
        }
    }
    func basBitir() {
        guard let k = kayitci else { return }
        akisZaman?.invalidate(); akisZaman = nil
        let pcm = k.durdur(); kayitci = nil; simgeGuncelle()
        istek("/bas-konus", ["pcm": pcm.base64EncodedString()], sure: 20) { [weak self] v in
            if let v = v, (v["ok"] as? Bool) == false { DispatchQueue.main.async { self?.uyar(v["err"] as? String ?? TE("Gönderilemedi", "Could not send")) } }
        }
    }
    func uyar(_ m: String) { NSSound(named: "Basso")?.play(); oge.button?.toolTip = "Suflor.me — " + m; print("UYARI: " + m) }
}

// --- Kart katmanı (30 Ekim; v2 aynı gün, gerçek toplantı bulgularıyla): üç katman, hepsi kendi küçük NSPanel'inde ----------------------------
// 1) Önemli kart (Söyle, Dur, Cevap, Ne diyeyim, onay kartı, sesle sorulan "yazayım mı?" işi): ekranın alt ortasında (varsayılan ana ekranın
//    altından 110 pt yukarı; sürüklenir, yer UserDefaults `kartKatmaniYer`, çift tık ya da sağ tık → sıfırla). Aynı anda yalnız bir tane; tam metin
//    (çok uzunsa kart içinde kayar); kullanıcı kapatana kadar kalır: ✕ (katmandan çıkar, okunmuş sayılır; kart yan panelde kalır), Tamam · Sonra · Gerek yok
//    (/card-ack), onay kartında Onayla · Reddet, "yazayım mı?" işinde Onayla · Reddet (/eylem-karar). Bekleyenler sırada ("+2 sırada"), Dur sıranın
//    başına geçer; kapatınca sıradaki yumuşak geçişle gelir. Panodan, şeritten ya da sesle kapanan kart katmandan da çıkar.
// 2) Bilgi akışı (Not kartı, anlık uyarı — uzun konuşma, adın geçti —, kalan süre 15/5/0 dk, gündem kayması, sessiz kip, disk ve dil uyarısı):
//    ekranın sağ altında küçük, yarı saydam satır; gelişte bir kez yumuşak nabız; ayar.json `kart_sure.bilgi` (10) sn sonra söner (fare üstündeyken
//    beklemez); üst üste en çok 3; düğme yok, tıklayınca yan panel açılır.
// 3) Yan şerit: ekranın sağ kenarında ince dikey çizgi ve okunmamış kart rozeti (yan panel son açıldıktan sonra gelen açık kartlar); fare gelince
//    genişler; tıklayınca menü uygulamasının paneli sağ kenarda açılır (bütün kartlar tam metinle, yazı kutusu, mikrofon).
// Üçü de paylaşımda görünmez, odak çalmaz, tam ekranda görünür; kart dışına tıklama alttaki uygulamaya gider (ekranı kaplayan pencere yok).
// Aktarıcı /cards cevabında `kart_katmani: true` verirken çalışır (ayar kart_katmani: false kapatır); yalnız uygulama açıldıktan sonra gelenler.
func kRenk(_ h: UInt32, _ a: CGFloat = 1) -> NSColor { NSColor(srgbRed: CGFloat((h >> 16) & 255) / 255, green: CGFloat((h >> 8) & 255) / 255, blue: CGFloat(h & 255) / 255, alpha: a) }
func kDinamik(_ acik: NSColor, _ koyu: NSColor) -> NSColor { NSColor(name: nil) { $0.bestMatch(from: [.aqua, .darkAqua]) == .darkAqua ? koyu : acik } }
func TE(_ tr: String, _ en: String) -> String { ARAYUZ_EN ? en : tr }
enum KR {  // pano/renk.css ile aynı aile (11 Aralık: nötr zemin, kırmızı vurgu; krem kalktı)
    // Kartın saydamlığı tek sabitte: cam üstündeki nötr tülün örtücülüğü (açık görünüm); koyu görünümde KOYU_KAT katı — sistem camı arkadaki
    // görüntünün parlaklığına uyar, açık zeminde koyu kartın açık yazısı yalnız böyle okunur (31 Ekim: 0.10 koyu tül beyaz zeminde okunmuyordu). macOS 26+'da kart Bildirim Merkezi'nin
    // camı (NSGlassEffectView .regular): arkadaki görüntü bulanık ve hafif seçilir, renk ve ışık geçer; tül yalnız yazıyı her zeminde okunur tutar.
    // 31 Ekim ölçümü (gerçek ekran görüntüsü): NSVisualEffectView'in arka pencere malzemeleri (hudWindow, popover, menu…) macOS 27'de arkayı
    // tamamen eritip tek renge çeviriyor — kart buzlu değil düz renkli kutu gibi görünüyordu; üstündeki 0.32 tül bunu daha da opak yapıyordu.
    static let ORTU: CGFloat = 0.14, KOYU_KAT: CGFloat = 2.5
    static let MALZEME: NSVisualEffectView.Material = .popover  // yalnız macOS 26 öncesi yedek (cam yok)
    static func zemin(_ a: CGFloat = ORTU) -> NSColor { kDinamik(kRenk(0xFBFBFC, a), kRenk(0x16191E, min(1, a * KOYU_KAT))) }
    static let cizgi = kDinamik(kRenk(0x0F1216, 0.12), kRenk(0xECEEF1, 0.14))
    static let yazi = kDinamik(kRenk(0x0F1216), kRenk(0xECEEF1)), yazi2 = kDinamik(kRenk(0x414852), kRenk(0xAEB4BD)), yazi3 = kDinamik(kRenk(0x666D77), kRenk(0x838A95))
    static let dur = kDinamik(kRenk(0xB3202C), kRenk(0xFF7A82)), soyle = kDinamik(kRenk(0x414852), kRenk(0xAEB4BD))
    static let cevap = kDinamik(kRenk(0x2A62A6), kRenk(0x78AEEB)), not = kDinamik(kRenk(0x666D77), kRenk(0x838A95)), onay = kDinamik(kRenk(0x9A4A00), kRenk(0xF29D52))
    static func tur(_ c: [String: Any]) -> NSColor {
        if c["onay"] != nil || c["eylem"] != nil { return onay }
        switch c["kind"] as? String { case "dur": return dur; case "soyle": return soyle; case "cevap": return cevap; default: return not }
    }
}
final class KartPanel: NSPanel {
    override var canBecomeKey: Bool { false }  // odak çalmaz: toplantıdaki yazma ve kısayollar bozulmaz
    override var canBecomeMain: Bool { false }
}
final class TersGorunum: NSView { override var isFlipped: Bool { true } }
// --- 1) önemli kart ---
final class KartGorunum: NSView {
    let kart: [String: Any]; let anahtar: String; weak var katman: KartKatmani?
    var sirada = 0, ustunde = false, mesgul = false
    var basNokta: NSPoint?, basYer = NSPoint.zero, surukledi = false
    var kaydirma: NSScrollView?; var dugmeler: [NSButton] = []
    init(_ c: [String: Any], anahtar a: String) { kart = c; anahtar = a; super.init(frame: .zero) }
    required init?(coder: NSCoder) { nil }
    override var isFlipped: Bool { true }
    override func acceptsFirstMouse(for e: NSEvent?) -> Bool { true }
    override func hitTest(_ p: NSPoint) -> NSView? {  // yazılar tıklamayı tutmasın: düğme ve kaydırma çubuğu dışında her yer kartın kendisi
        guard let v = super.hitTest(p) else { return nil }
        var u: NSView? = v; while let x = u, x !== self { if x is NSButton || x is NSScroller { return x }; u = x.superview }
        return self
    }
    var tur: String { kart["kind"] as? String ?? "not" }
    var onayli: Bool { kart["onay"] != nil || kart["eylem"] != nil }
    var baslik: String {
        let ad = onayli ? T("Onay bekliyor") : kart["replik"] != nil ? T("Ne diyeyim") : T(["soyle": "Söyle", "dur": "Dur", "cevap": "Cevap"][tur] ?? "Not")
        return (kart["geri"] != nil ? "↩ " : "") + ad.uppercased(with: Locale(identifier: ARAYUZ_EN ? "en" : "tr")) + (kart["gizli"] != nil ? " · " + T("gizli") : "")
    }
    var kaynak: URL? {  // kart metninde ya da ayrıntısında ilk bağlantı
        let t = [kart["text"], kart["why"]].compactMap { $0 as? String }.joined(separator: " ")
        guard let r = t.range(of: "https?://[^\\s<>\"']+", options: .regularExpression) else { return nil }
        return URL(string: String(t[r]).replacingOccurrences(of: "[.,;:!?)]+$", with: "", options: .regularExpression))
    }
    static func yazi(_ s: String, _ f: NSFont, _ c: NSColor, satir: Int = 0) -> NSTextField {
        let t = NSTextField(wrappingLabelWithString: s); t.font = f; t.textColor = c; t.isSelectable = false; t.drawsBackground = false; t.isBordered = false
        t.lineBreakMode = .byWordWrapping; t.maximumNumberOfLines = satir; t.cell?.truncatesLastVisibleLine = satir > 0; return t
    }
    static func boy(_ t: NSTextField, _ w: CGFloat) -> NSSize { t.cell!.cellSize(forBounds: NSRect(x: 0, y: 0, width: w, height: 10000)) }
    // içeriği kurar, kartın boyunu döndürür (W: en çok genişlik, H: en çok boy — metin bundan uzunsa kart içinde kayar)
    func kur(en W: CGFloat, enBoy H: CGFloat) -> NSSize {
        subviews.forEach { $0.removeFromSuperview() }; kaydirma = nil; dugmeler = []
        let sol: CGFloat = 18, sag: CGFloat = 12, ust: CGFloat = 10, alt: CGFloat = 12
        let fBas = NSFont.systemFont(ofSize: 10.5, weight: .semibold), fMetin = NSFont.systemFont(ofSize: 15, weight: .medium), fEk = NSFont.systemFont(ofSize: 12.5)
        let b = KartGorunum.yazi(baslik, fBas, KR.tur(kart))
        let sr = sirada > 0 ? KartGorunum.yazi(TE("+\(sirada) sırada", "+\(sirada) waiting"), NSFont.systemFont(ofSize: 11, weight: .medium), KR.yazi3) : nil
        let x = NSButton(image: NSImage(systemSymbolName: "xmark", accessibilityDescription: T("Kapat"))!.withSymbolConfiguration(.init(pointSize: 10, weight: .semibold))!,
                         target: self, action: #selector(dugme(_:)))
        x.identifier = .init("kapat"); x.isBordered = false; x.contentTintColor = KR.yazi2; x.toolTip = TE("Kapat (kart yan panelde kalır)", "Close (the card stays in the side panel)")
        var govdeler = [KartGorunum.yazi(kart["text"] as? String ?? "", fMetin, KR.yazi)]
        if let q = kart["q"] as? String, !q.isEmpty { govdeler.insert(KartGorunum.yazi("↳ " + q, fEk, KR.yazi2), at: 0) }
        if let d = kart["durum"] as? String, !d.isEmpty { govdeler.append(KartGorunum.yazi(d, fEk, KR.yazi2)) }
        if let w = kart["why"] as? String, !w.isEmpty { govdeler.append(KartGorunum.yazi(w, fEk, KR.yazi3)) }
        let liste: [(String, String)] = onayli ? [("onaylandi", "Onayla"), ("reddedildi", "Reddet")]
            : [(["cevap", "not"].contains(tur) ? "okundu" : "yapildi", "Tamam"), ("ertele", "Sonra"), ("gecildi", "Gerek yok")] + (kaynak != nil ? [("kaynak", "Kaynağı aç")] : [])
        for (i, (s, ad)) in liste.enumerated() {
            let d = NSButton(title: T(ad), target: self, action: #selector(dugme(_:))); d.identifier = .init(s); d.bezelStyle = .rounded; d.controlSize = .small
            d.font = .systemFont(ofSize: 12); if i == 0 { d.bezelColor = KR.tur(kart) }; d.isEnabled = !mesgul; d.sizeToFit(); dugmeler.append(d)
        }
        // genişlik: yazıya göre (en az 380, en çok W); düğmeler sığsın
        let dw = dugmeler.reduce(CGFloat(0)) { $0 + $1.frame.width + 4 }
        let dogal = max(KartGorunum.boy(b, 10000).width + (sr.map { KartGorunum.boy($0, 10000).width } ?? 0) + 40, govdeler.map { KartGorunum.boy($0, 10000).width }.max() ?? 0, dw)
        let en = max(min(380, W), min(W, ceil(dogal) + sol + sag + 8)), ic = en - sol - sag
        var y = ust
        let bh = KartGorunum.boy(b, ic).height
        x.frame = NSRect(x: en - sag - 18, y: y - 3, width: 20, height: 20); addSubview(x)
        var bsag = en - sag - 24
        if let sr = sr { let s = KartGorunum.boy(sr, 10000); sr.frame = NSRect(x: bsag - s.width, y: y, width: s.width, height: s.height); addSubview(sr); bsag -= s.width + 8 }
        b.frame = NSRect(x: sol, y: y, width: bsag - sol, height: bh); addSubview(b); y += bh + 5
        // gövde: soru, metin, durum, ayrıntı — kesilmez; sığmazsa kaydırılır
        let gv = TersGorunum(); var gy: CGFloat = 0
        for (i, t) in govdeler.enumerated() { if i > 0 { gy += 5 }; let h = KartGorunum.boy(t, ic - 4).height; t.frame = NSRect(x: 0, y: gy, width: ic - 4, height: h); gv.addSubview(t); gy += h }
        let dh: CGFloat = dugmeler.isEmpty ? 0 : 10 + dugmeler[0].frame.height
        let gorunen = min(ceil(gy), max(60, H - y - dh - alt))
        gv.frame = NSRect(x: 0, y: 0, width: ic, height: ceil(gy))
        if gorunen < ceil(gy) {
            let sv = NSScrollView(frame: NSRect(x: sol, y: y, width: ic + 6, height: gorunen)); sv.drawsBackground = false; sv.hasVerticalScroller = true
            sv.scrollerStyle = .overlay; sv.autohidesScrollers = true; sv.borderType = .noBorder; sv.contentView.drawsBackground = false
            sv.documentView = gv; addSubview(sv); kaydirma = sv
        } else { gv.frame.origin = NSPoint(x: sol, y: y); addSubview(gv) }
        y += gorunen
        if !dugmeler.isEmpty {
            y += 10; var dx = sol - 6
            for d in dugmeler { d.frame.origin = NSPoint(x: dx, y: y); addSubview(d); dx += d.frame.width + 4 }
            y += dugmeler[0].frame.height
        }
        y += alt
        dugmeAlfa(canli: false); needsDisplay = true
        return NSSize(width: en, height: ceil(y))
    }
    // düğmeler sakin durur, üstüne gelince belirginleşir; onay kartında hep belirgin
    func dugmeAlfa(canli: Bool) {
        let a: CGFloat = onayli || ustunde ? 1 : 0.42
        for d in dugmeler { if canli { d.animator().alphaValue = a } else { d.alphaValue = a } }
    }
    override func draw(_ r: NSRect) {
        let yol = NSBezierPath(roundedRect: bounds.insetBy(dx: 0.5, dy: 0.5), xRadius: 12, yRadius: 12)
        KR.zemin().setFill(); yol.fill()
        NSGraphicsContext.saveGraphicsState(); yol.addClip()
        KR.tur(kart).setFill(); NSRect(x: 0, y: 0, width: 3, height: bounds.height).fill()
        NSGraphicsContext.restoreGraphicsState()
        KR.cizgi.setStroke(); yol.lineWidth = 1; yol.stroke()
    }
    override func viewDidChangeEffectiveAppearance() { needsDisplay = true }
    @objc func dugme(_ d: NSButton) {
        guard let s = d.identifier?.rawValue else { return }
        if s == "kaynak" { if let u = kaynak { NSWorkspace.shared.open(u) }; return }
        if s == "kapat" { katman?.okunduKapat(self); return }
        mesgul = true; dugmeler.forEach { $0.isEnabled = false }; katman?.yanitla(self, s)
    }
    override func scrollWheel(with e: NSEvent) { if let k = kaydirma { k.scrollWheel(with: e) } else { super.scrollWheel(with: e) } }
    // fare: üstüne gelince düğmeler belirginleşir; sürükle taşı; çift tık yer sıfırla
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways, .inVisibleRect], owner: self))
    }
    override func mouseEntered(with e: NSEvent) { ustunde = true; NSAnimationContext.runAnimationGroup { c in c.duration = 0.15; dugmeAlfa(canli: true) } }
    override func mouseExited(with e: NSEvent) { ustunde = false; NSAnimationContext.runAnimationGroup { c in c.duration = 0.3; dugmeAlfa(canli: true) } }
    override func mouseDown(with e: NSEvent) {
        if e.clickCount == 2 { katman?.yerSifirla(); return }
        basNokta = NSEvent.mouseLocation; basYer = katman?.yer ?? .zero; surukledi = false
    }
    override func mouseDragged(with e: NSEvent) {
        guard let b = basNokta, let k = katman else { return }
        let p = NSEvent.mouseLocation, dx = p.x - b.x, dy = p.y - b.y
        if !surukledi && hypot(dx, dy) < 3 { return }
        surukledi = true; k.yer = NSPoint(x: basYer.x + dx, y: basYer.y + dy); k.onemliYerlestir()
    }
    override func mouseUp(with e: NSEvent) { defer { basNokta = nil }; if surukledi { katman?.yerKaydet() } }
    override func rightMouseDown(with e: NSEvent) {
        let m = NSMenu()
        m.addItem(withTitle: T("Kartların yerini sıfırla"), action: #selector(yerSifirla), keyEquivalent: "").target = self
        m.addItem(withTitle: TE("Kartı kapat", "Close card"), action: #selector(kapat), keyEquivalent: "").target = self
        m.addItem(withTitle: TE("Tüm kartlar (yan panel)", "All cards (side panel)"), action: #selector(panelAc), keyEquivalent: "").target = self
        m.addItem(withTitle: T("Panoyu aç"), action: #selector(panoAc), keyEquivalent: "").target = self
        NSMenu.popUpContextMenu(m, with: e, for: self)
    }
    @objc func yerSifirla() { katman?.yerSifirla() }
    @objc func kapat() { katman?.okunduKapat(self) }
    @objc func panelAc() { katman?.panelAc() }
    @objc func panoAc() { katman?.panoAc() }
}
// --- 2) bilgi satırı ---
final class BilgiGorunum: NSView {
    let metin: String; let renk: NSColor; weak var katman: KartKatmani?
    var kalan: Double, ustunde = false
    init(_ m: String, renk r: NSColor, sure: Double) { metin = m; renk = r; kalan = sure; super.init(frame: .zero) }
    required init?(coder: NSCoder) { nil }
    override var isFlipped: Bool { true }
    override func acceptsFirstMouse(for e: NSEvent?) -> Bool { true }
    override func hitTest(_ p: NSPoint) -> NSView? { super.hitTest(p) != nil ? self : nil }
    func kur() -> NSSize {
        subviews.forEach { $0.removeFromSuperview() }
        let t = KartGorunum.yazi(metin, NSFont.systemFont(ofSize: 12, weight: .regular), KR.yazi2, satir: 2)
        let sol: CGFloat = 22, sag: CGFloat = 12, enCok: CGFloat = 340
        let ic = min(enCok - sol - sag, ceil(KartGorunum.boy(t, 10000).width) + 2), h = KartGorunum.boy(t, ic).height
        t.frame = NSRect(x: sol, y: 7, width: ic, height: h); addSubview(t)
        needsDisplay = true
        return NSSize(width: ic + sol + sag, height: ceil(h + 14))
    }
    override func draw(_ r: NSRect) {
        let yol = NSBezierPath(roundedRect: bounds.insetBy(dx: 0.5, dy: 0.5), xRadius: 9, yRadius: 9)
        KR.zemin().setFill(); yol.fill(); KR.cizgi.setStroke(); yol.lineWidth = 1; yol.stroke()
        renk.setFill(); NSBezierPath(ovalIn: NSRect(x: 10, y: 13, width: 6, height: 6)).fill()
    }
    override func viewDidChangeEffectiveAppearance() { needsDisplay = true }
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways, .inVisibleRect], owner: self))
    }
    override func mouseEntered(with e: NSEvent) { ustunde = true }
    override func mouseExited(with e: NSEvent) { ustunde = false }
    override func mouseUp(with e: NSEvent) { katman?.panelAc() }
}
// --- 3) yan şerit ---
final class SeritGorunum: NSView {
    weak var katman: KartKatmani?; var sayi = 0 { didSet { if sayi != oldValue { needsDisplay = true } } }; var genis = false
    static let EN: CGFloat = 40, BOY: CGFloat = 150, CIZGI: CGFloat = 120
    override var isFlipped: Bool { true }
    override func acceptsFirstMouse(for e: NSEvent?) -> Bool { true }
    override func draw(_ r: NSRect) {
        // fare alanı (sağdaki 14 pt) neredeyse görünmez dolgu: saydam piksele gelen fare olayı alttaki pencereye gider
        NSColor.black.withAlphaComponent(0.01).setFill(); NSRect(x: bounds.width - 14, y: 0, width: 14, height: bounds.height).fill()
        let w: CGFloat = genis ? 6 : 3, cy = (bounds.height - SeritGorunum.CIZGI) / 2
        let c = NSRect(x: bounds.width - w - 3, y: cy, width: w, height: SeritGorunum.CIZGI)
        (sayi > 0 ? KR.cevap.withAlphaComponent(genis ? 0.95 : 0.75) : KR.yazi2.withAlphaComponent(genis ? 0.7 : 0.4)).setFill()
        NSBezierPath(roundedRect: c, xRadius: w / 2, yRadius: w / 2).fill()
        guard sayi > 0 else { return }
        let s = sayi > 99 ? "99+" : "\(sayi)" as NSString
        let at: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 10.5, weight: .semibold), .foregroundColor: NSColor.white]
        let ts = s.size(withAttributes: at), bw = max(18, ts.width + 9)
        let br = NSRect(x: c.minX - bw - 4, y: bounds.midY - 9, width: bw, height: 18)
        KR.cevap.setFill(); NSBezierPath(roundedRect: br, xRadius: 9, yRadius: 9).fill()
        s.draw(at: NSPoint(x: br.midX - ts.width / 2, y: br.midY - ts.height / 2), withAttributes: at)
    }
    override func updateTrackingAreas() {
        trackingAreas.forEach(removeTrackingArea)
        addTrackingArea(NSTrackingArea(rect: bounds, options: [.mouseEnteredAndExited, .activeAlways, .inVisibleRect], owner: self))
    }
    override func mouseEntered(with e: NSEvent) { genis = true; needsDisplay = true }
    override func mouseExited(with e: NSEvent) { genis = false; needsDisplay = true }
    override func mouseUp(with e: NSEvent) { katman?.panelAc() }
    override func rightMouseDown(with e: NSEvent) {  // v0.252.0b: şerit gizlenemiyordu (beta geri bildirimi); ayar kart_katmani=false, geri açmak ⚙ Ayarlar → Toplantı → Masaüstü kart şeridi
        let m = NSMenu()
        m.addItem(withTitle: TE("Şeridi gizle", "Hide strip"), action: #selector(seritGizle), keyEquivalent: "").target = self
        m.addItem(withTitle: TE("Tüm kartlar (yan panel)", "All cards (side panel)"), action: #selector(panelAc), keyEquivalent: "").target = self
        m.addItem(withTitle: T("Panoyu aç"), action: #selector(panoAc), keyEquivalent: "").target = self
        NSMenu.popUpContextMenu(m, with: e, for: self)
    }
    @objc func seritGizle() { katman?.seritGizle() }
    @objc func panelAc() { katman?.panelAc() }
    @objc func panoAc() { katman?.panoAc() }
}
// --- 4) sırada bekleyen kart: kart tavanı (dakikada bir) yüzünden bekleyen SÖYLE/NOT varsa küçük cam kapsül, kart yerinin hemen üstünde ---
final class BekleGorunum: NSView {
    weak var katman: KartKatmani?; var metin = "" { didSet { if metin != oldValue { needsDisplay = true } } }
    static let BOY: CGFloat = 24
    static let font = NSFont.monospacedDigitSystemFont(ofSize: 11.5, weight: .medium)
    override var isFlipped: Bool { true }
    override func acceptsFirstMouse(for e: NSEvent?) -> Bool { true }
    static func en(_ m: String) -> CGFloat { ceil((m as NSString).size(withAttributes: [.font: font]).width) + 40 }
    override func draw(_ r: NSRect) {
        let yol = NSBezierPath(roundedRect: bounds.insetBy(dx: 0.5, dy: 0.5), xRadius: bounds.height / 2, yRadius: bounds.height / 2)
        KR.zemin().setFill(); yol.fill(); KR.cizgi.setStroke(); yol.lineWidth = 1; yol.stroke()
        if let im = NSImage(systemSymbolName: "clock", accessibilityDescription: nil)?.withSymbolConfiguration(.init(pointSize: 11, weight: .medium)) {
            let t = NSImage(size: im.size, flipped: false) { b in im.draw(in: b); KR.yazi.set(); b.fill(using: .sourceAtop); return true }
            t.draw(in: NSRect(x: 11, y: (bounds.height - im.size.height) / 2, width: im.size.width, height: im.size.height), from: .zero, operation: .sourceOver, fraction: 1, respectFlipped: true, hints: nil)
        }
        let at: [NSAttributedString.Key: Any] = [.font: BekleGorunum.font, .foregroundColor: KR.yazi]
        let ts = (metin as NSString).size(withAttributes: at)
        (metin as NSString).draw(at: NSPoint(x: 29, y: (bounds.height - ts.height) / 2), withAttributes: at)
    }
    override func viewDidChangeEffectiveAppearance() { needsDisplay = true }
    override func mouseUp(with e: NSEvent) { katman?.panelAc() }
}
final class KartKatmani {
    let paylasim: NSWindow.SharingType
    let ack: (String, String, @escaping (Bool) -> Void) -> Void, eylemKarar: (String, String, @escaping (Bool) -> Void) -> Void
    let panoAc: () -> Void, panelAc: () -> Void
    var goruldu = Set<String>(), panelGoruldu = Set<String>(), ilk = true, acik = false, dondur = false
    var sira: [[String: Any]] = []                       // bekleyen önemli kartlar
    var simdiki: (panel: KartPanel, gorunum: KartGorunum)?  // ekrandaki önemli kart
    var bilgiler: [(panel: KartPanel, gorunum: BilgiGorunum)] = []  // eskiden yeniye; yenisi en altta
    var serit: (panel: KartPanel, gorunum: SeritGorunum)?
    var bekle: (panel: KartPanel, gorunum: BekleGorunum)?, bekleT: Double = 0, bekleN = 0, bekleSaat: Timer?
    var zaman: Timer?
    static let BILGI_EN_COK = 3, BILGI_ARA: CGFloat = 6
    init(paylasim: NSWindow.SharingType = .none, ack: @escaping (String, String, @escaping (Bool) -> Void) -> Void,
         eylemKarar: @escaping (String, String, @escaping (Bool) -> Void) -> Void, panoAc: @escaping () -> Void, panelAc: @escaping () -> Void) {
        self.paylasim = paylasim; self.ack = ack; self.eylemKarar = eylemKarar; self.panoAc = panoAc; self.panelAc = panelAc
        yer = KartKatmani.kayitliYer() ?? KartKatmani.varsayilanYer()
        NotificationCenter.default.addObserver(forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main) { [weak self] _ in
            guard let self = self else { return }
            if !KartKatmani.ekrandaMi(self.yer) { self.yer = KartKatmani.varsayilanYer() }
            self.onemliYerlestir(); self.bilgiYerlestir(); self.seritYerlestir(); self.bekleYerlestir()
        }
    }
    // --- yer: önemli kartın alt ortası (ekran koordinatı) ---
    var yer: NSPoint
    static func anaEkran() -> NSScreen? { NSScreen.screens.first ?? NSScreen.main }
    static func varsayilanYer() -> NSPoint { let e = anaEkran()?.frame ?? NSRect(x: 0, y: 0, width: 1440, height: 900); return NSPoint(x: e.midX, y: e.minY + 110) }
    static func ekrandaMi(_ p: NSPoint) -> Bool { NSScreen.screens.contains { $0.frame.insetBy(dx: -1, dy: -1).contains(p) } }
    static func kayitliYer() -> NSPoint? {
        guard let a = UserDefaults.standard.array(forKey: "kartKatmaniYer") as? [Double], a.count == 2 else { return nil }
        let p = NSPoint(x: a[0], y: a[1]); return ekrandaMi(p) ? p : nil
    }
    var yerEkrani: NSRect { NSScreen.screens.first { $0.frame.insetBy(dx: -1, dy: -1).contains(yer) }?.frame ?? KartKatmani.anaEkran()?.frame ?? NSRect(x: 0, y: 0, width: 1440, height: 900) }
    func yerKaydet() { UserDefaults.standard.set([Double(yer.x), Double(yer.y)], forKey: "kartKatmaniYer") }
    func yerSifirla() { UserDefaults.standard.removeObject(forKey: "kartKatmaniYer"); yer = KartKatmani.varsayilanYer(); onemliYerlestir(canli: true) }
    static func bilgiSure() -> Double {  // ayar.json kart_sure.bilgi (sn)
        let yol = NSHomeDirectory() + "/Library/Application Support/Suflor/ayar.json"
        let ay = FileManager.default.contents(atPath: yol).flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] } ?? [:]
        if let s = (ay["kart_sure"] as? [String: Any])?["bilgi"] as? Double, s > 0 { return s }
        return 10
    }
    // --- tür eşlemesi ---
    static func onemliMi(_ c: [String: Any]) -> Bool { c["onay"] != nil || c["eylem"] != nil || c["replik"] != nil || ["soyle", "dur", "cevap"].contains(c["kind"] as? String ?? "") }
    static func anahtar(_ c: [String: Any]) -> String { (c["id"] as? String ?? "") + (c["geri"] as? String ?? "") }
    static func eylemKart(_ x: [String: Any]) -> [String: Any] {  // sesle sorulan "yazayım mı?" işi → onay görünümlü önemli kart
        var t = x["baslik"] as? String ?? ""; if let k = x["kim"] as? String, !k.isEmpty { t += " — " + k }
        var c: [String: Any] = ["id": "e:" + (x["id"] as? String ?? ""), "eid": x["id"] as? String ?? "", "eylem": true, "kind": "not", "text": t]
        // Ham JSON gösterilmez: izin/kayıt ayrıntısı JSON olarak saklanır; nesne ise yalnız insan okur özet (ozet, yoksa neden)
        var nesne: [String: Any]? = x["ayrinti"] as? [String: Any]
        if nesne == nil, let a = x["ayrinti"] as? String {
            let t = a.trimmingCharacters(in: .whitespacesAndNewlines)
            if t.hasPrefix("{") || t.hasPrefix("[") { nesne = (try? JSONSerialization.jsonObject(with: Data(t.utf8))) as? [String: Any]; if nesne == nil { nesne = [:] } }
            else if !t.isEmpty { c["why"] = a }
        }
        if let n = nesne, let o = (n["ozet"] as? String) ?? (n["neden"] as? String), !o.isEmpty { c["why"] = o }
        return c
    }
    // aktarıcının durum alanlarından bilgi satırları: (anahtar, metin, renk). "d:" ile başlayan anahtar durum sürdükçe bir kez gösterilir,
    // durum kalkınca unutulur (yeniden gelirse yeniden gösterilir)
    static func durumBilgileri(_ v: [String: Any]) -> [(String, String, NSColor)] {
        var o: [(String, String, NSColor)] = []
        if let a = v["anlik"] as? [String: Any], let id = a["id"] as? String, let m = a["metin"] as? String {
            let ay = a["ayrinti"] as? String ?? ""
            o.append(("a:" + id, m + (ay.isEmpty ? "" : " — " + ay), (a["tur"] as? String) == "uzun" ? KR.dur : KR.onay))
        }
        if let s = v["sure"] as? [String: Any], let k = s["kalan_dk"] as? Int {
            if k <= 0 { o.append(("d:sure:0", k == 0 ? TE("Süre doldu", "Time is up") : TE("Süre \(-k) dk aşıldı", "\(-k) min over time"), KR.dur)) }
            else if k <= 5 { o.append(("d:sure:5", TE("Son \(k) dk", "Last \(k) min"), KR.onay)) }
            else if k <= 15 { o.append(("d:sure:15", TE("\(k) dk kaldı", "\(k) min left"), KR.not)) }
            if let ky = s["kayma"] as? Int, ky >= 2 { o.append(("d:kayma:\(ky)", TE("Gündemde \(ky) madde geride", "\(ky) agenda items behind"), KR.onay)) }
        }
        if let vy = v["veri_yok"] as? [String: Any], let sn = vy["sn"] as? Int {  // toplantı sürüyor ama satır yok (panodaki sarı uyarıyla aynı metin); anahtar sabit: sayaç her saniye değişse de bir kez
            let k = vy["kanallar"] as? [String: Any] ?? [:], g = { (a: String) in k[a] as? String ?? "" }
            let A = ["acik": TE("açık", "on"), "yok": TE("yok", "none")]
            let B = ["yok": TE("mikrofon bilgisi yok", "no microphone info"), "hata": TE("mikrofon açılamadı", "microphone could not be opened"), "kapali": TE("mikrofon kanalı kapalı", "microphone channel off"),
                     "sessiz": TE("mikrofon sessizde", "microphone muted"), "sorun": TE("mikrofon açık ama ses gelmiyor", "microphone on but no audio")]
            let C = ["izin": TE("ses kaydı izni yok", "audio recording permission missing"), "yok": TE("ses yardımcısı yok", "audio helper missing"), "kapali": TE("ses yardımcısı kapalı", "audio helper off"),
                     "bekliyor": TE("ses yardımcısı hazır, ses gelmiyor", "audio helper ready, no audio"), "dinliyor": TE("ses yardımcısı dinliyor, satır yok", "audio helper listening, no lines"), "web": TE("tarayıcı sesi, satır yok", "browser audio, no lines")]
            o.append(("d:veriyok", TE("Toplantı sürüyor ama \(sn) sn'dir döküm gelmiyor", "The meeting is on but no transcript for \(sn) s") + " — " + TE("altyazı", "captions") + ": " + (A[g("altyazi")] ?? g("altyazi"))
                + " · " + TE("ben", "you") + ": " + (B[g("ben")] ?? g("ben")) + " · " + TE("karşı taraf", "other side") + ": " + (C[g("karsi")] ?? g("karsi")), KR.onay))
        }
        if let ss = v["sessiz"] as? [String: Any], (ss["acik"] as? Bool) == true {
            o.append(("d:sessiz", TE("Sessiz: kartlar bekliyor · bitiş \(ss["bitis"] as? String ?? "")", "Quiet: cards are held · ends \(ss["bitis"] as? String ?? "")"), KR.not))
        }
        if let u = v["uyari"] as? String, !u.isEmpty { o.append(("d:disk:" + (u.contains("DOLU") || u.contains("FULL") ? "dolu" : "az"), u, KR.onay)) }
        if let d = (v["dil"] as? [String: Any])?["uyari"] as? String, !d.isEmpty { o.append(("d:dil", d, KR.onay)) }
        return o
    }
    // --- aktarıcıdan gelen durum (/cards: "cards" görünür açık kartlar — sessizde tutulan ve tavanda bekleyen zaten yok; "eylem", "anlik", "sure"…) ---
    func isle(_ v: [String: Any], panelAcik: Bool) {
        acik = (v["kart_katmani"] as? Bool) == true  // aktarıcı eskiyse alan yok: katman kapalı
        let kartlar = v["cards"] as? [[String: Any]] ?? []
        let eylemler = ((v["eylem"] as? [String: Any])?["liste"] as? [[String: Any]] ?? [])
            .filter { ($0["durum"] as? String) == "bekliyor" && $0["sunuldu"] != nil && !($0["sunuldu"] is NSNull) }.map(KartKatmani.eylemKart)
        let hepsi = kartlar + eylemler
        let gecerli = Set(hepsi.filter(KartKatmani.onemliMi).map(KartKatmani.anahtar))
        sira.removeAll { !gecerli.contains(KartKatmani.anahtar($0)) }  // panodan, şeritten ya da sesle kapandı
        if let s = simdiki, !gecerli.contains(s.gorunum.anahtar) { onemliKapat(s.gorunum) } else if let s = simdiki, s.gorunum.sirada != sira.count { onemliYerlestir() }
        // okunmamış: yan panel son açıldıktan sonra gelen açık kartlar
        let ids = Set(kartlar.filter { $0["sessiz"] == nil }.compactMap { $0["id"] as? String }); sonIds = ids
        if panelAcik || ilk { panelGoruldu.formUnion(ids) }
        panelGoruldu.formIntersection(ids)
        let tv = v["tavan"] as? [String: Any]
        bekleGuncelle(acik ? (tv?["n"] as? Int ?? 0) : 0, t: (tv?["t"] as? Double) ?? 0)
        let durumlar = KartKatmani.durumBilgileri(v), simdi = Set(durumlar.map { $0.0 })
        goruldu = goruldu.filter { !$0.hasPrefix("d:") || simdi.contains($0) }
        if !acik || ilk {
            goruldu.formUnion(hepsi.map(KartKatmani.anahtar)); goruldu.formUnion(simdi); ilk = false
            if !acik { hepsiniKaldir() } else { seritGuncelle(ids.subtracting(panelGoruldu).count) }
            return
        }
        for c in hepsi {
            let a = KartKatmani.anahtar(c); guard !goruldu.contains(a) else { continue }; goruldu.insert(a)
            if KartKatmani.onemliMi(c) { kuyruga(c) } else { bilgiGoster(c["text"] as? String ?? "", renk: KR.not) }
        }
        for (a, m, r) in durumlar where !goruldu.contains(a) { goruldu.insert(a); bilgiGoster(m, renk: r) }
        seritGuncelle(ids.subtracting(panelGoruldu).count)
    }
    func seritGizle() {  // kart katmanının tamamı kapanır (kartlar da); aktarıcı ayarı yazar, sonraki /cards cevabı kart_katmani:false verir
        acik = false; hepsiniKaldir()
        istek("/ayar", ["degisen": ["kart_katmani": false]]) { v in print("KART ŞERİDİ: gizlendi (kart_katmani=false)" + ((v?["ok"] as? Bool) == true ? "" : " — ayar yazılamadı")) }
    }
    func hepsiniKaldir() {
        sira = []; if let s = simdiki { s.panel.orderOut(nil); simdiki = nil }
        for b in bilgiler { b.panel.orderOut(nil) }; bilgiler = []
        serit?.panel.orderOut(nil); bekleGuncelle(0, t: 0)
    }
    func yeniPanel(golge: Bool = true) -> KartPanel {
        let p = KartPanel(contentRect: NSRect(x: 0, y: 0, width: 400, height: 60), styleMask: [.nonactivatingPanel, .borderless], backing: .buffered, defer: false)
        p.isFloatingPanel = true; p.level = .statusBar; p.hidesOnDeactivate = false; p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
        p.sharingType = paylasim == .none ? paylasimTuru() : paylasim  // ekran paylaşımında görünmesin (kartlar karşı tarafa gitmesin)
        p.isOpaque = false; p.backgroundColor = .clear; p.hasShadow = golge; p.becomesKeyOnlyIfNeeded = true; p.isReleasedWhenClosed = false
        return p
    }
    // buzlu cam (pencerenin arkası bulanık) + üstünde ince krem/koyu tül (görünüm çizer). macOS 26+: sistem camı (köşeyi kendisi yuvarlatır).
    // Yedek: NSVisualEffectView — panel hiç anahtar olmadığı için state .active şart (.followsWindowActiveState pasif pencerede düz zemin çizer)
    func buzlu(_ p: KartPanel, _ g: NSView, kose: CGFloat) {
        if #available(macOS 26.0, *) {
            let c = NSGlassEffectView(frame: p.contentView!.bounds); c.style = .regular; c.cornerRadius = kose
            g.frame = c.bounds; g.autoresizingMask = [.width, .height]; c.contentView = g; p.contentView = c; return
        }
        let ve = NSVisualEffectView(frame: p.contentView!.bounds); ve.material = KR.MALZEME; ve.blendingMode = .behindWindow; ve.state = .active; ve.isEmphasized = false
        ve.maskImage = KartKatmani.maske(kose)
        g.frame = ve.bounds; g.autoresizingMask = [.width, .height]; ve.addSubview(g); p.contentView = ve
    }
    static func maske(_ r: CGFloat) -> NSImage {  // yuvarlak köşeli, uzayabilir maske (buzlu cam için)
        let e = r * 2 + 1
        let im = NSImage(size: NSSize(width: e, height: e), flipped: false) { b in NSColor.black.set(); NSBezierPath(roundedRect: b, xRadius: r, yRadius: r).fill(); return true }
        im.capInsets = NSEdgeInsets(top: r, left: r, bottom: r, right: r); im.resizingMode = .stretch; return im
    }
    func saatiKur() {
        if zaman == nil { let t = Timer(timeInterval: 0.25, repeats: true) { [weak self] _ in self?.tik() }; RunLoop.main.add(t, forMode: .common); zaman = t }
    }
    func tik() {
        guard !dondur else { return }
        for b in bilgiler where !b.gorunum.ustunde { b.gorunum.kalan -= 0.25; if b.gorunum.kalan <= 0 { bilgiKaldir(b.panel) } }
        if bilgiler.isEmpty { zaman?.invalidate(); zaman = nil }
    }
    // --- 1) önemli kart: tek, sıralı ---
    func kuyruga(_ c: [String: Any]) {
        if !TANI { print("KART KATMANI: \(c["eylem"] != nil ? "eylem" : c["onay"] != nil ? "onay" : (c["kind"] as? String ?? "?")) önemli\(simdiki == nil ? "" : ", sırada \(sira.count + 1)")") }  // içerik günlüğe yazılmaz
        if simdiki == nil { onemliGoster(c); return }
        if (c["kind"] as? String) == "dur" && c["onay"] == nil, let i = sira.firstIndex(where: { ($0["kind"] as? String) != "dur" }) { sira.insert(c, at: i) } else { sira.append(c) }
        onemliYerlestir()
    }
    var enCokBoy: CGFloat { min(440, floor(yerEkrani.height * 0.45)) }
    var genislik: CGFloat { min(720, floor(yerEkrani.width * 0.46)) }
    func onemliGoster(_ c: [String: Any]) {
        let p = yeniPanel(), g = KartGorunum(c, anahtar: KartKatmani.anahtar(c)); g.katman = self; buzlu(p, g, kose: 12)
        simdiki = (p, g); g.sirada = sira.count
        let s = g.kur(en: genislik, enBoy: enCokBoy), r = NSRect(x: round(yer.x - s.width / 2), y: round(yer.y), width: s.width, height: s.height)
        p.setFrame(r.offsetBy(dx: 0, dy: -12), display: false); p.alphaValue = 0; p.orderFrontRegardless()
        NSAnimationContext.runAnimationGroup { c in c.duration = 0.2; c.timingFunction = CAMediaTimingFunction(name: .easeOut); p.animator().setFrame(r, display: true); p.animator().alphaValue = 1 }
        p.invalidateShadow(); bekleYerlestir(ust: r.maxY)
    }
    func onemliYerlestir(canli: Bool = false) {
        guard let (p, g) = simdiki else { return }
        g.sirada = sira.count
        let s = g.kur(en: genislik, enBoy: enCokBoy), r = NSRect(x: round(yer.x - s.width / 2), y: round(yer.y), width: s.width, height: s.height)
        NSAnimationContext.runAnimationGroup { c in c.duration = canli ? 0.18 : 0; p.animator().setFrame(r, display: true) }
        p.invalidateShadow(); bekleYerlestir(ust: r.maxY)
    }
    var sonIds = Set<String>()
    func okunduKapat(_ g: KartGorunum) {  // ✕: kart okunmuş sayılır (yan şerit rozetinden düşer), aktarıcıda açık kalır
        if let id = g.kart["id"] as? String { panelGoruldu.insert(id); seritGuncelle(sonIds.subtracting(panelGoruldu).count) }
        onemliKapat(g)
    }
    func onemliKapat(_ g: KartGorunum) {
        guard let (p, gg) = simdiki, gg === g else { sira.removeAll { KartKatmani.anahtar($0) == g.anahtar }; return }
        simdiki = nil; bekleYerlestir(ust: yer.y)
        NSAnimationContext.runAnimationGroup({ c in c.duration = 0.18; c.timingFunction = CAMediaTimingFunction(name: .easeIn)
            p.animator().setFrame(p.frame.offsetBy(dx: 0, dy: -8), display: true); p.animator().alphaValue = 0 }, completionHandler: { p.orderOut(nil) })
        if !sira.isEmpty {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.14) { [weak self] in
                guard let self = self, self.simdiki == nil, !self.sira.isEmpty else { return }
                self.onemliGoster(self.sira.removeFirst())
            }
        }
    }
    func yanitla(_ g: KartGorunum, _ durum: String) {
        let bitti: (Bool) -> Void = { [weak self] ok in DispatchQueue.main.async {
            if ok { self?.onemliKapat(g) } else { NSSound(named: "Basso")?.play(); g.mesgul = false; self?.onemliYerlestir() }
        } }
        if g.kart["eylem"] != nil, let eid = g.kart["eid"] as? String { eylemKarar(eid, durum, bitti) }
        else if let id = g.kart["id"] as? String { ack(id, durum, bitti) }
    }
    // --- 2) bilgi akışı: sağ alt ---
    func bilgiGoster(_ m: String, renk: NSColor) {
        guard !m.isEmpty else { return }
        if !TANI { print("KART KATMANI: bilgi") }
        let p = yeniPanel(golge: false), g = BilgiGorunum(m, renk: renk, sure: KartKatmani.bilgiSure()); g.katman = self; buzlu(p, g, kose: 9)
        bilgiler.append((p, g))
        while bilgiler.count > KartKatmani.BILGI_EN_COK { bilgiKaldir(bilgiler[0].panel) }
        bilgiYerlestir(yeni: p); saatiKur()
    }
    func bilgiKaldir(_ p: KartPanel) {
        guard let i = bilgiler.firstIndex(where: { $0.panel === p }) else { return }
        bilgiler.remove(at: i)
        NSAnimationContext.runAnimationGroup({ c in c.duration = 0.3; p.animator().alphaValue = 0 }, completionHandler: { p.orderOut(nil) })
        bilgiYerlestir()
    }
    func bilgiYerlestir(yeni: KartPanel? = nil) {
        let e = KartKatmani.anaEkran()?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 875)
        var y = e.minY + 18
        for (p, g) in bilgiler.reversed() {
            let s = g.kur(), r = NSRect(x: round(e.maxX - 18 - s.width), y: round(y), width: s.width, height: s.height)
            if p === yeni {
                p.setFrame(r.offsetBy(dx: 16, dy: 0), display: false); p.alphaValue = 0; p.orderFrontRegardless()
                NSAnimationContext.runAnimationGroup({ c in c.duration = 0.2; c.timingFunction = CAMediaTimingFunction(name: .easeOut); p.animator().setFrame(r, display: true); p.animator().alphaValue = 1 },
                    completionHandler: {  // bir kez yumuşak nabız
                        NSAnimationContext.runAnimationGroup({ c in c.duration = 0.45; p.animator().alphaValue = 0.5 }, completionHandler: {
                            NSAnimationContext.runAnimationGroup { c in c.duration = 0.45; p.animator().alphaValue = 1 } })
                    })
            } else { NSAnimationContext.runAnimationGroup { c in c.duration = 0.18; p.animator().setFrame(r, display: true) } }
            y += s.height + KartKatmani.BILGI_ARA
        }
    }
    // --- 3) yan şerit: sağ kenar ---
    func seritGuncelle(_ okunmamis: Int) {
        if serit == nil {
            let p = yeniPanel(golge: false), g = SeritGorunum(frame: NSRect(x: 0, y: 0, width: SeritGorunum.EN, height: SeritGorunum.BOY)); g.katman = self
            g.toolTip = TE("Tüm kartlar", "All cards"); p.contentView = g; serit = (p, g); seritYerlestir()
        }
        serit?.gorunum.sayi = okunmamis
        if serit?.panel.isVisible == false { serit?.panel.orderFrontRegardless() }
    }
    func seritYerlestir() {
        guard let (p, _) = serit else { return }
        let e = KartKatmani.anaEkran()?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 875)
        p.setFrame(NSRect(x: e.maxX - SeritGorunum.EN, y: round(e.midY - SeritGorunum.BOY / 2), width: SeritGorunum.EN, height: SeritGorunum.BOY), display: true)
    }
    // --- 4) sırada bekleyen kart: "1 kart sırada · 40 sn" — sayaç yerelde saniyede bir, süre dolunca aktarıcı kartı açar ve kapsül kalkar ---
    func bekleMetin() -> String {
        let k = max(1, Int((bekleT - Date().timeIntervalSince1970).rounded()))
        return TE("\(bekleN) kart sırada · \(k) sn", "\(bekleN) card\(bekleN == 1 ? "" : "s") queued · \(k) s")
    }
    func bekleGuncelle(_ n: Int, t: Double) {
        bekleN = n; bekleT = t
        guard n > 0, t > Date().timeIntervalSince1970 else {
            bekleSaat?.invalidate(); bekleSaat = nil
            if let (p, _) = bekle, p.isVisible { NSAnimationContext.runAnimationGroup({ c in c.duration = 0.25; p.animator().alphaValue = 0 }, completionHandler: { p.orderOut(nil) }) }
            return
        }
        if bekle == nil {
            let p = yeniPanel(golge: false), g = BekleGorunum(frame: NSRect(x: 0, y: 0, width: 160, height: BekleGorunum.BOY)); g.katman = self
            g.toolTip = TE("Kartlar dakikada bir gelir; bu kart sırası gelince görünecek", "Cards arrive at most once a minute; this one will show when its turn comes")
            buzlu(p, g, kose: BekleGorunum.BOY / 2); bekle = (p, g)
        }
        let (p, g) = bekle!; g.metin = bekleMetin(); bekleYerlestir()
        if !p.isVisible || p.alphaValue < 1 {
            p.alphaValue = 0; p.orderFrontRegardless(); NSAnimationContext.runAnimationGroup { c in c.duration = 0.25; p.animator().alphaValue = 1 }
        }
        if bekleSaat == nil {
            let t = Timer(timeInterval: 1, repeats: true) { [weak self] _ in
                guard let self = self else { return }
                if self.bekleT <= Date().timeIntervalSince1970 { self.bekleGuncelle(0, t: 0) } else if let (_, g) = self.bekle { g.metin = self.bekleMetin(); self.bekleYerlestir() }
            }
            RunLoop.main.add(t, forMode: .common); bekleSaat = t
        }
    }
    // yer: önemli kart ekrandaysa onun hemen üstü, yoksa kartın geleceği yer (alt orta)
    func bekleYerlestir(ust: CGFloat? = nil) {
        guard let (p, g) = bekle else { return }
        let w = BekleGorunum.en(g.metin), y = ust ?? (simdiki.map { $0.panel.frame.maxY } ?? yer.y)
        let r = NSRect(x: round(yer.x - w / 2), y: round(y + 8), width: w, height: BekleGorunum.BOY)
        if p.frame != r { p.setFrame(r, display: true) }
    }
    // teşhis görüntüsü için: ekrandaki bütün katman pencereleri (pencere, çizen görünüm, buzlu mu, köşe)
    var paneller: [(KartPanel, NSView, Bool, CGFloat)] {
        (simdiki.map { [($0.panel, $0.gorunum as NSView, true, CGFloat(12))] } ?? []) + bilgiler.map { ($0.panel, $0.gorunum as NSView, true, CGFloat(9)) }
            + (serit.map { [($0.panel, $0.gorunum as NSView, false, CGFloat(0))] } ?? [])
            + (bekle.map { $0.panel.isVisible ? [($0.panel, $0.gorunum as NSView, true, BekleGorunum.BOY / 2)] : [] } ?? [])
    }
}

// --- Masaüstü toplantı uygulaması: Erişilebilirlik ile toplantı durumu (Teams yeni sürüm, Zoom) ---------------------------------
// İzin: Sistem Ayarları → Gizlilik ve Güvenlik → Erişilebilirlik → Suflor.me. Teams (WebView2/Chromium) erişilebilirlik ağacını yalnız
// istenince kurar: uygulama öğesine AXManualAccessibility ve AXEnhancedUserInterface verilir (12 Ekim gerçek Teams: ikisi de hata kodu döndü ama
// ağaç ancak ikincisiyle açıldı — her taramada yeniden verilir; `--ax-dokum` etiketleri döker). 3 sn'de bir, pencere başına en çok 6000 öğe;
// durum değişince ya da toplantıda 10 sn'de bir POST /masaustu. Okunanlar (v0.31.0): "Ayrıl" (toplantıda), mikrofon düğmesi (sessiz),
// ekran paylaşımı (karşı taraf paylaşıyor / kullanıcı kendisi paylaşıyor), konuşan kişi göstergesi ve Kişiler paneli (katılımcı adları;
// yalnız ayar `masaustu_kisiler: true` iken 3 dk'da bir açılıp okunur ve kapatılır — 12 Ekim deneme 7: her açılış Teams'i öne getirip yeni
// pencere açıyordu, kullanıcı istemedi; varsayılan kapalı). Teams'te "Ayrıl" ve mikrofon adları gerçek uygulamada
// doğrulandı (12 Ekim); paylaşım, konuşan, Kişiler ve Zoom adları herkese açık bilgiyle — ilk gerçek kullanımda `--ax-dokum` ile genişlet.
final class Masaustu {
    let UYG: [(bundle: String, ad: String)] = [("com.microsoft.teams2", "Teams"), ("com.microsoft.teams", "Teams"), ("us.zoom.xos", "Zoom")]
    static func rx(_ p: String) -> NSRegularExpression { try! NSRegularExpression(pattern: p, options: [.caseInsensitive]) }
    let AYRIL = rx("^(leave|ayrıl|end meeting|end|toplantıdan ayrıl|toplantıyı sonlandır|hang ?up)\\b")
    let SESSIZ = rx("^(unmute|sesi aç|sesini aç|mikrofonun sesini aç|mikrofonu aç|turn on mic)")
    let ACIK = rx("^(mute|sesi kapat|sesini kapat|mikrofonu sessize al|mikrofonu kapat|turn off mic)")
    // kullanıcının kendi paylaşımı (paylaşılan ekran kendi ekranı: kanıt alınmaz) — karşı tarafın paylaşımı
    let KENDI_PAYLAS = rx("paylaşmayı durdur|sunmayı durdur|sunuyu durdur|paylaşımı durdur|sunuyorsunuz|ekranınızı paylaşıyorsunuz|stop sharing|stop presenting|stop share|you('| a)re (presenting|sharing)")
    let PAYLAS = rx("(ekran(ı|ını)?|içeri(k|ği)) paylaşıyor|ekranı paylaşılıyor|\\bsunuyor$|is (sharing|presenting)|'s screen|ekranını görüntülüyorsunuz|you are viewing|^view options$|^görünüm seçenekleri$|paylaşılan (ekran|içerik)|shared (screen|content)")
    let KONUSAN = rx("^(.{2,40}?)[,\\s–-]+(konuşuyor|is speaking|speaking|is talking)$")
    let KISILER = rx("^(kişiler|katılımcılar|katılımcıları yönet|participants|manage participants|people|show participants)\\b")
    let ARAYUZ = Set(["mute", "unmute", "invite", "all", "share", "more", "participants", "people", "in", "the", "meeting", "waiting", "room", "lobby", "admit",
                      "close", "search", "leave", "host", "co-host", "organizer", "presenter", "attendee", "attendees", "you", "me", "guest", "raise", "hand", "chat",
                      "kişiler", "katılımcılar", "toplantıda", "davet", "et", "sessize", "al", "herkesi", "düzenleyici", "sunucu", "katılımcı", "konuk", "siz", "ben",
                      "ara", "kapat", "bekleme", "odası", "lobi", "kabul", "microsoft", "teams", "zoom"])
    var micDugme: AXUIElement?; let kilit = NSLock()  // toplantı penceresinin mikrofon düğmesi: 0,5 sn'de bir yalnız onun etiketi okunur
    var son: [String: Any] = [:]; var sonGonder = Date.distantPast; var izinSoruldu = false, izinYazildi = false
    static let KAYIP_ESIK = 4; var kayip = 0, cikis = Date.distantPast
    var toplantiPid: pid_t = 0, toplantiBaslik = ""  // kanıt görüntüsü bu pencereden
    var paylasimAday: Bool? = nil, paylasimSay = 0, paylasim: Bool? = nil  // iki tarama aynıysa kararlı
    var kisilerSon = Date.distantPast, toplantiBas = Date.distantPast, katilimcilar: [String]? = nil, kisilerDugme: AXUIElement?, kisiEtiketYazildi = ""
    func uy(_ r: NSRegularExpression, _ t: String) -> Bool { r.firstMatch(in: t, range: NSRange(t.startIndex..., in: t)) != nil }
    func yakala(_ r: NSRegularExpression, _ t: String) -> String? {
        guard let m = r.firstMatch(in: t, range: NSRange(t.startIndex..., in: t)), m.numberOfRanges > 1, let g = Range(m.range(at: 1), in: t) else { return nil }
        return String(t[g]).trimmingCharacters(in: .whitespaces)
    }
    func deger(_ e: AXUIElement, _ a: String) -> AnyObject? { var v: AnyObject?; return AXUIElementCopyAttributeValue(e, a as CFString, &v) == .success ? v : nil }
    func etiket(_ e: AXUIElement) -> String {
        [kAXTitleAttribute, kAXDescriptionAttribute, kAXHelpAttribute].compactMap { deger(e, $0) as? String }.first { !$0.isEmpty }?.trimmingCharacters(in: .whitespaces) ?? ""
    }
    func ac(_ kok: AXUIElement) {
        AXUIElementSetAttributeValue(kok, "AXManualAccessibility" as CFString, kCFBooleanTrue)
        AXUIElementSetAttributeValue(kok, "AXEnhancedUserInterface" as CFString, kCFBooleanTrue)
    }
    // bir pencerenin taraması: düğmeler (ayrıl, mikrofon, kişiler, kendi paylaşımı) + tüm etiket/metinler (paylaşım, konuşan)
    struct Tarama { var ayril = false, sessiz: Bool? = nil, md: AXUIElement? = nil, kisiler: AXUIElement? = nil, kendi = false, karsi = false, konusan: String? = nil, kisiSayi: Int? = nil, kisiEtiket: String = "" }
    // Katılımcı sayısı paneli açmadan (19 Ekim, kullanıcı: "c yolunu dene"): Kişiler düğmesinin etiketi ya da içindeki rozet ("Kişiler (3)", "3 katılımcı", rozet "3").
    // Klavye kısayolundaki rakam sayılmaz (⌘ ⌥ ⇧ ⌃ Ctrl Shift Alt Cmd). Teams/Zoom biçimi doğrulanmadı: düğmenin bütün etiketleri toplantı başına bir kez günlüğe (MASAÜSTÜ: Kişiler düğmesi …).
    static let SAYI = rx("(?:^|[\\s(])(\\d{1,3})(?:\\)|\\s*(?:kişi|katılımcı|participant|people|person)|$)")
    // 19 Ekim gerçek toplantı: masaüstü Teams'te Kişiler düğmesinde sayı yok ("Kişiler | Kişiler"); toplantı sohbeti başlığında "Kişi ve aracı ekle, 1 katılımcı" var
    // (sohbetteki hesap sayısı — aynı hesaptan iki giriş tek sayılır). Pencerenin herhangi bir öğesinde "N katılımcı / N participants" aranır.
    static let KATILIMCI_N = rx("(?:^|[,(\\s])(\\d{1,3})\\s+(?:katılımcı|participants?)\\b")
    static let KISAYOL = rx("[⌘⌥⇧⌃]|\\b(ctrl|shift|alt|cmd|option|command)\\b")
    func kisiSayisi(_ d: AXUIElement) -> (Int?, String) {
        var et: [String] = [kAXTitleAttribute, kAXDescriptionAttribute, kAXHelpAttribute, kAXValueAttribute].compactMap { deger(d, $0) as? String }.filter { !$0.isEmpty }
        var yigin: [(AXUIElement, Int)] = (deger(d, kAXChildrenAttribute) as? [AXUIElement] ?? []).map { ($0, 1) }
        while let (e, k) = yigin.popLast(), et.count < 12 {  // rozet: düğmenin alt öğelerindeki kısa metin
            for a in [kAXTitleAttribute, kAXDescriptionAttribute, kAXValueAttribute] { if let t = deger(e, a) as? String, !t.isEmpty, t.count < 40 { et.append(t) } }
            if k < 3, let c = deger(e, kAXChildrenAttribute) as? [AXUIElement] { yigin.append(contentsOf: c.map { ($0, k + 1) }) }
        }
        for t in et where !uy(Masaustu.KISAYOL, t) {
            if let m = Masaustu.SAYI.firstMatch(in: t, range: NSRange(t.startIndex..., in: t)), let r = Range(m.range(at: 1), in: t), let n = Int(t[r]), n > 0 { return (n, et.joined(separator: " | ")) }
        }
        return (nil, et.joined(separator: " | "))
    }
    func pencereTara(_ w: AXUIElement) -> Tarama {
        var s = Tarama(), n = 0, yigin: [(AXUIElement, Int)] = [(w, 0)]
        while let (e, d) = yigin.popLast(), n < 6000 {
            n += 1
            let rol = (deger(e, kAXRoleAttribute) as? String) ?? ""
            if rol == kAXButtonRole as String || rol == "AXCheckBox" || rol == "AXMenuButton" {
                let t = etiket(e)
                if uy(AYRIL, t) { s.ayril = true } else if uy(SESSIZ, t) { s.sessiz = true; s.md = s.md ?? e } else if uy(ACIK, t) { s.sessiz = false; s.md = s.md ?? e }
                else if uy(KISILER, t) { if s.kisiler == nil { s.kisiler = e; let (n, et) = kisiSayisi(e); s.kisiSayi = s.kisiSayi ?? n; s.kisiEtiket = et + (s.kisiEtiket.isEmpty ? "" : " | " + s.kisiEtiket) } }
                if uy(KENDI_PAYLAS, t) { s.kendi = true }
            }
            for t in [deger(e, kAXDescriptionAttribute) as? String, deger(e, kAXTitleAttribute) as? String, rol == kAXStaticTextRole as String ? deger(e, kAXValueAttribute) as? String : nil].compactMap({ $0 }) where t.count < 160 {
                let tt = t.trimmingCharacters(in: .whitespaces)
                if s.kisiSayi == nil, let m = Masaustu.KATILIMCI_N.firstMatch(in: tt, range: NSRange(tt.startIndex..., in: tt)), let r = Range(m.range(at: 1), in: tt), let n = Int(tt[r]), n > 0 {
                    s.kisiSayi = n; s.kisiEtiket += (s.kisiEtiket.isEmpty ? "" : " | ") + "[\(rol)] " + tt }
                if uy(KENDI_PAYLAS, tt) { s.kendi = true } else if uy(PAYLAS, tt) { s.karsi = true }
                if s.konusan == nil, let ad = yakala(KONUSAN, tt) { s.konusan = ad }
            }
            if d < 45, let c = deger(e, kAXChildrenAttribute) as? [AXUIElement] { yigin.append(contentsOf: c.map { ($0, d + 1) }) }
        }
        return s
    }
    func tara() -> [String: Any]? {
        guard AXIsProcessTrusted() else {
            if !izinYazildi { izinYazildi = true; print("MASAÜSTÜ: Erişilebilirlik izni yok (Aygıt Denetimi ve Veri Erişimi → Suflor.me)") }
            if !izinSoruldu, NSWorkspace.shared.runningApplications.contains(where: { a in UYG.contains { $0.bundle == a.bundleIdentifier } }) {
                izinSoruldu = true; AXIsProcessTrustedWithOptions([kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String: true] as CFDictionary)
            }
            return nil
        }
        var bos: [String: Any]? = nil  // toplantıda olmayan ilk uygulama (Teams açık ama toplantı Zoom'daysa Zoom'a da bakılır)
        for app in NSWorkspace.shared.runningApplications {
            guard let u = UYG.first(where: { $0.bundle == app.bundleIdentifier }) else { continue }
            let kok = AXUIElementCreateApplication(app.processIdentifier); ac(kok)
            for w in (deger(kok, kAXWindowsAttribute) as? [AXUIElement] ?? []) {
                let s = pencereTara(w)
                guard s.ayril else { continue }
                let baslik = (deger(w, kAXTitleAttribute) as? String) ?? ""
                kilit.lock(); micDugme = s.md; toplantiPid = app.processIdentifier; toplantiBaslik = baslik; kisilerDugme = s.kisiler; kilit.unlock()
                // paylaşım: kendi paylaşımı → false; karşı → true; iki tarama aynı olunca kararlı
                let p = s.kendi ? false : s.karsi
                if p == paylasimAday { paylasimSay += 1 } else { paylasimAday = p; paylasimSay = 1 }
                if paylasimSay >= 2 { paylasim = p }
                var v: [String: Any] = ["uygulama": u.ad, "toplantida": true, "sessiz": s.sessiz as Any, "baslik": baslik]
                if let pp = paylasim { v["paylasim"] = pp }
                if let k = s.konusan { v["konusan"] = k }
                if let n = s.kisiSayi { v["kisi_sayisi"] = n }
                if s.kisiler != nil || s.kisiSayi != nil, kisiEtiketYazildi != baslik { kisiEtiketYazildi = baslik; print("MASAÜSTÜ: Kişiler düğmesi · \(s.kisiEtiket.prefix(200)) · sayı \(s.kisiSayi.map(String.init) ?? "yok")") }
                return v
            }
            if bos == nil { bos = ["uygulama": u.ad, "toplantida": false] }
        }
        kilit.lock(); micDugme = nil; if !tutuluyor { toplantiPid = 0 }; kisilerDugme = nil; kilit.unlock()
        paylasimAday = nil; paylasimSay = 0; paylasim = nil; katilimcilar = nil
        return bos
    }
    // tüm pencerelerin metinleri (Kişiler paneli açılmadan önce/sonra farkı = katılımcı adları; Zoom'da panel ayrı pencere olabilir)
    func metinler(_ pid: pid_t) -> Set<String> {
        let kok = AXUIElementCreateApplication(pid); var out = Set<String>()
        for w in (deger(kok, kAXWindowsAttribute) as? [AXUIElement] ?? []) {
            var n = 0, yigin: [(AXUIElement, Int)] = [(w, 0)]
            while let (e, d) = yigin.popLast(), n < 8000 {
                n += 1
                for a in [kAXTitleAttribute, kAXDescriptionAttribute, kAXValueAttribute] { if let t = deger(e, a) as? String, !t.isEmpty, t.count < 80 { out.insert(t.trimmingCharacters(in: .whitespaces)) } }
                if d < 45, let c = deger(e, kAXChildrenAttribute) as? [AXUIElement] { yigin.append(contentsOf: c.map { ($0, d + 1) }) }
            }
        }
        return out
    }
    // ad gibi mi: 1–4 sözcük, harf (ve . ' -), her sözcük büyük harfle, arayüz sözcüğü yok. "(Siz)", ", Düzenleyici" gibi ekler atılır.
    func adMi(_ ham: String) -> String? {
        var t = ham.replacingOccurrences(of: "\\s*\\((siz|you|ben|me|düzenleyici|organizer|host|konuk|guest|misafir)\\)", with: "", options: [.regularExpression, .caseInsensitive])
        t = t.components(separatedBy: ",").first?.trimmingCharacters(in: .whitespaces) ?? ""
        let ks = t.split(separator: " ").map(String.init)
        guard (1...4).contains(ks.count), t.count >= 2, t.count <= 40 else { return nil }
        for k in ks {
            guard let i = k.first, i.isUppercase, k.allSatisfy({ $0.isLetter || ".'’-".contains($0) }), !ARAYUZ.contains(k.lowercased(with: Locale(identifier: "tr"))) else { return nil }
        }
        return t
    }
    // Kişiler paneli: kapalıysa aç (AXPress), adları oku, açan bizsek kapat. Toplantı başından 15 sn sonra ve 3 dk'da bir.
    func katilimciOku() -> [String]? {
        kilit.lock(); let pid = toplantiPid, dugme = kisilerDugme; kilit.unlock()
        guard pid != 0, let d = dugme else { return nil }
        let once = metinler(pid)
        guard AXUIElementPerformAction(d, kAXPressAction as CFString) == .success else { return nil }
        Thread.sleep(forTimeInterval: 2.0)
        let sonra = metinler(pid)
        let yeni = sonra.subtracting(once)
        var adlar: [String]
        if yeni.count >= 1 {  // panel bizimle açıldı: yeni metinlerden adlar; sonra kapat
            adlar = yeni.compactMap { adMi($0) }
            AXUIElementPerformAction(d, kAXPressAction as CFString)
        } else {  // panel zaten açıktı ve biz kapattık: geri aç, açıkken görünen (kapanınca kaybolan) metinlerden adlar
            AXUIElementPerformAction(d, kAXPressAction as CFString); Thread.sleep(forTimeInterval: 1.5)
            adlar = metinler(pid).subtracting(sonra).compactMap { adMi($0) }
            if adlar.isEmpty { adlar = once.subtracting(sonra).compactMap { adMi($0) } }
        }
        let tekil = Array(Set(adlar)).sorted()
        print("MASAÜSTÜ: Kişiler paneli okundu · \(tekil.count) ad")
        return tekil.isEmpty ? nil : Array(tekil.prefix(50))
    }
    // Teşhis: `--ax-dokum` → toplantı uygulamasının pencerelerindeki düğme etiketleri ve diğer metinler stdout'a (gerçek ağaçla adları doğrulamak için)
    func dokum() { print(dokumMetin(bekle: true), terminator: "") }
    func dokumMetin(bekle: Bool) -> String {
        var o = "izin: \(AXIsProcessTrusted())\n"
        for app in NSWorkspace.shared.runningApplications {
            guard UYG.contains(where: { $0.bundle == app.bundleIdentifier }) else { continue }
            let kok = AXUIElementCreateApplication(app.processIdentifier); ac(kok); if bekle { Thread.sleep(forTimeInterval: 2.5) }
            for w in (deger(kok, kAXWindowsAttribute) as? [AXUIElement] ?? []) {
                o += "== \(app.bundleIdentifier ?? "") · \((deger(w, kAXTitleAttribute) as? String) ?? "")\n"
                var n = 0, yigin: [(AXUIElement, Int)] = [(w, 0)], metin = Set<String>()
                while let (e, d) = yigin.popLast(), n < 8000 {
                    n += 1; let r = (deger(e, kAXRoleAttribute) as? String) ?? ""
                    let t = [kAXTitleAttribute, kAXDescriptionAttribute, kAXHelpAttribute].compactMap { deger(e, $0) as? String }.filter { !$0.isEmpty }
                    if r == "AXButton" || r == "AXCheckBox" || r == "AXMenuButton" || r == "AXToggle" { if !t.isEmpty { o += "  \(r) · \(t.joined(separator: " | ").prefix(120))\n" } }
                    else { for x in t + [(r == kAXStaticTextRole as String ? deger(e, kAXValueAttribute) as? String : nil) ?? ""] where !x.isEmpty && x.count < 120 { metin.insert("\(r) · \(x)") } }
                    if d < 45, let c = deger(e, kAXChildrenAttribute) as? [AXUIElement] { yigin.append(contentsOf: c.map { ($0, d + 1) }) }
                }
                for m in metin.sorted().prefix(300) { o += "  ~ \(m)\n" }
                o += "  öğe: \(n)\n"
            }
        }
        return o
    }
    // Teşhis (v0.35.0, deneme 9'un 7. maddesi): `--ax-altyazi <sn>` → toplantı sürerken (Teams'te canlı altyazı açık) sn saniye boyunca 1,5 sn'de bir
    // ağaç taranır; değişen her metin, öğenin yolu (rol, DOM kimliği/sınıfı, sıra) ve saatiyle ~/Library/Logs/suflor-ax/altyazi-<zaman>.txt'ye; sonda en
    // çok değişen öğeler (altyazı ve konuşan adı adayları). Karşı tarafın adı altyazıdan okunabiliyor mu, seçici ne — bununla ölçülür. Adlar içerir: iç belge.
    func altyaziIzle(_ sn: Double, uyg: String? = nil) {  // uyg: başka bir uygulamanın paket kimliği (deneme)
        let kl = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/suflor-ax")
        try? FileManager.default.createDirectory(at: kl, withIntermediateDirectories: true)
        let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"; let sf = DateFormatter(); sf.dateFormat = "HH:mm:ss"
        let yol = kl.appendingPathComponent("altyazi-\(f.string(from: Date())).txt")
        var o = "izin: \(AXIsProcessTrusted()) · süre \(Int(sn)) sn\n", son: [String: String] = [:], deg: [String: Int] = [:], ornek: [String: String] = [:], tur = 0
        let bas = Date()
        while Date().timeIntervalSince(bas) < sn {
            tur += 1
            for app in NSWorkspace.shared.runningApplications where uyg.map({ $0 == app.bundleIdentifier }) ?? UYG.contains(where: { $0.bundle == app.bundleIdentifier }) {
                let kok = AXUIElementCreateApplication(app.processIdentifier); ac(kok)
                for (wi, w) in (deger(kok, kAXWindowsAttribute) as? [AXUIElement] ?? []).enumerated() {
                    var n = 0, yigin: [(AXUIElement, Int, String)] = [(w, 0, "w\(wi)")]
                    while let (e, d, yl) = yigin.popLast(), n < 9000 {
                        n += 1; let r = (deger(e, kAXRoleAttribute) as? String) ?? ""
                        let t = ([kAXValueAttribute, kAXTitleAttribute, kAXDescriptionAttribute].compactMap { deger(e, $0) as? String }.filter { !$0.isEmpty }).joined(separator: " | ")
                        if !t.isEmpty, t.count < 600, son[yl] != t {
                            if son[yl] != nil { deg[yl, default: 0] += 1 }
                            son[yl] = t; ornek[yl] = t
                            if tur > 1 { o += "\(sf.string(from: Date())) \(yl.suffix(160)) :: \(t.prefix(300))\n" }
                        }
                        if d < 45, let c = deger(e, kAXChildrenAttribute) as? [AXUIElement] {
                            for (i, x) in c.enumerated() {
                                let rr = ((deger(x, kAXRoleAttribute) as? String) ?? "?").replacingOccurrences(of: "AX", with: "")
                                let id = (deger(x, "AXDOMIdentifier") as? String).map { "#" + $0.prefix(40) } ?? ""
                                let cl = (deger(x, "AXDOMClassList") as? [String]).map { "." + $0.prefix(3).joined(separator: ".").prefix(60) } ?? ""
                                yigin.append((x, d + 1, yl + "/\(rr)\(id)\(cl)[\(i)]"))
                            }
                        }
                    }
                }
            }
            Thread.sleep(forTimeInterval: 1.5)
        }
        o += "\n== en çok değişen öğeler (\(tur) tarama)\n" + deg.sorted { $0.value > $1.value }.prefix(30).map { "\($0.value)× \($0.key.suffix(220)) :: \(ornek[$0.key]?.prefix(160) ?? "")" }.joined(separator: "\n") + "\n"
        do { try o.write(to: yol, atomically: true, encoding: .utf8); print("altyazı izi: \(yol.path) · \(tur) tarama · \(deg.count) değişen öğe") } catch { print("yazılamadı: \(error)") }
    }
    // toplantı sürerken "Ayrıl" bir taramada bulunamayınca o anki ağaç kendiliğinden dosyaya (13 Ekim deneme 8: 78 sn kayıp, elle `--ax-dokum` gerekti).
    // Toplantı başına en çok 3, aralarında ≥ 60 sn; ~/Library/Logs/suflor-ax/<zaman>.txt (adlar içerir: iç belge, makinede kalır).
    var otoDokumSay = 0, otoDokumSon = Date.distantPast
    func otoDokum() {
        guard otoDokumSay < 3, Date().timeIntervalSince(otoDokumSon) > 60 else { return }
        otoDokumSay += 1; otoDokumSon = Date()
        let kl = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/suflor-ax")
        try? FileManager.default.createDirectory(at: kl, withIntermediateDirectories: true)
        let f = DateFormatter(); f.dateFormat = "yyyyMMdd-HHmmss"
        let yol = kl.appendingPathComponent("\(f.string(from: Date())).txt")
        do { try dokumMetin(bekle: false).write(to: yol, atomically: true, encoding: .utf8); print("MASAÜSTÜ: \"Ayrıl\" bulunamadı → ağaç döküldü: \(yol.path)") }
        catch { print("MASAÜSTÜ: ağaç dökülemedi (\(error.localizedDescription))") }
    }
    // sessiz mi (hızlı yol): saklanan düğmenin etiketi; düğme yoksa ya da okunamazsa son taramanın sonucu
    func sessizHizli() -> Bool? {
        kilit.lock(); let d = micDugme, s = son["sessiz"] as? Bool ?? (tutuluyor ? tutSessiz : nil); kilit.unlock()  // tutmada: çıkıştan önceki durum
        if let d = d { let t = etiket(d); if uy(SESSIZ, t) { return true }; if uy(ACIK, t) { return false } }
        return s
    }
    // aktarıcı "Ayrıl"sız toplantıyı tutuyorsa (toplantı sesi sürüyor, v0.32.7) mikrofon ve kanıt da sürer (v0.32.9)
    var tutuluyor = false, tutSessiz: Bool? = nil
    var toplantida: Bool { kilit.lock(); defer { kilit.unlock() }; return (son["toplantida"] as? Bool) ?? false || tutuluyor }
    var masaustuToplantida: Bool { kilit.lock(); defer { kilit.unlock() }; return (son["toplantida"] as? Bool) ?? false }  // yalnız masaüstü uygulamasındaki toplantı (tutma değil)
    var paylasimVar: Bool { kilit.lock(); defer { kilit.unlock() }; return (son["paylasim"] as? Bool) ?? false }
    var pencere: (pid_t, String) { kilit.lock(); defer { kilit.unlock() }; return (toplantiPid, toplantiBaslik) }
    func dongu() {
        DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + 3) { [weak self] in
            guard let self = self else { return }
            var v = self.tara() ?? [:]
            // toplantıdan çıkış ancak art arda KAYIP_ESIK taramada (~12 sn) "Ayrıl" bulunmayınca: 13 Ekim deneme 8'de tek tarama kaçınca
            // toplantı bitti sayıldı, ses yardımcısı aç-kapa döngüsüne girdi. Uygulama kapandıysa (tara() nil/boş) beklenmez.
            if !(v["toplantida"] as? Bool ?? false), self.son["toplantida"] as? Bool ?? false, !v.isEmpty, self.kayip + 1 < Masaustu.KAYIP_ESIK {
                self.kayip += 1; v = self.son; v.removeValue(forKey: "katilimcilar"); v.removeValue(forKey: "konusan")
                if self.kayip == 1 { self.otoDokum() }
            } else { self.kayip = 0 }
            let top = v["toplantida"] as? Bool ?? false, once = self.son["toplantida"] as? Bool ?? false
            if top && !once { self.toplantiBas = Date(); self.kisilerSon = .distantPast; self.otoDokumSay = 0 }
            if !top && once { self.cikis = Date(); self.kilit.lock(); self.tutSessiz = self.son["sessiz"] as? Bool; self.kilit.unlock() }
            // Kişiler paneli: toplantı başından 15 sn sonra, sonra 3 dk'da bir
            if top, args.contains("--kisiler-ac"), Date().timeIntervalSince(self.toplantiBas) > 15, Date().timeIntervalSince(self.kisilerSon) > 180 {
                self.kisilerSon = Date()
                if let k = self.katilimciOku() { self.katilimcilar = k; v["katilimcilar"] = k }
            }
            let degisti = self.son.isEmpty || top != once || (v["sessiz"] as? Bool) != (self.son["sessiz"] as? Bool) || (v["paylasim"] as? Bool) != (self.son["paylasim"] as? Bool)
                || v["katilimcilar"] != nil || (v["konusan"] as? String) != nil
            // toplantı dışında da 60 sn'de bir: aktarıcı yeniden başlayınca durumu (menü uygulaması bağlı, toplantı yok) değişiklik beklemeden alır
            // çıkıştan sonraki 10 dk da 10 sn'de bir: aktarıcı toplantı sesi sürüyorsa toplantıyı sürüyor sayar ve sık durum ister
            // Faz B (S165): eklentisiz web toplantıda aktarıcı "tut" der → mikrofon (ben kanalı) açılır; açılması ≤ 15 sn, kapanması ≤ 10 sn sürsün
            let sik = top || self.tutuluyor || Date().timeIntervalSince(self.cikis) < 600
            if !v.isEmpty && (degisti || Date().timeIntervalSince(self.sonGonder) > (sik ? 10 : 15)) {
                var g = v; if g["sessiz"] is NSNull || (g["sessiz"] as? Bool) == nil { g.removeValue(forKey: "sessiz") }
                istek("/masaustu", g) { y in
                    let t = (y?["tut"] as? Bool) ?? false
                    self.kilit.lock(); let once = self.tutuluyor; self.tutuluyor = t && !top
                    if self.tutuluyor && !once && Date().timeIntervalSince(self.cikis) > 600 { self.tutSessiz = nil }  // web toplantısı: eski masaüstü sessiz durumu taşınmasın
                    self.kilit.unlock()
                    if t && !top && !once { print("MASAÜSTÜ: aktarıcı toplantıyı tutuyor (\"Ayrıl\" yok, ses sürüyor) — mikrofon ve kanıt açık") }
                }; self.sonGonder = Date()
            }
            self.kilit.lock(); self.son = v; self.kilit.unlock(); self.dongu()
        }
    }
}

// --- Masaüstü Teams canlı altyazısı (13 Kasım, oturum "altyazi") ---------------------------------------------------------------------------------
// Masaüstü Teams toplantısı sürerken Teams'in canlı altyazı paneli Erişilebilirlik ağacından okunur ve ham görüntü POST /masaustu-altyazi ile aktarıcıya
// gider (yalnız 127.0.0.1, anahtarla). Satır kimliği, sabitleme ve yineleme ayıklama aktarıcıda (aktarici/masaustu-altyazi.py, Python testi var); burada
// yalnız bulma ve okuma. 13 Kasım gerçek izleri: altyazı paneli düğmeleri DOM kimliğiyle (captions-panel-dismiss-button, closed-captions-pop-out-button,
// closed-captions-overflow-menu-button, captions-settings-menu-trigger-button…); her girdi Group .fui-ChatMessageCompact__body, içinde StaticText'ler
// (konuşmacı adı, söz; dış katılımcıda arada etiket Group'u). Aynı sınıf toplantı sohbetinde ve döküm panelinde de var (.fui-Chat altında) → onlara inilmez.
// Bulma: tam ağaçta panel düğmesi (en çok 4 sn'de bir, ≤ 12000 öğe), oradan en çok 6 üst öğe çıkılıp girdileri içeren ilk kapsayıcı saklanır; sonra 1 sn'de bir
// yalnız o alt ağaç okunur (≤ 2500 öğe). Öğe geçersizleşirse (panel kapandı) yeniden bulunur. Görüntü değişmediyse ve aktarıcıda bekleyen satır yoksa gönderilmez.
// Altyazı ~45 sn bulunamazsa günlüğe bir kez ve aktarıcıya "yok" (kullanıcıya ipucu bildirimi aktarıcıdan, toplantı başına bir kez).
// Aktarıcı "kapali" derse (ayar masaustu_altyazi: false) 60 sn okumaz. AXObserver kullanılmadı: Chromium'un WebView2'de altyazı için bildirim gönderdiği
// doğrulanmadı; 1 sn yoklama küçük alt ağaçta ucuz (izde satırlar 1–2 sn içinde topluca düşüyor).
final class MasaustuAltyazi {
    let masaustu: Masaustu; let q = DispatchQueue(label: "suflor.masaustu-altyazi", qos: .utility)
    static let CAPA = ["captions-panel-dismiss-button", "closed-captions-pop-out-button", "closed-captions-overflow-menu-button", "captions-settings-menu-trigger-button"]
    var kap: AXUIElement?, kapPid: pid_t = 0, panelVar = false, sonBul = Date.distantPast, bulunamadi: Date? = nil, yokGonderildi = false, bulunduYazildi = false
    var bilinen: [(AXUIElement, Int)] = [], sayac = 0, sonImza = "", bekleyen = 0, doluGonderildi = false, kapaliKadar = Date.distantPast, mesgul = false
    init(_ m: Masaustu) { masaustu = m }
    func dongu() { q.asyncAfter(deadline: .now() + 1) { [weak self] in self?.tik(); self?.dongu() } }
    func deger(_ e: AXUIElement, _ a: String) -> AnyObject? { masaustu.deger(e, a) }
    func siniflar(_ e: AXUIElement) -> [String] { (deger(e, "AXDOMClassList") as? [String]) ?? [] }
    func teams(_ pid: pid_t) -> Bool { (NSRunningApplication(processIdentifier: pid)?.bundleIdentifier ?? "").hasPrefix("com.microsoft.teams") }
    func tik() {
        guard !mesgul, Date() >= kapaliKadar else { return }
        let (pid, _) = masaustu.pencere
        guard masaustu.masaustuToplantida, pid != 0, teams(pid) else { bitir(); return }
        if kap == nil || kapPid != pid {
            guard Date().timeIntervalSince(sonBul) > 4 else { return }
            sonBul = Date(); kapPid = pid; bilinen.removeAll()
            let (k, p) = bul(pid); kap = k; panelVar = p
            if k == nil && !p {
                if bulunamadi == nil { bulunamadi = Date() }
                if !yokGonderildi, let b = bulunamadi, Date().timeIntervalSince(b) > 45 {
                    yokGonderildi = true; print("MASAÜSTÜ ALTYAZI: altyazı bulunamadı — Teams'te altyazıyı aç")
                    istek("/masaustu-altyazi", ["durum": "yok"], sure: 5) { [weak self] y in self?.q.async { self?.cevap(y) } }
                }
                if doluGonderildi { gonder([]) }  // altyazı kapandı: bekleyen satırlar boşalsın
                return
            }
            bulunamadi = nil
            if k != nil && !bulunduYazildi { bulunduYazildi = true; print("MASAÜSTÜ ALTYAZI: altyazı paneli bulundu, okunuyor") }
            guard k != nil else { return }  // panel açık, henüz girdi yok: 4 sn sonra yeniden
        }
        guard let k = kap, let g = oku(k) else { kap = nil; sonBul = .distantPast; return }
        gonder(g)
    }
    func bitir() {  // toplantı bitti: son görüntü boş gönderilir (sabitlenmemiş satırlar kaybolmasın), toplantı başı durumları sıfırlanır
        if doluGonderildi { gonder([]) }
        kap = nil; panelVar = false; bulunamadi = nil; yokGonderildi = false; bulunduYazildi = false; bilinen.removeAll(); sonImza = ""
    }
    func gonder(_ g: [(Int, [String])]) {
        let imza = g.map { "\($0.0):" + $0.1.joined(separator: "\u{1}") }.joined(separator: "\u{2}")
        guard imza != sonImza || bekleyen > 0 else { return }
        sonImza = imza; mesgul = true; doluGonderildi = !g.isEmpty
        istek("/masaustu-altyazi", ["girdiler": g.map { ["ax": $0.0, "m": $0.1] as [String: Any] }], sure: 5) { [weak self] y in
            self?.q.async { guard let s = self else { return }; s.mesgul = false; if y == nil { s.sonImza = "" }; s.cevap(y) }
        }
    }
    func cevap(_ y: [String: Any]?) {
        bekleyen = (y?["bekleyen"] as? Int) ?? 0
        if (y?["kapali"] as? Bool) == true { if kapaliKadar < Date() { print("MASAÜSTÜ ALTYAZI: ayarda kapalı (masaustu_altyazi) — okunmuyor") }; kapaliKadar = Date().addingTimeInterval(60); kap = nil }
    }
    // girdiler (en çok sinir öğe): .fui-Chat altına inilmez (toplantı sohbeti, döküm paneli), girdinin içine de inilmez
    func govdeler(_ kok: AXUIElement, sinir: Int) -> [AXUIElement] {
        var out: [AXUIElement] = [], n = 0, yigin: [(AXUIElement, Int)] = [(kok, 0)]
        while let (e, d) = yigin.popLast(), n < sinir {
            n += 1; let c = siniflar(e)
            if c.contains("fui-ChatMessageCompact__body") { out.append(e); continue }
            if c.contains("fui-Chat") { continue }
            if d < 14, let ch = deger(e, kAXChildrenAttribute) as? [AXUIElement] { yigin.append(contentsOf: ch.reversed().map { ($0, d + 1) }) }
        }
        return out
    }
    // panel düğmesi → girdileri içeren en yakın üst öğe. (kapsayıcı, panel açık mı)
    func bul(_ pid: pid_t) -> (AXUIElement?, Bool) {
        let kok = AXUIElementCreateApplication(pid); var capa: AXUIElement? = nil
        for w in (deger(kok, kAXWindowsAttribute) as? [AXUIElement] ?? []) {
            var n = 0, yigin: [(AXUIElement, Int)] = [(w, 0)]
            while let (e, d) = yigin.popLast(), n < 12000, capa == nil {
                n += 1
                if let id = deger(e, "AXDOMIdentifier") as? String, MasaustuAltyazi.CAPA.contains(where: { id.hasPrefix($0) }) { capa = e; break }
                if d < 60, let c = deger(e, kAXChildrenAttribute) as? [AXUIElement] { yigin.append(contentsOf: c.map { ($0, d + 1) }) }
            }
            if capa != nil { break }
        }
        guard var e = capa else { return (nil, false) }
        for _ in 0..<6 {
            guard let p = deger(e, kAXParentAttribute), CFGetTypeID(p) == AXUIElementGetTypeID() else { break }
            let ust = p as! AXUIElement
            if (deger(ust, kAXRoleAttribute) as? String) == "AXWebArea" { break }
            if !govdeler(ust, sinir: 3000).isEmpty { return (ust, true) }
            e = ust
        }
        return (nil, true)
    }
    // kapsayıcıdaki girdiler (ekran sırasıyla): (öğe numarası, doğrudan StaticText metinleri). Kapsayıcı geçersizse nil.
    func oku(_ k: AXUIElement) -> [(Int, [String])]? {
        var r: AnyObject?
        guard AXUIElementCopyAttributeValue(k, kAXRoleAttribute as CFString, &r) == .success else { return nil }
        var out: [(Int, [String])] = []
        for b in govdeler(k, sinir: 2500) {
            let m = ((deger(b, kAXChildrenAttribute) as? [AXUIElement]) ?? []).filter { (deger($0, kAXRoleAttribute) as? String) == kAXStaticTextRole as String }
                .compactMap { (deger($0, kAXValueAttribute) as? String) ?? (deger($0, kAXTitleAttribute) as? String) }
                .map { String($0.prefix(4000)) }.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
            if !m.isEmpty { out.append((jeton(b), m)) }
        }
        return Array(out.suffix(40))
    }
    func jeton(_ e: AXUIElement) -> Int {  // aynı AX öğesi aynı numara (Chromium öğeyi DOM düğümü yaşadıkça tutar); yeniden kurulursa aktarıcı metin başıyla eşler
        if let b = bilinen.first(where: { CFEqual($0.0, e) }) { return b.1 }
        sayac += 1; bilinen.append((e, sayac)); if bilinen.count > 150 { bilinen.removeFirst(bilinen.count - 150) }
        return sayac
    }
}

// --- Masaüstü toplantı penceresinin görüntüsü (v0.31.0; ScreenCaptureKit, izin: Ekran ve Sistem Sesi Kaydı → Suflor.me) --------
// Kanıt isteği (pano 📷, Option + Shift + K, Claude) masaüstü toplantıdayken toplantı penceresinden alınır → POST /kanit-masaustu.
// Karşı taraf ekran paylaşırken 3 sn'de bir küçük (64×40 gri) görüntü karşılaştırılır: belirgin değişip duruluyunca ve son kendiliğinden
// görüntüden ≥ 10 sn geçtiyse tam görüntü (kaynak "oto"; eklentinin web kuralının karşılığı). Görüntü yalnız aktarıcıya (127.0.0.1) gider.
final class MasaustuKanit {
    let masaustu: Masaustu; var sonIstek = "", oncekiKucuk: [UInt8]? = nil, degisti = false, sonOto = Date.distantPast, mesgul = false, izinYazildi = false
    var secilen: (id: CGWindowID, t: Date)? = nil, bosYazildi = false
    init(_ m: Masaustu) { masaustu = m }
    func adaylar(_ pid: pid_t, _ baslik: String) async -> [SCWindow] {
        guard let ic = try? await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: false) else {
            if !izinYazildi { izinYazildi = true; print("MASAÜSTÜ KANIT: ekran kaydı izni yok (Ekran ve Sistem Sesi Kaydı → Suflor.me)") }
            return []
        }
        // ekranda görünen, başlıklı pencereler önce (Teams'in gizli/başlıksız yardımcı pencereleri siyah görüntü verir — 12 Ekim denemesi)
        let hepsi = ic.windows.filter { $0.owningApplication?.processID == pid && $0.frame.width > 300 && $0.frame.height > 200 }
        let gorunen = hepsi.filter { $0.isOnScreen && !($0.title ?? "").isEmpty }, ws = gorunen.isEmpty ? hepsi : gorunen
        // sıra: toplantı başlıklı pencere (en büyüğün en az %40'ıysa), sonra büyükten küçüğe. Deneme 9 (13 Ekim): karşı taraf paylaşırken başlığı tutan
        // pencere Teams'in 465×249'luk küçük toplantı penceresiydi, görüntü bomboş beyaz; paylaşım ana penceredeydi.
        let alan = { (w: SCWindow) in w.frame.width * w.frame.height }, enBuyuk = ws.map(alan).max() ?? 0
        return ws.sorted { a, b in
            let ab = !baslik.isEmpty && (a.title ?? "") == baslik && alan(a) >= enBuyuk * 0.4, bb = !baslik.isEmpty && (b.title ?? "") == baslik && alan(b) >= enBuyuk * 0.4
            return ab != bb ? ab : alan(a) > alan(b)
        }
    }
    func bos(_ im: CGImage) -> Bool {  // tek renk (beyaz/siyah) görüntü: küçük kopyanın parlaklık sapması çok düşük
        let k = kucuk(im), n = Double(k.count), o = k.reduce(0.0) { $0 + Double($1) } / n
        return (k.reduce(0.0) { $0 + pow(Double($1) - o, 2) } / n).squareRoot() < 3
    }
    func pencereBul(_ pid: pid_t, _ baslik: String) async -> SCWindow? {  // boş görüntü vermeyen ilk aday; seçim 15 sn saklanır (3 sn'lik döngü her seferinde denemesin)
        let ws = await adaylar(pid, baslik)
        if let s = secilen, Date().timeIntervalSince(s.t) < 15, let w = ws.first(where: { $0.windowID == s.id }) { return w }
        for w in ws {
            guard let im = await goruntu(w, en: 256, boy: 160) else { continue }
            if !bos(im) {
                if secilen?.id != w.windowID { print("MASAÜSTÜ KANIT: pencere \(Int(w.frame.width))×\(Int(w.frame.height))" + (ws.count > 1 ? " (\(ws.count) aday)" : "")) }
                secilen = (w.windowID, Date()); bosYazildi = false; return w
            }
        }
        if !ws.isEmpty && !bosYazildi { bosYazildi = true; print("MASAÜSTÜ KANIT: \(ws.count) pencerenin görüntüsü boş (tek renk) — kanıt alınmadı") }
        secilen = nil; return nil
    }
    func goruntu(_ w: SCWindow, en: Int, boy: Int) async -> CGImage? {
        let c = SCStreamConfiguration(); c.width = en; c.height = boy; c.showsCursor = false
        return try? await SCScreenshotManager.captureImage(contentFilter: SCContentFilter(desktopIndependentWindow: w), configuration: c)
    }
    func tam(_ kaynak: String, istek idx: String?) {
        let (pid, baslik) = masaustu.pencere
        guard pid != 0, !mesgul else { return }
        mesgul = true
        Task {
            defer { self.mesgul = false }
            guard let w = await pencereBul(pid, baslik) else { return }
            let olcek = NSScreen.main?.backingScaleFactor ?? 2
            guard let im = await goruntu(w, en: Int(w.frame.width * olcek), boy: Int(w.frame.height * olcek)),
                  let png = NSBitmapImageRep(cgImage: im).representation(using: .png, properties: [:]) else { print("MASAÜSTÜ KANIT: görüntü alınamadı"); return }
            var g: [String: Any] = ["png": png.base64EncodedString(), "kaynak": kaynak, "w": Int(w.frame.width), "h": Int(w.frame.height)]
            if let i = idx { g["istek"] = i }
            istek("/kanit-masaustu", g, sure: 30) { v in if (v?["ok"] as? Bool) != true { print("MASAÜSTÜ KANIT: kaydedilmedi (\(v?["err"] as? String ?? "yanıt yok"))") } }
        }
    }
    func iste(_ ki: [String: Any]?) {  // şeridin uzun yoklamasındaki kanit_iste
        guard let ki = ki, let id = ki["id"] as? String, id != sonIstek else { return }
        if (ki["hedef"] as? String) == "ekran" { sonIstek = id; ekran(ki["kaynak"] as? String ?? "sesli", istek: id); return }  // web toplantısında da
        guard masaustu.toplantida else { return }
        sonIstek = id; tam(ki["kaynak"] as? String ?? "pano", istek: id)
    }
    // v0.115.0: sesli "ekran görüntüsü al" (hedef ekran; "kanıt al" toplantı ekranı kalır) — o an bakılan pencere: ön plandaki uygulamanın en üstteki
    // penceresi (yoksa en üstteki normal pencere). Tüm ekran değil: toplantı kenarda dururken konu olan pencere okunaklı kalsın, bildirim ve öbür
    // pencereler girmesin. Suflor'un kendi pencereleri (pano, Ayarlar) ekran paylaşımında gizli (sharingType none) — ekran kaydı onları boş verir;
    // bu yüzden sayfanın kendi görüntüsü alınır.
    var ekranMesgul = false
    func onPencere() -> (id: CGWindowID, pid: pid_t, ad: String, boy: CGRect)? {
        let on = NSWorkspace.shared.frontmostApplication?.processIdentifier
        guard let liste = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]] else { return nil }
        let cerceve = { (w: [String: Any]) -> CGRect in (w[kCGWindowBounds as String] as! CFDictionary?).flatMap { CGRect(dictionaryRepresentation: $0) } ?? .zero }
        let normal = liste.filter { w in (w[kCGWindowLayer as String] as? Int) == 0 && ((w[kCGWindowAlpha as String] as? Double) ?? 1) > 0.1 && cerceve(w).width > 200 && cerceve(w).height > 150 }
        guard let w = normal.first(where: { ($0[kCGWindowOwnerPID as String] as? pid_t) == on }) ?? normal.first,
              let id = w[kCGWindowNumber as String] as? CGWindowID, let pid = w[kCGWindowOwnerPID as String] as? pid_t else { return nil }
        var ad = w[kCGWindowOwnerName as String] as? String ?? ""
        if pid == getpid() { ad = "Suflor.me" + (NSApp.windows.first { CGWindowID($0.windowNumber) == id }.map { $0.title.isEmpty ? "" : " — " + $0.title } ?? "") }
        return (id, pid, ad, cerceve(w))
    }
    func kendiGoruntu(_ id: CGWindowID, _ bitti: @escaping (Data?) -> Void) {  // ana iş parçacığında: Suflor penceresinin sayfası
        guard let p = NSApp.windows.first(where: { CGWindowID($0.windowNumber) == id }), let v = p.contentView else { bitti(nil); return }
        func bul(_ x: NSView) -> WKWebView? { if let w = x as? WKWebView { return w }; for a in x.subviews { if let w = bul(a) { return w } }; return nil }
        if let web = bul(v) {
            web.takeSnapshot(with: nil) { im, _ in bitti(im?.tiffRepresentation.flatMap { NSBitmapImageRep(data: $0) }?.representation(using: .png, properties: [:])) }
        } else if let r = v.bitmapImageRepForCachingDisplay(in: v.bounds) { v.cacheDisplay(in: v.bounds, to: r); bitti(r.representation(using: .png, properties: [:])) }
        else { bitti(nil) }
    }
    func ekranPng(_ bitti: @escaping (Data?, (id: CGWindowID, pid: pid_t, ad: String, boy: CGRect)?) -> Void) {
        guard let on = onPencere() else { bitti(nil, nil); return }
        if on.pid == getpid() { kendiGoruntu(on.id) { bitti($0, on) }; return }
        Task {
            let ic = try? await SCShareableContent.excludingDesktopWindows(true, onScreenWindowsOnly: true)
            guard let w = ic?.windows.first(where: { $0.windowID == on.id }) else {
                if ic == nil && !self.izinYazildi { self.izinYazildi = true; print("MASAÜSTÜ KANIT: ekran kaydı izni yok (Ekran ve Sistem Sesi Kaydı → Suflor.me)") }
                DispatchQueue.main.async { bitti(nil, on) }; return
            }
            let olcek = NSScreen.main?.backingScaleFactor ?? 2
            let im = await self.goruntu(w, en: Int(w.frame.width * olcek), boy: Int(w.frame.height * olcek))
            let png = im.flatMap { NSBitmapImageRep(cgImage: $0).representation(using: .png, properties: [:]) }
            DispatchQueue.main.async { bitti(png, on) }
        }
    }
    func ekran(_ kaynak: String, istek idx: String) {
        guard !ekranMesgul else { return }
        ekranMesgul = true
        ekranPng { [weak self] png, on in
            self?.ekranMesgul = false
            guard let png = png, let on = on else { print("MASAÜSTÜ KANIT: ekran görüntüsü alınamadı (\(on?.ad ?? "pencere yok"))"); return }
            print("MASAÜSTÜ KANIT: ekran görüntüsü · \(on.ad) · \(Int(on.boy.width))×\(Int(on.boy.height))")
            istek("/kanit-masaustu", ["png": png.base64EncodedString(), "kaynak": kaynak, "istek": idx, "hedef": "ekran", "uyg": on.ad, "w": Int(on.boy.width), "h": Int(on.boy.height)], sure: 30) { v in
                if (v?["ok"] as? Bool) != true { print("MASAÜSTÜ KANIT: kaydedilmedi (\(v?["err"] as? String ?? "yanıt yok"))") }
            }
        }
    }
    func kucuk(_ im: CGImage) -> [UInt8] {
        var b = [UInt8](repeating: 0, count: 64 * 40)
        b.withUnsafeMutableBytes { p in
            if let cx = CGContext(data: p.baseAddress, width: 64, height: 40, bitsPerComponent: 8, bytesPerRow: 64, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0) {
                cx.interpolationQuality = .low; cx.draw(im, in: CGRect(x: 0, y: 0, width: 64, height: 40))
            }
        }
        return b
    }
    func dongu() {
        Timer.scheduledTimer(withTimeInterval: 3, repeats: true) { [weak self] _ in
            guard let self = self else { return }
            guard self.masaustu.toplantida, self.masaustu.paylasimVar, !self.mesgul else { self.oncekiKucuk = nil; self.degisti = false; return }
            let (pid, baslik) = self.masaustu.pencere
            self.mesgul = true
            Task {
                defer { self.mesgul = false }
                guard let w = await self.pencereBul(pid, baslik), let im = await self.goruntu(w, en: 256, boy: 160) else { return }
                let k = self.kucuk(im)
                let fark = self.oncekiKucuk.map { o in zip(o, k).reduce(0) { $0 + abs(Int($1.0) - Int($1.1)) } / k.count } ?? 255
                self.oncekiKucuk = k
                if fark > 6 { self.degisti = true; return }  // değişiyor: durulmasını bekle
                if self.degisti && Date().timeIntervalSince(self.sonOto) >= 10 {
                    self.degisti = false; self.sonOto = Date()
                    DispatchQueue.main.async { self.tam("oto", istek: nil) }
                }
            }
        }
    }
}

// --- Masaüstü toplantıda kullanıcının mikrofonu (v0.30.0) -----------------------------------------------------------------
// Toplantı uygulamasında toplantıdayken mikrofon açılır (aktarıcı "ben" kanalı; eklentinin web Teams'teki işinin karşılığı). 1 sn'lik parça
// 1 sn bekletilir: o arada mikrofon düğmesi "sesini aç" gösterirse (sessize alındı) parça atılır — sessizdeki söz yazılmaz. Düğme 0,5 sn'de bir
// okunur. Bas-konuş basılıyken parça gönderilmez (Claude'a söylenen toplantı dökümüne girmez). Aygıt değişince (kulaklık takıldı) motor yeniden
// başlar. Ses yalnız 127.0.0.1'deki aktarıcıya gider, diske yazılmaz.
final class MasaustuMic {
    let masaustu: Masaustu; var kayitci: Kayitci?; var bas: () -> Bool
    var tampon = Data(), t0 = 0.0, bekleyen: [(t0: Double, veri: Data, hazir: Double)] = [], sonSessiz = 0.0, izinYazildi = false
    let kilit = NSLock(); var gozlem: NSObjectProtocol?
    init(_ m: Masaustu, bas: @escaping () -> Bool) { masaustu = m; self.bas = bas }
    var aygitAd = "?", sonDegisim = 0.0
    func aygit() -> String { aygitAd }
    func dongu() {
        Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in self?.tik() }
    }
    func tik() {
        let simdi = Date().timeIntervalSince1970
        guard masaustu.toplantida else { if kayitci != nil { durdur() }; return }
        // aygıt değişiminden sonra 2 sn bekle: gevşek kulaklık jakı aygıtı art arda değiştirince mikrofon her seferinde yeniden açılıyordu (deneme 8)
        if kayitci == nil { if simdi - sonDegisim >= 2 { baslat() }; return }
        let sessiz = masaustu.sessizHizli() == true || bas()
        kilit.lock()
        if sessiz { sonSessiz = simdi; tampon = Data(); bekleyen.removeAll() }
        // hazır parçalar: bekleme süresi doldu ve parçanın başından beri sessize alınmadı
        let gidecek = bekleyen.filter { simdi >= $0.hazir && sonSessiz < $0.t0 }
        bekleyen.removeAll { simdi >= $0.hazir }
        kilit.unlock()
        for g in gidecek { istek("/ses-masaustu", ["t": Int(g.t0 * 1000), "pcm": g.veri.base64EncodedString(), "aygit": aygit()]) { _ in } }
    }
    func baslat() {
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .notDetermined: AVCaptureDevice.requestAccess(for: .audio) { _ in }; return
        case .denied, .restricted:
            if !izinYazildi { izinYazildi = true; print("MASAÜSTÜ MİKROFON: izin yok"); istek("/ses-masaustu", ["olay": "izin"]) { _ in } }
            return
        default: break
        }
        aygitAd = AVCaptureDevice.default(for: .audio)?.localizedName ?? "?"
        let k = Kayitci()
        k.akis = { [weak self] veri, t in
            guard let self = self else { return }
            self.kilit.lock(); defer { self.kilit.unlock() }
            if self.tampon.isEmpty { self.t0 = t }
            self.tampon.append(veri)
            if self.tampon.count >= 32000 {  // 1 sn (16 kHz × 2 bayt)
                self.bekleyen.append((self.t0, self.tampon, Date().timeIntervalSince1970 + 1.0)); self.tampon = Data()
            }
        }
        guard k.basla() else { print("MASAÜSTÜ MİKROFON: açılamadı"); return }
        kayitci = k; print("MASAÜSTÜ MİKROFON: açıldı · \(aygit())"); istek("/ses-masaustu", ["olay": "acildi", "aygit": aygit()]) { _ in }
        gozlem = NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: k.motor, queue: .main) { [weak self] _ in
            print("MASAÜSTÜ MİKROFON: aygıt değişti, yeniden açılıyor"); self?.sonDegisim = Date().timeIntervalSince1970; self?.durdur(sessizce: true)  // 2 sn sonra yeniden açılır
        }
    }
    func durdur(sessizce: Bool = false) {
        if let g = gozlem { NotificationCenter.default.removeObserver(g); gozlem = nil }
        _ = kayitci?.durdur(); kayitci = nil
        kilit.lock(); tampon = Data(); bekleyen.removeAll(); kilit.unlock()
        if !sessizce { print("MASAÜSTÜ MİKROFON: kapandı"); istek("/ses-masaustu", ["olay": "kapandi"]) { _ in } }
    }
}

// --- mikrofon → 16 kHz tek kanal Int16 ----------------------------------------------------------------------------------
final class Kayitci {
    let motor = AVAudioEngine(); var veri = Data(); let kilit = NSLock(); var donus: AVAudioConverter?
    var akis: ((Data, Double) -> Void)?  // akış kipi (masaüstü toplantı): her tampon (16 kHz Int16, ilk örneğin epoch sn'si) buraya, veri biriktirilmez
    let hedef = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16000, channels: 1, interleaved: true)!
    func basla() -> Bool {
        let giris = motor.inputNode; let bic = giris.outputFormat(forBus: 0)
        guard bic.sampleRate > 0, let d = AVAudioConverter(from: bic, to: hedef) else { return false }
        donus = d
        giris.installTap(onBus: 0, bufferSize: 4096, format: bic) { [weak self] buf, _ in
            guard let self = self, let d = self.donus else { return }
            let cap = AVAudioFrameCount(Double(buf.frameLength) * 16000 / bic.sampleRate) + 32
            guard let cik = AVAudioPCMBuffer(pcmFormat: self.hedef, frameCapacity: cap) else { return }
            var verildi = false
            d.convert(to: cik, error: nil) { _, durum in if verildi { durum.pointee = .noDataNow; return nil }; verildi = true; durum.pointee = .haveData; return buf }
            guard let p = cik.int16ChannelData else { return }
            let parca = Data(buffer: UnsafeBufferPointer(start: p[0], count: Int(cik.frameLength)))
            if let a = self.akis { a(parca, Date().timeIntervalSince1970 - Double(buf.frameLength) / bic.sampleRate); return }
            self.kilit.lock(); self.veri.append(parca); self.kilit.unlock()
        }
        do { try motor.start() } catch { giris.removeTap(onBus: 0); return false }
        return true
    }
    var gonderilen = 0  // v0.46.0: konuşurken yazıya dökme — yeni() son çağrıdan beri biriken sesi verir (veri silinmez; bırakışta bütün kayıt gider)
    func yeni() -> Data { kilit.lock(); defer { kilit.unlock() }; let d = veri.count > gonderilen ? veri.subdata(in: gonderilen..<veri.count) : Data(); gonderilen = veri.count; return d }
    func durdur() -> Data { motor.inputNode.removeTap(onBus: 0); motor.stop(); kilit.lock(); defer { kilit.unlock() }; return veri }
}

// Toplantıya sesli söyle (v0.38.0; ayar toplantiya_ses → --ortak-mik): gerçek mikrofon → BlackHole çıkışı. Teams'te mikrofon "BlackHole 2ch"
// seçiliyse karşı taraf kullanıcıyı bu geçişten duyar; aktarıcı Suflor'un sesini (say -a) aynı aygıta çalar, Core Audio ikisini karıştırır.
// Geçiş yalnız gerekince açık: kapalıyken BlackHole'u biri kullanmaya başlayınca (Teams mikrofonu açtı) başlar, bu uygulamadan başka mikrofon okuyan
// süreç 10 sn kalmayınca durur — toplantı dışında mikrofon açık kalmaz. BlackHole kullanıcının ayrı kurduğu sürücüdür (GPL), Suflor'a gömülmez.
func caObje<T>(_ id: AudioObjectID, _ sec: AudioObjectPropertySelector, _ bos: T, kapsam: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal) -> T? {
    var a = AudioObjectPropertyAddress(mSelector: sec, mScope: kapsam, mElement: kAudioObjectPropertyElementMain); var v = bos; var n = UInt32(MemoryLayout<T>.size)
    return AudioObjectGetPropertyData(id, &a, 0, nil, &n, &v) == noErr ? v : nil
}
func caDizi(_ id: AudioObjectID, _ sec: AudioObjectPropertySelector, kapsam: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal) -> [AudioObjectID] {
    var a = AudioObjectPropertyAddress(mSelector: sec, mScope: kapsam, mElement: kAudioObjectPropertyElementMain); var n: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(id, &a, 0, nil, &n) == noErr, n > 0 else { return [] }
    var d = [AudioObjectID](repeating: 0, count: Int(n) / MemoryLayout<AudioObjectID>.size)
    return AudioObjectGetPropertyData(id, &a, 0, nil, &n, &d) == noErr ? d : []
}
final class OrtakMik {
    // İki ayrı motor (v0.38.1): tek motorda çıkış aygıtını AudioUnitSetProperty ile değiştirmek gerçekte sesi kulaklığa verdi (15 Ekim denemesi: kullanıcı kendi
    // sesini ve klavyeyi kulaklıkta duydu). Giriş motoru varsayılan mikrofonu dinler, örnekler kısa kuyruğa; çıkış motorunun aygıtı
    // auAudioUnit.setDeviceID ile BlackHole, kaynak düğümü kuyruktan okur. Kuyruk en çok 0,25 sn (gecikme sınırlı); açılışta gerçek aygıtlar günlüğe.
    var giris: AVAudioEngine?; var cikis: AVAudioEngine?; var bos = 0; var gozlem: [NSObjectProtocol] = []
    var kuyruk: [Float] = []; let kilit = NSLock(); var tavan = 12000; var sonUyari = Date.distantPast; var girisBH = false
    // Teams BlackHole'u okurken aktarım kurulamazsa karşı taraf kullanıcıyı duymaz → bildirim (en çok 5 dk'da bir)
    func uyar(_ m: String, govde: String = TE("Teams'te mikrofonu geçici olarak Harici Mikrofon'a al.", "In Teams, temporarily switch the microphone to the external microphone.")) {
        print("ORTAK MİK: UYARI — \(m)"); guard Date().timeIntervalSince(sonUyari) > 300 else { return }; sonUyari = Date()
        let c = UNMutableNotificationContent(); c.title = "Suflor.me"; c.subtitle = m; c.body = govde; c.sound = .default
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil)) { _ in }
    }
    var motor: AVAudioEngine? { cikis }
    func blackhole() -> AudioObjectID? {
        caDizi(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyDevices).first { id in
            let ad = (caObje(id, kAudioObjectPropertyName, "" as CFString) as String?) ?? ""
            return ad.hasPrefix("BlackHole") && !caDizi(id, kAudioDevicePropertyStreams, kapsam: kAudioObjectPropertyScopeOutput).isEmpty
        }
    }
    func ad(_ id: AudioObjectID) -> String { (caObje(id, kAudioObjectPropertyName, "" as CFString) as String?) ?? "?" }
    func paket(_ id: AudioObjectID) -> String { (caObje(id, kAudioProcessPropertyBundleID, "" as CFString) as String?) ?? "" }
    func baskaGiris() -> Bool {  // bu uygulamadan başka mikrofon okuyan süreç (toplantı uygulaması, tarayıcı, ses yardımcısı)
        // 13 Kasım: öbür macOS hesabının menü uygulaması sayılmaz — iki hesapta geçiş açıkken ikisi birbirini "mikrofon okuyan" görüp toplantı dışında
        // da kapanmıyordu (denetimde iki SuflorMenu, toplantı yokken BlackHole + Harici Mikrofon açık)
        let ben = getpid()
        return caDizi(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyProcessObjectList).contains { id in
            (caObje(id, kAudioProcessPropertyPID, pid_t(0)) ?? 0) != ben && (caObje(id, kAudioProcessPropertyIsRunningInput, UInt32(0)) ?? 0) != 0 && paket(id) != "local.suflor.menu"
        }
    }
    func dongu() { Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { [weak self] _ in self?.bak() } }
    // 13 Kasım: aktarıcıya durum (POST /ortak-mik, değişince ya da 10 sn'de bir) — masaüstü toplantıda Teams'in mikrofonu BlackHole değilse panoda uyarı
    // kartı (aktarici/masaustu-uyari.py). bh_okunuyor: bu uygulamadan başka bir süreç BlackHole'u giriş aygıtı olarak kullanıyor (geçiş açıkken de
    // doğru ayırır: "çalışıyor" bilgisi kendi çıkışımızla da doğru olur). Suflor'un kendi süreçleri (local.suflor.*) sayılmaz: BlackHole'a yazan menü
    // uygulaması — öbür macOS hesabındaki dahil — giriş listesinde de BlackHole görünür (çift yönlü aygıt; 13 Kasım denemesi).
    var sonRapor = Date.distantPast; var sonBildirilen: [Bool] = []
    func bhOkuyan(_ bh: AudioObjectID) -> Bool {
        let ben = getpid()
        return caDizi(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyProcessObjectList).contains { id in
            (caObje(id, kAudioProcessPropertyPID, pid_t(0)) ?? 0) != ben && caDizi(id, kAudioProcessPropertyDevices, kapsam: kAudioObjectPropertyScopeInput).contains(bh)
                && !paket(id).hasPrefix("local.suflor.")
        }
    }
    func bildir(_ bh: AudioObjectID?) {
        let d = [bh != nil, bh.map(bhOkuyan) ?? false, cikis != nil]
        guard d != sonBildirilen || Date().timeIntervalSince(sonRapor) >= 10 else { return }
        sonBildirilen = d; sonRapor = Date()
        istek("/ortak-mik", ["bh_var": d[0], "bh_okunuyor": d[1], "gecis": d[2]], sure: 5) { _ in }
    }
    func bak() {
        let bhId = blackhole(); defer { bildir(bhId) }
        guard let bh = bhId else { if cikis != nil { durdur("BlackHole yok") }; return }
        if cikis == nil {
            // 13 Kasım: geçiş yalnız Suflor dışı bir süreç (Teams, Zoom…) BlackHole'u GİRİŞ olarak okurken başlar. Eskiden BlackHole'un herhangi bir yerde
            // çalışması yetiyordu: öbür macOS hesabının menü uygulaması BlackHole'a yazınca bu hesap da kendi mikrofonunu açıp karıştırıyordu (denetimde iki
            // SuflorMenu toplantı yokken BlackHole + Harici Mikrofon açık). macOS 14 öncesinde süreç aygıt listesi yok: eski koşul.
            if bhBaslat(bh) {
                // v0.80.3 (18 Ekim): Mac'in varsayılan girişi BlackHole'a geçmişse geçiş BlackHole → BlackHole döngüsüne girer (kendi çıkışı BlackHole'u
                // "çalışıyor" yapar, aygıt değişimiyle durur, yeniden başlar); karşı taraf kullanıcıyı duymaz. Başlamaz, bir kez günlük + bildirim.
                let gAyg = caObje(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyDefaultInputDevice, AudioObjectID(0)) ?? 0
                if gAyg == bh || ad(gAyg).hasPrefix("BlackHole") {
                    if !girisBH { girisBH = true; uyar(TE("Mac'in mikrofonu BlackHole'a geçmiş — Teams'e sesin gitmiyor", "The Mac's microphone is set to BlackHole — Teams cannot hear you"), govde: TE("Sistem Ayarları → Ses → Giriş'te kendi mikrofonunu seç.", "Choose your own microphone in System Settings → Sound → Input.")) }
                    return
                }
                if girisBH { girisBH = false; print("ORTAK MİK: varsayılan giriş yeniden gerçek mikrofon (\(ad(gAyg)))") }
                basla(bh)
            }
        } else if bhDevam(bh) { bos = 0 } else { bos += 1; if bos >= 10 { durdur("BlackHole'u okuyan toplantı yok") } }
    }
    func bhBaslat(_ bh: AudioObjectID) -> Bool {
        if #available(macOS 14.0, *) { return bhOkuyan(bh) }
        return (caObje(bh, kAudioDevicePropertyDeviceIsRunningSomewhere, UInt32(0)) ?? 0) != 0
    }
    func bhDevam(_ bh: AudioObjectID) -> Bool {  // geçiş açıkken: Teams mikrofonu BlackHole'dan başka aygıta alınınca da ~10 sn'de kapanır
        if #available(macOS 14.0, *) { return bhOkuyan(bh) }
        return baskaGiris()
    }
    func basla(_ bh: AudioObjectID) {
        guard AVCaptureDevice.authorizationStatus(for: .audio) == .authorized else { uyar(TE("Mikrofon izni yok — Teams'e sesin gitmiyor", "No microphone permission — Teams cannot hear you")); return }
        let g = AVAudioEngine(), c = AVAudioEngine()
        do { try c.outputNode.auAudioUnit.setDeviceID(bh) } catch { uyar(TE("Ses BlackHole'a aktarılamadı — Teams'e sesin gitmiyor", "Audio could not be routed to BlackHole — Teams cannot hear you")); return }
        let bic = g.inputNode.outputFormat(forBus: 0); guard bic.sampleRate > 0, let mono = AVAudioFormat(standardFormatWithSampleRate: bic.sampleRate, channels: 1) else { return }
        tavan = Int(bic.sampleRate / 4); kilit.lock(); kuyruk.removeAll(); kilit.unlock()
        let kaynak = AVAudioSourceNode(format: mono) { [weak self] _, _, n, abl -> OSStatus in
            guard let self = self, let p = UnsafeMutableAudioBufferListPointer(abl).first?.mData?.assumingMemoryBound(to: Float.self) else { return noErr }
            self.kilit.lock(); let k = min(Int(n), self.kuyruk.count)
            for i in 0..<k { p[i] = self.kuyruk[i] }; self.kuyruk.removeFirst(k); self.kilit.unlock()
            for i in k..<Int(n) { p[i] = 0 }
            return noErr
        }
        c.attach(kaynak); c.connect(kaynak, to: c.mainMixerNode, format: mono)
        g.inputNode.installTap(onBus: 0, bufferSize: 512, format: bic) { [weak self] buf, _ in
            guard let self = self, let d = buf.floatChannelData else { return }
            self.kilit.lock(); self.kuyruk.append(contentsOf: UnsafeBufferPointer(start: d[0], count: Int(buf.frameLength)))
            if self.kuyruk.count > self.tavan { self.kuyruk.removeFirst(self.kuyruk.count - self.tavan) }; self.kilit.unlock()
        }
        do { try c.start(); try g.start() } catch { g.inputNode.removeTap(onBus: 0); c.stop(); uyar(TE("Mikrofon aktarımı başlamadı — Teams'e sesin gitmiyor", "Microphone routing did not start — Teams cannot hear you") + " (\(error.localizedDescription))"); return }
        giris = g; cikis = c; bos = 0
        for m in [g, c] { gozlem.append(NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: m, queue: .main) { [weak self] _ in self?.durdur("aygıt değişti") }) }  // döngü yeniden kurar
        let gAyg = caObje(AudioObjectID(kAudioObjectSystemObject), kAudioHardwarePropertyDefaultInputDevice, AudioObjectID(0)) ?? 0
        print("ORTAK MİK: \(ad(gAyg)) → \(ad(c.outputNode.auAudioUnit.deviceID)) (\(Int(bic.sampleRate)) Hz)")
        if c.outputNode.auAudioUnit.deviceID != bh { durdur("çıkış BlackHole değil — kulaklığa gitmesin"); uyar(TE("Ses BlackHole'a aktarılamadı — Teams'e sesin gitmiyor", "Audio could not be routed to BlackHole — Teams cannot hear you")) }
    }
    func durdur(_ neden: String) {
        gozlem.forEach { NotificationCenter.default.removeObserver($0) }; gozlem = []
        giris?.inputNode.removeTap(onBus: 0); giris?.stop(); cikis?.stop(); giris = nil; cikis = nil; print("ORTAK MİK: durdu — \(neden)")
    }
}

// --- Pano penceresi: tam pano Chrome sekmesi yerine bu uygulamada (deneme). Mac'in web görünümü (WKWebView, Safari motoru).
// Mac düzeni (v0.103.0): araç çubuğunda Mini pano · Geri bildirim · Ayarlar; ekranın üstündeki menüde Suflor.me (Hakkında, Ayarlar… Command + Virgül,
// Geri bildirim), Düzen, Görünüm, Pencere; Dock'ta Replik işareti. Panonun kendi işaret/düğmeleri yalnız bu pencerede gizlenir (sayfaya eklenen
// stil; pano.html değişmez, Chrome'daki pano aynı kalır). Araç çubuğu ve menü sayfadaki gizli düğmeye tıklar: iş panoda kalır.
// Pencere açıkken uygulama Dock'ta görünür (Command + Tab), kapanınca yine yalnız menü çubuğunda.
// Mikrofon (Sohbet, Konuş) yalnız aktarıcının kökenine; bağlantılar varsayılan tarayıcıda; .md indirme İndirilenler'e.
// v0.110.1 (kullanıcı, 22 Ekim: İngilizcede Ayarlar sekmeleri Türkçe kalıyordu): uygulamanın kendi metinleri (menüler, sekmeler, pencere başlıkları,
// onay düğmeleri) arayüz diline göre. Dil açılışta /status'tan, sonra her sayfa yüklenişinde sayfadan (<html lang>) gelir; değişince "SuflorDil" bildirimi.
var ARAYUZ_EN = false
let EN_METIN: [String: String] = [
    "Panoyu aç": "Open panel", "Panoyu tarayıcıda aç": "Open panel in browser", "Paneli yenile": "Reload mini panel", "Paneli kapat (Esc)": "Close mini panel (Esc)",
    "Bas-konuş: Option + Shift + Boşluk basılı tut": "Talk: hold Option + Shift + Space", "Kanıt: Option + Shift + K": "Evidence: Option + Shift + K",
    "Ne diyeyim?: Option + Shift + O": "What should I say?: Option + Shift + O", "Sessiz (10 dk kart yok): Option + Shift + M": "Quiet (no cards for 10 min): Option + Shift + M",
    "Asistan sussun: Option + Shift + S": "Assistant, stop: Option + Shift + S", "Suflor.me menüsünden çık": "Quit Suflor.me menu", "Panoyu aç (tam pencere)": "Open panel (full window)",
    "Menü paneli": "Menu panel", "Geri bildirim": "Feedback", "Ayarlar": "Settings", "Önemli an": "Key moment", "Gizli toplantı": "Private meeting", "Sesli çeviri": "Spoken translation",
    "Sessiz (10 dk)": "Quiet (10 min)", "Kanıt al": "Capture evidence", "Yan panel": "Side panel", "Kenar çubuğu": "Sidebar", "Asistan sohbeti": "Assistant chat",
    "Suflor.me hakkında": "About Suflor.me", "Ayarlar…": "Settings…", "Geri bildirim gönder…": "Send feedback…", "Suflor.me penceresini gizle": "Hide Suflor.me", "Diğerlerini gizle": "Hide others",
    "Düzen": "Edit", "Geri al": "Undo", "Yinele": "Redo", "Kes": "Cut", "Kopyala": "Copy", "Yapıştır": "Paste", "Tümünü seç": "Select all",
    "Toplantı": "Meeting", "Toplantı başlat…": "Start a meeting…", "Ne diyeyim?": "What should I say?", "Sessiz (10 dk kart yok)": "Quiet (no cards for 10 min)",
    "Görünüm": "View", "Kenar çubuğunu gizle/göster": "Show/hide sidebar", "Yenile": "Reload", "Tam ekran": "Full screen",
    "Pencere": "Window", "Mini pano": "Mini panel", "Küçült": "Minimize", "Büyüt": "Zoom", "Kapat": "Close", "Yardım": "Help", "Suflor.me Yardımı": "Suflor.me Help",
    "Asistanla konuş: Option + Shift + Boşluk basılı tut": "Talk to the assistant: hold Option + Shift + Space",
    "Sessiz: Option + Shift + M": "Quiet: Option + Shift + M", "Tamam": "OK", "Vazgeç": "Cancel", "Evet": "Yes",
    "Hazırlık": "Prepare", "Katıl": "Join", "Sonra": "Later", "Gerek yok": "Not needed", "Kaynağı aç": "Open source", "Onayla": "Approve", "Reddet": "Decline", "Kartların yerini sıfırla": "Reset card position",
    "Kartı gizle": "Hide card", "Onay bekliyor": "Needs your approval", "Ne diyeyim": "What do I say", "Söyle": "Say", "Dur": "Stop", "Cevap": "Answer", "Not": "Note", "gizli": "private",
    "Genel": "General", "Ses": "Voice", "Konuş": "Talk", "Kanıt": "Evidence", "Çeviri": "Translation", "E-posta": "Email", "Gizlilik": "Privacy", "Proje": "Project",
    "Ses ve konuşma": "Voice and speech", "Asistan ve kişilik": "Assistant", "Takvim ve e-posta": "Calendar and email", "Kayıt ve ekip": "Records and team", "Bilgi kaynakları": "Sources", "Gelişmiş": "Advanced",
    "Asistan": "Assistant", "Takvim": "Calendar", "Kayıt": "Records", "Kaynaklar": "Sources"]
func T(_ s: String) -> String { ARAYUZ_EN ? (EN_METIN[s] ?? s) : s }
func dilAyarla(_ dil: String?) {  // sayfa ya da /status bildirdi; değiştiyse açık pencereler ve menüler yeni dille
    guard let d = dil, ["tr", "en"].contains(d), (d == "en") != ARAYUZ_EN else { return }
    ARAYUZ_EN = d == "en"; NotificationCenter.default.post(name: .init("SuflorDil"), object: nil)
}
// v0.114.0: tema ayarı (sistem | acik | koyu) — /status'tan açılışta, sayfadan değişince; tüm pencereler, menü paneli ve WKWebView'lerin prefers-color-scheme'i
func temaAyarla(_ t: String?) {
    guard let t = t, ["sistem", "acik", "koyu"].contains(t) else { return }
    NSApp.appearance = t == "koyu" ? NSAppearance(named: .darkAqua) : t == "acik" ? NSAppearance(named: .aqua) : nil
}
func yerelKoken(_ o: WKSecurityOrigin) -> Bool { o.host == "127.0.0.1" && o.port == PORT }
let ISARET_SVG = ##"<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14.4" fill="#0F1216"/><rect x="0.12" y="0.12" width="63.76" height="63.76" rx="14.28" fill="none" stroke="rgba(255,255,255,.10)" stroke-width="0.24"/><g transform="translate(32 32) scale(0.9414) translate(-37.35 -35.30)"><path fill="#FBFBFC" d="M23.50 37.60A7.60 7.60 0 1 1 31.10 30.38C31.48 39.50 26.16 45.58 18.56 48.24C23.65 44.44 25.17 40.79 23.50 37.60Z"/><path fill="#FBFBFC" d="M42.50 37.60A7.60 7.60 0 1 1 50.10 30.38C50.48 39.50 45.16 45.58 37.56 48.24C42.65 44.44 44.17 40.79 42.50 37.60Z"/><circle cx="55.4" cy="23.8" r="3.4" fill="#FF5335"/></g></svg>"##
let suflorSimge: NSImage? = {  // Dock ve Hakkında için: Mac simgeleri gibi kenarda boşluk (marka/suflor-isaret.svg ile aynı çizim)
    guard let svg = NSImage(data: Data(ISARET_SVG.utf8)) else { return nil }
    let r = NSImage(size: NSSize(width: 512, height: 512)); r.lockFocus(); svg.draw(in: NSRect(x: 50, y: 50, width: 412, height: 412)); r.unlockFocus(); return r
}()
// sayfaya: işaret, ⚙, geri bildirim ve mini pano düğmeleri gizli (pencerede araç çubuğu ve menüde); başlık satırı araç çubuğunun altında sıkı
// durum cümlesi (ve toplantıda ad · süre) pencere başlığının altında (subtitle); sayfa başlık satırı yalnız etiket, eylem düğmesi ya da Güncelle varken
let MAC_STIL = "header .brand,#yb,#gb,#ay,#shb,#mini,#t,#sure,#dm,#da,#durum .dot{display:none!important}html.bas-bos header{display:none!important}"
let BASLIK_IZLE = """
(()=>{try{webkit.messageHandlers.suflor.postMessage({dil:document.documentElement.lang})}catch(e){}
const h=document.querySelector('header');if(!h||!window.webkit)return;let son=null;const $=i=>document.getElementById(i),m=e=>e?e.textContent.trim():''
const gor=e=>e&&!e.hidden&&getComputedStyle(e).display!=='none'&&e.textContent.trim()
const yaz=()=>{const du=$('durum'),uy=!!du&&/\\b(wa|er)\\b/.test(du.className)
  const alt=(uy?'⚠︎ ':'')+[[m($('t')),m($('sure'))].filter(Boolean).join(' · '),[m($('dm')),m($('da'))].filter(Boolean).join(' — ')].filter(Boolean).join(' · ')
  if(alt!==son){son=alt;webkit.messageHandlers.suflor.postMessage({alt})}
  document.documentElement.classList.toggle('bas-bos',!(gor($('chips'))||gor($('de'))||gor($('gun'))))}
new MutationObserver(yaz).observe(h,{subtree:true,childList:true,characterData:true,attributes:true});yaz()
let sonD='';const dur=()=>{const k=document.documentElement.classList,d={toplanti:k.contains('toplantida'),yan:!k.contains('yan-kapali'),acik:['yz','gz','sc','sz'].filter(i=>$(i)&&$(i).classList.contains('on')),sohbet:k.contains('sh-acik')}
  const j=JSON.stringify(d);if(j!==sonD){sonD=j;webkit.messageHandlers.suflor.postMessage(d)}}
new MutationObserver(dur).observe(document.documentElement,{attributes:true,attributeFilter:['class']});const nb=document.querySelector('.nb');if(nb)new MutationObserver(dur).observe(nb,{subtree:true,attributes:true,attributeFilter:['class']});dur()})()
"""
final class PanoPencere: NSObject, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate, NSToolbarDelegate, WKScriptMessageHandler {
    let pencere: NSWindow; let web: WKWebView; let mini: () -> Void; var yuklendi: (() -> Void)?; var surum = ""
    var pdfler: [(WKWebView, NSWindow)] = []  // PDF'e aktar: panonun açtığı görünmez pencereler (yazdırılınca kapanır)
    static let ARACLAR: [(NSToolbarItem.Identifier, String, String, String)] = [  // kimlik, SF simgesi, ad, sayfadaki düğme
        (.init("mini"), "menubar.rectangle", "Menü paneli", "mini"), (.init("gb"), "bubble.left", "Geri bildirim", "gb"), (.init("ay"), "gearshape", "Ayarlar", "ay"),
        // v0.106.0: toplantı sürerken görünenler (panodaki alt çubuktan taşındı; açık olan dolu simgeyle)
        (.init("yz"), "star", "Önemli an", "yz"), (.init("gz"), "lock", "Gizli toplantı", "gz"), (.init("sc"), "headphones", "Sesli çeviri", "sc"),
        (.init("sz"), "bell.slash", "Sessiz (10 dk)", "sz"), (.init("kz"), "camera", "Kanıt al", "kz"), (.init("yan"), "sidebar.right", "Yan panel", ""),
        (.init("kenar"), "sidebar.left", "Kenar çubuğu", ""),
        (.init("sohbet"), "text.bubble", "Asistan sohbeti", "")]  // 9 Kasım: sağdaki sohbet paneli (sayfadaki #shb Mac'te gizli; durum sayfadan gelir, açıkken dolu simge)
    static let TOPLANTI: Set<String> = ["yz", "gz", "sc", "sz", "kz", "yan"]
    static let DOLU = ["yz": "star.fill", "gz": "lock.fill", "sc": "headphones.circle.fill", "sz": "bell.slash.fill"]
    var baslikIzle: NSKeyValueObservation?
    init(mini: @escaping () -> Void) {
        self.mini = mini
        pencere = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1100, height: 760), styleMask: [.titled, .closable, .miniaturizable, .resizable, .fullSizeContentView], backing: .buffered, defer: false)
        pencere.title = "Suflor.me"; pencere.minSize = NSSize(width: 480, height: 360); pencere.isReleasedWhenClosed = false
        pencere.sharingType = paylasimTuru()  // mini panel gibi: ekran paylaşımında görünmez (kartlar karşı tarafa gitmesin)
        pencere.tabbingMode = .disallowed
        let c = WKWebViewConfiguration(); c.websiteDataStore = .default()
        c.userContentController.addUserScript(WKUserScript(source: "document.documentElement.classList.add('mac');const s=document.createElement('style');s.textContent='\(MAC_STIL)';document.documentElement.appendChild(s)", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        web = WKWebView(frame: pencere.contentView!.bounds, configuration: c); web.autoresizingMask = [.width, .height]
        c.userContentController.addUserScript(WKUserScript(source: BASLIK_IZLE, injectionTime: .atDocumentEnd, forMainFrameOnly: true))
        super.init()
        c.userContentController.add(self, name: "suflor")
        web.navigationDelegate = self; web.uiDelegate = self; pencere.delegate = self
        // araç çubuğu pencerenin başlığıyla tek satır (Mac'in birleşik araç çubuğu); sayfa altından başlar
        let t = NSToolbar(identifier: "SuflorPano"); t.delegate = self; t.displayMode = .iconOnly; t.allowsUserCustomization = false
        pencere.toolbar = t; pencere.toolbarStyle = .unified; pencere.titlebarSeparatorStyle = .automatic
        let kap = NSView(frame: pencere.contentView!.bounds); kap.autoresizingMask = [.width, .height]
        // v0.108.0: sayfanın zemini saydam; kenar çubuğunun arkasında Mac'in kenar çubuğu malzemesi (buzlu cam), içerik alanı kendi zeminini çizer
        let cam = NSVisualEffectView(frame: kap.bounds); cam.autoresizingMask = [.width, .height]; cam.material = .sidebar; cam.blendingMode = .behindWindow; cam.state = .followsWindowActiveState
        kap.addSubview(cam); web.setValue(false, forKey: "drawsBackground")
        web.frame = pencere.contentLayoutRect; kap.addSubview(web); pencere.contentView = kap
        pencere.center(); pencere.setFrameAutosaveName("SuflorPano")  // yer ve boy hatırlanır
        anaMenu()
        NotificationCenter.default.addObserver(forName: .init("SuflorDil"), object: nil, queue: .main) { [weak self] _ in
            guard let self = self else { return }; self.anaMenu()
            for o in self.pencere.toolbar?.items ?? [] { if let a = PanoPencere.ARACLAR.first(where: { $0.0 == o.itemIdentifier }) { o.label = T(a.2); o.toolTip = T(a.2) } }
        }
        // Dock rozeti: açık kart sayısı (pano başlığı "(n) Suflor.me pano")
        baslikIzle = web.observe(\.title, options: [.new]) { w, _ in
            let n = (w.title ?? "").range(of: #"^\((\d+)\)"#, options: .regularExpression).map { String((w.title ?? "")[$0].dropFirst().dropLast()) }
            DispatchQueue.main.async { NSApp.dockTile.badgeLabel = n }
        }
    }
    func windowDidResize(_ n: Notification) { web.frame = pencere.contentLayoutRect }
    func userContentController(_ u: WKUserContentController, didReceive m: WKScriptMessage) {
        guard let d = m.body as? [String: Any] else { return }
        if let alt = d["alt"] as? String { pencere.subtitle = alt }
        if let k = d["ayarlar"] as? String { ayarPenceresi(k) }
        if let dl = d["dil"] as? String { dilAyarla(dl) }
        if let tm = d["tema"] as? String { temaAyarla(tm) }
        if d["yardim"] != nil { yardim() }
        if d["toplanti"] != nil { durumIsle(d) }
    }
    func goster(bolum: String = "") {
        let b = String(bolum.lowercased().filter { $0 >= "a" && $0 <= "z" }.prefix(12))  // yalnız küçük harf: adrese ve JS'e güvenle girer
        if web.url == nil { let k = anahtar().addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? ""; if let u = URL(string: "\(KOK)/?k=\(k)" + (b.isEmpty ? "" : "#bolum=\(b)")) { web.load(URLRequest(url: u)) } }
        else if !b.isEmpty { web.evaluateJavaScript("typeof panoBolum==='function'&&panoBolum('\(b)')") }  // pencere zaten açık: sayfa kendisi gider
        NSApp.setActivationPolicy(.regular); if let s = suflorSimge { NSApp.applicationIconImage = s }
        anaMenu(); web.frame = pencere.contentLayoutRect; pencere.makeKeyAndOrderFront(nil); NSApp.activate(ignoringOtherApps: true)
        istek("/status") { [weak self] v in if let s = v?["surum"] as? String { DispatchQueue.main.async { self?.surum = s } } }
    }
    func windowWillClose(_ n: Notification) { NSApp.dockTile.badgeLabel = nil; politikaYenile() }
    // --- araç çubuğu ---
    func toolbarDefaultItemIdentifiers(_ t: NSToolbar) -> [NSToolbarItem.Identifier] {
        [NSToolbarItem.Identifier("kenar"), .flexibleSpace] + ["yz", "gz", "sc", "sz", "kz", "yan"].map { NSToolbarItem.Identifier($0) } + [.space] + ["mini", "gb", "ay", "sohbet"].map { NSToolbarItem.Identifier($0) }
    }
    func toolbarAllowedItemIdentifiers(_ t: NSToolbar) -> [NSToolbarItem.Identifier] { toolbarDefaultItemIdentifiers(t) }
    func toolbar(_ t: NSToolbar, itemForItemIdentifier id: NSToolbarItem.Identifier, willBeInsertedIntoToolbar f: Bool) -> NSToolbarItem? {
        guard let a = PanoPencere.ARACLAR.first(where: { $0.0 == id }) else { return nil }
        let o = NSToolbarItem(itemIdentifier: id); o.label = T(a.2); o.toolTip = T(a.2); o.isBordered = true
        o.image = NSImage(systemSymbolName: a.1, accessibilityDescription: a.2); o.target = self; o.action = #selector(aracTik(_:))
        if #available(macOS 15.0, *), PanoPencere.TOPLANTI.contains(id.rawValue) { o.isHidden = true }  // toplantı başlayınca görünür
        return o
    }
    @objc func aracTik(_ o: NSToolbarItem) {
        if o.itemIdentifier.rawValue == "yan" { web.evaluateJavaScript("yanAcKapa()"); return }
        if o.itemIdentifier.rawValue == "kenar" { kenarAcKapa(); return }
        if o.itemIdentifier.rawValue == "sohbet" { web.evaluateJavaScript("typeof shAc==='function'&&shAc(!shAcik,true)"); return }
        if let a = PanoPencere.ARACLAR.first(where: { $0.0 == o.itemIdentifier }) { tikla(a.3) }
    }
    // sayfadan: toplantıda mı, hangi düğme açık, yan panel açık mı → araç çubuğu
    func durumIsle(_ d: [String: Any]) {
        let top = d["toplanti"] as? Bool ?? false, acik = Set(d["acik"] as? [String] ?? []), yan = d["yan"] as? Bool ?? true, sohbet = d["sohbet"] as? Bool ?? false
        for o in pencere.toolbar?.items ?? [] {
            let k = o.itemIdentifier.rawValue
            if k == "sohbet" { o.image = NSImage(systemSymbolName: sohbet ? "text.bubble.fill" : "text.bubble", accessibilityDescription: T("Asistan sohbeti")); continue }
            guard PanoPencere.TOPLANTI.contains(k), let a = PanoPencere.ARACLAR.first(where: { $0.0 == o.itemIdentifier }) else { continue }
            if #available(macOS 15.0, *) { o.isHidden = !top }
            let ad = k == "yan" ? (yan ? "sidebar.right" : "sidebar.squares.right") : acik.contains(k) ? (PanoPencere.DOLU[k] ?? a.1) : a.1
            o.image = NSImage(systemSymbolName: ad, accessibilityDescription: a.2)
        }
    }
    func tikla(_ dugme: String) { web.evaluateJavaScript("(()=>{const b=document.getElementById('\(dugme)');if(b){b.click();return true}return false})()") { v, _ in if (v as? Bool) != true { print("PENCERE: sayfada \(dugme) düğmesi yok") } } }
    @objc func ayarlar() { ayarPenceresi("") }
    // v0.107.0: Ayarlar ayrı Mac penceresi (?gorunum=ayarlar; sayfa yalnız Ayarlar'ı gösterir, Kaydet ve kapat pencereyi kapatır)
    var ayarPen: AyarPencere?
    func ayarPenceresi(_ bolum: String) { if ayarPen == nil { ayarPen = AyarPencere() }; ayarPen?.goster(bolum) }
    var yardimPen: AyarPencere?
    @objc func yardim() { if yardimPen == nil { yardimPen = AyarPencere(yardim: true) }; yardimPen?.goster("") }  // v0.109.0: Yardım ve sık sorulanlar (?gorunum=yardim)
    // Toplantı menüsü panodaki alt çubuk düğmelerine tıklar (durum ve onay panoda kalır); Option + Shift kısayolları Mac genelinde zaten var
    static let MENU_DUGME = ["Önemli an": "yz", "Kanıt al": "kz", "Ne diyeyim?": "oz", "Sessiz (10 dk kart yok)": "sz", "Sesli çeviri": "sc", "Gizli toplantı": "gz"]
    @objc func menuDugme(_ o: NSMenuItem) { if let d = PanoPencere.MENU_DUGME[(o.representedObject as? String) ?? o.title] { tikla(d) } }  // Türkçe ad representedObject'te (menü İngilizce de olsa)
    @objc func baslat() {  // boş panodaki büyük kartın Başlat'ı (sıradaki takvim toplantısıyla); yoksa (toplantı sürerken) boş form
        goster(); web.evaluateJavaScript("(()=>{const b=document.querySelector('button[data-bas]');if(b){b.click();return true}if(typeof tkForm==='function'){tkForm(null);return true}return false})()") { v, _ in if (v as? Bool) != true { print("PENCERE: Başlat formu açılamadı") } }
    }
    @objc func chromeda() { let k = anahtar().addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? ""; if let u = URL(string: "\(KOK)/?k=\(k)") { NSWorkspace.shared.open(u) } }
    @objc func geriBildirim() { tikla("gb") }
    @objc func miniPano() { mini() }
    @objc func kenarAcKapa() { web.evaluateJavaScript("kenarAcKapa()") }
    @objc func hakkinda() {
        var o: [NSApplication.AboutPanelOptionKey: Any] = [.applicationName: "Suflor.me", .applicationVersion: surum.isEmpty ? "—" : surum, .version: ""]
        if let s = suflorSimge { o[.applicationIcon] = s }
        NSApp.orderFrontStandardAboutPanel(options: o); NSApp.activate(ignoringOtherApps: true)
    }
    // Ekranın üstündeki menü. Command + C/V/X/A/Z metin kutularında ancak Düzen menüsü varsa çalışır.
    func anaMenu() {
        let ana = NSMenu()
        func alt(_ ad: String, _ ogeler: [(String, Selector?, String, NSEvent.ModifierFlags, AnyObject?)]) {
            let m = NSMenu(title: ad)
            for (t, s, k, f, h) in ogeler { if t == "-" { m.addItem(.separator()); continue }; let o = m.addItem(withTitle: T(t), action: s, keyEquivalent: k); o.keyEquivalentModifierMask = f; o.target = h; o.representedObject = t }
            let o = NSMenuItem(title: T(ad), action: nil, keyEquivalent: ""); m.title = T(ad); o.submenu = m; ana.addItem(o)
        }
        alt("Suflor.me", [("Suflor.me hakkında", #selector(hakkinda), "", [], self), ("-", nil, "", [], nil),
                          ("Ayarlar…", #selector(ayarlar), ",", .command, self), ("Geri bildirim gönder…", #selector(geriBildirim), "", [], self), ("-", nil, "", [], nil),
                          ("Suflor.me penceresini gizle", #selector(NSApplication.hide(_:)), "h", .command, nil),
                          ("Diğerlerini gizle", #selector(NSApplication.hideOtherApplications(_:)), "h", [.command, .option], nil)])
        alt("Düzen", [("Geri al", Selector(("undo:")), "z", .command, nil), ("Yinele", Selector(("redo:")), "z", [.command, .shift], nil), ("-", nil, "", [], nil),
                      ("Kes", #selector(NSText.cut(_:)), "x", .command, nil), ("Kopyala", #selector(NSText.copy(_:)), "c", .command, nil),
                      ("Yapıştır", #selector(NSText.paste(_:)), "v", .command, nil), ("Tümünü seç", #selector(NSText.selectAll(_:)), "a", .command, nil)])
        alt("Toplantı", [("Toplantı başlat…", #selector(baslat), "n", .command, self), ("-", nil, "", [], nil),
                         ("Önemli an", #selector(menuDugme(_:)), "", [], self), ("Kanıt al", #selector(menuDugme(_:)), "k", [.option, .shift], self),
                         ("Ne diyeyim?", #selector(menuDugme(_:)), "o", [.option, .shift], self), ("-", nil, "", [], nil),
                         ("Sessiz (10 dk kart yok)", #selector(menuDugme(_:)), "m", [.option, .shift], self), ("Sesli çeviri", #selector(menuDugme(_:)), "", [], self),
                         ("Gizli toplantı", #selector(menuDugme(_:)), "", [], self)])
        alt("Görünüm", [("Kenar çubuğunu gizle/göster", #selector(kenarAcKapa), "s", [.command, .option], self), ("Mini pano", #selector(miniPano), "", [], self), ("Panoyu tarayıcıda aç", #selector(chromeda), "", [], self), ("-", nil, "", [], nil),
                        ("Yenile", #selector(yenile), "r", .command, self), ("Tam ekran", #selector(NSWindow.toggleFullScreen(_:)), "f", [.command, .control], nil)])
        alt("Pencere", [("Küçült", #selector(NSWindow.performMiniaturize(_:)), "m", .command, nil), ("Büyüt", #selector(NSWindow.performZoom(_:)), "", [], nil),
                        ("Kapat", #selector(NSWindow.performClose(_:)), "w", .command, nil)])
        alt("Yardım", [("Suflor.me Yardımı", #selector(yardim), "?", .command, self), ("Geri bildirim gönder…", #selector(geriBildirim), "", [], self), ("-", nil, "", [], nil),
                       ("Asistanla konuş: Option + Shift + Boşluk basılı tut", nil, "", [], nil), ("Kanıt: Option + Shift + K", nil, "", [], nil),
                       ("Ne diyeyim?: Option + Shift + O", nil, "", [], nil), ("Sessiz: Option + Shift + M", nil, "", [], nil),
                       ("Asistan sussun: Option + Shift + S", nil, "", [], nil)])
        NSApp.mainMenu = ana
    }
    @objc func yenile() { web.reload() }
    func webView(_ w: WKWebView, didFinish n: WKNavigation!) { yuklendi?(); yuklendi = nil }
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if a.shouldPerformDownload || a.request.url?.scheme == "blob" && a.navigationType == .linkActivated { decisionHandler(.download); return }
        if let u = a.request.url, a.navigationType == .linkActivated, !(u.host == "127.0.0.1" && u.port == PORT) { NSWorkspace.shared.open(u); decisionHandler(.cancel); return }
        decisionHandler(.allow)
    }
    func webView(_ w: WKWebView, decidePolicyFor r: WKNavigationResponse, decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        decisionHandler(r.canShowMIMEType ? .allow : .download)
    }
    func webView(_ w: WKWebView, navigationAction a: WKNavigationAction, didBecome d: WKDownload) { d.delegate = self }
    func webView(_ w: WKWebView, navigationResponse r: WKNavigationResponse, didBecome d: WKDownload) { d.delegate = self }
    func download(_ d: WKDownload, decideDestinationUsing r: URLResponse, suggestedFilename ad: String, completionHandler: @escaping (URL?) -> Void) {
        let klasor = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask)[0]
        var hedef = klasor.appendingPathComponent(ad); var i = 2
        while FileManager.default.fileExists(atPath: hedef.path) {
            let u = (ad as NSString).pathExtension, k = (ad as NSString).deletingPathExtension
            hedef = klasor.appendingPathComponent(u.isEmpty ? "\(k) \(i)" : "\(k) \(i).\(u)"); i += 1
        }
        completionHandler(hedef)
    }
    func downloadDidFinish(_ d: WKDownload) { if let u = d.progress.fileURL { NSWorkspace.shared.activateFileViewerSelecting([u]) } }
    // window.open: adres = varsayılan tarayıcı; boş 360 genişlikli pencere = panodaki mini pano (openMini) → menü paneli; başka boş pencere
    // = PDF'e aktar: görünmez pencerede açılır, pano içeriği yazıp print() deyince PDF İndirilenler'e kaydedilir ve Önizleme'de açılır
    func webView(_ w: WKWebView, createWebViewWith c: WKWebViewConfiguration, for a: WKNavigationAction, windowFeatures f: WKWindowFeatures) -> WKWebView? {
        if let u = a.request.url, u.scheme == "http" || u.scheme == "https" { NSWorkspace.shared.open(u); return nil }
        if f.width?.intValue == 360 { mini(); return nil }
        let pp = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 800, height: 1000), styleMask: [.titled], backing: .buffered, defer: false); pp.isReleasedWhenClosed = false
        let pw = WKWebView(frame: pp.contentView!.bounds, configuration: c); pw.uiDelegate = self; pp.contentView = pw
        pdfler.append((pw, pp)); return pw
    }
    func webViewDidClose(_ w: WKWebView) { pdfBirak(w) }
    func pdfBirak(_ w: WKWebView) { pdfler.removeAll { $0.0 === w } }
    // window.print(): WebKit'in macOS yazdırma çağrısı (genel API'de karşılığı yok; Safari ve diğer WKWebView uygulamaları da bunu kullanır)
    @objc(_webView:printFrame:) func yazdirCagri(_ w: WKWebView, _ f: WKFrameInfo) { pdfYaz(w) }
    @objc(_webView:printFrame:pdfFirstPageSize:completionHandler:) func yazdirCagri2(_ w: WKWebView, _ f: WKFrameInfo, _ b: CGSize, _ bitti: @escaping () -> Void) { pdfYaz(w); bitti() }
    func pdfYaz(_ w: WKWebView) {
        guard let pp = pdfler.first(where: { $0.0 === w })?.1 else { print("PENCERE: yazdırma pano penceresinde istendi — yok sayıldı"); return }
        let ad = (w.title ?? "").replacingOccurrences(of: "/", with: "-").trimmingCharacters(in: .whitespaces)
        let klasor = FileManager.default.urls(for: .downloadsDirectory, in: .userDomainMask)[0]
        var hedef = klasor.appendingPathComponent((ad.isEmpty ? "Suflor" : ad) + ".pdf"); var i = 2
        while FileManager.default.fileExists(atPath: hedef.path) { hedef = klasor.appendingPathComponent("\(ad.isEmpty ? "Suflor" : ad) \(i).pdf"); i += 1 }
        let pi = NSPrintInfo(dictionary: [.jobSavingURL: hedef]); pi.jobDisposition = .save
        pi.topMargin = 36; pi.bottomMargin = 36; pi.leftMargin = 36; pi.rightMargin = 36; pi.horizontalPagination = .fit; pi.verticalPagination = .automatic
        let op = w.printOperation(with: pi); op.showsPrintPanel = false; op.showsProgressPanel = false; op.view?.frame = w.bounds
        op.runModal(for: pp, delegate: self, didRun: #selector(pdfBitti(_:basarili:bilgi:)), contextInfo: Unmanaged.passRetained(hedef as NSURL).toOpaque())
    }
    @objc func pdfBitti(_ op: NSPrintOperation, basarili: Bool, bilgi: UnsafeMutableRawPointer?) {
        guard let b = bilgi else { return }; let hedef = Unmanaged<NSURL>.fromOpaque(b).takeRetainedValue() as URL
        if basarili && FileManager.default.fileExists(atPath: hedef.path) { print("PENCERE: PDF → \(hedef.lastPathComponent)"); NSWorkspace.shared.open(hedef) }
        else { print("PENCERE: PDF yazılamadı") }
        if let w = op.view as? WKWebView ?? pdfler.last?.0 { pdfBirak(w) }
    }
    @available(macOS 12.0, *)
    func webView(_ w: WKWebView, requestMediaCapturePermissionFor o: WKSecurityOrigin, initiatedByFrame f: WKFrameInfo, type t: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(yerelKoken(o) && t == .microphone ? .grant : .deny)
    }
    func webView(_ w: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = m; a.addButton(withTitle: T("Tamam")); a.addButton(withTitle: T("Vazgeç"))
        a.beginSheetModal(for: pencere) { completionHandler($0 == .alertFirstButtonReturn) }
    }
    func webView(_ w: WKWebView, runJavaScriptAlertPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = NSAlert(); a.messageText = m; a.beginSheetModal(for: pencere) { _ in completionHandler() }
    }
    func webView(_ w: WKWebView, runOpenPanelWith p: WKOpenPanelParameters, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        let o = NSOpenPanel(); o.allowsMultipleSelection = p.allowsMultipleSelection; o.canChooseDirectories = p.allowsDirectories
        o.beginSheetModal(for: pencere) { completionHandler($0 == .OK ? o.urls : nil) }
    }
}

// Teşhis: `--panel-dene <png>` → yalnız menü paneli (mini pano + büyüt düğmesi); yüklenince görüntüsü dosyaya
if arg("--panel-dene") != nil {
    final class PDene: NSObject, NSApplicationDelegate {
        let u = Uygulama()
        func applicationDidFinishLaunching(_ n: Notification) {
            u.panelKur(); u.panel.sharingType = .readOnly; u.panelYukle(); u.panel.center(); u.panel.makeKeyAndOrderFront(nil)
            DispatchQueue.main.asyncAfter(deadline: .now() + 5) { [u] in
                let ve = u.panel.contentView!
                u.web.takeSnapshot(with: nil) { sayfa, _ in
                    let im = NSImage(size: ve.bounds.size); im.lockFocus(); NSColor.windowBackgroundColor.setFill(); ve.bounds.fill(); sayfa?.draw(in: u.web.frame)
                    for d in ve.subviews where d is NSButton { if let r = d.bitmapImageRepForCachingDisplay(in: d.bounds) { d.cacheDisplay(in: d.bounds, to: r); r.draw(in: d.frame) } }
                    im.unlockFocus()
                    if let t = im.tiffRepresentation, let png = NSBitmapImageRep(data: t)?.representation(using: .png, properties: [:]) { let yol = arg("--panel-dene")!; try? png.write(to: URL(fileURLWithPath: yol)); print("görüntü:", yol) }
                    exit(0)
                }
            }
        }
    }
    let d = PDene(); NSApplication.shared.delegate = d; NSApplication.shared.setActivationPolicy(.accessory); NSApplication.shared.run()
}
final class AyarPencere: NSObject, NSWindowDelegate, WKScriptMessageHandler, WKNavigationDelegate, NSToolbarDelegate, WKUIDelegate {
    let pencere: NSWindow; let web: WKWebView; let yardimKipi: Bool
    // v0.109.0: Mac Ayarlar penceresi gibi üstte simgeli sekmeler (sıra panodaki AYG gruplarıyla aynı); seçilen grup sayfada gösterilir, başlık grubun adı
    // Tek gezinme: araç çubuğu (sayfadaki #ayt başlık listesi bu pencerede gizli). Sıra ve adlar pano.html'deki AYH ile birebir aynı; ayGrup(i) AYH sırasını alır.
    static let GRUPLAR = [("Genel", "gearshape"), ("Görünüm", "paintbrush"), ("Toplantı", "person.2"), ("Ses ve konuşma", "speaker.wave.2"), ("Asistan ve kişilik", "mic"),
                          ("Takvim ve e-posta", "calendar"), ("Kayıt ve ekip", "folder"), ("Bilgi kaynakları", "globe"), ("Gizlilik", "hand.raised"), ("Gelişmiş", "slider.horizontal.3")]
    // 9 Kasım (kullanıcı: "tek başlık satırı, tüm ikonlar görünsün"): araç çubuğunda kısa ad — on simge » taşmasız sığar; tam ad ipucunda ve pencere başlığında
    static let KISA = ["Ses ve konuşma": "Ses", "Asistan ve kişilik": "Asistan", "Takvim ve e-posta": "Takvim", "Kayıt ve ekip": "Kayıt", "Bilgi kaynakları": "Kaynaklar"]
    static func kisa(_ ad: String) -> String { T(KISA[ad] ?? ad) }
    static let EN: CGFloat = 640, ILK_EN: CGFloat = 720  // ölçüldü (9 Kasım, macOS 27): on kısa etiketli simge (.preference) 600 px'ten itibaren taşmasız, uzun adlarla 820'de bile 9/10; en dar boy 640
    func kimlik(_ i: Int) -> NSToolbarItem.Identifier { .init("g\(i)") }
    var seciliGrup = 0
    func toolbarDefaultItemIdentifiers(_ t: NSToolbar) -> [NSToolbarItem.Identifier] { AyarPencere.GRUPLAR.indices.map(kimlik) }
    func toolbarAllowedItemIdentifiers(_ t: NSToolbar) -> [NSToolbarItem.Identifier] { toolbarDefaultItemIdentifiers(t) }
    func toolbarSelectableItemIdentifiers(_ t: NSToolbar) -> [NSToolbarItem.Identifier] { toolbarDefaultItemIdentifiers(t) }
    func toolbar(_ t: NSToolbar, itemForItemIdentifier id: NSToolbarItem.Identifier, willBeInsertedIntoToolbar f: Bool) -> NSToolbarItem? {
        guard let i = Int(id.rawValue.dropFirst()), i < AyarPencere.GRUPLAR.count else { return nil }
        let (ad, simge) = AyarPencere.GRUPLAR[i], o = NSToolbarItem(itemIdentifier: id)
        o.label = AyarPencere.kisa(ad); o.toolTip = T(ad); o.image = NSImage(systemSymbolName: simge, accessibilityDescription: T(ad)); o.target = self; o.action = #selector(sekme(_:)); return o
    }
    @objc func sekme(_ o: NSToolbarItem) { if let i = Int(o.itemIdentifier.rawValue.dropFirst()) { grupSec(i, sayfaya: true) } }
    func grupSec(_ i: Int, sayfaya: Bool) {
        guard i >= 0, i < AyarPencere.GRUPLAR.count else { return }
        pencere.toolbar?.selectedItemIdentifier = kimlik(i); pencere.title = T(AyarPencere.GRUPLAR[i].0); seciliGrup = i
        if sayfaya { web.evaluateJavaScript("typeof ayGrup==='function'&&ayGrup(\(i))") }
    }
    init(yardim: Bool = false) {  // yardim: aynı pencere Yardım için (sekmesiz, ?gorunum=yardim)
        yardimKipi = yardim
        pencere = NSWindow(contentRect: NSRect(x: 0, y: 0, width: yardim ? 640 : AyarPencere.ILK_EN, height: yardim ? 720 : 600), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        pencere.title = T(yardim ? "Suflor.me Yardımı" : "Ayarlar"); pencere.minSize = NSSize(width: yardim ? 460 : AyarPencere.EN, height: 380); pencere.isReleasedWhenClosed = false; pencere.tabbingMode = .disallowed
        let c = WKWebViewConfiguration(); c.websiteDataStore = .default()
        c.userContentController.addUserScript(WKUserScript(source: "document.documentElement.classList.add('mac')", injectionTime: .atDocumentStart, forMainFrameOnly: true))
        c.userContentController.addUserScript(WKUserScript(source: "try{webkit.messageHandlers.suflor.postMessage({dil:document.documentElement.lang})}catch(e){}", injectionTime: .atDocumentEnd, forMainFrameOnly: true))
        web = WKWebView(frame: pencere.contentView!.bounds, configuration: c); web.autoresizingMask = [.width, .height]
        super.init()
        c.userContentController.add(self, name: "suflor"); web.navigationDelegate = self; web.uiDelegate = self; pencere.delegate = self; pencere.contentView = web
        if !yardim {
            let t = NSToolbar(identifier: "SuflorAyar"); t.delegate = self; t.displayMode = .iconAndLabel; t.allowsUserCustomization = false
            pencere.toolbar = t; pencere.toolbarStyle = .preference; grupSec(0, sayfaya: false)
        }
        pencere.center(); pencere.setFrameAutosaveName(yardim ? "SuflorYardim" : "SuflorAyar")
        if !yardim, pencere.frame.width < AyarPencere.EN { var f = pencere.frame; f.size.width = AyarPencere.EN; pencere.setFrame(f, display: false) }  // eski kayıtlı dar boy (640) simgeleri taşırırdı
        NotificationCenter.default.addObserver(forName: .init("SuflorDil"), object: nil, queue: .main) { [weak self] _ in  // sekmeler ve başlık yeni dille
            guard let self = self else { return }
            if self.yardimKipi { self.pencere.title = T("Suflor.me Yardımı"); return }
            for o in self.pencere.toolbar?.items ?? [] { if let i = Int(o.itemIdentifier.rawValue.dropFirst()), i < AyarPencere.GRUPLAR.count { o.label = AyarPencere.kisa(AyarPencere.GRUPLAR[i].0); o.toolTip = T(AyarPencere.GRUPLAR[i].0) } }
            self.pencere.title = T(AyarPencere.GRUPLAR[self.seciliGrup].0)
        }
    }
    func goster(_ bolum: String) {
        let k = anahtar().addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? "", b = bolum.addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? ""
        if !pencere.isVisible || !bolum.isEmpty, let u = URL(string: "\(KOK)/?gorunum=\(yardimKipi ? "yardim" : "ayarlar")&k=\(k)" + (b.isEmpty ? "" : "&ayar=\(b)")) { web.load(URLRequest(url: u)) }
        // politika değişimi bir döngü turu sonra işler; etkinleştirme ve öne getirme o zaman, yoksa pencere gri (etkin olmayan) kalır
        NSApp.setActivationPolicy(.regular)
        DispatchQueue.main.async { [pencere] in
            if pencere.isMiniaturized { pencere.deminiaturize(nil) }
            NSApp.activate(ignoringOtherApps: true); pencere.makeKeyAndOrderFront(nil); pencere.orderFrontRegardless()
        }
    }
    // "Varsayılanlara dön" onayı (v0.110.0): yanıtlayıcı olmadan WebKit confirm()'u sessizce "hayır" sayar
    func webView(_ w: WKWebView, runJavaScriptConfirmPanelWithMessage m: String, initiatedByFrame f: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = NSAlert(); a.messageText = m; a.addButton(withTitle: T("Evet")); a.addButton(withTitle: T("Vazgeç"))
        a.beginSheetModal(for: pencere) { completionHandler($0 == .alertFirstButtonReturn) }
    }
    func userContentController(_ u: WKUserContentController, didReceive m: WKScriptMessage) {
        guard let d = m.body as? [String: Any] else { return }
        if d["kapat"] != nil { pencere.performClose(nil) }
        if let g = d["grup"] as? Int { grupSec(g, sayfaya: false) }
        if let tm = d["tema"] as? String { temaAyarla(tm) }  // Ayarlar penceresinde tema değişti
        if let dl = d["dil"] as? String { dilAyarla(dl) }  // sayfa bir ayara doğrudan açıldı (ör. Gemini satırı): sekme ona göre
    }
    func webView(_ w: WKWebView, decidePolicyFor a: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        if let u = a.request.url, a.navigationType == .linkActivated, !(u.host == "127.0.0.1" && u.port == PORT) { NSWorkspace.shared.open(u); decisionHandler(.cancel); return }
        decisionHandler(.allow)
    }
    func windowWillClose(_ n: Notification) { politikaYenile() }  // başka pencere açıksa .regular kalır
    func windowDidBecomeKey(_ n: Notification) { if NSApp.activationPolicy() != .regular { NSApp.setActivationPolicy(.regular) } }
}
// Görünür bir Suflor penceresi (Pano, Ayarlar, Yardım) açık kaldıkça uygulama .regular (öne gelebilir, düğmeler etkin); son pencere kapanınca menü çubuğuna döner.
func politikaYenile() {
    DispatchQueue.main.async {
        let acik = NSApp.windows.contains { $0.isVisible && $0.styleMask.contains(.titled) && !($0 is NSPanel) }
        let hedef: NSApplication.ActivationPolicy = acik ? .regular : .accessory
        if NSApp.activationPolicy() != hedef { NSApp.setActivationPolicy(hedef) }
    }
}
func goruntuAl(_ p: PanoPencere, _ yol: String) {  // çerçeve (araç çubuğu) + sayfa tek PNG (pencere paylaşımda görünmediği için ekran görüntüsü yerine)
    guard let cerceve = p.pencere.contentView?.superview else { return }
    p.web.takeSnapshot(with: nil) { sayfa, _ in
        guard let rep = cerceve.bitmapImageRepForCachingDisplay(in: cerceve.bounds) else { return }
        cerceve.cacheDisplay(in: cerceve.bounds, to: rep)
        let im = NSImage(size: cerceve.bounds.size); im.addRepresentation(rep); im.lockFocus(); sayfa?.draw(in: p.web.convert(p.web.bounds, to: cerceve)); im.unlockFocus()
        if let t = im.tiffRepresentation, let png = NSBitmapImageRep(data: t)?.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: yol)); print("görüntü:", yol) }
    }
}
// Teşhis: `--pencere-dene [sn]` → yalnız pano penceresi (menü simgesi, kısayol, masaüstü yok); yüklenince mikrofonu dener ve sonucu yazar
if args.contains("--pencere-dene") {
    final class Dene: NSObject, NSApplicationDelegate {
        var p: PanoPencere?
        func applicationDidFinishLaunching(_ n: Notification) {
            let p = PanoPencere { print("mini pano istendi") }; self.p = p
            p.web.configuration.userContentController.addUserScript(WKUserScript(source: "window.__h=[];addEventListener('error',e=>__h.push(e.message+' @'+e.lineno));addEventListener('unhandledrejection',e=>__h.push('söz: '+e.reason))", injectionTime: .atDocumentStart, forMainFrameOnly: true))
            p.yuklendi = { [weak p] in
                print("yüklendi:", p?.web.url?.path ?? "?")
                // --goruntu <png> [--js <kod>] [--bekle <sn>]: yalnız görüntü (mikrofon ve düğme denemesi yok); --js görüntüden önce sayfada çalışır
                if let yol = arg("--goruntu") {
                    DispatchQueue.main.asyncAfter(deadline: .now() + (Double(arg("--bekle") ?? "") ?? 4)) {
                        p?.web.evaluateJavaScript(arg("--js") ?? "0") { v, e in if let e = e { print("js hata:", e.localizedDescription) } else if let v = v { print("js:", v) } }
                        DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) {
                            guard let p = p else { return }
                            if args.contains("--yardim-pen") {  // Yardım penceresi görüntüsü
                                p.yardim(); DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
                                    p.yardimPen?.web.takeSnapshot(with: nil) { im, _ in if let t = im?.tiffRepresentation, let png = NSBitmapImageRep(data: t)?.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: yol)); print("görüntü:", yol) } }
                                }
                            } else if args.contains("--ayar-pen") {  // Ayarlar penceresi: aç, yüklenince sayfa görüntüsü
                                p.ayarPenceresi(""); DispatchQueue.main.asyncAfter(deadline: .now() + 2) { if let g = arg("--ayar-grup").flatMap({ Int($0) }) { p.ayarPen?.grupSec(g, sayfaya: true) } }
                                DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
                                    if let ap = p.ayarPen, let cerceve = ap.pencere.contentView?.superview { ap.web.takeSnapshot(with: nil) { sayfa, _ in
                                        guard let rep = cerceve.bitmapImageRepForCachingDisplay(in: cerceve.bounds) else { return }
                                        cerceve.cacheDisplay(in: cerceve.bounds, to: rep); let im = NSImage(size: cerceve.bounds.size); im.addRepresentation(rep); im.lockFocus(); sayfa?.draw(in: ap.web.convert(ap.web.bounds, to: cerceve)); im.unlockFocus()
                                        if let t = im.tiffRepresentation, let png = NSBitmapImageRep(data: t)?.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: yol)); print("görüntü:", yol) } } }
                                }
                            } else { goruntuAl(p, yol) }
                        }
                    }
                    return
                }
                DispatchQueue.main.asyncAfter(deadline: .now() + 4) {  // pano ilk yoklamasını yapsın
                    p?.web.evaluateJavaScript("[document.title,document.body.innerText.length,document.querySelectorAll('button').length,JSON.stringify(__h)].join(' · ')") { v, _ in print("sayfa:", v ?? "?") }
                    p?.ayarlar(); DispatchQueue.main.asyncAfter(deadline: .now() + 1) {  // araç çubuğu/menü → sayfadaki düğme: Ayarlar, sonra Geri bildirim açılıyor mu
                        p?.web.evaluateJavaScript("const a=document.getElementById('ayd').open;document.getElementById('ayd').close();a") { v, _ in print("ayarlar açıldı:", v ?? "?") }
                        p?.geriBildirim(); DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
                            p?.web.evaluateJavaScript("const g=document.getElementById('gbd').open;document.getElementById('gbd').close();g") { v, _ in print("geri bildirim açıldı:", v ?? "?") }
                            // PDF'e aktar yolu: boş pencere + document.write + print() (panonun akYap'ı gibi) → İndirilenler/Suflor deneme PDF.pdf
                            if args.contains("--pdf-dene") { p?.web.evaluateJavaScript("(()=>{const w=window.open('','_blank');if(!w)return 'pencere yok';w.document.write('<!doctype html><title>Suflor deneme PDF</title><h1>Deneme</h1><p>'+'Satır. '.repeat(3000)+'</p>');w.document.close();setTimeout(()=>w.print(),300);return 'yazıldı'})()") { v, e in print("pdf:", v ?? e?.localizedDescription ?? "?") } }
                        }
                    }
                }
                p?.web.callAsyncJavaScript("try{const s=await navigator.mediaDevices.getUserMedia({audio:true});const t=s.getAudioTracks();const r='mikrofon: açıldı ('+t.length+' iz, '+(t[0]&&t[0].label)+')';t.forEach(x=>x.stop());return r}catch(e){return 'mikrofon: '+e.name+' '+e.message}", arguments: [:], in: nil, in: .page) { r in
                    switch r { case .success(let v): print(v); case .failure(let e): print("js hata:", e.localizedDescription) }
                }
            }
            if args.contains("--koyu") { NSApp.appearance = NSAppearance(named: .darkAqua) }  // denemede koyu görünüm
            if let b = arg("--boy")?.split(separator: "x").compactMap({ Double($0) }), b.count == 2 { p.pencere.setContentSize(NSSize(width: b[0], height: b[1])) }
            p.goster(); p.pencere.sharingType = .readOnly; print("pencere no:", p.pencere.windowNumber)  // denemede ekran görüntüsü alınabilsin (screencapture -l)
            if let i = args.firstIndex(of: "--pencere-dene"), i + 1 < args.count, let sn = Double(args[i + 1]) { DispatchQueue.main.asyncAfter(deadline: .now() + sn) { exit(0) } }
        }
    }
    let d = Dene(); NSApplication.shared.delegate = d; NSApplication.shared.setActivationPolicy(.accessory); NSApplication.shared.run()
}
// Kurulum: `--simge-yaz <dosya.png>` → Dock simgesi 1024 px; kurulum.py bundan paket simgesi (AppIcon.icns) yapar — simge yalnız çalışırken verilince
// pencere kapanıp uygulama Dock'tan çekilince sabitlenmiş kısayol boş kalıyordu
if let yol = arg("--simge-yaz") {
    guard let s = suflorSimge, let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1024, pixelsHigh: 1024, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true,
                                                         isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0) else { exit(1) }
    rep.size = NSSize(width: 512, height: 512)
    NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
    s.draw(in: NSRect(x: 0, y: 0, width: 512, height: 512)); NSGraphicsContext.restoreGraphicsState()
    guard let d = rep.representation(using: .png, properties: [:]) else { exit(1) }
    do { try d.write(to: URL(fileURLWithPath: yol)); exit(0) } catch { exit(1) }
}
// Teşhis: `--kart-dene [<dosya.png>] [--koyu|--acik] [--onay] [--uzun] [--tavan] [--sn <n>]` → kurgu verilerle kart katmanının üç katmanı: önemli kart (Cevap;
// --onay uzun metinli onay kartı, --uzun kayan çok uzun onay kartı) + "+2 sırada", sağ altta 3 bilgi satırı, sağ kenarda 4 okunmamışlı yan şerit.
// Süre işlemez; paylaşım .readOnly (screencapture -l <pencere no> alınabilsin), pencere numaralarını yazar; dosya verilirse birleşik görüntü (izin istemez)
if args.contains("--kart-dene") {
    final class KDene: NSObject, NSApplicationDelegate {
        var k: KartKatmani?
        func applicationDidFinishLaunching(_ n: Notification) {
            if args.contains("--koyu") { NSApp.appearance = NSAppearance(named: .darkAqua) } else if args.contains("--acik") { NSApp.appearance = NSAppearance(named: .aqua) }
            let k = KartKatmani(paylasim: .readOnly, ack: { id, s, b in print("ack:", id, s); b(true) }, eylemKarar: { id, s, b in print("eylem:", id, s); b(true) },
                                panoAc: { print("pano istendi") }, panelAc: { print("yan panel istendi") }); self.k = k; k.dondur = true; k.acik = true
            let uzunOnay = "Toplantıda konuşulanlara göre üç iş çıkardım. Birincisi: teslim planı iki hafta ileri alınacak; yeni tarihi proje takvimine işleyip ekibe kısa bir not geçeyim. "
                + "İkincisi: bütçe tablosundaki ikinci kalem finans onayı gelene kadar taslak olarak işaretlensin; tabloya bir açıklama satırı ekleyeceğim. "
                + "Üçüncüsü: tedarik tarafındaki gecikme için ayrı bir görüşme açılacak; takvimde gelecek salı öğleden sonra boş görünen bir saate taslak davet hazırlayayım, gönderimi sen yaparsın. "
                + "Bunların hepsi yalnız senin onayınla yapılır; istersen tek tek de onaylayabilirsin."
            let ilk: [String: Any] = args.contains("--uzun")
                ? ["id": "d1", "kind": "not", "onay": true, "text": Array(repeating: uzunOnay, count: 3).joined(separator: "\n\n"), "why": "Kayıt yalnız onayınla yapılır."]
                : args.contains("--onay") ? ["id": "d1", "kind": "not", "onay": true, "text": uzunOnay, "why": "Kayıt yalnız onayınla yapılır."]
                : ["id": "d1", "kind": "cevap", "text": "Teslim tarihi sözleşmede 15 Kasım olarak geçiyor; ek protokolde iki haftalık uzatma hakkı var.", "q": "Teslim tarihi ne zamandı?",
                   "why": "Kaynak: sözleşme taslağı, madde 4.2 — https://ornek.test/sozlesme", "durum": "Konu: teslim planı"]
            for c in [ilk, ["id": "d2", "kind": "soyle", "text": "Bütçe kalemlerini bir sonraki toplantıya kadar netleştirmeyi önerebilirsin."],
                      ["id": "d3", "kind": "dur", "text": "Bu rakam henüz onaylanmadı; şimdilik paylaşma."]] { k.kuyruga(c) }
            k.bilgiGoster("Ek protokol klasörde: sozlesme-ek-2.pdf", renk: KR.not)
            k.bilgiGoster("90 sn'dir kesintisiz konuşuyorsun — söz vermek iyi olabilir", renk: KR.dur)
            k.bilgiGoster(TE("12 dk kaldı", "12 min left"), renk: KR.not)
            k.seritGuncelle(4)
            if args.contains("--tavan") { k.bekleGuncelle(1, t: Date().timeIntervalSince1970 + 40) }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) {
                for (p, g, _, _) in k.paneller { print("pencere no: \(p.windowNumber) · \(type(of: g)) · \(NSStringFromRect(p.frame))") }
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 2.2) {  // nabız bitsin
                if let yol = arg("--kart-dene"), yol.hasSuffix(".png") {
                    let fr = k.paneller.map { $0.0.frame }.reduce(NSRect.null) { $0.union($1) }.insetBy(dx: -30, dy: -30)
                    // arka plan: toplantı görüntüsü yerine renkli kutular + sahte altyazı satırları (saydamlık seviyesi görülsün)
                    let arka = NSImage(size: fr.size, flipped: false) { b in
                        kRenk(0x2B2E2C).setFill(); b.fill()
                        kRenk(0x3D6FB6).setFill(); NSRect(x: b.width * 0.08, y: b.height * 0.05, width: b.width * 0.34, height: b.height * 0.55).fill()
                        kRenk(0xD98A3A).setFill(); NSRect(x: b.width * 0.55, y: b.height * 0.02, width: b.width * 0.42, height: b.height * 0.3).fill()
                        kRenk(0xF2F2F2).setFill(); NSRect(x: b.width * 0.3, y: b.height * 0.12, width: b.width * 0.4, height: b.height * 0.12).fill()
                        kRenk(0x6A8F5A).setFill(); NSRect(x: b.width * 0.86, y: b.height * 0.35, width: b.width * 0.14, height: b.height * 0.4).fill()
                        let at: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 22, weight: .semibold), .foregroundColor: NSColor.white]
                        let ak: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 22, weight: .semibold), .foregroundColor: NSColor.black]
                        var y: CGFloat = 20
                        while y < b.height { ("Deniz T: Altyazı satırı burada akıyor, toplantıda konuşulanlar bu bantta görünür — Deniz T: Altyazı satırı burada akıyor — " as NSString).draw(at: NSPoint(x: 10, y: y), withAttributes: y > b.height * 0.12 && y < b.height * 0.24 ? ak : at); y += 34 }
                        return true
                    }
                    let im = NSImage(size: fr.size); im.lockFocus()
                    arka.draw(in: NSRect(origin: .zero, size: fr.size))
                    let arkaCG = arka.cgImage(forProposedRect: nil, context: nil, hints: nil)
                    for (p, g, buz, kose) in k.paneller {
                        let kr = NSRect(x: p.frame.minX - fr.minX, y: p.frame.minY - fr.minY, width: g.bounds.width, height: g.bounds.height)
                        // buzlu camın benzeri: arka planın o bölgesi bulanık (gerçek pencerede WindowServer yapar)
                        if buz, let cg = arkaCG, let f = CIFilter(name: "CIGaussianBlur") {
                            let ci = CIImage(cgImage: cg).clampedToExtent(); f.setValue(ci, forKey: kCIInputImageKey); f.setValue(24 * CGFloat(cg.width) / fr.width, forKey: kCIInputRadiusKey)
                            let olc = CGFloat(cg.width) / fr.width
                            if let cik = f.outputImage, let bul = CIContext().createCGImage(cik, from: CGRect(x: kr.minX * olc, y: kr.minY * olc, width: kr.width * olc, height: kr.height * olc)) {
                                NSGraphicsContext.saveGraphicsState(); NSBezierPath(roundedRect: kr, xRadius: kose, yRadius: kose).addClip()
                                NSImage(cgImage: bul, size: kr.size).draw(in: kr)
                                // malzemenin kendi tülü (yaklaşık; gerçeğini WindowServer çizer): bunsuz benzetim gerçek ekrandan saydam görünür
                                g.effectiveAppearance.performAsCurrentDrawingAppearance { kDinamik(NSColor(white: 1, alpha: 0.4), NSColor(white: 0.1, alpha: 0.45)).setFill() }
                                kr.fill(using: .sourceOver); NSGraphicsContext.restoreGraphicsState()
                            }
                        }
                        g.effectiveAppearance.performAsCurrentDrawingAppearance {
                            let sc = p.backingScaleFactor
                            if let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: Int(g.bounds.width * sc), pixelsHigh: Int(g.bounds.height * sc), bitsPerSample: 8, samplesPerPixel: 4,
                                                        hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0) {  // saydam köşeler
                                r.size = g.bounds.size; g.cacheDisplay(in: g.bounds, to: r)
                                r.draw(in: kr, from: .zero, operation: .sourceOver, fraction: 1, respectFlipped: true, hints: nil)
                            }
                        }
                    }
                    im.unlockFocus()
                    if let t = im.tiffRepresentation, let png = NSBitmapImageRep(data: t)?.representation(using: .png, properties: [:]) { try? png.write(to: URL(fileURLWithPath: yol)); print("görüntü:", yol) }
                }
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + (Double(arg("--sn") ?? "") ?? 8)) { exit(0) }
        }
    }
    let d = KDene(); NSApplication.shared.delegate = d; NSApplication.shared.setActivationPolicy(.accessory); NSApplication.shared.run()
}
if args.contains("--ax-dokum") { Masaustu().dokum(); exit(0) }
if let s = arg("--ax-altyazi") { Masaustu().altyaziIzle(Double(s) ?? 120, uyg: arg("--uyg")); exit(0) }
// Ekran Kaydı izni (masaüstü kanıt görüntüsü, v0.31.0): `--ekran-izni` izni sorar ve sonucu yazar (kurulumda ya da elle bir kez)
// Teşhis: `--kanit-dene <dosya.png>` → açık Teams/Zoom penceresinin görüntüsü dosyaya (ekran kaydı izni ve ScreenCaptureKit denemesi)
if let yol = arg("--kanit-dene") {
    _ = NSApplication.shared; let m = Masaustu(); let k = MasaustuKanit(m); let uygArg = arg("--uyg")  // --uyg <bundle>: başka bir uygulamada pencere seçimini dene
    guard let app = NSWorkspace.shared.runningApplications.first(where: { a in uygArg.map { $0 == a.bundleIdentifier } ?? m.UYG.contains { $0.bundle == a.bundleIdentifier } }) else { print("toplantı uygulaması açık değil"); exit(1) }
    Task {
        for w in await k.adaylar(app.processIdentifier, arg("--baslik") ?? "") {
            if let im = await k.goruntu(w, en: 256, boy: 160) { print("aday: \(Int(w.frame.width))×\(Int(w.frame.height)) · \(w.title ?? "") · \(k.bos(im) ? "boş" : "dolu")") }
        }
        if let w = await k.pencereBul(app.processIdentifier, arg("--baslik") ?? ""), let im = await k.goruntu(w, en: Int(w.frame.width * 2), boy: Int(w.frame.height * 2)),
           let png = NSBitmapImageRep(cgImage: im).representation(using: .png, properties: [:]) {
            try? png.write(to: URL(fileURLWithPath: yol)); print("görüntü: \(im.width)×\(im.height) · \(w.title ?? "") · \(png.count / 1024) KB")
            let kc = k.kucuk(im); print("küçük ortalama: \(kc.reduce(0) { $0 + Int($1) } / kc.count)")
        } else { print("görüntü alınamadı") }
        exit(0)
    }
    NSApplication.shared.run()
}
// Teşhis: `--ekran-dene <dosya.png>` → 3 sn sonra o an bakılan pencerenin görüntüsü (sesli "ekran görüntüsü al"ın yolu) + kıyas için tüm ekran (<dosya>-tam.png)
if let yol = arg("--ekran-dene") {
    _ = NSApplication.shared; let k = MasaustuKanit(Masaustu())
    DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
        k.ekranPng { png, on in
            if let png = png, let on = on { try? png.write(to: URL(fileURLWithPath: yol)); print("pencere: \(on.ad) · \(Int(on.boy.width))×\(Int(on.boy.height)) · \(png.count / 1024) KB") }
            else { print("pencere görüntüsü alınamadı (\(on?.ad ?? "pencere yok"))") }
            Task {
                if let ic = try? await SCShareableContent.excludingDesktopWindows(false, onScreenWindowsOnly: true), let ek = ic.displays.first {
                    let c = SCStreamConfiguration(); c.width = ek.width * 2; c.height = ek.height * 2; c.showsCursor = false
                    if let im = try? await SCScreenshotManager.captureImage(contentFilter: SCContentFilter(display: ek, excludingWindows: []), configuration: c),
                       let p2 = NSBitmapImageRep(cgImage: im).representation(using: .png, properties: [:]) {
                        try? p2.write(to: URL(fileURLWithPath: yol.replacingOccurrences(of: ".png", with: "-tam.png"))); print("tüm ekran: \(im.width)×\(im.height) · \(p2.count / 1024) KB")
                    }
                }
                exit(0)
            }
        }
    }
    NSApplication.shared.setActivationPolicy(.accessory); NSApplication.shared.run()
}
// İzin durumu (v0.119.0, sormaz): kurulum taşınmadan sonra izinlerin kalıp kalmadığını bununla ölçer (open -W -n -a … --args --izin-durum)
if args.contains("--izin-durum") {
    let m: String
    switch AVCaptureDevice.authorizationStatus(for: .audio) { case .authorized: m = "var"; case .notDetermined: m = "sorulmadı"; default: m = "yok" }
    print("mikrofon=\(m) erisilebilirlik=\(AXIsProcessTrusted() ? "var" : "yok") ekran=\(CGPreflightScreenCaptureAccess() ? "var" : "yok")"); exit(0)
}
if args.contains("--ekran-izni") { print("ekran izni:", CGPreflightScreenCaptureAccess() ? "var" : (CGRequestScreenCaptureAccess() ? "verildi" : "soruldu")); exit(0) }
// v0.255.8: macOS'un açtığı kopya (oturum açılışı, Ayarlar'da "Çık ve Yeniden Aç", Launchpad) `open --stdout` almaz; çıktı /dev/null'a gider ve
// günlük kaybolur (9 Aralık: 14:38'deki yeniden başlamanın izi yoktu). Çıktı dosyaya, boruya ya da uçbirime gitmiyorsa günlüğü kendisi açar (ekleyerek).
func gunlugeBagla() -> String {
    var st = stat(); guard fstat(1, &st) == 0 else { return "bilinmiyor" }
    let tur = st.st_mode & S_IFMT
    if tur == S_IFREG { return "aktarıcı" }
    if tur == S_IFIFO || isatty(1) != 0 { return "uçbirim" }
    let lg = NSHomeDirectory() + "/Library/Logs/"
    guard freopen(lg + "suflor-menu.log", "a", stdout) != nil else { return "macOS, günlük açılamadı" }
    setvbuf(stdout, nil, _IOLBF, 0); _ = freopen(lg + "suflor-menu-hata.log", "a", stderr)
    return "macOS"
}
print("MENÜ: açıldı (pid \(getpid()), açan: \(gunlugeBagla()), \(ELLE ? "argümansız" : "aktarıcı argümanlarıyla"))")
let uyg = NSApplication.shared
let d = Uygulama()
uyg.delegate = d
uyg.setActivationPolicy(.accessory)
uyg.run()
