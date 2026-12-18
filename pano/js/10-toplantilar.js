// ---- Toplantılar sayfası (plan Aşama 3, 11 Aralık): kenar çubuğundaki "Geçmiş"in yerine. Solda toplantı listesi (tarihe göre gruplu, arama, ses/ekran/rapor
// göstergeleri), sağda toplantı: başlık + künye, yapışkan konuşma şeridi (aynı zamanda oynatıcı), özet, işler, bölümler, döküm, ekran görüntüleri, konuşma payı.
// Veri: GET /toplantilar[?q=], /toplantilar/rapor, /toplantilar/dokum, /toplantilar/zarf; ses POST /toplantilar/ses-bilet → <audio> (202 = hazırlanıyor).
// rapor.json'u olmayan toplantı (tur "eski"): bölüm yerine saat dilimleri, şerit yalnız konuşmacı yolları ve ekran imleriyle; özet eski .md'den.
// Sayfa bnCiz ile çizilmez (yoklama her 2–5 sn yeniden çizerdi): #tps'e bir kez kurulur, durumunu kendi tutar. Stil pano/toplantilar.css. Dışarıya tek ad: TOP.
// Çubuk yüksekliği gerçek ses düzeyidir (zarf: kanal başına yarım saniyelik RMS); zarf yoksa bütün çubuklar aynı boydadır, düzey uydurulmaz.
ICO.dalga='<path d="M4 10v4M8 6.5v11M12 3.5v17M16 7.5v9M20 10v4"/>'
const TOP=(()=>{
  const kok=document.getElementById('tps'),q=s=>kok.querySelector(s),qa=s=>[...kok.querySelectorAll(s)]
  const p2=n=>String(n).padStart(2,'0'),bekle=ms=>new Promise(r=>setTimeout(r,ms))
  const IK={cal:'<path d="M4.5 2.5v11l9-5.5z"/>',dur:'<path d="M3.5 2.5h3v11h-3zM9.5 2.5h3v11h-3z"/>',ara:'<circle cx="7" cy="7" r="4.5"/><path d="M10.5 10.5L14 14"/>',ray:'<rect x="2" y="3" width="12" height="10" rx="1.5"/><path d="M6 3v10"/>',
    ekran:'<rect x="2" y="3" width="12" height="8" rx="1"/><path d="M6 13.5h4"/>',is:'<rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M5.5 8.2l1.8 1.8 3.4-3.8"/>',ses:'<path d="M2.5 7v2M5.2 4.5v7M8 2.5v11M10.8 5v6M13.5 7v2"/>',
    ok:'<path d="M6 3.5L10.5 8 6 12.5"/>',geri:'<path d="M10 3.5L5.5 8l4.5 4.5"/>',kapat:'<path d="M4 4l8 8M12 4l-8 8"/>',yukari:'<path d="M4.5 9.5L8 6l3.5 3.5"/>',asagi:'<path d="M4.5 6.5L8 10l3.5-3.5"/>',
    izle:'<circle cx="8" cy="8" r="5.5"/><circle cx="8" cy="8" r="1.6" fill="currentColor" stroke="none"/><path d="M8 1v2M8 13v2M1 8h2M13 8h2"/>',belge:'<path d="M4 2.5h5.5L12 5v8.5H4zM9.5 2.5V5H12"/>'}
  const ik=(ad,dolu)=>`<svg class="tpIk${dolu?' dolu':''}" viewBox="0 0 16 16" aria-hidden=true>${IK[ad]}</svg>`
  const UCGEN='<svg class=tpUc viewBox="0 0 8 9" aria-hidden=true><path d="M0 0l8 4.5L0 9z"/></svg>'
  const azMi=matchMedia('(prefers-reduced-motion: reduce)')
  const kaydir=(el,blok)=>{if(el)el.scrollIntoView({behavior:azMi.matches?'auto':'smooth',block:blok||'start'})}
  const sonIdx=(dizi,t,al)=>{let a=0,b=dizi.length-1,r=-1;while(a<=b){const m=(a+b)>>1;if(al(dizi[m])<=t){r=m;a=m+1}else b=m-1}return r}
  // Türkçe duyarlı katlama: İ/I/ı/i doğru eşlenir, şapka ve noktalar aramayı engellemez; uzunluk bire bir korunur (vurgu yerleri kaymasın)
  const KAT={'ç':'c','ğ':'g','ı':'i','ö':'o','ş':'s','ü':'u','â':'a','î':'i','û':'u','“':'"','”':'"','’':"'"}
  const katla=s=>{let o='';for(const c of String(s)){const k=c==='İ'?'i':c==='I'?'ı':c.toLowerCase(),y=KAT[k]||k;o+=y.length===c.length?y:(y[0]||' ').padEnd(c.length,' ')}return o}
  const loc=()=>L('tr-TR')
  const tarihOf=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(String(s||''));return m?new Date(+m[1],+m[2]-1,+m[3]):new Date(NaN)}
  const sureTxt=sn=>{const dk=Math.max(1,Math.round((sn||0)/60));return dk>=60?L('{s} sa {d} dk',{s:Math.floor(dk/60),d:dk%60}):L('{n} dk',{n:dk})}
  const PLATFORM={teams:'Microsoft Teams',meet:'Google Meet',zoom:'Zoom'},PLATFORM_KISA={teams:'Teams',meet:'Meet',zoom:'Zoom'}

  let acik=false,kuruldu=false,liste=null,listeT=0,D=null,acZ=0,araZ=0,araT=0,araSonuc=null,rayQ=''
  let ses=null,t=0,simdiSatir=-2,simdiBolum=-2,simdiEkranI=-2,sonElle=0,suruklu=false,izleAcik=true,hizI=0,yolN=0,yolMob=null,yolZarf=null
  let sorgu='',isabet=[],isabetI=-1,icAraT=0,isikI=-1,isikOnce=null,sekilSecili={}
  const HIZ=[1,1.25,1.5,2]

  // ================= iskelet =================
  function kur(){if(kuruldu)return;kuruldu=true
    kok.innerHTML=`<div class=tp id=tpKap><div class=tpRay role=navigation aria-label="${L('Toplantı listesi')}"><div class=tpRayBas><h1>${L('Toplantılar')}</h1><span class="tpSay tpMono" id=tpSay></span></div>`
      +`<label class=tpRayAra>${ik('ara')}<span class=tpGizli>${L('Toplantılarda ara')}</span><input type=search id=tpQ placeholder="${L('Toplantılarda ara')}" autocomplete=off spellcheck=false><button type=button class=tpDugme id=tpQx hidden aria-label="${L('Aramayı temizle')}">${ik('kapat')}</button></label>`
      +`<div class=tpListe id=tpListe></div><div class=tpRayAlt><button type=button class=tpMetinDugme data-tp=cikti>${L('Araştırmalar ve çıktılar')}</button><button type=button class=tpMetinDugme data-tp=sozluk id=tpSzG hidden>${L('Sözlük onayı')}<span class=tpMono></span></button></div></div>`
      +`<div class=tpAna id=tpAna tabindex=-1><div id=tpGor></div></div></div>`
      +`<div class=tpIsik id=tpIsik role=dialog aria-modal=true aria-label="${L('Ekran görüntüsü')}"><div class=tpIsikUst><span class=tpMono id=tpIsikNo></span><span id=tpIsikBolum></span><span class=tpBosluk></span><span class=tpIpu><kbd>←</kbd> <kbd>→</kbd> ${L('gezin')} · <kbd>Esc</kbd> ${L('kapat')}</span><button type=button class=tpDugme id=tpIsikKapat aria-label="${L('Kapat')}">${ik('kapat')}</button></div>`
      +`<div class=tpIsikOrta><button type=button class=tpDugme id=tpIsikGeri aria-label="${L('Önceki ekran')}">${ik('geri')}</button><div class=tpRes><img id=tpIsikImg alt=""></div><button type=button class=tpDugme id=tpIsikIleri aria-label="${L('Sonraki ekran')}">${ik('ok')}</button></div>`
      +`<div class=tpIsikAlt><p id=tpIsikAcik></p><button type=button id=tpIsikDinle></button></div></div><audio id=tpSes preload=metadata></audio>`
    ses=q('#tpSes')
    try{if(localStorage.getItem('tpRay')==='0')q('#tpKap').classList.add('rayKapali')}catch(e){}
    ses.addEventListener('play',()=>{kok.classList.add('caliyor');sonElle=0;requestAnimationFrame(dongu)})
    ses.addEventListener('pause',()=>{kok.classList.remove('caliyor');guncelle()})
    ses.addEventListener('seeked',()=>guncelle());ses.addEventListener('timeupdate',()=>{if(ses.paused)guncelle()})
    ses.addEventListener('ended',()=>kok.classList.remove('caliyor'))
    ses.addEventListener('error',sesHata)
    ;['wheel','touchmove'].forEach(o=>q('#tpAna').addEventListener(o,()=>{sonElle=performance.now()},{passive:true}))
    q('#tpQ').addEventListener('input',()=>{clearTimeout(araT);araT=setTimeout(rayAra,250)})
    q('#tpQ').addEventListener('keydown',ev=>{if(ev.key==='Enter'){ev.preventDefault();clearTimeout(araT);rayAra()}else if(ev.key==='Escape'&&ev.target.value){ev.stopPropagation();ev.target.value='';rayAra()}})
    q('#tpQx').onclick=()=>{q('#tpQ').value='';rayAra();q('#tpQ').focus()}
    kok.addEventListener('click',tik);kok.addEventListener('input',ev=>{if(ev.target.id==='tpIcQ'){clearTimeout(icAraT);const v=ev.target.value;icAraT=setTimeout(()=>ara(v),140)}})
    kok.addEventListener('keydown',ev=>{if(ev.target.id==='tpIcQ'&&ev.key==='Enter'){ev.preventDefault();clearTimeout(icAraT);if(katla(ev.target.value.trim())!==sorgu)ara(ev.target.value);isabeteGit(isabetI+(ev.shiftKey?-1:1))}
      if(ev.target.id==='tpCizimKap'&&D){if(ev.keyCode===36){git_(0,false);ev.preventDefault()}if(ev.key==='End'){git_(D.SURE-5,false);ev.preventDefault()}}})
    q('#tpIsikKapat').onclick=isikKapat;q('#tpIsikImg').onclick=isikKapat;q('#tpIsikGeri').onclick=()=>isikAc(isikI-1);q('#tpIsikIleri').onclick=()=>isikAc(isikI+1)
    q('#tpIsikDinle').onclick=ev=>{const s=+ev.currentTarget.dataset.s;isikKapat();git_(s,true)}
    q('#tpIsik').addEventListener('click',ev=>{if(ev.target.classList.contains('tpRes')||ev.target.id==='tpIsik')isikKapat()})
    document.addEventListener('keydown',tus)
    new ResizeObserver(()=>{if(acik&&D){yolCiz();bantOlc();guncelle()}}).observe(q('#tpAna'))}
  const dar=()=>kok.clientWidth<860  // tek bölme: liste ya da toplantı (toplantilar.css'teki kapsayıcı sorgusuyla aynı eşik)
  const mob=()=>q('#tpAna').clientWidth<720

  // ================= liste =================
  function grupOf(d,bugun){const f=Math.round((bugun-d)/864e5),hg=(bugun.getDay()+6)%7
    if(f<=0)return L('Bugün');if(f===1)return L('Dün');if(f<=hg)return L('Bu hafta');if(f<=hg+7)return L('Geçen hafta')
    return d.toLocaleDateString(loc(),{month:'long',...(d.getFullYear()!==bugun.getFullYear()?{year:'numeric'}:{})})}
  const gosterge=x=>(x.ses?`<span class=tpIt title="${L('Ses kaydı var')}">${ik('ses')}</span>`:'')+(x.ekran?`<span class=tpIt title="${esc(L('{n} ekran görüntüsü',{n:x.ekran}))}">${ik('ekran')}${x.ekran}</span>`:'')
    +(x.rapor?(x.is_sayisi?`<span class=tpIt title="${esc(L('Rapor var · {n} iş',{n:x.is_sayisi}))}">${ik('is')}${x.is_sayisi}</span>`:`<span class=tpIt title="${L('Rapor var')}">${ik('belge')}</span>`):'')
  function listeSatir(x,gr,d){const kisa=gr===L('Bugün')||gr===L('Dün')?'':d.toLocaleDateString(loc(),{weekday:'short'})+' '+d.getDate()+' · '
    return`<button type=button class="tpOge${x.satir?'':' sessiz'}" data-tp=ac data-id="${esc(x.id)}"${D&&D.id===x.id?' aria-current=true':''}><span class="tpSa tpMono">${esc(String(x.bas||'').slice(11,16))}</span><span class=tpAd>${esc(x.ad||x.baslik||'')}</span>`
      +`<span class=tpAlt><span>${esc(kisa)}${x.satir?esc(sureTxt(x.sure_sn)):L('döküm boş')}${x.platform?' · '+PLATFORM_KISA[x.platform]:''}</span><span class=tpItler>${gosterge(x)}</span></span></button>`}
  function listeCiz(){const el=q('#tpListe');if(!liste){el.innerHTML=`<p class=tpListeBos>${L('Yükleniyor…')}</p>`;return}
    q('#tpSay').textContent=liste.length||''
    if(rayQ){araCiz();return}
    if(!liste.length){el.innerHTML=`<p class=tpListeBos>${L('Henüz toplantı dökümü yok.')}</p>`;return}
    const bugun=new Date();bugun.setHours(0,0,0,0);let h='',g=null
    for(const x of liste){const d=tarihOf(x.bas),gr=grupOf(d,bugun)
      if(gr!==g){g=gr;h+=`<div class="tpGrup tpKunye"><span>${esc(gr)}</span>${gr===L('Bugün')?`<span class=tpGrupEk>${esc(d.toLocaleDateString(loc(),{day:'numeric',month:'long'}))}</span>`:''}</div>`}
      h+=listeSatir(x,gr,d)}
    el.innerHTML=h}
  async function listeYukle(zorla){if(liste&&!zorla&&Date.now()-listeT<60000)return
    try{const r=await j('/toplantilar');liste=r.toplantilar||[];listeT=Date.now()}catch(e){if(!liste)liste=[]}
    listeCiz()}
  // arama: toplantı adları (bu sayfada) + bütün dökümlerde ve özetlerde satırlar (aktarıcı; Türkçe ek için kök eşleşmesi)
  async function rayAra(){const v=q('#tpQ').value.trim(),z=++araZ;rayQ=v;q('#tpQx').hidden=!v
    if(!v){araSonuc=null;listeCiz();return}
    let r={};try{r=await j('/toplantilar?q='+encodeURIComponent(v))}catch(e){}
    if(z!==araZ)return;araSonuc=r;araCiz()}
  function araCiz(){const el=q('#tpListe'),r=araSonuc||{},k=katla(rayQ),adlar=(liste||[]).filter(x=>katla(x.ad||x.baslik||'').includes(k)).slice(0,8),s=r.sonuclar||[];let h=''
    if(adlar.length){const bugun=new Date();bugun.setHours(0,0,0,0);h+=`<div class="tpGrup tpKunye"><span>${L('Toplantılar')}</span></div>`+adlar.map(x=>{const d=tarihOf(x.bas);return listeSatir(x,d.toLocaleDateString(loc(),{day:'numeric',month:'short'}),d)}).join('')}
    if(s.length){h+=`<div class="tpGrup tpKunye"><span>${esc(L('{n} sonuç · {t} toplantıda',{n:r.toplam,t:r.toplanti_sayisi}))}</span></div>`+(r.tam?'':`<p class=tpListeNot>${L('Hepsini içeren satır yok; en yakınlar.')}</p>`);let son=null
      for(const x of s){if(x.id!==son){son=x.id;const d=tarihOf(x.at);h+=`<div class=tpSonucBas><b>${esc(x.baslik)}</b><span>${esc(d.toLocaleDateString(loc(),{day:'numeric',month:'short',...(d.getFullYear()!==new Date().getFullYear()?{year:'numeric'}:{})}))}</span></div>`}
        h+=`<button type=button class=tpSonuc data-tp=sonuc data-id="${esc(x.id)}" data-satir="${x.ozet?'':x.satir}"${x.ozet?' data-ozet=1':''}><span class="tpSa tpMono">${x.ozet?'':esc(String(x.saat).slice(0,5))}</span><span class=tpSonucM><small>${esc(x.ozet?L('Özet'):x.kim)}</small>${(x.parcalar||[]).map(p=>p[1]?'<mark>'+esc(p[0])+'</mark>':esc(p[0])).join('')}</span></button>`}
      if(r.toplam>s.length)h+=`<p class=tpListeNot>${esc(L('İlk {n} sonuç gösteriliyor; aramayı daralt.',{n:s.length}))}</p>`}
    el.innerHTML=h||`<p class=tpListeBos>${araSonuc?L('Sonuç yok. Türkçe harfler olmadan da yazabilirsin.'):L('Aranıyor…')}</p>`;el.scrollTop=0}

  // ================= toplantıyı aç =================
  const benMi=(kim,ad)=>{const a=katla(kim).trim(),b=katla(ad||'').trim();return!!a&&(a==='ben'||a==='me'||(!!b&&(a===b||a.split(/\s+/)[0]===b.split(/\s+/)[0])))}
  async function ac(id,o){o=o||{};kur();const z=++acZ;sesBirak();SZO.birak()
    const x=(liste||[]).find(l=>l.id===id);qa('.tpOge').forEach(e=>{if(e.dataset.id===id)e.setAttribute('aria-current','true');else e.removeAttribute('aria-current')})
    q('#tpKap').classList.add('detay');D=null
    q('#tpGor').innerHTML=`<div class="tpBas tpIc"><div class=tpBasUst>${rayDug()}<div class=tpKun></div></div><h1>${esc(x?(x.ad||x.baslik):'')}</h1></div><div class="tpIc tpYuk"><p class=tpBosAlt>${L('Yükleniyor…')}</p></div>`
    q('#tpAna').scrollTop=0
    let r={},dk={};try{[r,dk]=await Promise.all([j('/toplantilar/rapor?id='+encodeURIComponent(id)),j('/toplantilar/dokum?id='+encodeURIComponent(id))])}catch(e){}
    if(z!==acZ)return
    if(!r.ok||!dk.ok){q('#tpGor').innerHTML=`<div class="tpBas tpIc"><div class=tpBasUst>${rayDug()}<div class=tpKun></div></div><h1>${esc(x?(x.ad||x.baslik):'')}</h1></div><div class="tpIc tpOku">${bosPorte()}<p class=tpBosMetin>${L('Bu toplantı açılamadı.')}</p><p class=tpBosAlt>${esc(r.err||dk.err||L('Aktarıcıya ulaşılamadı.'))}</p></div>`;return}
    veriKur(id,r,dk);gorCiz()
    qa('.tpOge').forEach(e=>{if(e.dataset.id===id)e.setAttribute('aria-current','true')})
    if(o.satir!=null&&o.satir!==''){const s=D.satir.find(y=>y.i>=+o.satir);if(s){sonElle=performance.now();git_(s.sn+.02,false);satiraGit(s.i,true)}}
    else if(o.ozet)kaydir(q('#tpOzet'))
    if(r.ses_durum==='hazir')sesHazirla()
    if(r.ses_durum)zarfYukle(id)}
  function veriKur(id,r,dk){const rapor=r.tur==='rapor',bas=new Date(String(r.bas||'').replace(' ','T')),T0=isNaN(bas)?0:bas.getHours()*3600+bas.getMinutes()*60+bas.getSeconds()
    const ham=(dk.satirlar||[]).map((x,i)=>({i,sn:typeof x.sn==='number'?Math.max(0,x.sn):null,kim:x.kim||'',metin:x.metin||'',isaret:x.isaret||'',sistem:!!x.sistem,saat:x.saat})).filter(x=>x.sn!==null&&!(x.sistem&&GURULTU.test(x.kim))).sort((a,b)=>a.sn-b.sn||a.i-b.i)
    // satır süresi: bir sonraki satıra kadar, ama sözcük sayısından tahmini aşmaz (uzun sessizlik konuşma sayılmasın)
    ham.forEach((x,n)=>{const tah=Math.min(45,Math.max(1.5,x.metin.split(/\s+/).length*.42)),ara_=n+1<ham.length?ham[n+1].sn-x.sn:0;x.sure=ara_>0?Math.min(ara_,tah):tah})
    const SURE=Math.max(30,r.sure_sn||0,ham.length?ham[ham.length-1].sn+ham[ham.length-1].sure:0)
    // konuşmacılar: konuşma payına göre sıralı; kullanıcı mürekkep rengi, ötekiler k-1…k-5, sonrası "Diğer" yolunda
    const benAd=(last&&last.ad)||'',pay=r.konusma_payi||[],tam={};(r.katilimcilar||[]).forEach(k=>{tam[k.ad]=k.tam&&k.tam!==k.ad?k.tam:''})
    const adlar=[...new Set([...pay.map(p=>p.kim),...ham.filter(x=>!x.sistem).map(x=>x.kim)])].filter(Boolean),K=[],KI={};let renk=0
    for(const ad of adlar){const ben=benMi(ad,benAd),belirsiz=/^(karşı taraf|diğer|bilinmeyen|other|unknown)/i.test(ad)
      KI[ad]=K.length;K.push({ad,tam:tam[ad]||'',ben,renk:ben?'var(--k-ben)':belirsiz||renk>=5?'var(--k-diger)':`color-mix(in oklab,var(--k-${++renk}) 62%,var(--metin-3))`})}
    const yol=K.map((k,i)=>i).slice(0,5),diger=K.length>5  // şeritte en çok 5 ad yolu; fazlası tek "Diğer" yolunda
    K.forEach((k,i)=>{k.yol=i<5?i:5})
    ham.forEach(x=>{x.k=x.sistem?-1:(KI[x.kim]??-1)})
    // bölümler: raporda Claude'un bölümleri; eski toplantıda saat dilimleri (5/10/15 dk, saat başına hizalı)
    let B=[]
    if(rapor&&(r.bolumler||[]).length)B=r.bolumler.map((b,i)=>({s:i?Math.max(0,b.sn||0):0,t:Math.max(0,b.sn||0),e:b.bit_sn||SURE,baslik:b.baslik,metin:b.metin||'',dk:b.dk}))
    else{const adim=(SURE<=1200?5:SURE<=5400?10:15)*60;let s=0,sonraki=Math.ceil((T0+1)/adim)*adim-T0
      while(s<SURE){const e=Math.min(SURE,sonraki);if(e-s<adim*.34&&B.length&&e>=SURE){B[B.length-1].e=e;break}B.push({s,t:s,e,yapay:true});s=e;sonraki+=adim}
      if(B.length>1&&B[0].e-B[0].s<adim*.34){B[1].s=B[1].t=0;B.shift()}}
    B.forEach((b,i)=>{if(i+1<B.length)b.e=B[i+1].s})
    const bolumOf=s=>Math.max(0,sonIdx(B,s,b=>b.s))
    const ekran=(r.ekranlar||[]).filter(e=>e.dosya).map(e=>({n:e.n,dosya:e.dosya,a:e.aciklama||'',s:typeof e.sn==='number'?Math.max(0,Math.min(SURE,e.sn)):0})).sort((a,b)=>a.s-b.s||a.n-b.n)
    ekran.forEach((e,i)=>{e.i=i;e.b=bolumOf(e.s)});ham.forEach(x=>{x.b=bolumOf(x.sn)})
    const isler=(r.isler||[]).map(x=>({...x,ben:!!x.ben||(!rapor&&benMi(x.kim||'',benAd)),s:typeof x.sn==='number'?Math.max(0,x.sn):null})).map(x=>({...x,b:x.s!==null?bolumOf(x.s):null}))  // eski toplantıda özetin "Toplantı çıktısı"ndan
    const sorular=(rapor?r.sorular||[]:[]).map(x=>({...x,s:typeof x.sn==='number'?Math.max(0,x.sn):null})).map(x=>({...x,b:x.s!==null?bolumOf(x.s):null}))
    if(yapayBos(B,ham,ekran))B=B.filter((b,i)=>ham.some(x=>x.b===i)||ekran.some(e=>e.b===i)).map(b=>b)
    if(B.some(b=>b.yapay)){const yeni=s=>Math.max(0,sonIdx(B,s,b=>b.s));ekran.forEach(e=>{e.b=yeni(e.s)});ham.forEach(x=>{x.b=yeni(x.sn)})}
    D={id,r,rapor,T0,SURE,satir:ham,K,KI,yolSay:yol.length+(diger?1:0),diger,B,ekran,isler,sorular,kesildi:!!dk.kesildi,sesVar:!!r.ses_durum,ofset:(r.ses&&typeof r.ses.ofset_sn==='number')?r.ses.ofset_sn:0,
      sesSure:(r.ses&&r.ses.sure_sn)||0,sesUrl:null,sesBek:false,sesHataT:0,bekleyen:null,zarf:null,dokumAcik:{}}
    t=0;simdiSatir=simdiBolum=simdiEkranI=-2;sorgu='';isabet=[];isabetI=-1;sekilSecili={};yolN=0;hizI=0;if(ses)ses.playbackRate=1}
  const GURULTU=/^(SUNULAN EKRAN|SHARED SCREEN|KART\b|CARD\b)|KANIT|EVIDENCE/  // ekran paylaşımı, kanıt ve kart satırları: ekranlar görüntü olarak zaten sayfada
  const yapayBos=(B,ham,ekran)=>B.some((b,i)=>b.yapay&&!ham.some(x=>x.b===i)&&!ekran.some(e=>e.b===i))
  const saat=(s,sn)=>{const x=Math.floor(((D.T0+s)%86400+86400)%86400);return p2(Math.floor(x/3600))+':'+p2(Math.floor(x%3600/60))+(sn?':'+p2(x%60):'')}
  const gecen=s=>{s=Math.max(0,Math.floor(s));return(s>=3600?Math.floor(s/3600)+':':'')+p2(Math.floor(s%3600/60))+':'+p2(s%60)}
  const yuzde=s=>(Math.max(0,Math.min(1,s/D.SURE))*100).toFixed(3)+'%'
  const kRenk=k=>k>=0&&D.K[k]?D.K[k].renk:'var(--k-diger)'
  const kAd=k=>k>=0&&D.K[k]?D.K[k].ad:''
  const eYol=(e,kucuk)=>'/'+String(e.dosya).split('/').map(encodeURIComponent).join('/')+kq()+(kucuk?'&kucuk=1':'')
  const an=(s,sn)=>s===null||s===undefined?'':`<button type=button class="tpAn tpMono" data-tp=an data-s="${s}" title="${D.sesVar?L('Bu anı dinle'):L('Dökümde bu ana git')}">${D.sesVar?UCGEN:''}${saat(s,sn)}</button>`
  const vurgula=metin=>{if(!sorgu)return esc(metin);const k=katla(metin);let o='',i=0,n;while((n=k.indexOf(sorgu,i))>=0){o+=esc(metin.slice(i,n))+'<mark>'+esc(metin.slice(n,n+sorgu.length))+'</mark>';i=n+sorgu.length}return o+esc(metin.slice(i))}
  const bolumOf=s=>Math.max(0,sonIdx(D.B,s,b=>b.s)),ekranOf=s=>sonIdx(D.ekran,s,e=>e.s),satirOf=s=>sonIdx(D.satir,s,r=>r.sn)
  const rayDug=()=>`<button type=button class="tpDugme tpRayAc" data-tp=ray aria-label="${L('Toplantı listesini aç ya da kapat')}" title="${L('Toplantı listesi')}">${ik('ray')}${ik('geri')}<span>${L('Toplantılar')}</span></button>`  // dar ekranda "‹ Toplantılar" (listeye dön)
  const bosPorte=()=>'<div class=tpBosPorte aria-hidden=true><i></i><i></i><i></i><i></i><i></i></div>'
  const KISAYOL=()=>`<span><kbd>${L('Boşluk')}</kbd> ${L('oynat, duraklat')}</span><span><kbd>J</kbd> ${L('15 sn geri')}</span><span><kbd>L</kbd> ${L('15 sn ileri')}</span><span><kbd>←</kbd> <kbd>→</kbd> ${L('ekranlar')}</span><span><kbd>/</kbd> ${L('bu toplantıda ara')}</span><span><kbd>⌘K</kbd> ${L('tüm toplantılarda ara')}</span><span><kbd>Esc</kbd> ${L('kapat')}</span>`

  // ================= görünüm =================
  function gorCiz(){const r=D.r,d=tarihOf(r.bas),bit=D.T0+D.SURE,kun=[]
    if(!isNaN(d))kun.push(`<span>${esc(d.toLocaleDateString(loc(),{day:'numeric',month:'long',year:'numeric'})+', '+d.toLocaleDateString(loc(),{weekday:'long'}))}</span>`)
    kun.push(`<span class=tpMono>${saat(0)}–${saat(D.SURE)}</span>`,`<span>${esc(sureTxt(D.SURE))}</span>`);if(r.platform)kun.push(`<span class=tpGen>${PLATFORM[r.platform]||esc(r.platform)}</span>`)
    if(r.proje&&r.proje.ad)kun.push(`<span class=tpGen>${esc(L('Proje: {ad}',{ad:r.proje.ad}))}</span>`)
    const kisi=D.K.slice(0,8).map(k=>`<span><i class=tpNokta style="--k:${k.renk}"></i><b>${esc(k.ad)}</b>${k.tam?` <span class=tpTam>${esc(k.tam)}</span>`:''}</span>`).join('')+(D.K.length>8?`<span>${esc(L('+{n} kişi',{n:D.K.length-8}))}</span>`:'')
    const sesli=D.sesVar
    q('#tpGor').innerHTML=`<div class="tpBas tpIc"><div class=tpBasUst>${rayDug()}<div class=tpKun>${kun.join('')}</div></div><h1>${esc(r.baslik||'')}</h1><div class=tpKisiler>${kisi}</div>${D.rapor&&r.kart?`<div class=tpRp id=tpRp>${rpSatir()}</div>`:''}</div>`
      +`<div role=region class="tpBant tpIc${sesli?'':' sessiz'}${D.rapor&&!D.B[0].yapay?'':' bolumsuz'}" id=tpBant aria-label="${L('Konuşma şeridi ve oynatıcı')}"><div class=tpTasima>`
      +`<div class=tpOynatYer>${sesli?`<button type=button class=tpOynat id=tpOynat data-tp=oynat aria-label="${L('Oynat ya da duraklat (Boşluk)')}">${ik('cal',1)}${ik('dur',1)}</button>`:''}</div>`
      +`<div class=tpZaman><b class=tpMono id=tpZSaat></b><span class=tpMono id=tpZGecen></span></div><div class=tpAltyazi id=tpAltyazi></div><div class=tpArac>`
      +`<button type=button class=tpSimdiEkran id=tpSimdiEkran data-tp=simdi hidden><img alt="" id=tpSimdiImg><span>${L('Şu an ekranda')}<br><b class=tpMono id=tpSimdiNo></b></span></button>`
      +`<label class=tpIcAra id=tpIcAra>${ik('ara')}<span class=tpGizli>${L('Bu toplantıda ara')}</span><input type=search id=tpIcQ placeholder="${L('Bu toplantıda ara')}" autocomplete=off spellcheck=false><span class="tpAraSay tpMono" id=tpAraSay></span><span class=tpGez><button type=button class=tpDugme data-tp=arageri aria-label="${L('Önceki sonuç')}">${ik('yukari')}</button><button type=button class=tpDugme data-tp=araileri aria-label="${L('Sonraki sonuç')}">${ik('asagi')}</button></span></label>`
      +(sesli?`<button type=button class=tpIzle id=tpIzle data-tp=izle aria-pressed=${izleAcik} title="${L('Çalarken sayfa o anki satırı izler')}">${ik('izle')}<span>${L('İzle')}</span></button><button type=button class="tpHiz tpMono" id=tpHiz data-tp=hiz aria-label="${L('Oynatma hızı')}">1×</button>`:'')
      +`</div></div><div class=tpMobAlt id=tpMobAlt></div><div class=tpSerit id=tpSerit><div class=tpYol id=tpYol aria-hidden=true></div><div class=tpBolumAd id=tpBolumAd></div><div class=tpIsaret id=tpIsaret></div>`
      +`<div class=tpCizimKap id=tpCizimKap role=slider tabindex=0 aria-label="${L('Toplantıda konum')}" aria-valuemin=0 aria-valuemax=${Math.round(D.SURE)} aria-valuenow=0><svg class=tpCizim id=tpCizim preserveAspectRatio=none aria-hidden=true></svg><div class=tpIlerleme id=tpIlerleme></div><div id=tpVurular></div></div>`
      +`<div class="tpEksen tpMono" id=tpEksen></div><div class=tpIz id=tpIz></div><div class=tpImlec id=tpImlec></div><div class=tpIpucu id=tpIpucu></div></div></div><div class="tpOku tpIc" id=tpOku></div>`
    const ck=q('#tpCizimKap')
    ck.addEventListener('pointerdown',ev=>{if(ev.button)return;suruklu=true;ck.setPointerCapture(ev.pointerId);t=konumS(ev);guncelle();ev.preventDefault()})
    ck.addEventListener('pointermove',ev=>{if(suruklu){t=konumS(ev);guncelle()}if(ev.pointerType!=='touch')ipucuGoster(ev)})
    ck.addEventListener('pointerup',ev=>{if(!suruklu)return;const s=konumS(ev);suruklu=false;sonElle=performance.now();git_(s,true);if(!D.sesVar)aniGoster(s)})
    ck.addEventListener('pointercancel',()=>{suruklu=false;guncelle()});ck.addEventListener('pointerleave',()=>q('#tpSerit').classList.remove('uzerinde'))
    seritCiz();okuCiz();yolCiz();bantOlc();guncelle(true)}
  const bantOlc=()=>{const b=q('#tpBant');if(b)kok.style.setProperty('--tp-bant',Math.round(b.getBoundingClientRect().height)+'px')}
  const bantH=()=>{const b=q('#tpBant');return b?b.getBoundingClientRect().height:0}

  // ---- şerit: bölüm adları, ekran (kare) ve iş (baklava) imleri, eksen
  function seritCiz(){const ilk=k=>k.ad.split(/\s+/)[0],yollar=D.K.slice(0,5).map(k=>`<div style="--k:${k.renk}" title="${esc(k.ad)}"><i></i><span>${esc(D.K.slice(0,5).filter(o=>ilk(o)===ilk(k)).length>1?k.ad:ilk(k))}</span></div>`).join('')+(D.diger?`<div style="--k:var(--k-diger)"><i></i><span>${L('Diğer')}</span></div>`:'')
    q('#tpYol').innerHTML=(D.ekran.length||D.isler.length?`<div class=tpAcik>${D.ekran.length?`<i class=e></i>${L('ekran')}`:''}${D.isler.length?`<i class=d></i>${L('iş')}`:''}</div>`:'')+yollar
    q('#tpBolumAd').innerHTML=D.B[0].yapay?'':D.B.map((b,i)=>`<button type=button data-tp=bolum data-b="${i}" class="${b.s/D.SURE>.5?'sag':''}" style="left:${yuzde(b.s)};width:${yuzde(b.e-b.s)}" aria-label="${esc(L('Bölüm {n}: {ad}, {saat}',{n:i+1,ad:b.baslik,saat:saat(b.t)}))}"><b class=tpMono>${i+1}</b><span class=ad>${esc(b.baslik)}</span><span class=tam aria-hidden=true><b class=tpMono>${i+1}</b>${esc(b.baslik)}</span></button>`).join('')
    q('#tpIsaret').innerHTML=D.ekran.map(e=>`<button type=button class=ek tabindex=-1 data-tp=ekim data-e="${e.i}" style="left:${yuzde(e.s)}" aria-label="${esc(L('Ekran {n}, {saat}',{n:e.n,saat:saat(e.s)}))}"></button>`).join('')
      +D.isler.filter(x=>x.s!==null).map(x=>`<button type=button class=is tabindex=-1 data-tp=an data-s="${x.s}" style="left:${yuzde(x.s)}" aria-label="${esc(L('İş: {kim}, {saat}',{kim:x.kim||'',saat:saat(x.s)}))}"></button>`).join('')}
  // eksen: saat başına hizalı çentikler; aralık süreye ve genişliğe göre (etiketler üst üste binmez, uçlara yakın çentik atlanır)
  function eksenCiz(w){const en=Math.max(2,Math.floor(w/84)),adim=[60,120,300,600,900,1800,3600,7200].find(a=>D.SURE/a<=en)||14400,bos=58/w*D.SURE;let ek=`<span style="left:0">${saat(0)}</span>`
    for(let s=Math.ceil((D.T0+1)/adim)*adim-D.T0;s<D.SURE-bos;s+=adim)if(s>bos)ek+=`<span style="left:${yuzde(s)}">${saat(s+.5)}</span>`
    q('#tpEksen').innerHTML=ek+`<span style="left:100%">${saat(D.SURE)}</span>`}
  // konuşmacı yolları: her yol o kişinin konuştuğu anlarda çubuk çizer; susulan an boş kalır. Zarf varsa çubuk o kanalın (kullanıcı / karşı taraf) düzeyi kadar
  // yüksektir, yoksa bütün çubuklar aynı boydadır. Çubuk aralığı 3 piksel; genişlik değişince yeniden hesaplanır.
  function yolCiz(zorla){const ck=q('#tpCizimKap');if(!ck||!D)return;const w=ck.clientWidth;if(!w)return
    const m=mob(),n=Math.max(60,Math.round(w/3));if(!zorla&&n===yolN&&m===yolMob&&yolZarf===D.zarf)return;yolN=n;yolMob=m;yolZarf=D.zarf;eksenCiz(w)
    const S=D.SURE,YS=D.yolSay||1,YH=m?10:12,CH=YS*YH,ad=S/n,bw=ad*2/3,sv=q('#tpCizim');sv.setAttribute('viewBox',`0 0 ${S} ${CH}`);ck.style.height=(CH+1)+'px'
    const pay=Array.from({length:YS},()=>new Float32Array(n))
    for(const r of D.satir){if(r.k<0)continue;const y=D.K[r.k].yol,a=r.sn,b=Math.min(S,r.sn+r.sure);for(let i=Math.floor(a/ad);i<=Math.min(n-1,Math.floor(b/ad));i++)pay[y][i]+=Math.max(0,Math.min(b,(i+1)*ad)-Math.max(a,i*ad))}
    const z=D.zarf,za=z?z.adim_sn:0,duzey=(v,i)=>{if(!v||!v.length)return null;const a=Math.max(0,Math.floor((i*ad+D.ofset)/za)),b=Math.min(v.length,Math.max(a+1,Math.floor(((i+1)*ad+D.ofset)/za)));if(a>=v.length)return 0;let en=0;for(let k=a;k<b;k++)if(v[k]>en)en=v[k];return en/99}
    let h='';for(let y=0;y<YS;y++){const c=y*YH+YH/2;h+=`<line class=ray-c x1=0 x2="${S}" y1="${c}" y2="${c}"/>`}
    if(!D.B[0].yapay)D.B.forEach((b,i)=>{if(i)h+=`<line class=bol-c x1="${b.s}" x2="${b.s}" y1=0 y2="${CH}" stroke-dasharray="2 3"/>`})
    const esik=Math.min(.45,ad*.2),enb=YH-2
    for(let y=0;y<YS;y++){const c=y*YH+YH/2,kisi=y<5?D.K[y]:null,v=z?(kisi&&kisi.ben?z.ben:z.karsi):null;let d=''
      for(let i=0;i<n;i++){if(pay[y][i]<esik)continue;const dz=duzey(v,i),yuk=dz===null?Math.min(enb,5):3+Math.pow(Math.max(0,Math.min(1,(dz-.12)/.68)),1.3)*(enb-3);d+=`M${(i*ad).toFixed(2)} ${(c-yuk/2).toFixed(1)}h${bw.toFixed(2)}v${yuk.toFixed(1)}h-${bw.toFixed(2)}z`}
      h+=`<path${y<5&&D.K[y].ben?' class=ben':''} fill="${y<5?D.K[y].renk:'var(--k-diger)'}" d="${d}"/>`}
    sv.innerHTML=h
    // bölüm adı: yer varsa kısa ad da görünür (sığmazsa üç noktayla kesilir); çok darsa yalnız numara, üzerine gelince tam ad
    qa('#tpBolumAd button').forEach(b=>{const gen=b.getBoundingClientRect().width;b.classList.toggle('dar',gen<58);b.classList.toggle('kesik',gen>=58&&b.querySelector('.ad').scrollWidth>b.querySelector('.ad').clientWidth+1)})}
  async function zarfYukle(id){for(let i=0;i<30;i++){let z={};try{z=await j('/toplantilar/zarf?id='+encodeURIComponent(id))}catch(e){}
      if(!D||D.id!==id)return;if(z.ok){D.zarf=z;yolCiz();return}if(!z.hazirlaniyor)return;await bekle(2000)}}

  // ---- okuma sütunu
  const turHtml=ls=>{let h='',son=null,ac_=false,bas=0
    for(const r of ls){const yeni=son===null||r.k!==son.k||r.sistem||son.sistem||r.sn-(son.sn+son.sure)>6||r.sn-bas>75
      if(yeni){if(ac_)h+='</p></div>';bas=r.sn;h+=`<div class="tpTur${r.sistem?' sis':''}">${an(r.sn,1)}<p><span class=tpKisi style="--k:${r.sistem?'var(--metin-3)':kRenk(r.k)}">${esc(r.sistem?r.kim:kAd(r.k)||r.kim)}</span>`;ac_=true}
      h+=`<span class=tpS data-tp=satir data-i="${r.i}">${vurgula(r.metin)}</span>${r.isaret?` <span class=tpIm>${esc(r.isaret)}</span>`:''} `;son=r}
    return h+(ac_?'</p></div>':'')}
  const sekilHtml=(i,ek)=>ek.length?`<figure class=tpSekil data-b="${i}"><button type=button class=tpBuyut data-tp=buyut aria-label="${L('Ekranı büyüt')}"><img loading=lazy decoding=async alt=""></button><figcaption></figcaption>`
    +(ek.length>1?`<div class=tpFilm>${ek.map(e=>`<button type=button data-tp=film data-e="${e.i}" aria-pressed=false title="${esc(L('Ekran {n}, {saat}',{n:e.n,saat:saat(e.s)}))}"><img loading=lazy decoding=async src="${eYol(e,1)}" alt="${esc(L('Ekran {n}',{n:e.n}))}"></button>`).join('')}</div>`:'')+'</figure>':''
  const isTarih=x=>{const bugun=new Date(),bs=bugun.getFullYear()+'-'+p2(bugun.getMonth()+1)+'-'+p2(bugun.getDate());if(x.tarih===bs)return`<span class=tpEtk>${L('bugün')}</span>`
    const m=x.tarih_metin||(x.tarih?goreliTarih(x.tarih):'');return m?`<span class="tpEtk solgun">${esc(m)}</span>`:''}
  const gonderim=x=>{const g=x.gonderim||{};if(!g.durum||['yok','bekliyor'].includes(g.durum))return'';return`<span class="tpEtk solgun">${esc(g.durum==='acildi'?(g.hedef==='takvim'?L('Takvim sayfası açıldı'):L('Taslak açıldı')):g.durum==='hata'?L('Açılamadı'):g.hedef==='animsatici'?L('Anımsatıcılar’da'):g.hedef==='takvim'?L('Takvimde'):L('Gönderildi'))}</span>`}
  const isAn=x=>x.s===null?'<span></span>':x.saat_dogru===false?`<span class="tpAn tpMono solgun" title="${L('Bu saat dökümde doğrulanamadı')}">${saat(x.s)}</span>`:an(x.s)
  const isRenk=x=>x.ben?'var(--k-ben)':(D.KI[x.kim]!==undefined?kRenk(D.KI[x.kim]):'var(--metin)')
  // 12 Aralık: Toplantı çıktısı (kararlar, işler, açık kalanlar) — rapor ve eski toplantıda aynı blok. Kırmızı yalnız bugün ya da son 14 günde geciken işte
  const bugunS=()=>{const b=new Date();return b.getFullYear()+'-'+p2(b.getMonth()+1)+'-'+p2(b.getDate())}
  const trhEtk=x=>{const t=/^\d{4}-\d{2}-\d{2}$/.test(x.tarih||'')?x.tarih:'',bs=bugunS(),m=x.tarih_metin||(t?goreliTarih(t):'')
    if(!t&&!m)return`<span class="tpTrh yok">${L('tarihsiz')}</span>`
    if(t===bs)return`<span class="tpTrh dikkat" title="${esc(m)}">${L('bugün')}</span>`
    const gec=t&&t<bs?Math.round((tarihOf(bs)-tarihOf(t))/864e5):0
    return gec>0&&gec<=14?`<span class="tpTrh dikkat" title="${esc(m)}">${esc(L('{t} · gecikti',{t:m}))}</span>`:`<span class="tpTrh${gec?' gecmis':''}">${esc(m)}</span>`}
  const sahipAnah=x=>katla(x.kim||'').trim()||'\uffff'
  const sahibeGore=ls=>{const s={};ls.forEach((x,i)=>{const k=sahipAnah(x);if(!(k in s))s[k]=[x.ben?0:1,i]});return ls.map((x,i)=>({x,i})).sort((a,b)=>{const p=s[sahipAnah(a.x)],r_=s[sahipAnah(b.x)];return p[0]-r_[0]||p[1]-r_[1]||a.i-b.i})}
  function ciktiHtml(onec){const r=D.r,ka=(r.kararlar||[]).map(x=>({...x,s:typeof x.sn==='number'?Math.max(0,x.sn):null})),ac=r.acik_kalanlar||[],isl=D.isler
    if(!ka.length&&!isl.length&&!ac.length)return''
    const say=(ad,n)=>`<div class="tpOluk tpKunye">${ad} <span class="tpMono tpSayi">${n}</span></div>`,yan=()=>{const h=onec?`<div class=tpK3>${onec}</div>`:'';onec='';return h}
    const ozet=[ka.length?L('{n} karar',{n:ka.length}):'',isl.length?L('{n} iş',{n:isl.length}):'',ac.length?L('{n} açık kalan',{n:ac.length}):''].filter(Boolean).join(' · ')
    let h=`<section class=tpCikti id=tpCikti aria-label="${L('Toplantı çıktısı')}"><div class="tpIzgara tpCiktiBas"><div class="tpK23"><h2>${L('Toplantı çıktısı')}</h2><span class="tpKunye">${esc(ozet)}</span><span id=tpPrOz>${prOzet()}</span></div></div>`
    if(ka.length)h+=`<div class="tpIzgara tpCiktiSatir">${say(L('Kararlar'),ka.length)}<div class=tpK2><ol class="tpCiktiL tpKararL">`
      +ka.map((x,i)=>`<li><span class="tpNo tpMono">${i+1}</span><div><p class=tpCm>${esc(x.metin)}${prSec('kararlar',i,x)}</p>${x.kim||x.s!==null?`<p class=tpCAlt>${x.kim?`<span>${esc(x.kim)}</span>`:''}${x.s!==null?an(x.s):''}</p>`:''}</div></li>`).join('')+`</ol></div>${yan()}</div>`
    if(isl.length){let onceki=null;const bugunN=isl.filter(x=>x.tarih===bugunS()).length
      h+=`<div class="tpIzgara tpCiktiSatir tpIslerSatir">${say(L('İşler'),isl.length)}<div class=tpK2><ol class=tpIsler>`
        +sahibeGore(isl).map(({x,i})=>{const k=sahipAnah(x),ayni=k===onceki;onceki=k
          return`<li class="${ayni?'ayni':''}${x.ben?' ben':''}"><span class=tpKim style="color:${isRenk(x)}" title="${esc(x.kim||'')}">${x.ben?L('Ben'):esc(x.kim||'—')}</span><span class=tpNe>${esc(x.metin)}${prSec('isler',i,x)}${gonderim(x)}${hzDug(i)}</span>${trhEtk(x)}${isAn(x)}</li>`}).join('')
        +`</ol><p class=tpIslerAlt>${bugunN?esc(L('{n} işin tarihi bugün.',{n:bugunN}))+' ':''}${isl.some(x=>x.s!==null)?(D.sesVar?L('Saate tıkla, o an çalar.'):L('Saate tıkla, döküm o ana gider.')):''}</p></div>${yan()}</div>`}
    if(ac.length)h+=`<div class="tpIzgara tpCiktiSatir">${say(L('Açık kalanlar'),ac.length)}<div class=tpK2><ul class="tpCiktiL tpAcikL">`
      +ac.map((x,i)=>`<li><i class=tpHalka aria-hidden=true></i><div><p class=tpCm>${esc(x.metin)}${prSec('acik_kalanlar',i,x)}</p>${x.kim?`<p class=tpCAlt><span>${esc(x.kim)}</span></p>`:''}</div></li>`).join('')+`</ul></div>${yan()}</div>`
    if(r.oneri)h+=`<div class="tpIzgara tpCiktiSatir"><div class="tpOluk tpKunye">${L('Öneri')}</div><p class="tpK2 tpOneri">${esc(r.oneri)}</p></div>`
    return h+'</section>'}
  function payHtml(){const pay=(D.r.konusma_payi||[]).filter(p=>p.oran>0);if(!pay.length)return''
    const rk=p=>D.KI[p.kim]!==undefined?kRenk(D.KI[p.kim]):'var(--k-diger)'
    return`<div class="tpOluk tpKunye">${L('Konuşma payı')}</div><div class=tpK2><div class=tpPayYazi>${pay.map(p=>`<span><i class=tpNokta style="--k:${rk(p)}"></i>${esc(p.kim)}<b class=tpMono>%${String(Math.round(p.oran)).replace('.',',')}</b></span>`).join('')}</div><div class=tpPayCubuk>${pay.map(p=>`<i style="flex:${p.oran};--k:${rk(p)}"></i>`).join('')}</div><p class=tpDipnot>${L('Pay, döküm satırlarının süresinden hesaplanır.')}</p></div>`}
  // 12 Aralık (plan Aşama 4): projeye gönderim satırı (başlığın altında) ve hızlı iş düğmesi (iş satırının altında); tıklama 08-son-toplanti.js rpBagla (data-rp)
  function rpSatir(){const k=D.r.kart;if(!k)return'';if(k.gizli)return`<p class=tpBosAlt>${esc(L('Gizli toplantı: rapor projeye gönderilmez, taslak açılmaz.'))}</p>`
    const ps=k.projeler||[],pr=k.proje&&k.proje.ad||'',ds=k.disa||{},gon=ds.durum==='gonderildi'
    if(!ps.length)return`<p class=tpBosAlt>${esc(L('Raporu bir projeye göndermek için önce proje ekle: Ayarlar → Kayıt ve ekip → Rapor projeleri.'))} <button type=button class=bag data-rp=ayar>${esc(L('Ayarlara git'))}</button></p>`
    return`<select class=rpSec data-rp=proje data-id="${esc(k.id)}" aria-label="${esc(L('Proje'))}"><option value=""${pr?'':' selected'}>${esc(L('Proje seç…'))}</option>${ps.map(p=>`<option${p===pr?' selected':''}>${esc(p)}</option>`).join('')}</select>`
      +`<button type=button class="${rpB(gon?'iki':'ana')}" data-rp=gonder data-id="${esc(k.id)}"${pr?'':' disabled'}>${esc(gon?L('Yeniden gönder'):L('Projeye gönder'))}</button>`
      +(gon?`<span class=rpGon>${ic('check')}${esc(rpGonMetin(ds,pr))}</span>`:'')
      +`<button type=button class="${rpB('sade')}" data-rp=takip data-id="${esc(k.id)}">${(k.takip||{}).durum==='acildi'?ic('check'):''}${esc(L('Takip e-postası taslağı'))}</button>`}
  // S353 (16 Aralık): madde başına proje — ayarda en az iki proje varsa her maddede küçük seçici (ana projedeki madde satırın üstüne gelince görünür, başka projedeki hep
  // görünür, nötr çizgili etiket); seçim POST /toplantilar/islem {islem: madde} ile rapora yazılır. Başlıkta dağılım: yalnız başka projede madde varsa.
  // "Projelerim dışı" (proje_dis): seçicinin son seçeneği (değer '__dis__'); madde hiçbir projeye gitmez, burada soluk nötr etiketle kalır. Ayarda tek proje varken de seçici var.
  function prVar(){const k=D&&D.rapor&&D.r.kart;return!!(k&&!k.gizli&&(k.projeler||[]).length>=1)}
  function prSec(g,i,x){if(!prVar())return'';const k=D.r.kart,ps=k.projeler,ana=k.proje&&k.proje.ad||'',dis=x.proje_dis===true,pj=dis?'':x.proje||ana,fark=!dis&&!!(x.proje&&x.proje!==ana)
    return` <select class="tpPr${fark?' fark':''}${dis?' dis':''}" data-rp=madde data-id="${esc(k.id)}" data-g="${g}" data-i="${i}" aria-label="${esc(L('Bu maddenin projesi'))}" title="${esc(dis?L('Projelerim dışı: hiçbir projeye gitmez'):fark?L('Bu madde {p} projesine gider; ana rapor: {a}',{p:pj,a:ana||L('seçilmedi')}):L('Ana projede'))}">`
      +`${dis||pj&&ps.includes(pj)?'':`<option value="" selected>${esc(L('Proje yok'))}</option>`}${ps.map(p=>`<option${p===pj?' selected':''}>${esc(p)}</option>`).join('')}<option value="__dis__"${dis?' selected':''}>${esc(L('Projelerim dışı'))}</option></select>`}
  function prOzet(){const m=prVar()&&D.r.kart.maddeler;if(!m||!(m.diger||m.dis))return''
    return`<span class=tpPrOz>${esc(rpMdSatir(m))}</span><span class="tpKunye tpPrIp">${esc(L('Maddenin projesini değiştirmek için etiketine tıkla.'))}</span>`}
  function hzDug(i){const k=D.r.kart,x=k&&!k.gizli&&(k.hizli||[]).find(h=>h.i===i);return x?`<span class=tpIsHz data-i="${i}">${rpHizli(k.id,x,false,true)}</span>`:''}
  async function tazele(id){if(!D||D.id!==id)return;let r={};try{r=await j('/toplantilar/rapor?id='+encodeURIComponent(id))}catch(e){return}
    if(!r.ok||!D||D.id!==id)return;D.r.kart=r.kart;D.r.proje=r.proje;D.r.disa=r.disa;(r.isler||[]).forEach((x,i)=>{if(D.isler[i]){D.isler[i].gonderim=x.gonderim;D.isler[i].proje=x.proje;D.isler[i].proje_kaynak=x.proje_kaynak;D.isler[i].proje_dis=x.proje_dis}})
    ;['kararlar','acik_kalanlar'].forEach(g=>(r[g]||[]).forEach((x,i)=>{const y=(D.r[g]||[])[i];if(y){y.proje=x.proje;y.proje_kaynak=x.proje_kaynak;y.proje_dis=x.proje_dis}}))
    qa('select.tpPr').forEach(e=>{const g=e.dataset.g,i=+e.dataset.i,x=g==='isler'?D.isler[i]:(D.r[g]||[])[i];if(x)e.outerHTML=prSec(g,i,x).trim()});const oz=q('#tpPrOz');if(oz)oz.innerHTML=prOzet()
    const b=q('#tpRp');if(b)b.innerHTML=rpSatir();qa('.tpIsHz').forEach(e=>{const x=(r.kart.hizli||[]).find(h=>h.i===+e.dataset.i);if(x)e.innerHTML=rpHizli(id,x,false,true)})}
  function okuCiz(){const r=D.r;let h=''
    if(D.rapor){const oz=r.ozet||{},md=oz.maddeler||[]
      if(oz.cumle)h+=`<div class="tpIzgara tpOzetSatir" id=tpOzet><div class="tpOluk tpKunye">${L('Özet')}</div><p class="tpOzet tpK23">${esc(oz.cumle)}</p></div>`
      const onec=md.length?`<span class=tpKunye>${L('Öne çıkanlar')}</span><ul class=tpOnec>${md.map(o=>`<li>${esc(o)}</li>`).join('')}</ul>`:''
      const cikti=ciktiHtml(onec)
      if(cikti)h+=cikti
      else if(onec)h+=`<div class="tpIzgara tpIslerSatir"><div class="tpOluk tpKunye">${L('Öne çıkanlar')}</div><div class=tpK2><ul class="tpOnec ana">${md.map(o=>`<li>${esc(o)}</li>`).join('')}</ul></div></div>`}
    else{const p=[L('{n} satır döküm',{n:(r.satir||0).toLocaleString(loc())})];if(D.ekran.length)p.push(L('{n} ekran görüntüsü',{n:D.ekran.length}));p.push(D.sesVar?L('ses kaydı var'):L('ses kaydı yok'))
      if(r.ozet_md){h+=`<div class="tpIzgara tpOzetSatir" id=tpOzet><div class="tpOluk tpKunye">${L('Özet')}</div><div class=tpK2><div class="tpMd kisa" id=tpMd>${mdHtml(String(r.ozet_md).replace(/^\s*#\s+.*\n/,'').replace(/^\s*_[^\n]*_\s*\n/,''))}</div>`
        +`<div class=tpMdAlt><button type=button class=tpMetinDugme data-tp=mdac aria-expanded=false>${ik('asagi')}<span>${L('Özetin tamamı')}</span></button>${r.ozet_id?`<button type=button class=tpMetinDugme data-tp=ozetac data-id="${esc(r.ozet_id)}">${L('Özeti aç')}</button>`:''}</div></div></div>`+ciktiHtml('')}
      else if(ciktiHtml(''))h+=ciktiHtml('')
      else h+=`<div class="tpIzgara tpOzetSatir" id=tpOzet><div class="tpOluk tpKunye">${L('Özet')}</div><div class=tpK23><p class=tpBosMetin>${r.satir?L('Bu toplantının raporu yok.'):L('Bu toplantıda konuşma kaydedilmemiş.')}</p><p class=tpBosAlt>${esc(L('Kayıtta: {x}.',{x:p.join(', ')}))}</p></div></div>`}
    // bölümler (raporda) ya da saat dilimleri (eski toplantıda döküm açık gelir)
    const yapay=D.B[0].yapay
    h+=`<div class=tpBolumler><div class=tpIzgara><div class="tpK23 tpBolumlerBas"><span class=tpKunye>${yapay?esc(L('Döküm · {n} satır',{n:D.satir.filter(x=>!x.sistem).length.toLocaleString(loc())})):esc(L('Toplantının akışı · {n} bölüm',{n:D.B.length}))}</span>${yapay?'':`<button type=button class=tpMetinDugme data-tp=tumdokum aria-pressed=false>${L('Bütün dökümü aç')}</button>`}</div></div>`
    if(D.kesildi)h+=`<div class=tpIzgara><p class="tpK2 tpDipnot tpKesik">${esc(L('Uzun döküm: ilk {n} satır gösteriliyor.',{n:D.satir.length}))}</p></div>`
    if(!D.satir.length&&!D.ekran.length)h+=`<div class=tpIzgara><div class=tpK2>${bosPorte()}<p class=tpBosAlt>${L('Döküm boş.')}</p></div></div>`
    D.B.forEach((b,i)=>{const ek=D.ekran.filter(e=>e.b===i),sat=D.satir.filter(x=>x.b===i),sekil=sekilHtml(i,ek)
      if(yapay){h+=`<div class="tpBolum tpIzgara yapay" id=tpB${i} data-b="${i}"><div class=tpOluk>${an(b.t)}</div><div class="tpK3 tpKenar">${sekil}</div><div class="tpK2 tpDokumKap"><div class=tpDokum id=tpD${i}>${turHtml(sat)}</div></div></div>`;D.dokumAcik[i]=true;return}
      const notlar=D.isler.filter(x=>x.b===i).map(x=>`<div class="tpNot is"><div class=ust><span class=tpKunye>${L('İş')}</span><b style="color:${isRenk(x)}">${esc(x.kim||'')}</b>${x.saat_dogru===false?'':an(x.s)}</div><p>${esc(x.metin)} ${isTarih(x)}</p></div>`).join('')
        +D.sorular.filter(x=>x.b===i).map(x=>`<div class=tpNot><div class=ust><span class=tpKunye>${L('Soru')}</span><b style="color:${D.KI[x.kim]!==undefined?kRenk(D.KI[x.kim]):'var(--metin)'}">${esc(x.kim||'')}</b>${an(x.s)}</div><p class=soru>${esc(x.metin)}</p>${x.not?`<p>${esc(x.not)}</p>`:''}</div>`).join('')
      // kenar sütunu boş kalmaz: not varsa notlar kenarda, ekran metnin altında; not yoksa ekran kenara geçer
      h+=`<div class="tpBolum tpIzgara" id=tpB${i} data-b="${i}"><div class=tpOluk>${an(b.t)}<small>${esc(sureTxt(b.e-b.t))}</small></div><div class="tpK2 tpMetin"><h2><span class=no>${i+1}</span>${esc(b.baslik)}</h2>${String(b.metin||'').split(/\n{2,}/).filter(x=>x.trim()).map(x=>`<p class=x>${esc(x.trim())}</p>`).join('')}${notlar?sekil:''}</div>`
        +`<div class="tpK3 tpKenar">${notlar||sekil}</div><div class="tpK2 tpDokumKap">${sat.length?`<div><button type=button class=tpDokumAc data-tp=dokumac data-b="${i}" aria-expanded=false aria-controls=tpD${i}>${ik('ok')}<span class=y>${L('Dökümü aç')}</span> <span class=n>${esc(L('{n} satır',{n:sat.length}))}</span></button></div><div class=tpDokum id=tpD${i} hidden></div>`:''}</div></div>`})
    h+='</div>'
    const acikSoru=D.sorular.filter(x=>x.b===null)
    h+=`<div class="tpIzgara tpSon">`+(acikSoru.length?`<div class="tpOluk tpKunye">${L('Sorular')}</div><div class=tpK2>${acikSoru.map(x=>`<p class=tpSoruBuyuk>${esc(x.metin)}</p><div class=tpSoruAlt><span>${x.kim?`<b>${esc(x.kim)}</b> `:''}${esc(x.not||'')}</span></div>`).join('')}</div>`:'')+payHtml()
      +(D.rapor&&(r.dokum_notu||(r.duzeltmeler||[]).length)?`<div class="tpOluk tpKunye">${L('Döküm notu')}</div><div class=tpK2>${r.dokum_notu?`<p class=tpDipnot>${esc(r.dokum_notu)}</p>`:''}${(r.duzeltmeler||[]).length?`<ul class=tpDuzeltme>${r.duzeltmeler.map(d=>`<li>${typeof d==='string'?esc(d):esc(d.once||'')+' → '+esc(d.sonra||'')+(d.neden?` <span>${esc(d.neden)}</span>`:'')}</li>`).join('')}</ul>`:''}</div>`:'')
      +`<div class="tpOluk tpKunye">${L('Kısayollar')}</div><div class=tpK2><div class="tpDipnot tpKisayol">${KISAYOL()}</div></div></div>`
    q('#tpOku').innerHTML=h
    D.B.forEach((b,i)=>{const ek=D.ekran.filter(e=>e.b===i);if(ek.length)sekilSec(ek[0].i)})}
  // bölümdeki şekil: seçili ekran büyük durur; film şeridi ötekileri gösterir. Kenardaki şekil küçük görüntüyü, metin altındaki tam görüntüyü yükler.
  function sekilSec(ei){const e=D.ekran[ei];if(!e)return;const f=q(`.tpSekil[data-b="${e.b}"]`);if(!f||sekilSecili[e.b]===ei)return;sekilSecili[e.b]=ei
    const img=f.querySelector('.tpBuyut img');img.src=eYol(e,!!f.closest('.tpKenar'));img.alt=e.a||L('Ekran {n}',{n:e.n});f.querySelector('.tpBuyut').dataset.e=ei
    f.querySelector('figcaption').innerHTML=`<span class="tpMono tpEkNo">${esc(L('Ekran {n}',{n:e.n}))}</span><span>${e.a?vurgula(e.a)+' ':''}${an(e.s)}</span>`
    f.querySelectorAll('.tpFilm button').forEach(b=>b.setAttribute('aria-pressed',+b.dataset.e===ei))}
  function dokumCiz(bi){const kap=q('#tpD'+bi);if(!kap)return;kap.innerHTML=turHtml(D.satir.filter(x=>x.b===bi));kap.dataset.cizildi=sorgu||'-'}
  function dokumAc(bi,ac_){const d=q('#tpD'+bi),dug=q(`.tpDokumAc[data-b="${bi}"]`);if(!d||!dug)return;if(ac_===undefined)ac_=d.hidden
    if(ac_&&d.dataset.cizildi!==(sorgu||'-'))dokumCiz(bi)
    d.hidden=!ac_;D.dokumAcik[bi]=ac_;dug.setAttribute('aria-expanded',ac_);dug.querySelector('.y').textContent=ac_?L('Dökümü kapat'):L('Dökümü aç')
    if(ac_){simdiSatir=-2;guncelle(true)}}
  function satiraGit(i,parla){const s=D.satir.find(x=>x.i===i);if(!s)return;if(!D.dokumAcik[s.b])dokumAc(s.b,true)
    const el=q(`.tpS[data-i="${i}"]`);if(!el)return;kaydir(el,'center');if(parla){el.classList.remove('parla');void el.offsetWidth;el.classList.add('parla')}}
  function aniGoster(s){const si=satirOf(s);if(si>=0)satiraGit(D.satir[si].i,true)}  // ses yokken şerit gezinti aracıdır: döküm o ana gider

  // ================= oynatma ve eşleme =================
  function durumYaz(){if(!D)return;const o=q('#tpOynat');if(o){o.classList.toggle('bekliyor',!!D.sesBek);o.setAttribute('aria-busy',!!D.sesBek)}simdiSatir=-2;guncelle(true)}
  function guncelle(zorla){if(!D||!q('#tpCizimKap'))return
    if(!suruklu&&D.sesUrl&&!ses.paused)t=Math.max(0,Math.min(D.SURE,ses.currentTime-D.ofset))
    const w=q('#tpCizimKap').clientWidth,x=t/D.SURE*w
    q('#tpImlec').style.transform=`translateX(${x.toFixed(1)}px)`;q('#tpIlerleme').style.width=x.toFixed(1)+'px'
    q('#tpZSaat').textContent=saat(t,1);q('#tpZGecen').textContent=gecen(t)+' / '+gecen(D.SURE)
    const ck=q('#tpCizimKap');ck.setAttribute('aria-valuenow',Math.round(t));ck.setAttribute('aria-valuetext',saat(t,1))
    const bi=bolumOf(t),si=satirOf(t),ei=ekranOf(t),yapay=D.B[0].yapay,caliyor=D.sesUrl&&!ses.paused
    if(bi!==simdiBolum||zorla){const degisti=bi!==simdiBolum;simdiBolum=bi
      qa('#tpBolumAd button').forEach((b,i)=>{if(i===bi)b.setAttribute('aria-current','true');else b.removeAttribute('aria-current')})
      qa('.tpBolum').forEach(b=>b.classList.toggle('calan',+b.dataset.b===bi&&t>0))
      if(degisti&&!yapay&&izleUygun()&&!D.dokumAcik[bi])kaydir(q('#tpB'+bi));simdiSatir=-2}
    if(si!==simdiSatir||zorla){simdiSatir=si
      const r=si>=0?D.satir[si]:null,canli=r&&t<=r.sn+r.sure+2.5,b=D.B[bi],bl=yapay?'':`<span class=bl><b class=tpMono>${bi+1}</b>${esc(b.baslik)}</span>`
      const ipu=D.sesBek?L('Ses ilk kez hazırlanıyor; hazır olunca çalar.'):D.sesHata?L('Ses açılamadı. Yeniden denemek için Oynat’a bas.'):D.bekleyen!==null&&D.sesUrl?L('Ses hazır. Oynat’a bas.'):D.sesVar?L('Şeride tıkla ya da sürükle: o an çalar.'):L('Bu toplantının ses kaydı yok. Şeride tıkla: döküm o ana gider.')
      q('#tpAltyazi').innerHTML=bl+(r&&t>0&&!D.sesBek&&!D.sesHata?`<span class=ak style="--k:${r.sistem?'var(--metin-3)':kRenk(r.k)}">${esc(r.sistem?r.kim:kAd(r.k))}</span><span class=ax${canli?'':' data-soluk=1'}>${esc(r.metin)}</span>`:`<span class=ab>${ipu}</span>`)
      q('#tpMobAlt').innerHTML=D.sesBek||D.sesHata?esc(ipu):yapay?(r&&t>0?`<b style="color:${kRenk(r.k)}">${esc(kAd(r.k)||r.kim)}</b>`:''):`<b class=tpMono>${bi+1}</b>${esc(b.baslik)}`
      qa('.tpS.simdi').forEach(s=>s.classList.remove('simdi'))
      if(r&&t>0){const el=q(`.tpS[data-i="${r.i}"]`);if(el&&!el.closest('[hidden]')){el.classList.add('simdi');if(izleUygun()){const k=el.getBoundingClientRect(),a=q('#tpAna').getBoundingClientRect(),ust=a.top+bantH()+24;if(k.top<ust||k.bottom>a.bottom-60)kaydir(el,'center')}}}}
    if(ei!==simdiEkranI||zorla){const ilk=simdiEkranI===-2;simdiEkranI=ei;const dug=q('#tpSimdiEkran');dug.hidden=ei<0
      qa('#tpIsaret .ek').forEach((b,i)=>b.classList.toggle('simdi',i===ei))
      if(ei>=0){const e=D.ekran[ei];q('#tpSimdiImg').src=eYol(e,1);q('#tpSimdiNo').textContent=L('Ekran {n}',{n:e.n})+' · '+saat(e.s);dug.setAttribute('aria-label',L('Şu an ekranda: ekran {n}. Büyüt',{n:e.n}))
        if(!ilk){dug.classList.remove('yeni');void dug.offsetWidth;dug.classList.add('yeni')}if(caliyor||suruklu||zorla===2)sekilSec(ei)}}}
  const izleUygun=()=>izleAcik&&D.sesUrl&&!ses.paused&&!suruklu&&performance.now()-sonElle>3500
  function dongu(){guncelle();if(acik&&D&&D.sesUrl&&!ses.paused)requestAnimationFrame(dongu)}
  const sesKonum=s=>Math.max(0,Math.min((D.sesSure||ses.duration||D.SURE+D.ofset)-.2,s+D.ofset))
  // ses: bilet al, dosya hazır mı yokla (202 = aktarıcı karıştırıyor), sonra <audio>'ya ver. Oynatma kullanıcı dokunuşuyla başlar; uzun hazırlıktan sonra
  // tarayıcı (WKWebView) kendiliğinden çalmayı reddederse "Oynat'a bas" denir, konum korunur.
  async function sesHazirla(){if(!D||!D.sesVar)return false;if(D.sesUrl)return true;if(D.sesBek)return false
    const id=D.id,d=D;d.sesBek=true;d.sesHata=false;durumYaz();let tamam=false
    try{const b=await j('/toplantilar/ses-bilet',{method:'POST',body:JSON.stringify({id})});if(!b.ok)throw new Error('bilet')
      for(let i=0;i<240&&D===d;i++){const y=await fetch(b.url,{headers:{Range:'bytes=0-1'}});if(y.status===200||y.status===206){tamam=true;break}if(y.status!==202)throw new Error('ses');await bekle(2000)}
      if(tamam&&D===d){d.sesUrl=b.url;ses.src=b.url;ses.playbackRate=HIZ[hizI];try{ses.currentTime=sesKonum(t)}catch(e){}
        if(!d.zarf)zarfYukle(id)}}
    catch(e){if(D===d)d.sesHata=true}
    d.sesBek=false;if(D===d)durumYaz();return tamam&&D===d}
  function sesHata(){if(!D||!D.sesUrl||Date.now()-D.sesHataT<60000)return  // bilet 2 saatte bayatlar: bir kez yenisi alınır, konum korunur
    const cal=kok.classList.contains('caliyor');D.sesHataT=Date.now();D.sesUrl=null;sesHazirla().then(ok=>{if(ok&&cal)cal_()})}
  function cal_(){const d=D;ses.play().then(()=>{if(D===d){d.bekleyen=null}}).catch(()=>{if(D===d){d.bekleyen=t;durumYaz()}})}
  function git_(s,cal){if(!D)return;s=Math.max(0,Math.min(D.SURE-.2,s));t=s
    if(D.sesVar){if(D.sesUrl){try{ses.currentTime=sesKonum(s)}catch(e){}if(cal&&ses.paused)cal_()}
      else if(cal)sesHazirla().then(ok=>{if(ok){try{ses.currentTime=sesKonum(t)}catch(e){}cal_()}})}
    guncelle(2)}
  function oynatDurdur(){if(!D||!D.sesVar)return;if(!D.sesUrl){if(!D.sesBek)sesHazirla().then(ok=>{if(ok){try{ses.currentTime=sesKonum(t)}catch(e){}cal_()}});return}
    if(ses.paused){D.bekleyen=null;if(Math.abs(ses.currentTime-sesKonum(t))>1.5)try{ses.currentTime=sesKonum(t)}catch(e){}cal_();durumYaz()}else ses.pause()}
  function sesBirak(){if(!ses)return;try{ses.pause()}catch(e){}if(ses.getAttribute('src')){ses.removeAttribute('src');try{ses.load()}catch(e){}}kok.classList.remove('caliyor')}

  // şerit: tıkla, sürükle, üzerine gel
  const konumS=ev=>{const k=q('#tpCizimKap').getBoundingClientRect();return Math.max(0,Math.min(1,(ev.clientX-k.left)/k.width))*D.SURE}
  function ipucuGoster(ev){const s=konumS(ev),se=q('#tpSerit'),k=se.getBoundingClientRect(),x=ev.clientX-k.left;q('#tpIz').style.transform=`translateX(${x.toFixed(1)}px)`
    const si=satirOf(s),r=si>=0&&s<=D.satir[si].sn+D.satir[si].sure+3?D.satir[si]:null,ei=ekranOf(s),e=ei>=0?D.ekran[ei]:null,b=D.B[bolumOf(s)],ip=q('#tpIpucu')
    ip.innerHTML=`<div class=u><b class=tpMono>${saat(s,1)}</b>${r?`<span style="--k:${r.sistem?'var(--metin-3)':kRenk(r.k)}">${esc(r.sistem?r.kim:kAd(r.k))}</span>`:''}${b.yapay?'':`<em>${esc(b.baslik)}</em>`}</div>`+(r?`<p>${esc(r.metin)}</p>`:`<p class=yok>${L('Bu anda konuşma yok.')}</p>`)
      +(e?`<img src="${eYol(e,1)}" alt=""><small>${esc(L('Ekran {n} · {saat}’ten beri',{n:e.n,saat:saat(e.s)}))}</small>`:'')
    const oluk=parseFloat(getComputedStyle(q('#tpAna')).getPropertyValue('--oluk'))||0;ip.style.left=Math.max(-oluk,Math.min(k.width-300,x-150))+'px';se.classList.add('uzerinde')}

  // ================= bu toplantıda ara =================
  function ara(v,ilkineGit){if(!D)return;sorgu=katla(String(v||'').trim());if(sorgu.length<2)sorgu='';isabet=[];isabetI=-1
    if(sorgu){D.satir.forEach(r=>{if(katla(r.metin).includes(sorgu))isabet.push({s:r.sn,tur:'satir',i:r.i,b:r.b})});D.ekran.forEach(e=>{if(e.a&&katla(e.a).includes(sorgu))isabet.push({s:e.s,tur:'ekran',i:e.i,b:e.b})});isabet.sort((a,b)=>a.s-b.s)}
    q('#tpVurular').innerHTML=isabet.slice(0,400).map(x=>`<i class=tpVuru style="left:${yuzde(x.s)}"></i>`).join('')
    q('#tpIcAra').classList.toggle('dolu',!!sorgu);q('#tpAraSay').textContent=sorgu?(isabet.length?L('{n} sonuç',{n:isabet.length}):L('sonuç yok')):''
    D.B.forEach((b,bi)=>{const d=q('#tpD'+bi);if(!d)return;if(!d.hidden)dokumCiz(bi);else if(d.dataset.cizildi)d.dataset.cizildi=''})
    for(const b in sekilSecili){const ei=sekilSecili[b];sekilSecili[b]=-1;sekilSec(ei)}
    const ekHit=new Set(isabet.filter(x=>x.tur==='ekran').map(x=>x.i));qa('.tpFilm button').forEach(b=>b.classList.toggle('isabet',ekHit.has(+b.dataset.e)))
    simdiSatir=-2;guncelle(true);if(ilkineGit&&isabet.length)isabeteGit(0)}
  function isabeteGit(k){if(!isabet.length)return;isabetI=(k+isabet.length)%isabet.length;const x=isabet[isabetI];q('#tpAraSay').textContent=(isabetI+1)+' / '+isabet.length;sonElle=performance.now()
    git_(x.s+.05,false);if(x.tur==='satir')satiraGit(x.i,true);else{sekilSec(x.i);kaydir(q(`.tpSekil[data-b="${x.b}"]`),'center')}}

  // ================= büyütülmüş ekran =================
  function isikAc(ei){if(!D||!D.ekran.length)return;if(isikI<0)isikOnce=document.activeElement;isikI=(ei+D.ekran.length)%D.ekran.length;const e=D.ekran[isikI],b=D.B[e.b]
    q('#tpIsikImg').src=eYol(e);q('#tpIsikImg').alt=e.a||'';q('#tpIsikNo').textContent=L('Ekran {n} / {t}',{n:isikI+1,t:D.ekran.length})+' · '+saat(e.s,1);q('#tpIsikBolum').textContent=b&&!b.yapay?b.baslik:''
    q('#tpIsikAcik').textContent=e.a||'';const dn=q('#tpIsikDinle');dn.innerHTML=UCGEN+(D.sesVar?L('Bu anı dinle'):L('Dökümde bu ana git'));dn.dataset.s=e.s
    if(!q('#tpIsik').classList.contains('acik')){q('#tpIsik').classList.add('acik');q('#tpIsikKapat').focus()}
    ;[D.ekran[isikI+1],D.ekran[isikI-1]].forEach(o=>{if(o)new Image().src=eYol(o)})}
  function isikKapat(){if(isikI<0)return;const e=D&&D.ekran[isikI];isikI=-1;q('#tpIsik').classList.remove('acik');q('#tpIsikImg').removeAttribute('src');if(e)sekilSec(e.i);if(isikOnce&&isikOnce.focus)isikOnce.focus({preventScroll:true})}
  function ekranaAtla(yon){if(!D.ekran.length){git_(t+yon*15,D.sesUrl&&!ses.paused);return}const ei=ekranOf(t+.01);let h=yon>0?ei+1:(ei>=0&&t-D.ekran[ei].s>2?ei:ei-1)
    h=Math.max(0,Math.min(D.ekran.length-1,h));sonElle=performance.now();git_(D.ekran[h].s+.05,false);sekilSec(h);if(!D.sesUrl||ses.paused)kaydir(q(`.tpSekil[data-b="${D.ekran[h].b}"]`),'center')}

  // ================= olaylar =================
  function tik(ev){const b=ev.target.closest('[data-tp]');if(!b)return;const a=b.dataset.tp
    if(a==='ac')return ac(b.dataset.id)
    if(a==='sonuc')return ac(b.dataset.id,{satir:b.dataset.satir,ozet:!!b.dataset.ozet})
    if(a==='cikti')return git('gecmis')
    if(a==='sozluk')return szAc()
    if(a==='ray'){const k=q('#tpKap');if(dar()){k.classList.remove('detay');sesBirak();SZO.birak();if(D){D.sesUrl=null}return}const kap=k.classList.toggle('rayKapali');try{localStorage.setItem('tpRay',kap?'0':'1')}catch(e){}return}
    if(!D)return
    if(a==='oynat')return oynatDurdur()
    if(a==='an'){const s=+b.dataset.s;sonElle=performance.now();git_(s,true);if(!D.sesVar)aniGoster(s+.01);return}
    if(a==='bolum'){const i=+b.dataset.b;sonElle=performance.now();git_(D.B[i].t,true);kaydir(q('#tpB'+i));return}
    if(a==='ekim'){const e=D.ekran[+b.dataset.e];sonElle=performance.now();git_(e.s+.05,false);sekilSec(e.i);kaydir(q(`.tpSekil[data-b="${e.b}"]`),'center');return}
    if(a==='film')return sekilSec(+b.dataset.e)
    if(a==='buyut')return isikAc(+b.dataset.e)
    if(a==='simdi'){if(simdiEkranI>=0)isikAc(simdiEkranI);return}
    if(a==='dokumac')return dokumAc(+b.dataset.b)
    if(a==='tumdokum'){const ac_=b.getAttribute('aria-pressed')!=='true';D.B.forEach((_,i)=>dokumAc(i,ac_));b.setAttribute('aria-pressed',ac_);b.textContent=ac_?L('Bütün dökümü kapat'):L('Bütün dökümü aç');return}
    if(a==='satir'){if(getSelection().toString())return;const s=D.satir.find(x=>x.i===+b.dataset.i);if(s)git_(s.sn+.02,true);return}
    if(a==='hiz'){hizI=(hizI+1)%HIZ.length;ses.playbackRate=HIZ[hizI];b.textContent=String(HIZ[hizI]).replace('.',DIL==='en'?'.':',')+'×';return}
    if(a==='izle'){izleAcik=!izleAcik;b.setAttribute('aria-pressed',izleAcik);return}
    if(a==='arageri')return isabeteGit(isabetI-1)
    if(a==='araileri')return isabeteGit(isabetI+1)
    if(a==='mdac'){const m=q('#tpMd'),kisa=m.classList.toggle('kisa');b.setAttribute('aria-expanded',!kisa);b.querySelector('span').textContent=kisa?L('Özetin tamamı'):L('Özeti kısalt');return}
    if(a==='ozetac'){b.disabled=true;j('/son-ac',{method:'POST',body:JSON.stringify({id:b.dataset.id,tur:''})}).then(r=>{if(!r.ok)geciciDurum(L('Özet açılamadı'),r.err||'')}).catch(()=>{}).finally(()=>{b.disabled=false});return}}
  // Sözlük onayı (14 Aralık; pano/js/10-sozluk-onay.js): sağ bölmede toplantının yerine; toplantı seçimi ve sesi bırakılır
  function szAc(){kur();acZ++;sesBirak();D=null;qa('.tpOge').forEach(e=>e.removeAttribute('aria-current'));q('#tpKap').classList.add('detay');q('#tpAna').scrollTop=0;SZO.ac(q('#tpGor'),rayDug())}
  function tus(ev){if(!acik||!kuruldu||document.querySelector('dialog[open]'))return
    if(isikI>=0){if(ev.key==='Escape'){isikKapat();ev.stopPropagation()}else if(ev.key==='ArrowLeft')isikAc(isikI-1);else if(ev.key==='ArrowRight')isikAc(isikI+1)
      else if(ev.key===' '){ev.preventDefault();oynatDurdur()}
      else if(ev.key==='Tab'){ev.preventDefault();const o=qa('#tpIsik button'),i=o.indexOf(document.activeElement);o[(i+(ev.shiftKey?-1:1)+o.length)%o.length].focus()}
      return}
    const h=ev.target,yazi=h.matches&&h.matches('input,textarea,select,[contenteditable=""],[contenteditable=true]')
    if(ev.key==='Escape'){if(h.id==='tpIcQ'){if(h.value){h.value='';ara('')}h.blur()}else if(!yazi&&sorgu&&D){q('#tpIcQ').value='';ara('')}return}
    if(yazi||ev.metaKey||ev.ctrlKey||ev.altKey||!D||!kok.contains(q('#tpBant')))return
    if(!kok.contains(h)&&h!==document.body&&h.closest&&h.closest('button,a,[role=button],summary'))return  // başka yerdeki düğmenin kendi tuşu
    const k=ev.key.toLowerCase()
    if(ev.key===' '){if(h.closest&&h.closest('button')&&h.id!=='tpOynat')return;ev.preventDefault();oynatDurdur()}
    else if(k==='j')git_(t-15,D.sesUrl&&!ses.paused);else if(k==='l')git_(t+15,D.sesUrl&&!ses.paused)
    else if(ev.key==='ArrowLeft'&&h.id!=='tpCizimKap'){ev.preventDefault();ekranaAtla(-1)}else if(ev.key==='ArrowRight'&&h.id!=='tpCizimKap'){ev.preventDefault();ekranaAtla(1)}
    else if(ev.key==='ArrowLeft'){ev.preventDefault();git_(t-5,false)}else if(ev.key==='ArrowRight'){ev.preventDefault();git_(t+5,false)}
    else if(ev.key==='/'){ev.preventDefault();const i=q('#tpIcQ');if(i){i.focus();i.select()}}}

  // ================= sayfa =================
  // sayfa(true[, {id, satir, q, sozluk}]): Toplantılar'ı açar; id verilirse o toplantı (satir: dökümde o satıra gider), q verilirse liste araması, sozluk: Sözlük onayı görünümü. sayfa(false): kapatır, sesi durdurur.
  function sayfa(ac_,o){const h=document.documentElement
    if(!ac_){if(!acik)return;acik=false;h.classList.remove('tp-ac');kok.hidden=true;if(ses)try{ses.pause()}catch(e){}SZO.birak();return}
    o=o&&typeof o==='object'?o:{};kur();const ilk=!acik;acik=true;h.classList.add('tp-ac');kok.hidden=false;SZO.say()
    if(o.sozluk){listeYukle(ilk);szAc();return}
    if(o.q!==undefined){q('#tpQ').value=o.q;q('#tpKap').classList.remove('detay','rayKapali');listeYukle().then(rayAra);if(!dar())q('#tpQ').focus();return}
    listeYukle(ilk).then(()=>{if(o.id)return;if(!D&&acZ===0&&!dar()&&liste&&liste.length)ac(liste[0].id)})
    if(o.id)ac(o.id,o);else if(D&&ilk)requestAnimationFrame(()=>{yolCiz(true);bantOlc();guncelle(true)})}
  return{sayfa,tazele,ac:(id,o)=>sayfa(true,{...(o||{}),id}),get acik(){return acik},get veri(){return D},get liste(){return liste},get ses(){return ses},git:(s,cal)=>git_(s,cal),ara,isikAc,dokumAc,oynatDurdur}
})()
