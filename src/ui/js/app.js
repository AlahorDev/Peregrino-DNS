// Peregrino DNS - lógica da tela (lista, testes, botões)
/* =================================================================== */
/*  Aplicativo                                                         */
/* =================================================================== */
const $ = id => document.getElementById(id);
const SFX = { aplicar: new Audio('sons/aplicar.mp3'), limpar: new Audio('sons/limpar.mp3') };
function sfx(n) { try { const a = SFX[n]; a.currentTime = 0; a.play().catch(() => {}); } catch (e) {} }
const api = () => window.pywebview.api;
const S = { servers: [], res: {}, sel: null, testing: false, searching: false, active: [],
  v6: false, custom: false, info: {}, done: 0,
  filter: 'todos', enc: false, encOn: [], testList: [], autopilot: false, modeBusy: false };
// tipos de proteção (o mesmo do Python)
const TAGS = { seguranca: 'segurança', anuncios: 'sem anúncios', familia: 'bloqueia +18' };
const TIPO_NAMES = { livre: 'Sem filtro', seguranca: 'Segurança', anuncios: 'Sem anúncios', familia: 'Família' };
const HINTS = {
  todos: '',
  livre: 'DNS sem filtro nenhum: só resolvem os endereços, o mais rápido possível.',
  seguranca: 'Bloqueiam vírus, golpes e sites falsos. O primário e o secundário serão os dois desse tipo.',
  anuncios: 'Bloqueiam anúncios e rastreadores (e também golpes). Alguns sites podem mudar um pouco.',
  familia: 'Bloqueiam sites adultos (+18) e golpes. O primário e o secundário serão os dois de família, para não ter brecha.'
};
const PROTECT = ['seguranca', 'anuncios', 'familia'];
const inFilter = s => S.filter === 'todos' || s.cat === S.filter;
const visible = () => S.servers.filter(inFilter);

const fmt = ms => ms < 10 ? ms.toFixed(1) + ' ms' : Math.round(ms) + ' ms';
const color = ms => ms == null ? 'var(--red)' : ms < 30 ? 'var(--green)' : ms < 80 ? 'var(--yellow)' : 'var(--red)';
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function toast(msg, kind = 'info') {
  const c = { info: 'var(--accent)', ok: 'var(--green)', warn: 'var(--yellow)', err: 'var(--red)' }[kind];
  const el = document.createElement('div'); el.className = 'toast';
  el.innerHTML = `<i style="background:${c};box-shadow:0 0 10px ${c}"></i><div>${esc(msg)}</div>`;
  $('toasts').appendChild(el);
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 300); }, 3800);
}
function status(msg) { $('status').textContent = msg; }

function confirmBox(title, msg, okText = 'Confirmar') {
  return new Promise(res => {
    $('cfT').textContent = title; $('cfM').textContent = msg; $('cfOk').textContent = okText;
    const m = $('mConfirm'); m.classList.add('show');
    const done = v => { m.classList.remove('show'); $('cfOk').onclick = null; m.onclick = null; res(v); };
    $('cfOk').onclick = () => done(true);
    m.onclick = e => { if (e.target === m || e.target.hasAttribute('data-close')) done(false); };
  });
}

/* ---------- lista ---------- */
function rowHTML(s) {
  const ips = s.primary + (s.secondary ? ' / ' + s.secondary : '');
  const tagTxt = TAGS[s.cat] ? t('tag_' + s.cat) : '';
  return `<span class="dot"></span>
    <span class="name">${esc(s.name)}${s.custom ? `<small>${esc(t('row_saved'))}</small>` : ''}${tagTxt ? `<span class="ctag c-${s.cat}">${esc(tagTxt)}</span>` : ''}<span class="tag">${esc(t('row_fastest'))}</span>${s.trusted ? '' : `<span class="warn" title="Servidor encontrado na internet. Não sabemos quem cuida dele.">${esc(t('row_unverified'))}</span>`}</span>
    <span class="ips">${esc(ips)}</span>
    <span class="row-act"><span class="act"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#7c6cf0"/><path d="M7.5 12.5l3 3 6-6.5" stroke="#fff" stroke-width="2.2" fill="none" stroke-linecap="round"/></svg>${esc(t('row_active'))}</span><button class="row-apply" type="button" title="${esc(t('row_apply'))}">${esc(t('row_apply'))}</button></span>
    <span class="mbar"><i></i></span><span class="ms">—</span>`;
}
function syncButtons() {
  const hasSel = !!S.sel && visible().some(s => s.primary === S.sel);
  if ($('bApply')) $('bApply').classList.toggle('ready', hasSel || S.custom);
  if ($('bRemove')) $('bRemove').disabled = !hasSel;
}
function render() {
  const list = $('list'); list.innerHTML = '';
  const vis = visible();
  if (!vis.length) list.innerHTML = '<div class="empty">Nenhum servidor desse tipo na lista. Clique em “Buscar novos” para procurar mais.</div>';
  for (const s of vis) {
    const el = document.createElement('div'); el.className = 'row'; el.dataset.ip = s.primary;
    el.innerHTML = rowHTML(s);
    el.onclick = () => select(s.primary);
    el.ondblclick = () => { select(s.primary); applyDNS(); };
    el.oncontextmenu = e => { e.preventDefault(); select(s.primary); openCtx(e, s); };
    const btnApply = el.querySelector('.row-apply');
    if (btnApply) btnApply.onclick = e => { e.stopPropagation(); setCustom(false); select(s.primary); applyDNS(); };
    list.appendChild(el);
    paint(s.primary);
  }
  $('count').textContent = S.filter === 'todos'
    ? t('count_all', { n: S.servers.length })
    : t('count_flt', { v: vis.length, n: S.servers.length });
  markLeader();
  if (S.sel) select(S.sel, false);
  markActive();
  syncButtons();
}
const rowOf = ip => document.querySelector(`.row[data-ip="${CSS.escape(ip)}"]`);
function select(ip, scroll = false) {
  document.querySelectorAll('.row.sel').forEach(r => r.classList.remove('sel'));
  const r = rowOf(ip); if (!r) { syncButtons(); return; }
  r.classList.add('sel'); S.sel = ip;
  if (scroll) r.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  syncButtons();
}
function worst() { return Math.max(1, ...Object.values(S.res).map(r => r.avg || 0)); }
function paint(ip) {
  const r = rowOf(ip); if (!r) return;
  const v = S.res[ip], bar = r.querySelector('.mbar'), i = bar.querySelector('i'),
        ms = r.querySelector('.ms'), dot = r.querySelector('.dot');
  if (v === 'loading') {
    bar.classList.add('loading'); i.style.background = ''; ms.textContent = '…'; ms.style.color = 'var(--dim)';
    dot.style.background = 'var(--dim)'; dot.style.boxShadow = ''; return;
  }
  bar.classList.remove('loading');
  if (!v) { i.style.width = '0'; ms.textContent = '—'; ms.style.color = 'var(--dim)'; return; }
  const c = color(v.avg);
  dot.style.background = c; dot.style.boxShadow = `0 0 10px ${c}`;
  i.style.background = c;
  i.style.width = v.avg == null ? '100%' : Math.min(100, Math.max(10, v.avg / worst() * 100)) + '%';
  ms.textContent = v.avg == null ? 'falhou' : fmt(v.avg); ms.style.color = c;
  const part = x => x == null ? 'sem resposta' : fmt(x);
  ms.title = v.cached !== undefined
    ? `Sites populares: ${part(v.cached)}\nNomes novos: ${part(v.uncached)}\nEndereços .com: ${part(v.dotcom)}` +
      (v.fails ? `\n${v.fails} de ${v.total} consultas sem resposta` : '') : '';
}
function markActive() {
  document.querySelectorAll('.row').forEach(r => {
    const on = S.active.includes(r.dataset.ip);
    r.classList.toggle('is-active', on);
    r.querySelector('.act').classList.toggle('on', on);
  });
}
// reordena com animação (FLIP)
function sortAnimated() {
  const list = $('list'), rows = [...list.querySelectorAll('.row')];
  const first = new Map(rows.map(r => [r, r.getBoundingClientRect().top]));
  rows.forEach(r => r.getAnimations().forEach(a => { if (a.effect && a.effect.getKeyframes().some(k => k.transform)) a.cancel(); }));
  S.servers.sort((a, b) => {
    const A = S.res[a.primary], B = S.res[b.primary];
    const x = A && A.avg != null ? A.avg : 1e9, y = B && B.avg != null ? B.avg : 1e9;
    return x - y;
  });
  for (const s of S.servers) { const r = rowOf(s.primary); if (r) list.appendChild(r); }
  for (const r of rows) {
    const d = first.get(r) - r.getBoundingClientRect().top;
    if (!d) continue;
    r.style.animation = 'none';
    r.animate([{ transform: `translateY(${d}px)` }, { transform: 'none' }],
      { duration: 450, easing: 'cubic-bezier(.2,.8,.2,1)' });
  }
  markLeader();
}
// destaca quem está em primeiro agora
let leaderIp = null;
function markLeader() {
  document.querySelectorAll('.row.lead').forEach(r => r.classList.remove('lead'));
  const top = visible().find(s => S.res[s.primary] && S.res[s.primary].avg != null);
  if (!top) { leaderIp = null; return; }
  const r = rowOf(top.primary); if (!r) return;
  r.classList.add('lead');
  if (leaderIp !== top.primary) {
    leaderIp = top.primary;
    r.classList.remove('newlead'); void r.offsetWidth; r.classList.add('newlead');
  }
}
// durante o teste a lista vai se reordenando (no máximo a cada 0,35 s)
let sortTimer = null;
function liveSort() {
  if (sortTimer) return;
  sortTimer = setTimeout(() => { sortTimer = null; sortAnimated(); }, 350);
}

