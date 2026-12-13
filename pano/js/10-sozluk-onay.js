// ---- Sözlük onayı (14 Aralık): öğrenen sözlüğün onay soruları toplantıdan bağımsız tek listede (Toplantılar › sol sütun altı "Sözlük onayı · N").
// Görünüm Toplantılar'ın sağ bölmesine (#tpGor) çizilir; TOP 'sozluk' tıklamasında kendi sesini ve seçimini bırakıp SZO.ac'ı çağırır. Veri: GET /sozluk-onay[?say=1],
// cevap POST /sozluk-onay {id, sonuc, dogru_bicim?} (aktarici/sozluk-ogren.py so_cevap_yaz: döküm kontrolü sayfasının cevabıyla aynı satır, aynı tetik).
// Klavye: J/K ya da ↓/↑ gezin · Enter doğru · Backspace/X yanlış · A atla · E doğru biçimi düzelt · P dinle. Dinleme: toplantının sesi varsa (/toplantilar listesindeki
// ses) dökümde cümlenin satırı bulunur, toplantı sesinden o birkaç saniye çalınır (Toplantılar'ın bilet ve ofset yolu). Kırmızı yok: seçili satır mürekkep çizgisiyle.
const SZO=(()=>{
  let sor=[],i=0,root=null,n=null,yuk=false,isliyor=false,dinZ=0
  const ses=new Audio(),SES={},BICIM=/^[\p{L}\p{N}_ .'’&+-]+$/u
  let sesBit=0;ses.addEventListener('timeupdate',()=>{if(sesBit&&ses.currentTime>=sesBit){ses.pause();sesBit=0}})
  const q=s=>root&&root.querySelector(s)
  const norm=s=>String(s||'').replace(/İ/g,'i').replace(/I/g,'ı').toLocaleLowerCase('tr').normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/ı/g,'i').replace(/[^\p{L}\p{N}]+/gu,' ').trim()
  const tarih=s=>{const m=/^(\d{4})-(\d{2})-(\d{2})/.exec(s||'');return m?m[3]+'.'+m[2]:''}
  const KANIT={hakem:'Gemini dökümü',claude:'Claude özeti',ses:'ses benzerliği',elle:'senin düzeltmen'}
  const aktif=()=>!!root&&document.contains(root)&&typeof TOP!=='undefined'&&TOP.acik&&!document.querySelector('dialog[open]')
  function sayCiz(){const b=document.getElementById('tpSzG');if(b){b.hidden=!n;const s=b.querySelector('.tpMono');if(s)s.textContent=n||''}
    const k=q('#tpSzKal');if(k)k.textContent=n==null?'':n?L('{n} kaldı',{n}):L('hepsi bitti')}
  async function say(){try{const r=await j('/sozluk-onay?say=1');n=r&&r.ok?r.n:0}catch(e){n=0}sayCiz()}
  function birak(){dinZ++;sesBit=0;try{ses.pause()}catch(e){}}
  async function ac(gor,rayHtml){birak();i=0;sor=[];yuk=true
    gor.innerHTML=`<div class="tpBas tpIc tpSzBas"><div class=tpBasUst>${rayHtml||''}<div class=tpKun><span class=tpMono id=tpSzKal></span></div></div><h1>${L('Sözlük onayı')}</h1>`
      +`<p class=tpSzAcik>${esc(L('Toplantılarda yanlış duyulduğu düşünülen sözcükler. Doğru dersen sözlüğe girer, bundan sonra bütün dökümlerde düzeltilir; yanlış dersen bir daha sorulmaz.'))}</p>`
      +`<p class=tpSzKs>${[['J K','gezin'],['Enter','doğru'],['X','yanlış'],['A','atla'],['E','düzelt'],['P','dinle']].map(([k,m])=>`<span>${k.split(' ').map(x=>`<kbd>${x}</kbd>`).join(' ')} ${esc(L(m))}</span>`).join(' · ')}</p></div>`
      +`<div class="tpIc tpSz" id=tpSzKap tabindex=-1><ol class=tpSzL id=tpSzL><li class=tpSzBos>${L('Yükleniyor…')}</li></ol></div>`
    root=gor;let r={};try{r=await j('/sozluk-onay')}catch(e){}
    if(root!==gor||!document.contains(gor))return
    yuk=false;if(!r.ok){q('#tpSzL').innerHTML=`<li class=tpSzBos>${L('Aktarıcıya ulaşılamadı.')}</li>`;return}
    sor=r.sorular||[];n=sor.length;sayCiz();ciz();const k=q('#tpSzKap');if(k)k.focus({preventScroll:true})}
  function satir(x,k){const e=k===i,y=norm(x.yanlis),cm=esc(x.cumle||'').split(/(\s+)/).map(w=>w.trim()&&y&&norm(w)&&y.split(' ').includes(norm(w))?`<mark>${w}</mark>`:w).join('')
    const sesVar=e&&((TOP.liste||[]).find(l=>l.id===x.t)||{}).ses
    const kn=[L(KANIT[x.kanit]||x.kanit||''),x.elle&&x.kanit!=='elle'?L(KANIT.elle):'',x.toplanti_n>1?L('{n} toplantıda',{n:x.toplanti_n}):''].filter(Boolean)
    return`<li class="tpSzS${e?' etkin':''}" data-k="${k}"${e?' aria-current=true':''}><span class="tpSzOluk tpMono" title="${esc(String(x.t||'').slice(16).replace(/-/g,' '))}">${esc(tarih(x.tarih))}</span>`
      +`<div class=tpSzG><div class=tpSzCift><span class=tpSzY>${esc(x.yanlis)}</span><span class=tpSzOk aria-hidden=true>→</span>`
      +(e?`<input class=tpSzD id=tpSzD value="${esc(x.dogru)}" maxlength=60 spellcheck=false autocomplete=off aria-label="${esc(L('Doğru biçim'))}">`:`<span class=tpSzD>${esc(x.dogru)}</span>`)+`</div>`
      +(x.cumle?`<p class=tpSzCm>${cm}</p>`:'')
      +`<div class=tpSzAlt><span class=tpSzKn>${esc(kn.join(' · '))}</span>`
      +(e?`<span class=tpSzDg><button type=button class=tpSzAna data-sz=dogru>${L('Doğru')}</button><button type=button data-sz=yanlis>${L('Yanlış')}</button><button type=button data-sz=atla>${L('Atla')}</button>`
        +(sesVar?`<button type=button data-sz=dinle aria-label="${esc(L('Dinle'))}" title="${esc(L('Cümleyi toplantı sesinden dinle'))}">▶ ${L('Dinle')}</button>`:'')+`</span>`:'')
      +`</div>${e?'<p class=tpSzDurum id=tpSzDurum role=status></p>':''}</div></li>`}
  function ciz(kaydir_){const el=q('#tpSzL');if(!el)return;if(i>=sor.length)i=Math.max(0,sor.length-1)
    el.innerHTML=sor.length?sor.map(satir).join(''):`<li class=tpSzBos>${L('Onay bekleyen sözlük sorusu yok.')}</li>`;sayCiz()
    const e=el.querySelector('.etkin');if(e&&kaydir_!==false)gorunur(e)}
  function gorunur(e){const a=document.getElementById('tpAna');if(!a)return;const r=e.getBoundingClientRect(),k=a.getBoundingClientRect()  // scrollIntoView dış kapları da kaydırırdı (pano çerçevesi)
    if(r.top<k.top+8)a.scrollTop-=k.top+8-r.top;else if(r.bottom>k.bottom-24)a.scrollTop+=r.bottom-k.bottom+24}
  function durum(m){const d=q('#tpSzDurum');if(d)d.textContent=m||''}
  function sec(k){if(!sor.length)return;birak();i=Math.max(0,Math.min(sor.length-1,k));ciz()}
  async function cevap(sonuc){if(isliyor||!sor.length)return;const x=sor[i],inp=q('#tpSzD');let db=''
    if(sonuc==='dogru'){db=(inp?inp.value:x.dogru).replace(/\s+/g,' ').trim();if(!db||db.length>60||!BICIM.test(db)){durum(L('Doğru biçimde yalnız harf, rakam, boşluk ve . & + - olabilir (en çok 60 karakter).'));if(inp)inp.focus();return}}
    isliyor=true;birak();const li=q('.tpSzS.etkin');if(li)li.classList.add('gidiyor')
    let r={};try{r=await j('/sozluk-onay',{method:'POST',body:JSON.stringify({id:x.id,sonuc,...(sonuc==='dogru'&&db!==x.dogru?{dogru_bicim:db}:{})})})}catch(e){}
    isliyor=false
    if(!r.ok&&r.err!=='karar_verildi'){if(li)li.classList.remove('gidiyor');durum(L('Kaydedilemedi'));return}
    const az=matchMedia('(prefers-reduced-motion: reduce)').matches;await new Promise(z=>setTimeout(z,az?0:170))
    const k=sor.indexOf(x);if(k>=0)sor.splice(k,1);n=sor.length;ciz();const kp=q('#tpSzKap');if(kp&&!kp.contains(document.activeElement))kp.focus({preventScroll:true})}
  async function dinle(){const x=sor[i];if(!x)return;const tl=((TOP.liste||[]).find(l=>l.id===x.t))||{};if(!tl.ses)return
    const z=++dinZ;durum(L('Ses hazırlanıyor…'))
    try{let m=SES[x.t]
      if(!m){const[r,dk]=await Promise.all([j('/toplantilar/rapor?id='+encodeURIComponent(x.t)),j('/toplantilar/dokum?id='+encodeURIComponent(x.t))])
        m=SES[x.t]={ofset:r&&r.ses&&typeof r.ses.ofset_sn==='number'?r.ses.ofset_sn:0,satir:(dk&&dk.satirlar||[]).filter(s=>typeof s.sn==='number'),url:''}}
      const y=norm(x.yanlis),cw=new Set(norm(x.cumle).split(' ').filter(w=>w.length>2));let en=null,eb=0
      for(const s of m.satir){const t=norm(s.metin);let p=0;for(const w of t.split(' '))if(cw.has(w))p++;if(y&&(' '+t+' ').includes(' '+y+' '))p+=3;if(p>eb){eb=p;en=s}}
      if(!en||eb<3){if(z===dinZ)durum(L('Cümle dökümde bulunamadı.'));return}
      if(!m.url){const b=await j('/toplantilar/ses-bilet',{method:'POST',body:JSON.stringify({id:x.t})});if(!b||!b.ok)throw 0
        let tamam=false;for(let k=0;k<90&&z===dinZ;k++){const yy=await fetch(b.url,{headers:{Range:'bytes=0-1'}});if(yy.status===200||yy.status===206){tamam=true;break}if(yy.status!==202)throw 0;await new Promise(o=>setTimeout(o,2000))}
        if(!tamam)return;m.url=b.url}
      if(z!==dinZ)return
      if(ses.getAttribute('src')!==m.url)ses.src=m.url
      const bas=Math.max(0,en.sn+m.ofset-1),sure=Math.min(14,Math.max(4,String(en.metin||'').split(/\s+/).length*.45+2))
      await new Promise(o=>{if(ses.readyState>=1)o();else ses.addEventListener('loadedmetadata',o,{once:true})})
      if(z!==dinZ)return;ses.currentTime=bas;sesBit=bas+sure;await ses.play();durum('')}
    catch(e){if(z===dinZ)durum(L('Ses çalınamadı.'))}}
  function duzelt(){const inp=q('#tpSzD');if(inp){inp.focus();inp.select()}}
  document.addEventListener('click',ev=>{if(!aktif()||!root.contains(ev.target))return;const b=ev.target.closest('[data-sz]')
    if(b){const a=b.dataset.sz;if(a==='atla')return sec(i+1);if(a==='dinle')return dinle();return cevap(a)}
    const li=ev.target.closest('.tpSzS');if(li&&+li.dataset.k!==i){sec(+li.dataset.k);if(ev.target.closest('.tpSzD'))duzelt()}})
  document.addEventListener('keydown',ev=>{if(!aktif()||yuk)return;const h=ev.target
    if(h&&h.id==='tpSzD'){if(ev.key==='Enter'&&!ev.isComposing){ev.preventDefault();cevap('dogru')}else if(ev.key==='Escape'){ev.preventDefault();ev.stopPropagation();h.value=(sor[i]||{}).dogru||'';const k=q('#tpSzKap');if(k)k.focus({preventScroll:true})}return}
    if(ev.metaKey||ev.ctrlKey||ev.altKey||(h&&h.matches&&h.matches('input,textarea,select,[contenteditable=""],[contenteditable=true]')))return
    if(h&&h!==document.body&&!root.contains(h)&&h.closest&&h.closest('button,a,[role=button],summary'))return  // başka yerdeki düğmenin kendi tuşu
    if((ev.key==='Enter'||ev.key===' ')&&h&&h.closest&&h.closest('button'))return  // odaktaki düğme kendi tıklamasını yapar
    const k=ev.key.toLowerCase();let ok=true
    if(k==='j'||ev.key==='ArrowDown')sec(i+1);else if(k==='k'||ev.key==='ArrowUp')sec(i-1)
    else if(ev.key==='Enter')cevap('dogru');else if(ev.key==='Backspace'||k==='x')cevap('yanlis')
    else if(k==='a')sec(i+1);else if(k==='e')duzelt();else if(k==='p'||ev.key===' ')dinle();else ok=false
    if(ok)ev.preventDefault()})
  return{ac,say,birak,get n(){return n},get ses(){return ses}}
})()
