/*! MKM trendiradar – ECharts vaade. Kasutus:
 *   <div id="radar"></div>
 *   <script src="https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js"></script>
 *   <script src="https://karel150.github.io/trendiradar/trendiradar.js"></script>
 *   <script>TrendiRadar.mount('#radar', {andmed:'https://karel150.github.io/trendiradar/data/radar.json', pealkiri:false, teema:'light'})</script>
 */
(function () {
  'use strict';
  const PAL = {
    light: { bg: '#f4f6fa', card: '#ffffff', ink: '#16233F', mut: '#5b6782', line: '#dce2ec', soft: '#eef2f8',
      rings: ['#e1e9f5', '#eaeff8', '#f1f4fa', '#f8fafc'], sek: ['#2f6fb8', '#0d8584', '#1d2c4f', '#3d8838', '#b2334a', '#7650a6'],
      amber: '#E8A33D', blue: '#0072CE', dotink: '#ffffff', pos: '#2e7d4f', neg: '#b2334a' },
    dark: { bg: '#0d1422', card: '#151f33', ink: '#e6ecf6', mut: '#9aa8c2', line: '#27334d', soft: '#1b2740',
      rings: ['#1e2b45', '#1a263d', '#172236', '#151f31'], sek: ['#71a9ea', '#3ec3c0', '#c4cee3', '#7cc472', '#ef8193', '#b598e1'],
      amber: '#F0B455', blue: '#5aa9ef', dotink: '#0d1422', pos: '#7cc472', neg: '#ef8193' }
  };
  const TYYP = { megatrend: 'Megatrend', trend: 'Trend', signaal: 'Nõrk signaal', wildcard: 'Wild card' };
  const SYMB = { megatrend: 'emptyCircle', trend: 'circle', signaal: 'triangle', wildcard: 'diamond' };
  const TASE = ['', 'Madal', 'Keskmine', 'Kõrge'];
  const ALLIKAS = {
    openalex: ['Teadus', 'OpenAlex', 'teadustööd aastas (täisaastad)', 'aastakasv viimase 3 a jooksul'],
    epo: ['Patendid', 'EPO', 'avaldatud patendidokumente aastas (täisaastad)', 'aastakasv viimase 3 a jooksul'],
    gdelt: ['Meedia', 'GDELT', 'osakaal globaalsest meediakajastusest, nädalakeskmine', 'viimased 30 p vs eelnevad 60 p'],
    wiki: ['Avalik tähelepanu', 'Wikipedia', 'artikli vaatamisi kuus (inglise keel)', 'viimased 3 kuud vs eelnevad 12 kuud'],
    hn: ['Tehnoloogiakogukond', 'Hacker News', 'lugusid kvartalis', 'viimased 4 kvartalit vs eelnevad 4'],
    cordis: ['ELi projektid', 'CORDIS', 'alustatud Horisont 2020 ja Horisont Euroopa projekte aastas', 'aastakasv viimase 3 a jooksul'],
    comext: ['Eesti väliskaubandus', 'Eurostat Comext', 'eksport + import, mln € aastas', 'aastakasv viimase 3 a jooksul'],
    ted: ['ELi riigihanked', 'TED', 'hanketeateid aastas (kogu EL)', 'aastakasv viimase 3 a jooksul'],
    sec: ['Ettevõtete aruanded', 'SEC EDGAR', 'USA börsiettevõtete 10-K aruandeid, mis tehnoloogiat mainivad', 'aastakasv viimase 3 a jooksul']
  };
  const HOO = ['openalex', 'epo', 'cordis', 'gdelt', 'wiki', 'hn'], TURU = ['comext', 'ted', 'sec'];
  const LUHI = { openalex: 'Teadus', epo: 'Patendid', wiki: 'Tähelepanu', gdelt: 'Meedia', hn: 'Tehnoloogia', cordis: 'ELi projektid', comext: 'Kaubandus', ted: 'Hanked', sec: 'Aruanded' };
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const url = u => /^https?:\/\//i.test(String(u || '')) ? esc(u) : '#';
  const pct = k => k == null ? '—' : (k > 0 ? '+' : '') + Math.round(k * 100) + '%';
  const kpv = s => { if (!s) return ''; const d = String(s).slice(0, 10).split('-'); return d.length === 3 ? `${+d[2]}.${+d[1]}.${d[0]}` : s; };
  const kompakt = v => Math.abs(v) >= 1e6 ? (v / 1e6).toFixed(1).replace('.', ',') + ' mln' : Math.abs(v) >= 1e3 ? Math.round(v / 1e3) + ' tuh' : (Math.abs(v) < 1 && v !== 0 ? v.toPrecision(2) : String(Math.round(v * 10) / 10).replace('.', ','));

  const CSS = `
.tr{font-size:16px;line-height:1.5;color:var(--ink);background:var(--bg);box-sizing:border-box}
.tr *{box-sizing:border-box;min-width:0}.tr h1,.tr h2,.tr h3,.tr h4{margin:0;line-height:1.15;text-wrap:balance}
.tr button,.tr select,.tr input{font:inherit;color:inherit}
.tr button{min-height:38px;padding:5px 13px;border-radius:8px;border:1px solid var(--line);background:var(--card);cursor:pointer}
.tr button:focus-visible,.tr input:focus-visible,.tr select:focus-visible,.tr tr:focus-visible,.tr a:focus-visible{outline:3px solid var(--blue);outline-offset:2px}
.tr a{color:var(--blue)}.tr .mut{color:var(--mut)}
.tr-card{background:var(--card);border:1px solid var(--line);border-radius:14px}
.tr-hd{display:flex;flex-wrap:wrap;gap:14px 36px;align-items:flex-end;justify-content:space-between;margin-bottom:18px}
.tr-hd h1{font-size:clamp(30px,4vw,46px);font-weight:800}.tr-hd p{margin:6px 0 0;max-width:64ch;color:var(--mut)}
.tr-kpi{display:flex;flex-wrap:wrap;gap:10px}.tr-kpi div{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:9px 15px;min-width:112px}
.tr-kpi b{display:block;font-size:28px;line-height:1.1;font-weight:800}.tr-kpi span{font-size:13px;color:var(--mut)}
.tr-badge{display:inline-block;font-size:13px;font-weight:700;padding:2px 10px;border-radius:12px;background:var(--amber);color:#1c1405;margin-right:6px}
.tr-tabs{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}.tr-nav{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:14px}.tr-nav a{display:inline-flex;align-items:center;min-height:38px;padding:5px 14px;border-radius:19px;border:1px solid var(--line);background:var(--card);color:var(--ink);text-decoration:none;font-weight:600}.tr-nav a[aria-current=page]{background:var(--ink);color:var(--card);border-color:var(--ink)}.tr-tabs button[aria-pressed=true]{background:var(--ink);color:var(--card);border-color:var(--ink)}
.tr-main{display:grid;grid-template-columns:minmax(0,1.45fr) minmax(0,1fr);gap:18px;align-items:start}
.tr-main.wide{grid-template-columns:minmax(0,1fr)}
@media(max-width:920px){.tr-main{grid-template-columns:minmax(0,1fr)}}
.tr-chartcard{padding:14px}.tr-chart{width:100%;aspect-ratio:1/1;max-height:760px;min-height:320px}.tr-chart.mx{aspect-ratio:auto;height:clamp(360px,48vw,560px)}
.tr-lg{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;color:var(--mut);margin-top:6px}.tr-lg i{font-style:normal;color:var(--ink)}
.tr-side{display:grid;gap:18px}.tr-fl{padding:15px;display:grid;gap:11px}.tr-fl h2,.tr-dt h2{font-size:18px}
.tr-lbl{font-size:13px;color:var(--mut);margin-bottom:3px}
.tr-chips{display:flex;flex-wrap:wrap;gap:6px}.tr-chips button{min-height:34px;padding:3px 11px;border-radius:17px;font-size:14px;display:inline-flex;gap:6px;align-items:center}
.tr-chips button[aria-pressed=true]{border-color:var(--ink);box-shadow:inset 0 0 0 1px var(--ink);font-weight:700}
.tr-sw{width:11px;height:11px;border-radius:6px;display:inline-block}
.tr-row{display:flex;flex-wrap:wrap;gap:10px;align-items:center}
.tr input[type=search],.tr select{min-height:42px;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);font-size:16px}
.tr input[type=search]{flex:1 1 180px}.tr label{display:flex;gap:6px;align-items:center;font-size:15px}
.tr-lnk{background:none!important;border:0!important;color:var(--blue);padding:2px 0!important;min-height:0!important;text-decoration:underline}
.tr-dt{padding:17px}.tr-dh{display:flex;gap:10px;align-items:center;margin-bottom:9px}.tr-dh h3{font-size:22px}
.tr-nr{display:inline-grid;place-items:center;min-width:28px;height:28px;border-radius:14px;color:var(--dotink);font-weight:700;font-size:13px;padding:0 5px;flex:none}
.tr-tags{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}.tr-tags span{font-size:13px;padding:2px 10px;border-radius:12px;background:var(--soft)}
.tr-tags .am{background:var(--amber);color:#1c1405;font-weight:700}
.tr-hoog{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 16px;align-items:center;padding:12px;border-radius:12px;background:var(--soft);margin-bottom:12px}
.tr-hoog>b{font-size:44px;line-height:1;font-weight:800;grid-row:span 2}.tr-hoog small{font-size:13px;color:var(--mut)}
.tr-osad{display:grid;gap:3px;font-size:12.5px}.tr-osa{display:grid;grid-template-columns:7.5em minmax(0,1fr) 3em;gap:6px;align-items:center}
.tr-osa i{position:relative;height:8px;background:var(--card);border-radius:4px}.tr-osa i::after{content:"";position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:var(--mut)}
.tr-osa i b{position:absolute;top:0;bottom:0;border-radius:4px}.tr-osa em{font-style:normal;text-align:right;font-variant-numeric:tabular-nums}
.tr-meters{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.tr-mt{font-size:13px;color:var(--mut)}.tr-mt i{display:flex;gap:3px;margin:3px 0}.tr-mt i b{flex:1;height:7px;border-radius:4px;background:var(--soft)}.tr-mt i b.on{background:var(--blue)}.tr-mt em{font-style:normal;color:var(--ink);font-weight:600}
.tr-dt p{margin:8px 0}.tr-dt h4{font-size:15px;margin:16px 0 6px}.tr-dt dl{margin:10px 0 0}.tr-dt dt{font-size:13px;color:var(--mut);margin-top:6px}.tr-dt dd{margin:0}
.tr-src{border-top:1px solid var(--line);padding-top:10px;margin-top:12px}.tr-src header{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 12px;align-items:start}.tr-src header>div:last-child{text-align:right;max-width:13em}
.tr-src header b{font-size:15px}.tr-src header span{font-size:13px;color:var(--mut)}.tr-kasv{font-weight:800;font-size:17px;white-space:nowrap}
.tr-spark{height:120px;width:100%}.tr-note{font-size:12.5px;color:var(--mut)}
.tr-links{list-style:none;padding:0;margin:4px 0 0;display:grid;gap:7px;font-size:14.5px}.tr-links li span{display:block;font-size:12.5px;color:var(--mut)}
.tr-tbl{padding:14px}.tr-scroll{overflow-x:auto}.tr table{width:100%;border-collapse:collapse;font-size:14.5px}
.tr th{text-align:left;font-size:12.5px;color:var(--mut);font-weight:600;padding:7px;border-bottom:1px solid var(--line);white-space:nowrap;cursor:pointer;user-select:none}
.tr td{padding:7px;border-bottom:1px solid var(--line);vertical-align:middle}.tr td.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tr tbody tr{cursor:pointer}.tr tbody tr:hover{background:var(--soft)}.tr tbody tr.sel{background:var(--soft);box-shadow:inset 3px 0 0 var(--blue)}
.tr-bar{display:inline-block;width:56px;height:7px;background:var(--soft);border-radius:4px;vertical-align:middle;margin-left:6px}.tr-bar b{display:block;height:100%;border-radius:4px;background:var(--blue)}
.tr-rep{padding:16px}.tr-rep ul{list-style:none;padding:0;margin:0}.tr-rep li{padding:12px 0;border-bottom:1px solid var(--line)}
.tr-rep li a{font-weight:600;font-size:16px}.tr-rep li p{margin:4px 0;font-size:14px;color:var(--mut)}.tr-rep .tr-chips{margin-top:6px}
.tr-rep .tr-chips button{min-height:28px;font-size:12.5px;padding:1px 9px}
.tr-ft{margin-top:18px;font-size:13px;color:var(--mut)}.tr-ft details{margin-top:6px}.tr-ft summary{cursor:pointer;color:var(--blue)}
.tr-st{display:flex;flex-wrap:wrap;gap:6px 14px;margin-top:6px}.tr-st span b{color:var(--ink)}
.tr-dot{display:inline-block;width:8px;height:8px;border-radius:4px;margin-right:4px}
@media(max-width:600px){.tr-kpi{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));width:100%}.tr-hoog>b{font-size:36px}.tr-osa{grid-template-columns:6.5em minmax(0,1fr) 2.6em}}
@media (prefers-reduced-motion:reduce){.tr *{transition:none!important;animation:none!important}}`;

  function lisaCss() {
    if (document.getElementById('tr-css')) return;
    const s = document.createElement('style'); s.id = 'tr-css'; s.textContent = CSS; document.head.appendChild(s);
  }

  function rnd(seed) {
    let h = 2166136261; for (const c of seed) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
    return () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); h ^= h >>> 16; return (h >>> 0) / 4294967296; };
  }

  function mount(el, opt) {
    if (typeof el === 'string') el = document.querySelector(el);
    if (!el) throw new Error('TrendiRadar: konteinerit ei leitud');
    if (!window.echarts) { el.textContent = 'TrendiRadar vajab ECharts teeki (laadi echarts.min.js enne trendiradar.js-i).'; return; }
    opt = Object.assign({ andmed: 'data/radar.json', pealkiri: true, teema: 'auto', repo: 'karel150/trendiradar' }, opt || {});
    lisaCss();
    el.classList.add('tr');
    el.innerHTML = '<p class="mut" style="padding:20px">Laadin trendiradari andmeid…</p>';
    const st = { sek: new Set(), tyyp: new Set(), q: '', kiir: false, sel: null, vaade: 'radar', sort: ['nr', 1], voog: '', mx: 'moju' };
    let D = null, P = PAL.light, charts = [], peaChart = null, nrMap = {};

    const tume = () => {
      if (opt.teema === 'dark') return true; if (opt.teema === 'light') return false;
      const t = document.documentElement.dataset.theme;
      return t === 'dark' || (t !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches);
    };
    const rakendaTeema = () => {
      P = tume() ? PAL.dark : PAL.light;
      for (const [k, v] of Object.entries(P)) if (typeof v === 'string') el.style.setProperty('--' + k, v);
      P.sek.forEach((c, i) => el.style.setProperty('--s' + i, c));
    };

    fetch(opt.andmed, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(d => { D = d; ehita(); })
      .catch(e => { el.innerHTML = `<p style="padding:20px">Andmete laadimine ebaõnnestus (${esc(e.message)}). Kontrolli andmefaili aadressi: <code>${esc(opt.andmed)}</code></p>`; });

    const ok = s => {
      if (st.sek.size && !st.sek.has(s.sektor)) return false;
      if (st.tyyp.size && !st.tyyp.has(s.tyyp)) return false;
      if (st.kiir && s.suund !== 'kiireneb' && !s.uus) return false;
      if (st.q && !(s.nimi + ' ' + ((s.lisa || {}).en_nimi || '') + ' ' + s.kirjeldus + ' ' + s.moju_eestile + ' ' + s.valdkond).toLowerCase().includes(st.q)) return false;
      return true;
    };
    const vali = id => { st.sel = st.sel === id ? null : id; joonistaPea(); joonistaDetail(); joonistaTabel();
      if (st.sel && innerWidth < 920) el.querySelector('.tr-dt').scrollIntoView({ behavior: 'smooth', block: 'nearest' }); };

    function ehita() {
      rakendaTeema();
      const S = D.signaalid;
      [...S].sort((a, b) => a.sektor - b.sektor || a.horisont - b.horisont || a.nimi.localeCompare(b.nimi, 'et')).forEach((s, i) => { nrMap[s.id] = i + 1; });
      const kiir = S.filter(s => s.suund === 'kiireneb').length, uusi = S.filter(s => s.uus).length;
      const kuu = new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10);
      const rap = (D.raportid || []).filter(r => (r.kuupaev || '') >= kuu).length;
      const vana = Object.values(D.allikad_staatus || {}).some(v => v.vana > 0 || v.viga > 0);
      el.innerHTML = `
${(opt.radarid || []).length > 1 ? `<nav class="tr-nav" aria-label="Radarid">${opt.radarid.map(r => `<a href="${esc(r.url)}" aria-current="${r.aktiivne ? 'page' : 'false'}">${esc(r.nimi)}</a>`).join('')}</nav>` : ''}
${opt.pealkiri ? `<header class="tr-hd"><div><h1>${esc(D.pealkiri || 'Trendiradar')}</h1>
<p>${esc(D.kirjeldus || 'Majandus- ja Kommunikatsiooniministeeriumi tulevikuseire. Sektor, horisont ja mõju on analüütiku hinnang. Hoog näitab tähelepanu ja teadmuse kasvu (teadustööd, patendid, ELi projektid, meedia, Wikipedia, Hacker News), turuhoog kasutuselevõttu (Eesti väliskaubandus, ELi hanked, USA ettevõtete aruanded).')}</p>
<p style="margin-top:8px">${D.naidisandmed ? '<span class="tr-badge">Näidisandmed</span>' : ''}${vana ? '<span class="tr-badge">Osa allikaid vananenud</span>' : ''}<span class="mut" style="font-size:14px">Uuendatud ${esc(kpv(D.uuendatud))}</span></p></div>
<div class="tr-kpi"><div><b>${S.length}</b><span>${esc(D.yksus || 'signaali')}</span></div><div><b>${kiir}</b><span>kiirenevat</span></div><div><b>${uusi}</b><span>uut signaali</span></div><div><b>${rap}</b><span>raportit 30 päevas</span></div></div></header>` : ''}
<div class="tr-main">
<section class="tr-card tr-chartcard">
<div class="tr-tabs" role="tablist">${[['radar', 'Radar'], ['maatriks', 'Hoog × mõju'], ['tabel', 'Tabel'], ['raportid', 'Raportid']].map(([k, n]) => `<button data-v="${k}" aria-pressed="${st.vaade === k}">${n}</button>`).join('')}</div>
<div class="tr-view"></div>
</section>
<aside class="tr-side">
<section class="tr-card tr-fl"><h2>Filtrid</h2>
<div><div class="tr-lbl">Sektor</div><div class="tr-chips tr-csek"></div></div>
<div><div class="tr-lbl">Tüüp</div><div class="tr-chips tr-ctyyp"></div></div>
<div class="tr-row"><input type="search" class="tr-q" placeholder="Otsi signaali või valdkonda" aria-label="Otsi"><label><input type="checkbox" class="tr-kiir" style="width:20px;height:20px"> Kiirenevad ja uued</label></div>
<div class="tr-row"><span class="mut tr-cnt" style="font-size:14px"></span><button class="tr-lnk tr-clr">Tühjenda filtrid</button></div>
</section>
<section class="tr-card tr-dt" aria-live="polite"></section>
</aside></div>
<footer class="tr-ft"></footer>`;
      el.querySelector('.tr-tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; st.vaade = b.dataset.v;
        el.querySelectorAll('.tr-tabs button').forEach(x => x.setAttribute('aria-pressed', x === b)); joonistaVaade(); });
      el.querySelector('.tr-csek').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const k = +b.dataset.k; st.sek.has(k) ? st.sek.delete(k) : st.sek.add(k); uuenda(); });
      el.querySelector('.tr-ctyyp').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; const k = b.dataset.k; st.tyyp.has(k) ? st.tyyp.delete(k) : st.tyyp.add(k); uuenda(); });
      el.querySelector('.tr-q').addEventListener('input', e => { st.q = e.target.value.trim().toLowerCase(); uuenda(); });
      el.querySelector('.tr-kiir').addEventListener('change', e => { st.kiir = e.target.checked; uuenda(); });
      el.querySelector('.tr-clr').addEventListener('click', () => { st.sek.clear(); st.tyyp.clear(); st.q = ''; st.kiir = false; el.querySelector('.tr-q').value = ''; el.querySelector('.tr-kiir').checked = false; uuenda(); });
      joonistaFooter(); uuenda();
    }

    function uuenda() { joonistaChips(); joonistaVaade(); joonistaDetail(); }

    function joonistaChips() {
      el.querySelector('.tr-csek').innerHTML = D.sektorid.map((n, i) => `<button data-k="${i}" aria-pressed="${st.sek.has(i)}"><span class="tr-sw" style="background:var(--s${i})"></span>${esc(n)}</button>`).join('');
      el.querySelector('.tr-ctyyp').innerHTML = Object.entries(TYYP).map(([k, n]) => `<button data-k="${k}" aria-pressed="${st.tyyp.has(k)}">${n}</button>`).join('');
      el.querySelector('.tr-cnt').textContent = `Näidatud ${D.signaalid.filter(ok).length} / ${D.signaalid.length} signaali`;
    }

    function joonistaVaade() {
      const v = el.querySelector('.tr-view');
      if (peaChart) { peaChart.dispose(); peaChart = null; }
      if (st.vaade === 'radar' || st.vaade === 'maatriks') {
        v.innerHTML = `${st.vaade === 'maatriks' ? `<div class="tr-chips tr-mxv" style="margin-bottom:6px">${[['moju', 'Hoog × mõju'], ['turg', 'Hoog × turuhoog']].map(([k, n]) => `<button data-k="${k}" aria-pressed="${st.mx === k}">${n}</button>`).join('')}</div>` : ''}<div class="tr-chart${st.vaade === 'maatriks' ? ' mx' : ''}" role="img" aria-label="${st.vaade === 'radar' ? 'Trendiradar' : 'Hoog ja mõju'}"></div>
<div class="tr-lg"><span><i>●</i> trend</span><span><i>○</i> megatrend</span><span><i>▲</i> nõrk signaal</span><span><i>◆</i> wild card</span>${st.vaade === 'radar' ? '<span>suurus = hoog</span>' : ''}<span><i style="color:var(--amber)">◯</i> kiireneb või uus</span></div>
${st.vaade === 'radar' ? `<div class="tr-lg">${D.horisondid.map(h => `<span><i>${esc(h[0])}</i> ${esc(h[1].toLowerCase())}</span>`).join('')}</div>` : (st.mx === 'turg' ? `<div class="tr-lg"><span>Hoog = tähelepanu ja teadmus; turuhoog = kaubandus, hanked ja ettevõtete aruanded. Graafikul on ${D.signaalid.filter(x => x.turuhoog != null).length} signaali, millel on turuandmed.</span></div>` : '<div class="tr-lg"><span>Hoog 50 = signaalide mediaan; üle 50 kasvab tähelepanu teistest kiiremini.</span></div>')}`;
        const mxv = v.querySelector('.tr-mxv');
        if (mxv) mxv.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; st.mx = b.dataset.k; joonistaVaade(); });
        peaChart = echarts.init(v.querySelector('.tr-chart'), null, { renderer: 'canvas' });
        peaChart.on('click', p => { const id = p.data && p.data.id; if (id && ok(D.signaalid.find(s => s.id === id))) vali(id); });
        joonistaPea();
      } else if (st.vaade === 'tabel') {
        v.innerHTML = `<div class="tr-scroll"><table><thead><tr>${[['nr', 'Nr'], ['nimi', 'Signaal'], ['horisont', 'Horisont'], ['moju', 'Mõju'], ['hoog', 'Hoog'], ['turuhoog', 'Turuhoog'], ['openalex', 'Teadus'], ['epo', 'Patendid'], ['comext', 'Kaubandus'], ['ted', 'Hanked']].map(([k, n]) => `<th data-k="${k}">${n}${st.sort[0] === k ? (st.sort[1] > 0 ? ' ↑' : ' ↓') : ''}</th>`).join('')}</tr></thead><tbody></tbody></table></div>`;
        v.querySelector('thead').addEventListener('click', e => { const th = e.target.closest('th'); if (!th) return; const k = th.dataset.k; st.sort = [k, st.sort[0] === k ? -st.sort[1] : (['hoog', 'turuhoog', 'moju', 'openalex', 'epo', 'comext', 'ted', 'gdelt', 'wiki', 'hn'].includes(k) ? -1 : 1)]; joonistaVaade(); });
        v.querySelector('tbody').addEventListener('click', e => { const r = e.target.closest('tr[data-id]'); if (r) vali(r.dataset.id); });
        v.querySelector('tbody').addEventListener('keydown', e => { const r = e.target.closest('tr[data-id]'); if (r && e.key === 'Enter') vali(r.dataset.id); });
        joonistaTabel();
      } else {
        const vood = [...new Set((D.raportid || []).map(r => r.voog))];
        v.innerHTML = `<div class="tr-row" style="margin-bottom:6px"><select class="tr-voog" aria-label="Allikas"><option value="">Kõik allikad</option>${vood.map(x => `<option ${x === st.voog ? 'selected' : ''}>${esc(x)}</option>`).join('')}</select><label><input type="checkbox" class="tr-seot" style="width:20px;height:20px" ${st.seot ? 'checked' : ''}> Ainult signaalidega seotud</label></div><div class="tr-rep" style="padding:0"><ul></ul></div>`;
        v.querySelector('.tr-voog').addEventListener('change', e => { st.voog = e.target.value; joonistaRaportid(); });
        v.querySelector('.tr-seot').addEventListener('change', e => { st.seot = e.target.checked; joonistaRaportid(); });
        v.querySelector('ul').addEventListener('click', e => { const b = e.target.closest('button[data-id]'); if (b) vali(b.dataset.id); });
        joonistaRaportid();
      }
    }

    function joonistaRaportid() {
      const ul = el.querySelector('.tr-rep ul'); if (!ul) return;
      const list = (D.raportid || []).filter(r => (!st.voog || r.voog === st.voog) && (!st.seot || (r.signaalid || []).length));
      ul.innerHTML = list.length ? list.slice(0, 60).map(r => `<li><a href="${url(r.url)}" target="_blank" rel="noopener">${esc(r.pealkiri)}</a>
<p>${esc(r.voog)}${r.kuupaev ? ' · ' + esc(kpv(r.kuupaev)) : ''}${r.kokkuvote ? ' — ' + esc(r.kokkuvote) : ''}</p>
${(r.signaalid || []).length ? `<div class="tr-chips">${r.signaalid.map(id => { const s = D.signaalid.find(x => x.id === id); return s ? `<button data-id="${esc(id)}"><span class="tr-sw" style="background:var(--s${s.sektor})"></span>${esc(s.nimi)}</button>` : ''; }).join('')}</div>` : ''}</li>`).join('') : '<li class="mut">Kirjeid pole.</li>';
    }

    function radariAsukohad(W, H) {
      const R = Math.min(W, H) / 2 * rf(W), yhik = R / 4, SW = 360 / D.sektorid.length, AMX = Math.min(26, SW * 0.43);
      const pts = D.signaalid.map(s => {
        const r = rnd(s.id), size = suurus(s), b0 = RB[s.horisont], w = RB[s.horisont + 1] - b0, rr = b0 + w * (0.15 + r() * 0.7), am = Math.min(AMX, Math.max(5, (0.22 / Math.max(rr, 0.2)) * 57.3));
        const a = (s.sektor * SW + am + r() * (SW - 2 * am)) * Math.PI / 180;
        return { s, size, x: rr * Math.sin(a), y: rr * Math.cos(a), lo: b0 + w * 0.12, hi: b0 + w * 0.88 };
      });
      for (let it = 0; it < 80; it++) {
        for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) {
          const p = pts[i], q = pts[j], dx = q.x - p.x, dy = q.y - p.y, d = Math.hypot(dx, dy) || 0.001, m = ((p.size + q.size) / 2 + 5) / yhik;
          if (d < m) { const k = (m - d) / 2 / d; p.x -= dx * k; p.y -= dy * k; q.x += dx * k; q.y += dy * k; }
        }
        for (const p of pts) {
          const r = Math.min(p.hi, Math.max(p.lo, Math.hypot(p.x, p.y))), am = Math.min(AMX, Math.max(5, (0.22 / Math.max(r, 0.2)) * 57.3));
          let a = Math.atan2(p.x, p.y) * 57.2958; let rel = ((a - p.s.sektor * SW) % 360 + 360) % 360; if (rel > 180 + SW / 2) rel -= 360;
          rel = Math.min(SW - am, Math.max(am, rel)); a = (p.s.sektor * SW + rel) / 57.2958; p.x = r * Math.sin(a); p.y = r * Math.cos(a);
        }
      }
      return pts.map(p => ({ s: p.s, size: p.size, r: Math.hypot(p.x, p.y), ang: ((Math.atan2(p.x, p.y) * 57.2958) + 360) % 360 }));
    }
    const RB = [0, 1.45, 2.55, 3.35, 4];
    const rf = W => W < 540 ? 0.94 : W < 820 ? 0.64 : 0.72;
    const suurus = s => s.hoog == null ? 13 : 12 + s.hoog / 100 * 16;

    function punkt(s, size, value) {
      const on = ok(s), sel = s.id === st.sel, c = P.sek[s.sektor], kiir = s.suund === 'kiireneb' || s.uus, tyhi = s.tyyp === 'megatrend';
      return {
        id: s.id, name: s.nimi, value, symbol: SYMB[s.tyyp], symbolSize: s.tyyp === 'signaal' ? size * 1.15 : size,
        itemStyle: { color: tyhi ? P.card : c, borderColor: sel ? P.ink : kiir ? P.amber : c, borderWidth: sel ? 3.5 : kiir ? 3 : tyhi ? 3 : 0, opacity: on ? 1 : 0.12 },
        label: { show: size >= 16 && on, formatter: String(nrMap[s.id]), color: tyhi ? c : P.dotink, fontSize: 10, fontWeight: 700 },
        z: sel ? 10 : 3
      };
    }
    const tooltip = () => ({
      trigger: 'item', confine: true, backgroundColor: P.card, borderColor: P.line, textStyle: { color: P.ink, fontSize: 13 },
      formatter: p => { const s = D.signaalid.find(x => x.id === (p.data && p.data.id)); if (!s) return '';
        return `<b>${nrMap[s.id]}. ${esc(s.nimi)}</b><br>${esc(D.sektorid[s.sektor])} · ${TYYP[s.tyyp]} · ${esc(D.horisondid[s.horisont][0])}<br>Hoog ${s.hoog ?? '—'}${s.turuhoog != null ? ' · turuhoog ' + s.turuhoog : ''}${s.suund ? ' · ' + s.suund : ''}${s.uus ? ' · uus' : ''} · mõju ${TASE[s.moju].toLowerCase()}`; }
    });

    function joonistaPea() {
      if (!peaChart) return;
      const W = peaChart.getWidth(), H = peaChart.getHeight(), kitsas = W < 540;
      if (st.vaade === 'radar') {
        const pts = radariAsukohad(W, H);
        const SW = 360 / D.sektorid.length;
        const jooned = D.sektorid.map((_, i) => ({ type: 'line', coordinateSystem: 'polar', silent: true, symbol: 'none', lineStyle: { color: P.line, width: 1.2 }, data: [[0, i * SW], [4, i * SW]], z: 1 }));
        peaChart.setOption({
          animationDuration: 500, textStyle: { fontFamily: 'inherit' },
          polar: { radius: Math.round(rf(W) * 100) + '%', center: ['50%', '50%'] },
          angleAxis: { type: 'value', min: 0, max: 360, startAngle: 90, clockwise: true, interval: 30, axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false },
            axisLabel: { show: false } },
          radiusAxis: { type: 'value', min: 0, max: 4, interval: 1, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { show: false },
            splitLine: { show: false } },
          graphic: [3, 2, 1, 0].map(i => ({ type: 'circle', silent: true, z: 0, shape: { cx: W / 2, cy: H / 2, r: RB[i + 1] / 4 * Math.min(W, H) / 2 * rf(W) }, style: { fill: P.rings[i], stroke: P.line, lineWidth: 1 } })).concat(kitsas ? [] : D.sektorid.map((n, i) => { const ang = (i * SW + SW / 2) / 57.2958, Rp = Math.min(W, H) / 2 * rf(W) + 14, sx = Math.sin(ang);
            return { type: 'text', silent: true, z: 5, x: W / 2 + Rp * sx, y: H / 2 - Rp * Math.cos(ang), style: { text: n, fill: P.sek[i % 6], fontSize: 14, fontWeight: 700, fontFamily: getComputedStyle(el).fontFamily, align: sx > 0.2 ? 'left' : sx < -0.2 ? 'right' : 'center', verticalAlign: 'middle' } }; })),
          tooltip: tooltip(),
          series: [...jooned,
            { type: 'scatter', coordinateSystem: 'polar', silent: true, symbolSize: 0, z: 2, data: D.horisondid.map((h, i) => ({ value: [(RB[i] + RB[i + 1]) / 2, 0], label: { show: true, position: 'inside', formatter: h[0], color: P.mut, fontSize: 11, fontWeight: 600, textBorderColor: P.card, textBorderWidth: 3 } })) },
            { type: 'scatter', coordinateSystem: 'polar', z: 3, data: pts.map(p => punkt(p.s, p.size, [p.r, p.ang])), emphasis: { scale: 1.25 } }]
        }, true);
      } else {
        if (st.mx === 'turg') {
          const data = D.signaalid.filter(s => s.turuhoog != null).map(s => punkt(s, 18, [s.hoog ?? 50, s.turuhoog]));
          peaChart.setOption({
            animationDuration: 400, textStyle: { fontFamily: 'inherit' },
            grid: { left: kitsas ? 40 : 64, right: 16, top: 16, bottom: 46 },
            xAxis: { type: 'value', min: 0, max: 100, name: 'Hoog: tähelepanu ja teadmus', nameLocation: 'middle', nameGap: 28, nameTextStyle: { color: P.mut },
              axisLabel: { color: P.mut }, splitLine: { lineStyle: { color: P.line } }, axisLine: { lineStyle: { color: P.line } } },
            yAxis: { type: 'value', min: 0, max: 100, name: kitsas ? '' : 'Turuhoog', nameLocation: 'middle', nameGap: 40, nameTextStyle: { color: P.mut },
              axisLabel: { color: P.mut }, splitLine: { lineStyle: { color: P.line } } },
            tooltip: tooltip(),
            series: [{ type: 'scatter', data,
              markArea: { silent: true, itemStyle: { color: 'transparent' }, label: { color: P.mut, fontSize: 12, fontWeight: 700 },
                data: [[{ name: 'Tähelepanu ja turg kasvavad', coord: [50, 100], label: { position: 'insideTopRight' } }, { coord: [100, 50] }],
                  [{ name: 'Turg ees, tähelepanu järel', coord: [0, 100], label: { position: 'insideTopLeft' } }, { coord: [50, 50] }],
                  [{ name: 'Tähelepanu ees, turg järel', coord: [50, 50], label: { position: 'insideBottomRight' } }, { coord: [100, 0] }]] },
              markLine: { silent: true, symbol: 'none', lineStyle: { color: P.mut, type: 'dashed' }, label: { show: false }, data: [{ xAxis: 50 }, { yAxis: 50 }] } }]
          }, true);
          return;
        }
        const data = D.signaalid.map(s => { const r = rnd(s.id + 'm'); return punkt(s, 18, [s.hoog ?? 50, s.moju + (r() - 0.5) * 0.6]); });
        peaChart.setOption({
          animationDuration: 400, textStyle: { fontFamily: 'inherit' },
          grid: { left: kitsas ? 46 : 70, right: 16, top: 16, bottom: 46 },
          xAxis: { type: 'value', min: 0, max: 100, name: 'Hoog (andmetest)', nameLocation: 'middle', nameGap: 28, nameTextStyle: { color: P.mut },
            axisLabel: { color: P.mut }, splitLine: { lineStyle: { color: P.line } }, axisLine: { lineStyle: { color: P.line } } },
          yAxis: { type: 'value', min: 0.5, max: 3.5, interval: 1, axisLabel: { color: P.mut, formatter: v => kitsas ? ['', 'M', 'K', 'K+'][v] || '' : TASE[v] || '' },
            name: kitsas ? '' : 'Mõju (hinnang)', nameLocation: 'middle', nameGap: 54, nameTextStyle: { color: P.mut }, splitLine: { lineStyle: { color: P.line } } },
          tooltip: tooltip(),
          series: [{ type: 'scatter', data,
            markArea: { silent: true, itemStyle: { color: 'transparent' }, label: { color: P.mut, fontSize: 12, fontWeight: 700 },
              data: [[{ name: 'Oluline ja kiirenev', coord: [50, 3.5], label: { position: 'insideTopRight' } }, { coord: [100, 2] }],
                [{ name: 'Oluline, rahulik', coord: [0, 3.5], label: { position: 'insideTopLeft' } }, { coord: [50, 2] }],
                [{ name: 'Jälgi kasvu', coord: [50, 2], label: { position: 'insideBottomRight' } }, { coord: [100, 0.5] }]] },
            markLine: { silent: true, symbol: 'none', lineStyle: { color: P.mut, type: 'dashed' }, label: { show: false }, data: [{ xAxis: 50 }, { yAxis: 2 }] } }]
        }, true);
      }
    }

    function joonistaTabel() {
      const tb = el.querySelector('.tr-view tbody'); if (!tb) return;
      const g = (s, k) => k === 'nr' ? nrMap[s.id] : [...HOO, ...TURU].includes(k) ? (s.allikad[k] || {}).kasv ?? -1e9 : s[k] ?? -1;
      const list = D.signaalid.filter(ok).sort((a, b) => { const x = g(a, st.sort[0]), y = g(b, st.sort[0]); return (typeof x === 'string' ? x.localeCompare(y, 'et') : x - y) * st.sort[1]; });
      tb.innerHTML = list.length ? list.map(s => `<tr data-id="${esc(s.id)}" tabindex="0" class="${s.id === st.sel ? 'sel' : ''}"><td><span class="tr-nr" style="background:var(--s${s.sektor})">${nrMap[s.id]}</span></td><td><b>${esc(s.nimi)}</b>${s.uus ? ' <span class="tr-badge" style="font-size:11px">uus</span>' : ''}</td><td>${esc(D.horisondid[s.horisont][0])}</td><td>${TASE[s.moju]}</td>
<td class="n">${s.hoog ?? '—'}<span class="tr-bar"><b style="width:${s.hoog ?? 0}%;${s.suund === 'kiireneb' ? 'background:var(--amber)' : ''}"></b></span></td><td class="n">${s.turuhoog ?? '—'}</td>${['openalex', 'epo', 'comext', 'ted'].map(k => `<td class="n">${pct((s.allikad[k] || {}).kasv)}</td>`).join('')}</tr>`).join('')
        : '<tr><td colspan="11" class="mut">Filtritele vastavaid signaale pole.</td></tr>';
    }

    const meter = (l, v) => `<div class="tr-mt"><span>${l}</span><i>${[1, 2, 3].map(k => `<b class="${k <= v ? 'on' : ''}"></b>`).join('')}</i><em>${TASE[v]}</em></div>`;
    function spark(node, rida, varv) {
      const c = echarts.init(node); charts.push(c);
      c.setOption({
        animation: false, textStyle: { fontFamily: 'inherit' }, grid: { left: 44, right: 10, top: 10, bottom: 22 },
        tooltip: { trigger: 'axis', confine: true, backgroundColor: P.card, borderColor: P.line, textStyle: { color: P.ink, fontSize: 12 }, valueFormatter: v => kompakt(v) },
        xAxis: { type: 'category', data: rida.map(r => String(r[0])), boundaryGap: false, axisTick: { show: false }, axisLine: { lineStyle: { color: P.line } }, axisLabel: { color: P.mut, fontSize: 10, hideOverlap: true } },
        yAxis: { type: 'value', splitNumber: 2, scale: true, axisLabel: { color: P.mut, fontSize: 10, formatter: kompakt }, splitLine: { lineStyle: { color: P.line } } },
        series: [{ type: 'line', data: rida.map(r => r[1]), smooth: 0.25, showSymbol: false, lineStyle: { width: 2.2, color: varv }, itemStyle: { color: varv },
          areaStyle: { color: varv, opacity: 0.1 } }]
      });
    }

    const linkideLoend = (pealk, l) => l && l.length ? `<h4>${pealk}</h4><ul class="tr-links">${l.map(t => `<li><a href="${url(t.url)}" target="_blank" rel="noopener">${esc(t.pealkiri)}</a><span>${esc(t.allikas || '')}${t.kuupaev ? ' · ' + esc(kpv(t.kuupaev)) : ''}</span></li>`).join('')}</ul>` : '';
    const viimane = r => r && r.length ? r[r.length - 1] : null;
    function lisainfo(k, a) {
      const n = x => String(x).replace('.', ',');
      if (k === 'cordis') return `<div class="tr-note">Kokku ${a.projekte} projekti alates 2014, neist Eesti osalusega ${a.ee_projekte}.</div>`;
      if (k === 'comext') { const e = viimane(a.eksport), i = viimane(a.import); return e ? `<div class="tr-note">${e[0]}: eksport ${n(e[1])} mln €, import ${n(i[1])} mln € · HS ${esc((a.koodid || []).join(', '))}</div>` : ''; }
      if (k === 'ted') { const e = viimane(a.ee); return `<div class="tr-note">Eesti hankijatelt ${e ? `${e[0]}. aastal ${e[1]} teadet, ` : ''}viimase 12 kuu jooksul ${a.ee_12k ?? 0}.</div>`; }
      return '';
    }
    const osadHtml = osad => osad.length ? osad.map(([k, z]) => { const w = Math.min(50, Math.abs(z) / 3 * 50); return `<div class="tr-osa"><span>${LUHI[k] || k}</span><i><b style="${z >= 0 ? 'left:50%' : `left:${50 - w}%`};width:${w}%;background:${z >= 0 ? P.pos : P.neg}"></b></i><em>${z > 0 ? '+' : ''}${z.toFixed(1)}</em></div>`; }).join('') : '<span class="mut">Arvutamiseks pole piisavalt andmeid.</span>';

    function joonistaDetail() {
      charts.forEach(c => c.dispose()); charts = [];
      const box = el.querySelector('.tr-dt'), s = D.signaalid.find(x => x.id === st.sel);
      if (!s) { box.innerHTML = `<h2>Signaali kirjeldus</h2><p class="mut">Vali radarilt, maatriksist või tabelist signaal. Siin näed analüütiku hinnangut, hoo koostist allikate kaupa, andmegraafikuid ning värskeid teadustöid, artikleid ja raporteid.</p>`; return; }
      const c = P.sek[s.sektor], A = s.allikad || {};
      const allikaKaart = k => {
        const a = A[k]; if (!a || !a.rida || !a.rida.length) return '';
        let rida = a.rida; if (k === 'openalex' || k === 'epo' || k === 'cordis') rida = rida.filter(r => r[0] < new Date().getFullYear());
        const m = ALLIKAS[k];
        return `<div class="tr-src"><header><div><b>${m[0]} · ${m[1]}</b><br><span>${m[2]}</span></div><div style="text-align:right"><span class="tr-kasv" style="color:${a.kasv == null ? P.mut : a.kasv >= 0 ? P.pos : P.neg}">${pct(a.kasv)}</span><br><span>${m[3]}</span></div></header>
<div class="tr-spark" data-k="${k}"></div>${lisainfo(k, a)}${a.vananenud ? `<div class="tr-note">⚠ Allikas ei vastanud, näidatud seis ${esc(kpv(a.seisuga))}.</div>` : ''}${k === 'wiki' && a.artikkel ? `<div class="tr-note">Artikkel: <a href="https://en.wikipedia.org/wiki/${encodeURIComponent(a.artikkel)}" target="_blank" rel="noopener">${esc(a.artikkel.replace(/_/g, ' '))}</a></div>` : ''}</div>`;
      };
      const es = s.eurostat;
      const pat = (A.epo || {}).uued || [], top = (A.openalex || {}).top || [], art = (A.gdelt || {}).artiklid || [], rap = s.raportid || [];
      const osad = Object.entries(s.hoo_osad || {});
      const L = s.lisa || {}, loend = v => Array.isArray(v) ? v.join(', ') : String(v ?? '');
      box.innerHTML = `<div class="tr-dh"><span class="tr-nr" style="background:${c}">${nrMap[s.id]}</span><h3>${esc(s.nimi)}${L.en_nimi ? `<br><small class="mut" style="font-size:14px;font-weight:400">${esc(L.en_nimi)}</small>` : ''}</h3></div>
<div class="tr-tags"><span>${esc(D.sektorid[s.sektor])}</span><span>${TYYP[s.tyyp]}</span><span>${esc(D.horisondid[s.horisont].join(' · '))}</span>${s.uus ? '<span class="am">Uus</span>' : ''}${s.suund === 'kiireneb' ? '<span class="am">Kiireneb</span>' : ''}</div>
<div class="tr-hoog"><b>${s.hoog ?? '—'}</b><div><strong>Hoog</strong> <small>0–100, 50 = signaalide mediaan${s.hoo_muutus != null ? ` · ${s.hoo_muutus > 0 ? '+' : ''}${s.hoo_muutus} vs ${esc(kpv(D.eelmine_ylevaade))}` : ''}</small></div>
<div class="tr-osad">${osadHtml(osad)}</div></div>
${s.turuhoog != null || Object.keys(s.turu_osad || {}).length ? `<div class="tr-hoog"><b>${s.turuhoog ?? '—'}</b><div><strong>Turuhoog</strong> <small>kaubandus, hanked ja ettevõtete aruanded; 50 = mediaan</small></div><div class="tr-osad">${osadHtml(Object.entries(s.turu_osad || {}))}</div></div>` : ''}
<div class="tr-meters">${meter('Mõju (hinnang)', s.moju)}${meter('Ebakindlus (hinnang)', s.ebakindlus)}</div>
<p>${esc(s.kirjeldus)}</p><h4>Mõju Eesti majandusele</h4><p style="margin-top:0">${esc(s.moju_eestile)}</p>
<dl>${s.valdkond ? `<dt>MKM valdkond</dt><dd>${esc(s.valdkond)}</dd>` : ''}${L.nimetavad ? `<dt>Nimetavad ülevaated</dt><dd>${esc(loend(L.nimetavad))}</dd>` : ''}${L.taie && loend(L.taie) ? `<dt>Lähimad TAIE fookusvaldkonnad</dt><dd>${esc(loend(L.taie))}</dd>` : ''}${L.trl ? `<dt>Valmidustase (TRL)</dt><dd>${esc(L.trl)}${L.trl_allikas ? ` <span class="mut">(${esc(L.trl_allikas)})</span>` : ''}</dd>` : ''}${L.alamvaldkondi ? `<dt>Alamvaldkondi</dt><dd>${esc(L.alamvaldkondi)}</dd>` : ''}</dl>
${HOO.map(allikaKaart).join('')}${TURU.some(k => A[k]) ? `<h4 style="margin-top:20px">Turg ja kasutuselevõtt</h4>${TURU.map(allikaKaart).join('')}` : ''}
${es && es.rida ? `<div class="tr-src"><header><div><b>Eesti majandus · Eurostat</b><br><span>${esc(es.nimi)}, ${esc(es.yhik)}</span></div><div style="text-align:right"><span class="tr-kasv">${esc(String(es.rida[es.rida.length - 1][1]).replace('.', ','))}</span><br><span>${esc(es.rida[es.rida.length - 1][0])}</span></div></header><div class="tr-spark" data-k="eurostat"></div><div class="tr-note">Tabel <a href="https://ec.europa.eu/eurostat/databrowser/view/${encodeURIComponent(es.tabel)}/default/table" target="_blank" rel="noopener">${esc(es.tabel)}</a>${es.vananenud ? ' · ⚠ vananenud' : ''}</div></div>` : ''}
${top.length ? `<h4>Viimase aasta enimviidatud teadustööd</h4><ul class="tr-links">${top.map(t => `<li><a href="${url(t.url)}" target="_blank" rel="noopener">${esc(t.pealkiri)}</a><span>${esc(t.allikas || '')}${t.kuupaev ? ' · ' + esc(kpv(t.kuupaev)) : ''} · ${t.viiteid} viidet</span></li>`).join('')}</ul>` : ''}
${pat.length ? `<h4>Värsked patendid (viimased 6 kuud)</h4><ul class="tr-links">${pat.map(t => `<li><a href="${url(t.url)}" target="_blank" rel="noopener">${esc(t.pealkiri)}</a><span>${esc(t.allikas || '')}${t.kuupaev ? ' · ' + esc(kpv(t.kuupaev)) : ''}</span></li>`).join('')}</ul>` : ''}
${linkideLoend('Uusimad ELi projektid (CORDIS)', (A.cordis || {}).uued)}${linkideLoend('Eesti riigihanked viimase 12 kuu jooksul (TED)', (A.ted || {}).uued)}${linkideLoend('Viimased USA ettevõtete aastaaruanded (SEC)', (A.sec || {}).uued)}
${art.length ? `<h4>Värske meediakajastus</h4><ul class="tr-links">${art.slice(0, 5).map(t => `<li><a href="${url(t.url)}" target="_blank" rel="noopener">${esc(t.pealkiri)}</a><span>${esc(t.allikas || '')}${t.kuupaev ? ' · ' + esc(kpv(t.kuupaev)) : ''}</span></li>`).join('')}</ul>` : ''}
${rap.length ? `<h4>Seotud raportid ja eeltrükid</h4><ul class="tr-links">${rap.map(t => `<li><a href="${url(t.url)}" target="_blank" rel="noopener">${esc(t.pealkiri)}</a><span>${esc(t.voog)}${t.kuupaev ? ' · ' + esc(kpv(t.kuupaev)) : ''}</span></li>`).join('')}</ul>` : ''}
<p class="tr-note" style="margin-top:16px"><a href="https://github.com/${esc(opt.repo)}/blob/main/config/${esc(D.radar || 'signaalid')}.yaml" target="_blank" rel="noopener">Muuda hinnangut või päringuid GitHubis</a></p>`;
      box.querySelectorAll('.tr-spark').forEach(n => { const k = n.dataset.k; spark(n, k === 'eurostat' ? es.rida : (['openalex', 'epo', 'cordis'].includes(k) ? A[k].rida.filter(r => r[0] < new Date().getFullYear()) : A[k].rida), k === 'eurostat' ? P.blue : c); });
    }

    function joonistaFooter() {
      const nimed = { openalex: 'OpenAlex', epo: 'EPO patendid', cordis: 'CORDIS', comext: 'Comext', ted: 'TED', sec: 'SEC EDGAR', gdelt: 'GDELT', wiki: 'Wikipedia', hn: 'Hacker News', eurostat: 'Eurostat', rss: 'RSS-vood' };
      const st_ = D.allikad_staatus || {};
      const vead = Object.entries(st_).flatMap(([k, v]) => (v.vead || []).map(e => `${nimed[k] || k}: ${e}`));
      el.querySelector('.tr-ft').innerHTML = `<div>Andmed: OpenAlex (CC0), EPO Open Patent Services, CORDIS, Eurostat Comext, TED, SEC EDGAR, GDELT Project, Wikimedia pageviews, Hacker News (Algolia), Eurostat, asutuste RSS-vood. Uuendatud ${esc(kpv(D.uuendatud))}.${D.naidisandmed ? ' <b>Näidisandmed – mitte päris mõõtmised.</b>' : ''}</div>
<div class="tr-st">${Object.entries(st_).map(([k, v]) => `<span><span class="tr-dot" style="background:${v.viga ? (v.ok ? P.amber : P.neg) : v.ok ? P.pos : P.mut}"></span><b>${nimed[k] || k}</b> ${v.ok} ok${v.vana ? `, ${v.vana} vana` : ''}${v.viga ? `, ${v.viga} viga` : ''}</span>`).join('')}</div>
${vead.length ? `<details><summary>Allikate vead (${vead.length})</summary><ul>${vead.map(e => `<li>${esc(e)}</li>`).join('')}</ul></details>` : ''}`;
    }

    const ro = new ResizeObserver(() => { if (peaChart) { peaChart.resize(); if (st.vaade === 'radar') joonistaPea(); } charts.forEach(c => c.resize()); });
    ro.observe(el);
    const teemaMuutus = () => { if (!D) return; rakendaTeema(); joonistaVaade(); joonistaDetail(); joonistaFooter(); };
    if (opt.teema === 'auto') {
      matchMedia('(prefers-color-scheme: dark)').addEventListener('change', teemaMuutus);
      new MutationObserver(teemaMuutus).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
    }
    return { vali, uuenda: () => D && uuenda() };
  }

  window.TrendiRadar = { mount };
})();