/* ---------- herói ---------- */
function hero(title, sub, big, prog, good = false) {
  if (title != null) $('hTitle').textContent = title;
  if (sub != null) $('hSub').textContent = sub;
  if (big != null) { $('hBig').textContent = big; $('hBig').classList.toggle('good', good); }
  if (prog != null) { Sky.progress(prog); $('hFill').style.width = (prog * 100) + '%'; $('hFill').classList.toggle('show', prog > 0); }
}

/* ---------- escolha do tipo antes de testar ---------- */
function openTipo() {
  if (S.testing) return;
  document.querySelectorAll('#mTipo [data-tipo]').forEach(b =>
    b.classList.toggle('on', b.dataset.tipo === S.filter));
  $('mTipo').classList.add('show');
}
function closeTipo() { $('mTipo').classList.remove('show'); }

/* ---------- teste ---------- */
async function startTest() {
  if (S.testing) return;
  S.testList = visible();
  if (!S.testList.length) return toast('Não tem nenhum servidor desse tipo na lista.', 'warn');
  S.testing = true; S.done = 0;
  $('bTest').disabled = true; $('bTest').querySelector('span:not(.ico)').textContent = 'Testando…';
  for (const s of S.testList) { S.res[s.primary] = 'loading'; paint(s.primary); }
  leaderIp = null; document.querySelectorAll('.row.lead').forEach(r => r.classList.remove('lead'));
  $('list').scrollTo({ top: 0, behavior: 'smooth' });
  Sky.set('test');
  hero(`Em voo… 0 de ${S.testList.length} servidores`, 'Medindo sites populares, nomes novos e endereços .com', '0%', 0);
  status('Testando os servidores… leva alguns segundos.');
  const ok = await api().start_test(S.testList.map(s => s.primary));
  if (!ok) { S.testing = false; $('bTest').disabled = false; $('bTest').querySelector('span:not(.ico)').textContent = 'Testar DNS'; }
}
function onResult(r) {
  S.res[r.ip] = r; S.done++;
  const n = S.testList.length || S.servers.length, p = Math.min(1, S.done / n);
  hero(`Em voo… ${S.done} de ${n} servidores`, null, Math.round(p * 100) + '%', p);
  for (const ip in S.res) if (S.res[ip] !== 'loading') paint(ip);
  liveSort();
}
async function onTestDone() {
  S.testing = false;
  $('bTest').disabled = false; $('bTest').querySelector('span:not(.ico)').textContent = 'Testar DNS';
  Sky.set('leave');
  clearTimeout(sortTimer); sortTimer = null;
  sortAnimated();
  const best = visible().find(s => S.res[s.primary] && S.res[s.primary].avg != null);
  if (!best) {
    hero('Nenhum servidor respondeu', 'Verifique sua conexão com a internet', '—', 1);
    status('Nenhum servidor respondeu.'); setNet(null); return;
  }
  const ms = S.res[best.primary].avg;
  select(best.primary); $('list').scrollTo({ top: 0, behavior: 'smooth' });
  hero(`Concluído! Mais rápido: ${best.name}`, `${best.primary}${best.secondary ? ' / ' + best.secondary : ''}`, fmt(ms), 1, true);
  status(`Mais rápido: ${best.name} (${fmt(ms)}). Escolha no pódio ou dê dois cliques num servidor para aplicar.`);
  setNet(ms);
  ding();
  openPodium();
}
/* ---------- pódio: os 3 mais rápidos, para a pessoa escolher qual aplicar ---------- */
const PLACES = ['1º lugar', '2º lugar', '3º lugar'];
function openPodium() {
  const top = visible().filter(s => S.res[s.primary] && S.res[s.primary].avg != null)
    .sort((a, b) => S.res[a.primary].avg - S.res[b.primary].avg).slice(0, 3);
  if (!top.length) return;
  const tipo = TIPO_NAMES[S.filter];
  $('pdSub').textContent = tipo
    ? (top.length < 3
      ? `Só esses do tipo ${tipo} responderam. Clique no que você quer aplicar.`
      : `Os mais rápidos do tipo ${tipo}. Clique no que você quer aplicar.`)
    : (top.length < 3
      ? 'Só esses responderam. Clique no que você quer aplicar.'
      : 'Ranking do teste. Clique no que você quer aplicar.');
  const list = $('pdList'); list.innerHTML = '';
  top.forEach((s, i) => {
    const ms = S.res[s.primary].avg;
    const b = document.createElement('button');
    b.className = `pd-row p${i + 1}`;
    b.title = `Aplicar ${s.name}`;
    b.innerHTML = `<span class="pd-medal">${i + 1}º</span>
      <span class="pd-info"><b>${esc(s.name)}${TAGS[s.cat] ? `<span class="ctag c-${s.cat}">${TAGS[s.cat]}</span>` : ''}</b>
      <small>${esc(s.primary + (s.secondary ? ' / ' + s.secondary : ''))}</small></span>
      <span class="pd-ms" style="color:${color(ms)}">${fmt(ms)}<small>${PLACES[i]}</small></span>`;
    b.onclick = () => applyFromPodium(s);
    list.appendChild(b);
  });
  $('mPodium').classList.add('show');
}
function closePodium() { $('mPodium').classList.remove('show'); }
async function applyFromPodium(s) {
  closePodium();
  setCustom(false); select(s.primary);
  await applyDNS();
}
function setNet(ms) {
  const t = ms == null ? 'Sem resposta' : ms < 30 ? 'Latência ideal' : ms < 80 ? 'Latência boa' : 'Latência alta';
  $('net').textContent = (ms == null ? '' : 'Conectado • ') + t;
  $('netDot').style.background = color(ms); $('netDot').style.boxShadow = `0 0 8px ${color(ms)}`;
}

/* ---------- ações ---------- */
async function needAdmin() {
  if (await confirmBox('Precisa de administrador',
    'Para trocar o DNS o programa precisa rodar como administrador. Reabrir agora?', 'Reabrir'))
    api().relaunch_admin();
}
// DNS sem secundário: usa o próximo mais rápido do teste como reserva
// (num DNS com proteção, a reserva tem que ter a mesma proteção, senão vira brecha)
function backupFor(s) {
  const same = PROTECT.includes(s.cat);
  const pool = S.servers.filter(x => x.trusted && x.primary !== s.primary && (!same || x.cat === s.cat));
  const tested = pool.filter(x => S.res[x.primary] && S.res[x.primary].avg != null)
    .sort((a, b) => S.res[a.primary].avg - S.res[b.primary].avg);
  const pick = (S.enc && s.doh && tested.find(x => x.doh)) || tested[0] || (same ? pool[0] : null);
  if (pick) return { ip: pick.primary, name: pick.name };
  if (same) return { ip: '', name: 'nenhum' };
  return s.primary === '1.1.1.1' ? { ip: '8.8.8.8', name: 'Google' } : { ip: '1.1.1.1', name: 'Cloudflare' };
}
// avisa como ficou a criptografia depois de trocar
function encNote(r) {
  if (!r || !r.encrypt_wanted || !r.doh_supported) return '';
  if (r.enc && r.enc.length === r.addrs.length) return ' · criptografado';
  if (r.enc && r.enc.length) return ' · criptografado em parte';
  setTimeout(() => toast('Esse servidor não tem DNS criptografado, então ficou sem criptografia.', 'warn'), 400);
  return '';
}

/* ---------- menu do botão direito ---------- */
let ctxServer = null;
function openCtx(e, s) {
  ctxServer = s;
  const m = $('ctx');
  $('ctxHd').textContent = `${s.name} · ${s.primary}${s.secondary ? ' / ' + s.secondary : ''}`;
  $('ctxTrust').style.display = 'none';
  $('ctxTrust').lastChild.textContent = s.trusted ? 'Marcar como não verificado' : 'Marcar como confiável';
  m.classList.add('show');
  const r = m.getBoundingClientRect();
  m.style.left = Math.min(e.clientX, innerWidth - r.width - 8) + 'px';
  m.style.top = Math.min(e.clientY, innerHeight - r.height - 8) + 'px';
}
function closeCtx() { $('ctx').classList.remove('show'); }
function setCustom(on) { S.custom = on; $('tCustom').classList.toggle('on', on); $('custom').classList.toggle('off', !on); syncButtons(); }
async function ctxAction(act) {
  const s = ctxServer; closeCtx(); if (!s) return;
  if (act === 'apply') { setCustom(false); select(s.primary); return applyDNS(); }
  if (act === 'primary' || act === 'secondary') {
    const id = act === 'primary' ? 'cP' : 'cS';
    $(id).value = s.primary; $(id + '_r').textContent = ''; setCustom(true);
    $(id).animate([{ boxShadow: '0 0 0 3px #7c6cf0aa' }, { boxShadow: '0 0 0 0 transparent' }], 900);
    return toast(`${s.name} colocado como ${act === 'primary' ? 'primário' : 'secundário'}. Depois clique em “Aplicar DNS”.`, 'info');
  }
  if (act === 'test') {
    S.res[s.primary] = 'loading'; paint(s.primary);
    const r = await api().test_ip(s.primary);
    S.res[s.primary] = { ip: s.primary, avg: r.ok ? r.avg : null }; paint(s.primary);
    return toast(r.ok ? `${s.name}: ${fmt(r.avg)}` : `${s.name} não respondeu.`, r.ok ? 'ok' : 'err');
  }
  if (act === 'copy') {
    const txt = s.primary + (s.secondary ? ', ' + s.secondary : '');
    try { await navigator.clipboard.writeText(txt); } catch (e) {
      const t = document.createElement('textarea'); t.value = txt; document.body.appendChild(t); t.select();
      document.execCommand('copy'); t.remove(); }
    return toast('Copiado: ' + txt, 'ok');
  }
  if (act === 'remove') { select(s.primary); return removeSel(); }
  if (act === 'trust') {
    if (!s.trusted && !await confirmBox('Marcar como confiável',
      `Só marque “${s.name}” como confiável se você souber quem cuida desse servidor.`, 'Marcar')) return;
    s.trusted = !s.trusted; await api().set_trusted(s.primary, s.trusted); render();
    return toast(s.trusted ? `${s.name} marcado como confiável.` : `${s.name} marcado como não verificado.`, 'info');
  }
}

async function applyDNS(skipWarn = false) {
  if (!S.info.windows) return toast('A troca de DNS só funciona no Windows.', 'warn');
  let s;
  if (S.custom) {
    s = { name: 'DNS personalizado', primary: $('cP').value.trim(), secondary: $('cS').value.trim() };
    if (!s.primary) return toast('Digite o DNS personalizado primeiro.', 'warn');
  } else {
    s = S.servers.find(x => x.primary === S.sel);
    if (!s) return toast('Clique num servidor da lista primeiro.', 'warn');
    if (!s.trusted && !skipWarn && !await confirmBox('Servidor não verificado',
      `“${s.name}” foi encontrado na internet e não sabemos quem cuida dele. Um DNS desconhecido pode registrar os sites que você acessa ou mandar você para páginas falsas. Use só se confiar nele.`,
      'Aplicar mesmo assim')) return;
  }
  let sec = s.secondary || '', note = '';
  if (!sec) { const b = backupFor(s); sec = b.ip; note = b.ip ? ` (secundário reserva: ${b.name})` : ''; }
  const r = await api().apply($('adapter').value, s.name, s.primary, sec, S.v6, S.enc);
  if (r.need_admin) return needAdmin();
  if (r.ok) { sfx('aplicar'); toast(`DNS trocado para ${s.name}${note}${encNote(r)}`, 'ok'); status(`✔ DNS trocado para ${s.name} (${r.addrs.join('  ')})`); }
  else toast('Não consegui trocar o DNS: ' + (r.error || 'erro desconhecido'), 'err');
  refreshCurrent();
}
async function resetDNS() {
  $('mRestore').classList.remove('show');
  if (!S.info.windows) return toast('Só funciona no Windows.', 'warn');
  const r = await api().reset($('adapter').value);
  if (r.need_admin) return needAdmin();
  r.ok ? (sfx('aplicar'), toast('DNS voltou para o automático.', 'ok')) : toast('Erro: ' + r.error, 'err');
  refreshCurrent();
}
async function openRestore() {
  if (!S.info.windows) return toast('Só funciona no Windows.', 'warn');
  const info = await api().original_info($('adapter').value);
  const b = $('rOrig'), t = $('rOrigTxt');
  if (info.exists) {
    b.disabled = false;
    t.textContent = info.items.map(i => (info.items.length > 1 ? i.adapter + ': ' : '') + i.text).join(' · ') +
      (info.items[0].saved ? `  (guardado em ${info.items[0].saved})` : '');
  } else {
    b.disabled = true;
    t.textContent = 'Ainda não guardei: ele é guardado sozinho na primeira vez que você troca o DNS pelo Peregrino.';
  }
  $('mRestore').classList.add('show');
}
async function restoreDNS() {
  $('mRestore').classList.remove('show');
  const r = await api().restore($('adapter').value);
  if (r.need_admin) return needAdmin();
  if (r.ok) { sfx('aplicar'); toast('DNS original restaurado.' + (r.missing && r.missing.length ? ` (sem cópia de: ${r.missing.join(', ')})` : ''), 'ok'); }
  else toast('Não consegui restaurar: ' + (r.error || 'erro'), 'err');
  refreshCurrent();
}

/* ---------- filtros de proteção ---------- */
function setFilter(f, save = true) {
  if (S.testing) return toast('Espere o teste terminar para trocar o filtro.', 'warn');
  S.filter = f;
  document.querySelectorAll('#chips [data-f]').forEach(b => b.classList.toggle('on', b.dataset.f === f));
  const h = $('fhint'); const hintTxt = f !== 'todos' ? t('hint_' + f) : '';
  h.textContent = hintTxt; h.className = 'fhint' + (hintTxt ? ' show c-' + f : '');
  render();
  if (save) {
    api().save_setting('filter', f);
    if (f === 'familia') toast('Dica: para ninguém conseguir burlar, coloque esse DNS também no roteador da casa.', 'info');
  }
}

/* ---------- criptografia ---------- */
function paintEnc() { $('tEnc').classList.toggle('on', S.enc); }
async function toggleEnc() {
  if (!S.info.doh_supported) return toast('A criptografia de DNS do Windows só existe no Windows 11.', 'warn');
  S.enc = !S.enc; paintEnc();
  if (!S.info.admin) {
    await api().save_setting('encrypt', S.enc);
    return toast(S.enc ? 'Criptografia ligada: vale na próxima vez que trocar o DNS.' : 'Criptografia desligada.', 'info');
  }
  const r = await api().set_encryption($('adapter').value, S.enc);
  if (r.need_admin) return needAdmin();
  if (!r.ok) toast('Não consegui mudar a criptografia: ' + (r.error || 'erro'), 'err');
  else if (!r.applied) toast(S.enc ? 'Criptografia ligada: vale quando você aplicar um DNS.' : 'Criptografia desligada.', 'info');
  else if (S.enc) r.enc.length ? (sfx('aplicar'), toast('Pronto! Seu DNS agora está criptografado.', 'ok'))
    : toast('O DNS atual não tem versão criptografada. Escolha outro, como Cloudflare, Google, Quad9 ou AdGuard.', 'warn');
  else toast('Criptografia desligada.', 'info');
  refreshCurrent();
}
async function flushDNS() {
  if (!S.info.windows) return toast('Só funciona no Windows.', 'warn');
  const r = await api().flush();
  if (r.need_admin) return needAdmin();
  r.ok ? (sfx('limpar'), toast('Cache DNS limpo.', 'ok')) : toast('Erro: ' + r.error, 'err');
}

/* ---------- Raio-X do DNS ---------- */
const XR_ICO = {
  ok: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M8.5 12.2l2.4 2.4 4.6-5"/></svg>',
  warn: '<svg viewBox="0 0 24 24"><path d="M12 3.5l9 16.5H3z"/><path d="M12 10v4.2"/><circle cx="12" cy="17" r=".8" fill="currentColor" stroke="none"/></svg>',
  err: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/></svg>'
};
async function openXray() {
  $('mXray').classList.add('show');
  $('xrSub').textContent = 'Analisando velocidade, criptografia, sequestro e proteção…';
  $('xrList').innerHTML = '<div class="xr-loading">Verificando sua conexão atual…</div>';
  $('xrAgain').disabled = true;
  try {
    const r = await api().run_xray($('adapter').value);
    const nota = r.score === r.total ? 'Tudo excelente' : r.score >= 3 ? 'Bom, com 1 dica' : 'Atenção recomendada';
    $('xrSub').textContent = `${r.dns} · ${r.score}/${r.total} itens OK (${nota})`;
    $('xrList').innerHTML = (r.checks || []).map(c =>
      `<div class="xr-item ${esc(c.state)}"><span class="xr-ic">${XR_ICO[c.state] || XR_ICO.warn}</span><div><b>${esc(c.title)}</b><small>${esc(c.detail)}</small></div></div>`
    ).join('');
  } catch (e) {
    $('xrSub').textContent = 'Não foi possível concluir o Raio-X agora.';
    $('xrList').innerHTML = '';
  } finally {
    $('xrAgain').disabled = false;
  }
}

/* ---------- Modos prontos (1 clique) ---------- */
async function runMode(mode) {
  if (S.modeBusy || S.testing) return;
  if (!S.info.windows) return toast('A troca de DNS só funciona no Windows.', 'warn');
  S.modeBusy = true;
  const btns = [...document.querySelectorAll('[data-mode]')];
  btns.forEach(b => { b.disabled = true; b.classList.toggle('busy', b.dataset.mode === mode); });
  const labels = { jogo: 'Modo Jogo', blindado: 'Modo Blindado', familia: 'Modo Família' };
  status(`Ativando ${labels[mode] || mode}: escolhendo o servidor mais rápido…`);
  try {
    const r = await api().apply_mode($('adapter').value, mode, S.v6);
    if (r.need_admin) return needAdmin();
    if (!r.ok) return toast('Não consegui ativar o modo: ' + (r.error || 'erro'), 'err');
    sfx('aplicar');
    if (r.cat) setFilter(r.cat, false);
    if (mode !== 'jogo' && S.info.doh_supported) { S.enc = true; paintEnc(); }
    if (r.primary) select(r.primary, true);
    const extra = (r.flushed ? ' · cache limpo' : '') + encNote(r);
    toast(`${r.label} ativado: ${r.server} (${fmt(r.ms)})${extra}`, 'ok');
    status(`✔ ${r.label} ativo: ${r.server} (${fmt(r.ms)})${extra}`);
    refreshCurrent();
  } finally {
    S.modeBusy = false;
    btns.forEach(b => { b.disabled = false; b.classList.remove('busy'); });
  }
}

/* ---------- Piloto automático ---------- */
function paintAuto() { if ($('tAuto')) $('tAuto').classList.toggle('on', S.autopilot); }
async function toggleAuto() {
  if (!S.info.windows) return toast('O piloto automático só funciona no Windows.', 'warn');
  if (!S.info.admin) return needAdmin();
  S.autopilot = !S.autopilot; paintAuto();
  await api().set_autopilot(S.autopilot);
  toast(S.autopilot
    ? 'Piloto automático ligado: se seu DNS falhar ou ficar lento, eu troco sozinho.'
    : 'Piloto automático desligado.', S.autopilot ? 'ok' : 'info');
}
function onAutoPilot(d) { S.autopilot = !!(d && d.autopilot); paintAuto(); }
function onAutoSwitch(d) {
  if (d && d.msg) toast(d.msg, 'ok');
  refreshCurrent();
}
async function searchDNS() {
  if (S.searching || S.testing) return;
  S.searching = true;
  const b = $('bSearch'); b.disabled = true; b.querySelector('span:not(.ico)').textContent = 'Buscando…';
  Sky.set('test');
  hero('Procurando DNS seguros…', 'Testando servidores de empresas conhecidas', '', 0);
  status('Testando servidores DNS de empresas conhecidas…');
  let added = [];
  try { added = await api().search(); } catch (e) { added = []; }
  S.searching = false; b.disabled = false; b.querySelector('span:not(.ico)').textContent = 'Buscar novos';
  if (!added.length) {
    Sky.set('idle'); hero('Nenhum DNS novo', 'Você já tem todos os DNS seguros da lista, ou eles não responderam agora', '', 0);
    return toast('Nenhum DNS seguro novo para adicionar.', 'info');
  }
  S.servers.push(...added); render();
  toast(`Adicionei ${added.length} DNS de empresas conhecidas. Testando a lista…`, 'ok');
  startTest();
}
async function testField(id) {
  const out = $(id + '_r'); out.textContent = '…'; out.style.color = 'var(--muted)';
  const r = await api().test_ip($(id).value);
  if (r.error) { out.textContent = r.error; out.style.color = 'var(--red)'; return; }
  out.textContent = r.ok ? fmt(r.avg) : 'falhou'; out.style.color = color(r.ok ? r.avg : null);
}
function openAdd() {
  ['aN', 'aP', 'aS'].forEach(i => $(i).value = ''); $('aErr').textContent = '';
  $('mAdd').classList.add('show'); setTimeout(() => $('aN').focus(), 50);
}
async function addOk() {
  const r = await api().add($('aN').value, $('aP').value, $('aS').value);
  if (!r.ok) { $('aErr').textContent = r.error; return; }
  $('mAdd').classList.remove('show');
  S.servers.push(r.server); render(); select(r.server.primary, true);
  toast(`${r.server.name} adicionado.`, 'ok');
}
async function removeSel() {
  const s = S.servers.find(x => x.primary === S.sel);
  if (!s) return toast('Clique num servidor da lista primeiro.', 'warn');
  if (!await confirmBox('Remover da lista', `Remover “${s.name}” da lista?`, 'Remover')) return;
  await api().remove(s.primary);
  S.servers = S.servers.filter(x => x !== s); S.sel = null; render();
  toast(`${s.name} removido.`, 'info');
}

/* ---------- som de concluído ---------- */
let AC = null;
const DONE = new Audio('sons/concluido.mp3'); DONE.volume = .9;
function ding() {                                   // toca concluido.mp3; se não tiver, faz um "plim" sintetizado
  try { DONE.currentTime = 0; DONE.play().catch(dingSynth); } catch (e) { dingSynth(); }
}
function dingSynth() {
  try {
    AC = AC || new (window.AudioContext || window.webkitAudioContext)();
    const now = AC.currentTime;
    [[880, 0], [1318.5, .12], [1760, .24]].forEach(([f, d]) => {
      const o = AC.createOscillator(), g = AC.createGain();
      o.type = 'sine'; o.frequency.value = f;
      g.gain.setValueAtTime(0, now + d); g.gain.linearRampToValueAtTime(.18, now + d + .015);
      g.gain.exponentialRampToValueAtTime(.0001, now + d + .55);
      o.connect(g); g.connect(AC.destination); o.start(now + d); o.stop(now + d + .6);
    });
  } catch (e) {}
}

/* ---------- teste de internet ---------- */
const G = { cx: 170, cy: 125, r: 112, a0: -225, a1: 45 };      // arco de 270 graus
const MAXM = 1000, gScale = m => Math.log10(1 + Math.max(0, m)) / Math.log10(1 + MAXM);
function gPt(f, r = G.r) {
  const a = (G.a0 + (G.a1 - G.a0) * f) * Math.PI / 180;
  return [G.cx + r * Math.cos(a), G.cy + r * Math.sin(a)];
}
function gArc(f) {
  if (f <= 0.001) return '';
  const [x0, y0] = gPt(0), [x1, y1] = gPt(f), big = (G.a1 - G.a0) * f > 180 ? 1 : 0;
  return `M${x0} ${y0} A${G.r} ${G.r} 0 ${big} 1 ${x1} ${y1}`;
}
function gInit() {
  $('gTrack').setAttribute('d', gArc(1));
  $('gTicks').innerHTML = [0, 10, 50, 100, 250, 500, 1000].map(m => {
    const [x, y] = gPt(gScale(m), G.r - 28);
    return `<text x="${x}" y="${y + 4}" fill="#5d6878" font-size="11" text-anchor="middle">${m}</text>`;
  }).join('');
}
let gShown = 0, gTarget = 0, gRaf = 0;
function gLoop() {
  gRaf = 0;
  if (!$('mSpeed').classList.contains('show') || document.hidden) return;
  gShown += (gTarget - gShown) * .12;
  const f = gScale(gShown);
  $('gFill').setAttribute('d', gArc(f));
  drawGaugeBird(f);
  $('spVal').textContent = gShown < 10 ? gShown.toFixed(1) : Math.round(gShown);
  gRaf = requestAnimationFrame(gLoop);
}
function startGaugeLoop() { if (!gRaf) gRaf = requestAnimationFrame(gLoop); }
function stopGaugeLoop() { if (gRaf) { cancelAnimationFrame(gRaf); gRaf = 0; } }
// falcão que voa pelo arco do velocímetro (é o ponteiro)
const GB = { img: new Image(), flap: 1, frames: 6 };
GB.img.src = 'imagens/falcao_asas.png';
function drawGaugeBird(f) {
  const cv = $('gBird'); if (!cv) return;
  const dpr = window.devicePixelRatio || 1, W = 420, H = 320, OX = 40, OY = 40;
  if (cv.width !== W * dpr) { cv.width = W * dpr; cv.height = H * dpr; }
  const c = cv.getContext('2d'); c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, H);
  if (!GB.img.complete || !GB.img.naturalWidth) return;
  const a = (G.a0 + (G.a1 - G.a0) * f) * Math.PI / 180;
  const x = G.cx + G.r * Math.cos(a) + OX, y = G.cy + G.r * Math.sin(a) + OY;
  const vx = -Math.sin(a), vy = Math.cos(a);                 // direção do voo (sentido horário)
  // bate as asas mais rápido quanto maior a velocidade
  const sp = Math.min(gShown / 300, 1);
  GB.flap += SP.running ? .18 + sp * .5 : .06;
  const fi = Math.floor(GB.flap) % GB.frames, mix = GB.flap % 1;
  const fw = GB.img.naturalWidth / GB.frames, fh = GB.img.naturalHeight;
  const w = 86, h = w * fh / fw * (720 / 760);
  c.save(); c.translate(x, y);
  if (vx < 0) { c.scale(-1, 1); c.rotate(Math.atan2(vy, -vx)); } else c.rotate(Math.atan2(vy, vx));
  c.shadowColor = 'rgba(140,150,255,.8)'; c.shadowBlur = 14;
  c.drawImage(GB.img, fi * fw, 0, fw, fh, -w * .62, -h * .52, w, h);
  if (mix > .05) { c.shadowBlur = 0; c.globalAlpha = mix * .8;
    c.drawImage(GB.img, ((fi + 1) % GB.frames) * fw, 0, fw, fh, -w * .62, -h * .52, w, h); }
  c.restore();
}
const SP = { running: false };
function openSpeed() { $('mSpeed').classList.add('show'); Sky.pause(true); startGaugeLoop(); }
function closeSpeed() { $('mSpeed').classList.remove('show'); stopGaugeLoop(); Sky.pause(S.paused); }
async function startSpeed() {
  if (SP.running) return;
  SP.running = true; $('spGo').disabled = true; $('spGo').textContent = 'Testando…';
  ['vPing', 'vDown', 'vUp'].forEach(i => $(i).textContent = '—'); $('vJit').textContent = '';
  gTarget = 0;
  const ok = await api().speedtest();
  if (!ok) { SP.running = false; $('spGo').disabled = false; $('spGo').textContent = 'Iniciar teste'; }
}
function mark(id) { ['stPing', 'stDown', 'stUp'].forEach(i => $(i).classList.toggle('on', i === id)); }
const fmtM = m => m < 10 ? m.toFixed(1) : Math.round(m);
function onSpeed(e) {
  if (e.phase === 'find') {
    mark(null); $('spPhase').textContent = 'Procurando o servidor mais próximo…';
    if ($('spNote')) $('spNote').textContent = 'Buscando o servidor mais rápido perto de você…';
  } else if (e.phase === 'server') {
    if ($('spNote') && e.server) $('spNote').textContent = `Servidor selecionado: ${e.server} · usa uns 100 a 500 MB em conexões rápidas`;
  } else if (e.phase === 'ping') {
    mark('stPing'); $('spPhase').textContent = 'Medindo o ping…';
    if (e.ping != null) $('vPing').textContent = e.ping.toFixed(1);
    if (e.jitter != null && (e.done || e.jitter > 0)) $('vJit').textContent = `variação ${e.jitter.toFixed(1)} ms`;
  } else if (e.phase === 'download' || e.phase === 'upload') {
    const down = e.phase === 'download';
    mark(down ? 'stDown' : 'stUp');
    $('spPhase').textContent = down ? 'Testando download…' : 'Testando upload…';
    if (e.done) { $(down ? 'vDown' : 'vUp').textContent = fmtM(e.mbps); }
    else {
      gTarget = e.mbps; $(down ? 'vDown' : 'vUp').textContent = fmtM(e.mbps);
    }
  } else if (e.phase === 'end') {
    SP.running = false; mark(null); gTarget = e.download;
    $('spPhase').textContent = 'Concluído!';
    $('spGo').disabled = false; $('spGo').textContent = 'Testar de novo';
    ding(); toast(`Internet: ↓ ${fmtM(e.download)} Mbps · ↑ ${fmtM(e.upload)} Mbps · ping ${e.ping.toFixed(1)} ms`, 'ok');
  } else if (e.phase === 'error') {
    SP.running = false; mark(null); gTarget = 0;
    $('spPhase').textContent = 'Não consegui testar. Verifique sua conexão.';
    $('spGo').disabled = false; $('spGo').textContent = 'Tentar de novo';
    toast('Erro no teste de internet: ' + e.error, 'err');
  }
}

/* ---------- placa de rede ---------- */
async function loadAdapters() {
  const b = $('bRefresh'); b.classList.remove('spin'); void b.offsetWidth; b.classList.add('spin');
  if (!S.info.windows) { $('adapter').innerHTML = '<option>Só no Windows</option>'; $('adapter').disabled = true; return; }
  const list = await api().adapters();
  const sel = $('adapter'), prev = sel.value;
  const vals = list.length ? [S.info.all_adapters, ...list] : ['Nenhuma placa conectada'];
  sel.innerHTML = vals.map(v => `<option>${esc(v)}</option>`).join('');
  if (vals.includes(prev)) sel.value = prev;
  refreshCurrent();
}
async function refreshCurrent() {
  if (!S.info.windows) return;
  const a = $('adapter').value;
  if (!a || a === 'Nenhuma placa conectada') { $('cur').textContent = '—'; return; }
  const info = api().current_info ? await api().current_info(a) : { addrs: await api().current(a), enc: [] };
  S.active = info.addrs || []; S.encOn = info.enc || [];
  const v4 = S.active.filter(x => !x.includes(':'));
  $('cur').textContent = (v4.length ? v4 : S.active).join(', ') || 'automático';
  $('curLock').classList.toggle('on', S.encOn.length > 0);
  markActive();
}

let updateInfo = null;
function onUpdate(info) {
  if (!info || !info.available) return;
  updateInfo = info;
  const btn = $('bUpdate');
  if (!btn) return;
  const ver = info.version ? ` (${info.version})` : '';
  $('updTxt').textContent = `Atualizar para ${info.version || 'nova versão'}`;
  btn.title = `Baixar e instalar automaticamente a versão${ver}`;
  btn.classList.add('has-update');
  toast(`Nova versão disponível${ver}! Clique no botão verde para atualizar direto.`, 'ok');
}
function updDialog(title, msg, pct, kind, notes = null) {
  $('mUpdate').classList.add('show');
  if (title != null) $('uT').textContent = title;
  if (msg != null) $('uM').textContent = msg;
  if (pct != null) { $('uFill').style.width = pct + '%'; $('uPct').textContent = pct + '%'; }
  const bar = $('uFill').parentElement;
  bar.classList.toggle('ok', kind === 'ok'); bar.classList.toggle('err', kind === 'err');
  $('uAct').style.display = kind ? '' : 'none';
  $('uPct').style.display = kind ? 'none' : '';
  const box = $('uNotes'), dlg = $('mUpdate').querySelector('.dialog');
  if (notes && ((notes.novidades && notes.novidades.length) || (notes.correcoes && notes.correcoes.length))) {
    let html = '';
    if (notes.novidades && notes.novidades.length) {
      html += '<h4 class="n-add">Foi implementado</h4><ul>' +
        notes.novidades.map(t => `<li>${esc(t)}</li>`).join('') + '</ul>';
    }
    if (notes.correcoes && notes.correcoes.length) {
      html += '<h4 class="n-fix">Foi corrigido</h4><ul class="n-fix-list">' +
        notes.correcoes.map(t => `<li>${esc(t)}</li>`).join('') + '</ul>';
    }
    box.innerHTML = html;
    box.classList.add('show');
    dlg.classList.add('has-notes');
  } else {
    box.innerHTML = '';
    box.classList.remove('show');
    dlg.classList.remove('has-notes');
  }
}
function onUpdateProgress(p) {
  const btn = $('bUpdate');
  if (!btn) return;
  if (p.error) {
    btn.disabled = false; btn.classList.remove('spin');
    $('updTxt').textContent = `Atualizar para ${updateInfo ? updateInfo.version : 'nova versão'}`;
    updDialog('Não deu para atualizar', 'Motivo: ' + p.error + '. Tente de novo daqui a pouco.', 100, 'err');
    return;
  }
  if (p.done) {
    btn.classList.remove('spin');
    $('updTxt').textContent = 'Instalando…';
    updDialog('Instalando a nova versão', 'O Peregrino vai fechar e abrir de novo sozinho em alguns segundos.', 100);
    $('uPct').textContent = 'Instalando…';
    return;
  }
  if (typeof p.pct === 'number') {
    $('updTxt').textContent = `Baixando… ${p.pct}%`;
    updDialog(null, 'Baixando e conferindo a nova versão…', p.pct);
  }
}
async function clickUpdate() {
  const btn = $('bUpdate');
  if (!btn) return;
  if (updateInfo && updateInfo.available) {
    btn.disabled = true; btn.classList.add('spin');
    $('updTxt').textContent = 'Baixando… 0%';
    updDialog(`Atualizando para ${updateInfo.version}`, 'Baixando e conferindo a nova versão…', 0);
    if (window.pywebview && window.pywebview.api && window.pywebview.api.install_update) {
      await api().install_update(updateInfo.version, updateInfo.url || '');
    }
    return;
  }
  btn.disabled = true; btn.classList.add('spin');
  $('updTxt').textContent = 'Verificando…';
  try {
    const r = await api().check_update_now();
    if (r && r.available) {
      onUpdate(r);
    } else if (r && r.ok) {
      $('updTxt').textContent = 'Atualizado (' + S.info.version + ')';
      toast(`Você já está na versão mais recente (${S.info.version}).`, 'ok');
      setTimeout(() => { if (!updateInfo) $('updTxt').textContent = 'Atualizações'; }, 3500);
    } else {
      $('updTxt').textContent = 'Atualizações';
      toast('Não foi possível verificar atualizações agora. Verifique sua internet.', 'warn');
    }
  } catch (e) {
    $('updTxt').textContent = 'Atualizações';
    toast('Não foi possível verificar atualizações agora.', 'warn');
  } finally {
    if (!updateInfo) { btn.disabled = false; btn.classList.remove('spin'); }
    else { btn.disabled = false; btn.classList.remove('spin'); }
  }
}

/* ---------- liga tudo ---------- */
function toggle(id, key, cb) {
  $(id).onclick = () => { S[key] = !S[key]; $(id).classList.toggle('on', S[key]); cb && cb(); };
}
async function boot() {
  S.info = await api().init();
  S.servers = S.info.servers;
  $('ver').textContent = S.info.version;
  if ($('crVer')) $('crVer').textContent = S.info.version;
  if ($('abVer')) $('abVer').textContent = String(S.info.version || '').replace(/^v/i, '');
  const pill = $('adminPill');
  const paintAdmin = () => {
    if (!S.info.windows) { pill.className = 'pill off'; pill.querySelector('span').textContent = t('admin_win'); }
    else if (S.info.admin) { pill.className = 'pill ok'; pill.querySelector('span').textContent = t('admin_ok'); }
    else { pill.className = 'pill warn'; pill.querySelector('span').textContent = t('admin_warn'); pill.onclick = () => api().relaunch_admin(); }
  };
  paintAdmin();
  window.onLangChange = () => {
    paintAdmin();
    const h = $('fhint'); const hintTxt = S.filter !== 'todos' ? t('hint_' + S.filter) : '';
    h.textContent = hintTxt; h.className = 'fhint' + (hintTxt ? ' show c-' + S.filter : '');
    render();
    if (!S.testing && !S.modeBusy) status(t('status_ready'));
  };
  if ($('langSel')) $('langSel').onchange = e => applyLang(e.target.value, true);
  applyLang((S.info.settings || {}).lang || '', false);
  if (S.info.updated) {
    updDialog('Atualizado com sucesso!', `Você já está usando o Peregrino DNS ${S.info.updated}.`, 100, 'ok', S.info.release_notes);
    setTimeout(ding, 300);
  }
  $('mUpdate').onclick = e => { if ((e.target.id === 'mUpdate' && $('uAct').style.display !== 'none') || e.target.hasAttribute('data-close')) $('mUpdate').classList.remove('show'); };
  const st = S.info.settings || {};
  S.enc = !!st.encrypt && !!S.info.doh_supported; paintEnc();
  S.autopilot = !!st.autopilot; paintAuto();
  if (!S.info.doh_supported) { $('tEnc').classList.add('na'); $('tEnc').title = 'A criptografia de DNS do Windows só existe no Windows 11.'; }
  document.querySelectorAll('#chips [data-f]').forEach(b => b.onclick = () => setFilter(b.dataset.f));
  setFilter(st.filter || 'todos', false);
  status('Clique em “Testar DNS” para começar.');
  $('bTest').onclick = () => openTipo();
  $('mTipo').onclick = e => { if (e.target.id === 'mTipo' || e.target.closest('[data-close]')) closeTipo(); };
  document.querySelectorAll('#mTipo [data-tipo]').forEach(b => b.onclick = () => {
    closeTipo();
    setFilter(b.dataset.tipo);
    startTest();
  });
  $('mPodium').onclick = e => { if (e.target.id === 'mPodium' || e.target.hasAttribute('data-close')) closePodium(); };
  $('bApply').onclick = () => applyDNS();
  $('bNet').onclick = openSpeed; $('spGo').onclick = startSpeed; gInit();
  $('bXray').onclick = openXray; $('xrAgain').onclick = openXray;
  $('mXray').onclick = e => { if (e.target.id === 'mXray' || e.target.closest('[data-close]')) $('mXray').classList.remove('show'); };
  document.querySelectorAll('[data-mode]').forEach(b => b.onclick = () => runMode(b.dataset.mode));
  if ($('tAuto')) $('tAuto').onclick = toggleAuto;
  $('mSpeed').onclick = e => { if (e.target.id === 'mSpeed' || e.target.hasAttribute('data-close')) closeSpeed(); };
  $('bFlush').onclick = flushDNS;
  $('bReset').onclick = openRestore;
  $('rOrig').onclick = restoreDNS; $('rAuto').onclick = resetDNS;
  $('mRestore').onclick = e => { if (e.target.id === 'mRestore' || e.target.hasAttribute('data-close')) $('mRestore').classList.remove('show'); };
  $('tEnc').onclick = toggleEnc;
  $('bSearch').onclick = searchDNS;
  $('bAdd').onclick = openAdd;
  $('bRemove').onclick = removeSel;
  $('bRefresh').onclick = loadAdapters;
  $('adapter').onchange = refreshCurrent;
  $('aOk').onclick = addOk;
  $('mAdd').onclick = e => { if (e.target.id === 'mAdd' || e.target.hasAttribute('data-close')) $('mAdd').classList.remove('show'); };
  $('bAbout').onclick = () => $('mAbout').classList.add('show');
  if ($('bNotes')) $('bNotes').onclick = () => {
    $('mAbout').classList.remove('show');
    updDialog(`Novidades da versão ${S.info.version}`, 'Veja o que mudou nesta atualização:', 100, 'ok', S.info.release_notes);
  };
  $('mAbout').onclick = e => { if (e.target.id === 'mAbout' || e.target.closest('[data-close]')) $('mAbout').classList.remove('show'); };
  document.querySelectorAll('[data-url]').forEach(a => a.onclick = e => {
    e.preventDefault();
    const u = a.dataset.url;
    if (window.pywebview && window.pywebview.api && window.pywebview.api.open_url) api().open_url(u);
    else window.open(u, '_blank', 'noopener');
  });
  ['aN', 'aP', 'aS'].forEach(i => $(i).onkeydown = e => e.key === 'Enter' && addOk());
  document.querySelectorAll('[data-test]').forEach(b => b.onclick = () => testField(b.dataset.test));
  toggle('tV6', 'v6');
  document.querySelectorAll('#ctx [data-act]').forEach(b => b.onclick = () => ctxAction(b.dataset.act));
  document.addEventListener('click', e => { if (!e.target.closest('#ctx')) closeCtx(); });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      closeCtx();
      $('mAbout').classList.remove('show');
      $('mAdd').classList.remove('show');
      $('mRestore').classList.remove('show');
      $('mXray').classList.remove('show');
      closeTipo();
      closePodium();
      if (!SP.running) closeSpeed();
    }
  });
  document.addEventListener('contextmenu', e => { if (!e.target.closest('.row') && !e.target.closest('input')) e.preventDefault(); });
  $('list').addEventListener('scroll', closeCtx);
  toggle('tCustom', 'custom', () => { $('custom').classList.toggle('off', !S.custom); syncButtons(); });
  loadAdapters();
  if ($('bUpdate')) $('bUpdate').onclick = clickUpdate;
  if (S.info.windows) setInterval(() => { if (!S.testing && !S.paused && !document.hidden) refreshCurrent(); }, 5000);   // DNS atual sempre em dia
  if (window.pywebview && window.pywebview.api && window.pywebview.api.check_update) {
    api().check_update();
    setInterval(() => { if (!updateInfo) api().check_update(); }, 30 * 60 * 1000);
  }
}
function setPaused(v) {
  S.paused = !!v;
  Sky.pause(S.paused || $('mSpeed').classList.contains('show'));
  if (S.paused) stopGaugeLoop();
  else {
    if ($('mSpeed').classList.contains('show')) startGaugeLoop();
    if (!S.testing) refreshCurrent();
  }
}
window.app = { onResult, onTestDone, onSpeed, onUpdate, onUpdateProgress, setPaused, onAutoPilot, onAutoSwitch };
if (window.pywebview && window.pywebview.api && window.pywebview.api.init) boot();
else window.addEventListener('pywebviewready', boot);
