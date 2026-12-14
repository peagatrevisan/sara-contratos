// SARA – interface (sem frameworks)
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const BRL = (v) => v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const MI = (v) => v == null ? '—' : (v >= 1e6 ? 'R$ ' + (v / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + ' mi' : BRL(v));
const N = (v) => (v ?? 0).toLocaleString('pt-BR');
const PCT = (a, b) => b ? (a / b * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + '%' : '—';
const DATA = (iso) => iso ? iso.slice(0, 10).split('-').reverse().join('/') : '—';
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const faixaCls = (f) => ({ '≤30 dias': 'f30', '≤90 dias': 'f90', '≤120 dias': 'f120', '≤180 dias': 'f180' }[f] || 'f999');
const store = { get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d } catch { return d } }, set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)) } catch { } } };

async function api(url, opt = {}) {
  const r = await fetch(url, opt);
  const t = await r.text(); let j; try { j = JSON.parse(t) } catch { j = { detail: t } }
  if (!r.ok) throw new Error(j.detail || r.statusText);
  return j;
}
const post = (url, body) => api(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

let STATUS = {}, PAINEL = { contratos: [], cards: {} }, DOC = null;

// ---------------------------------------------------------------- abas ---
$$('.tab').forEach((b) => b.onclick = () => ir(b.dataset.tab));
$$('[data-goto]').forEach((b) => b.onclick = () => ir(b.dataset.goto));
function ir(t) { $$('.tab').forEach((x) => x.classList.toggle('on', x.dataset.tab === t)); $$('.view').forEach((v) => v.classList.toggle('on', v.id === 'tab-' + t)); if (t === 'fontes') statusBases(); }

// ---------------------------------------------------------------- status ---
async function carregarStatus() {
  STATUS = await api('/api/status');
  $('#ref').value = store.get('ref', STATUS.hoje);
  $('#email').value = store.get('email', STATUS.email_padrao);
  $('#cnpj').value = STATUS.cnpj_padrao; $('#unidade').value = STATUS.unidade_padrao;
  $('#btnEnviar').disabled = !STATUS.smtp;
  $('#btnEnviar').title = STATUS.smtp ? 'Envia pelo SMTP configurado no .env' : 'Configure o SMTP no .env para envio automático';
  $('#sideStatus').innerHTML = `<b>Bases</b><br>dados.sc.gov.br: ${N(STATUS.base_sc)}<br>PNCP: ${N(STATUS.base_pncp)}<br><br>
    <b>E-mail</b> ${STATUS.smtp ? 'SMTP ativo' : 'links Outlook/Gmail'}<br><b>IA</b> ${STATUS.llm ? 'ativa (revisar)' : 'desligada – só regras'}`;
}

// --------------------------------------------------------------- painel ---
async function carregarPainel() {
  store.set('ref', $('#ref').value);
  PAINEL = await api(`/api/painel?ref=${$('#ref').value}&fonte=${$('#fonte').value}`);
  const vazio = !PAINEL.contratos.length && !STATUS.base_sc && !STATUS.base_pncp;
  $('#vazio').classList.toggle('hidden', !vazio); $('#painel').classList.toggle('hidden', vazio);
  const c = PAINEL.cards, v = c.vigentes;
  $('#refInfo').textContent = `Data de referência ${DATA(PAINEL.ref)} · fonte: ${$('#fonte').selectedOptions[0].text}`;
  const card = (t, n, cls = '', pct = true) => `<div class="card ${cls}"><span>${t}</span><b>${n}</b>${pct ? `<span class="pct">${pct === true ? '' : pct}</span>` : ''}</div>`;
  $('#cards').innerHTML =
    card('Contratos vigentes', N(v), 'dark', '100% da base') +
    card('Vencem em até 30 dias', N(c.ate_30), 'acc', PCT(c.ate_30, v) + ' dos vigentes') +
    card('Até 90 dias', N(c.ate_90), '', PCT(c.ate_90, v) + ' dos vigentes') +
    card('Até 120 dias', N(c.ate_120), '', PCT(c.ate_120, v) + ' dos vigentes') +
    card('Até 180 dias (janela da norma)', N(c.ate_180), '', PCT(c.ate_180, v) + ' dos vigentes') +
    card('Alta criticidade em 30 dias', N(c.alta_30), '', 'sugestão por regra') +
    card('Valor que vence em 120 dias', MI(c.valor_120), '', 'soma do valor atual');
  tabela(); enviados(); prepararAlerta();
}

function filtrados() {
  const fx = $('#fFaixa').value, cr = $('#fCrit').value, ca = $('#fCat').value, q = $('#fBusca').value.toLowerCase(), o = $('#ordem').value;
  let l = PAINEL.contratos.filter((c) => (!fx || c.faixa === fx) && (!cr || c.criticidade === cr) && (!ca || c.categoria === ca) &&
    (!q || [c.objeto, c.numero, c.fornecedor].join(' ').toLowerCase().includes(q)));
  if (o === 'score') l = l.slice().sort((a, b) => b.score - a.score);
  if (o === 'valor') l = l.slice().sort((a, b) => (b.valor || 0) - (a.valor || 0));
  return l;
}

function tabela() {
  const l = filtrados();
  $('#tabela tbody').innerHTML = l.slice(0, 600).map((c, i) => `<tr data-i="${PAINEL.contratos.indexOf(c)}">
    <td class="r"><b>${c.dias}</b></td><td><span class="pill ${faixaCls(c.faixa)}">${c.faixa}</span></td><td>${esc(c.numero)}</td>
    <td class="obj">${esc((c.objeto || '').slice(0, 110))}${(c.objeto || '').length > 110 ? '…' : ''}</td><td>${esc(c.fornecedor)}</td>
    <td class="r">${BRL(c.valor)}</td><td><span class="pill c${c.criticidade}">${c.criticidade}</span></td><td class="r">${c.score.toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})}</td><td class="small">${c.fonte}</td></tr>`).join('');
  $('#contagem').textContent = `${N(l.length)} contratos no filtro${l.length > 600 ? ' (mostrando os 600 primeiros)' : ''}. Criticidade e categoria: sugestão por regra, revisar.`;
  $$('#tabela tbody tr').forEach((tr) => tr.onclick = () => detalhe(PAINEL.contratos[+tr.dataset.i]));
}
['#fFaixa', '#fCrit', '#fCat', '#ordem'].forEach((s) => $(s).onchange = tabela);
$('#fBusca').oninput = tabela;
$('#ref').onchange = carregarPainel; $('#fonte').onchange = carregarPainel;
$('#btnRecorte').onclick = () => { $('#ref').value = '2026-12-11'; carregarPainel(); };

function enviados() {
  const l = PAINEL.enviados || [];
  $('#enviados').innerHTML = !l.length ? 'Nenhum contrato enviado ainda. Use a aba “Ler contrato (PDF)”.' :
    l.map((e) => `<div class="env"><div><b>${esc(e.tipo || 'Documento')} ${esc(e.numero || '')}</b> · ${esc((e.objeto || '').slice(0, 90))}<br>
      <span class="muted small">Fim: ${DATA(e.fim)} · Valor: ${BRL(e.valor)} · ${esc(e.arquivo || '')} · não entra nos cartões</span></div>
      <button class="ghost sm" data-del="${e.id}">Remover</button></div>`).join('');
  $$('[data-del]').forEach((b) => b.onclick = async () => { await api('/api/enviados/' + b.dataset.del, { method: 'DELETE' }); carregarPainel(); });
}

// ---------------------------------------------------------------- detalhe ---
function detalhe(c) {
  $('#det').innerHTML = `<div class="det"><span class="pill ${faixaCls(c.faixa)}">${c.faixa} · ${c.dias} dias</span>
    <h2>Contrato ${esc(c.numero)}</h2><p>${esc(c.objeto)}</p>
    <div class="kv"><span>Fornecedor</span><b>${esc(c.fornecedor)}</b><span>Valor atual</span><b>${BRL(c.valor)}</b>
    <span>Fim da vigência</span><b>${DATA(c.fim)}</b><span>Unidade</span><b>${esc(c.unidade)}</b><span>Categoria</span><b>${c.categoria}</b>
    <span>Score</span><b>${c.score.toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2})}</b><span>Fonte</span><b>${c.fonte}${c.link ? ` · <a href="${c.link}" target="_blank">ver no PNCP</a>` : ''}</b></div>
    <div class="tagrow"><span class="tag regra">Regra</span><span class="pill c${c.criticidade}">${c.criticidade}</span></div>
    <p class="small muted">Por quê: ${esc(c.criticidade_motivo)}</p><p><b>Ação sugerida:</b> ${esc(c.acao)}</p>
    <div class="legal">Se este contrato vencer sem renovação ou nova contratação, o órgão pode ter de recorrer à contratação emergencial (Lei 14.133/2021, art. 75, VIII), que não pode ser prorrogada.</div>
    <div class="btns"><button class="ghost" id="btnIA" ${STATUS.llm ? '' : 'disabled title="Configure ANTHROPIC_API_KEY no .env"'}>Triar com IA</button>
    <button class="primary" id="btnUm">Enviar alerta deste contrato</button></div><div id="iaRes"></div><p class="msg" id="msgUm"></p></div>`;
  $('#drawer').classList.add('on');
  $('#btnIA').onclick = async () => { $('#iaRes').innerHTML = '<p class="muted">Consultando a IA…</p>';
    try { const r = await post('/api/triagem', c); $('#iaRes').innerHTML = `<div class="parecer"><span class="tag ia">${esc(r.fonte)}</span>
      <p><b>${esc(r.criticidade)}</b> · ${esc(r.justificativa)}</p><p>${esc(r.risco_se_vencer || '')}</p><p><b>Ação:</b> ${esc(r.acao)}</p></div>`; }
    catch (e) { $('#iaRes').innerHTML = `<p class="msg err">${esc(e.message)}</p>`; } };
  $('#btnUm').onclick = () => alertar({ ids: [c.id] }, '#msgUm', true);
}
$('#fechar').onclick = () => $('#drawer').classList.remove('on');
$('#drawer').onclick = (e) => { if (e.target.id === 'drawer') $('#drawer').classList.remove('on'); };

// ---------------------------------------------------------------- alerta ---
async function alertar(extra, alvoMsg, abrir) {
  store.set('email', $('#email').value);
  const enviar = STATUS.smtp;
  try {
    const r = await post('/api/alerta', { destinatario: $('#email').value, limite_dias: +$('#limite').value, ref: $('#ref').value, fonte: $('#fonte').value, enviar, ...extra });
    if (r.enviado) { $(alvoMsg).className = 'msg ok'; $(alvoMsg).textContent = `E-mail enviado para ${$('#email').value} (${r.quantidade} contrato(s)).`; }
    else { $(alvoMsg).className = 'msg'; $(alvoMsg).innerHTML = `${r.erro ? esc(r.erro) + ' ' : ''}<a href="${r.gmail}" target="_blank">Abrir no Gmail</a> · <a href="${r.mailto}">Abrir no Outlook</a>`;
      if (abrir && !enviar) window.open(r.gmail, '_blank'); }
    return r;
  } catch (e) { $(alvoMsg).className = 'msg err'; $(alvoMsg).textContent = e.message; }
}
async function prepararAlerta() {
  try { const r = await post('/api/alerta', { destinatario: $('#email').value, limite_dias: +$('#limite').value, ref: $('#ref').value, fonte: $('#fonte').value, enviar: false });
    $('#lnkGmail').href = r.gmail; $('#lnkOutlook').href = r.mailto; $('#msgAlerta').className = 'msg'; $('#msgAlerta').textContent = `${r.quantidade} contrato(s) entram no alerta.`; }
  catch { $('#lnkGmail').removeAttribute('href'); $('#lnkOutlook').removeAttribute('href'); $('#msgAlerta').textContent = 'Nenhum contrato nesse prazo.'; }
}
$('#limite').onchange = prepararAlerta; $('#email').onchange = () => { store.set('email', $('#email').value); prepararAlerta(); };
$('#btnEnviar').onclick = () => alertar({}, '#msgAlerta', false);

// ---------------------------------------------------------------- PDF ---
const drop = $('#drop');
['dragover', 'dragenter'].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add('over'); }));
['dragleave', 'drop'].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove('over'); }));
drop.addEventListener('drop', (e) => e.dataTransfer.files[0] && lerPdf(e.dataTransfer.files[0]));
$('#pdf').onchange = (e) => e.target.files[0] && lerPdf(e.target.files[0]);

async function lerPdf(f) {
  $('#msgPdf').className = 'msg'; $('#msgPdf').textContent = `Lendo ${f.name} (${(f.size / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MB)…`;
  $('#resPdf').classList.add('hidden'); $('#parecer').innerHTML = '';
  const fd = new FormData(); fd.append('arquivo', f);
  try { DOC = await api('/api/pdf/ler', { method: 'POST', body: fd }); }
  catch (e) { $('#msgPdf').className = 'msg err'; $('#msgPdf').textContent = e.message; return; }
  $('#msgPdf').className = 'msg ok'; $('#msgPdf').textContent = `${f.name} lido.`;
  $('#tipoDoc').textContent = DOC.tipo; $('#pagDoc').textContent = `${DOC.paginas} páginas`;
  const f2 = (t, v, cls = '') => `<div class="f ${cls}"><span>${t}</span><b>${v ?? '—'}</b></div>`;
  $('#campos').innerHTML = f2('Número', esc(DOC.numero)) + f2('Processo', esc(DOC.processo)) + f2('CNPJ da contratada', esc(DOC.cnpj_contratada)) +
    f2('Contratada', esc(DOC.contratada || (DOC.tipo === 'Termo de Referência' ? 'ainda não definida (TR)' : null))) +
    f2(DOC.tipo === 'Termo de Referência' ? 'Custo mensal estimado' : 'Preço mensal', BRL(DOC.preco_mensal)) +
    f2(DOC.tipo === 'Termo de Referência' ? 'Valor total estimado' : 'Total no período', BRL(DOC.valor_total ?? DOC.valor_estimado)) +
    f2('Vigência', DOC.vigencia_meses ? DOC.vigencia_meses + ' meses' : null) + f2('Prorrogável até', DOC.prorrogavel_ate_anos ? DOC.prorrogavel_ate_anos + ' anos' : null) +
    f2('Objeto', esc(DOC.objeto), 'wide');
  $('#avisos').innerHTML = DOC.avisos.map((a) => `<div class="aviso">${esc(a)}</div>`).join('');
  $('#boxPub').classList.toggle('hidden', !(DOC.conta_da_publicacao && !DOC.fim));
  $('#trechos').innerHTML = [...DOC.trechos_vigencia, ...DOC.trechos_prorrogacao].filter((v, i, a) => a.indexOf(v) === i).map((t) => `<div class="trecho">“${esc(t)}”</div>`).join('') || '<p class="muted">Nenhuma cláusula de vigência ou prorrogação encontrada.</p>';
  await calcularPrazo();
}
$('#pub').onchange = calcularPrazo;
async function calcularPrazo() {
  const r = await post('/api/pdf/prazo', { id: DOC.id, campos: DOC, publicacao: $('#pub').value || null, ref: $('#ref').value });
  DOC._prazo = r;
  const f2 = (t, v, cls = '') => `<div class="f ${cls}"><span>${t}</span><b>${v}</b></div>`;
  $('#prazo').innerHTML = f2('Fim da vigência', r.fim ? DATA(r.fim) : (DOC.conta_da_publicacao ? 'informe a publicação' : 'não encontrado')) +
    f2('Dias restantes', r.dias ?? '—') + f2('Faixa', r.faixa ? `<span class="pill ${faixaCls(r.faixa)}">${r.faixa}</span>` : '—') + f2('Ação (regra)', esc(r.acao), '');
  $('#resPdf').classList.remove('hidden');
}
$('#btnParecer').onclick = async () => {
  $('#parecer').innerHTML = '<p class="muted">Gerando parecer…</p>';
  try { const p = await post('/api/pdf/parecer', { id: DOC.id, campos: DOC, publicacao: $('#pub').value || null, ref: $('#ref').value });
    const ia = p.fonte.startsWith('LLM');
    $('#parecer').innerHTML = `<div class="parecer"><span class="tag ${ia ? 'ia' : 'regra'}">${esc(p.fonte)}</span>
      <h4>Resumo</h4><p>${esc(p.resumo)}</p><h4>O que fazer</h4><p>${esc(p.acao)}</p>
      <h4>Riscos</h4><ul>${(p.riscos || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
      <h4>Checklist do gestor</h4><ul>${(p.checklist || []).map((x) => `<li>${esc(x)}</li>`).join('')}</ul>
      <p class="small muted">Base legal: ${(p.base_legal || []).map(esc).join('; ')}. ${ia ? 'Sugestão da IA: o gestor confere antes de agir.' : 'Sem IA: configure ANTHROPIC_API_KEY no .env para parecer por LLM.'}</p></div>`; }
  catch (e) { $('#parecer').innerHTML = `<p class="msg err">${esc(e.message)}</p>`; }
};
$('#btnAdd').onclick = async () => {
  await post('/api/enviados', { campos: DOC, publicacao: $('#pub').value || null, arquivo: DOC.arquivo });
  $('#msgPdf').className = 'msg ok'; $('#msgPdf').textContent = 'Adicionado ao painel, na seção “Enviados pelo gestor”.'; carregarPainel();
};

// ---------------------------------------------------------------- fontes ---
$('#btnPncp').onclick = async () => {
  $('#btnPncp').disabled = true; $('#log').textContent = 'Iniciando…';
  const t = setInterval(async () => { try { $('#log').textContent = (await api('/api/log')).join('\n'); $('#log').scrollTop = 1e9; } catch { } }, 1500);
  try { const r = await post('/api/fontes/pncp/sincronizar', { cnpj: $('#cnpj').value, anos: +$('#anos').value });
    $('#log').textContent += `\nConcluído: ${N(r.contratos)} contratos.`; await carregarStatus(); await carregarPainel(); statusBases(); }
  catch (e) { $('#log').textContent += '\n' + e.message; }
  finally { clearInterval(t); $('#btnPncp').disabled = false; }
};
$('#btnMeta').onclick = async () => {
  $('#meta').textContent = 'Consultando a API do portal…';
  try { const m = await api('/api/fontes/sc');
    $('#meta').innerHTML = `<p><b>${esc(m.titulo)}</b> · metadados atualizados em ${esc((m.atualizado || '').replace('T', ' ').slice(0, 16))}</p>` +
      m.recursos.filter((r) => /json|csv/i.test(r.formato || '')).slice(0, 6).map((r) => `<div>• <a href="${r.url}" target="_blank">${esc(r.nome)}</a> (${esc(r.formato)}) – ${esc((r.atualizado || '').slice(0, 10))}</div>`).join('') +
      `<p><a href="${m.pagina}" target="_blank">Abrir o conjunto no portal</a></p>`; }
  catch (e) { $('#meta').innerHTML = `<span class="msg err">${esc(e.message)}</span>`; }
};
$('#arqSc').onchange = async (e) => {
  const f = e.target.files[0]; if (!f) return;
  $('#msgSc').className = 'msg'; $('#msgSc').textContent = `Lendo ${f.name}…`;
  const fd = new FormData(); fd.append('arquivo', f);
  try { const r = await api('/api/fontes/sc/arquivo?unidade=' + encodeURIComponent($('#unidade').value), { method: 'POST', body: fd });
    $('#msgSc').className = 'msg ok'; $('#msgSc').textContent = `${N(r.registros_lidos)} registros lidos, ${N(r.salvos)} salvos para a unidade filtrada.`;
    await carregarStatus(); await carregarPainel(); statusBases(); }
  catch (er) { $('#msgSc').className = 'msg err'; $('#msgSc').textContent = er.message; }
};
async function statusBases() {
  const s = await api('/api/status'), m = s.meta || {};
  $('#statusBases').innerHTML = `<h3>Bases carregadas</h3>
    <div>dados.sc.gov.br: <b>${N(s.base_sc)}</b> contratos${m.sc ? ` · arquivo ${esc(m.sc.arquivo)} · unidade “${esc(m.sc.unidade)}” · carregado em ${esc(m.sc.carregado_em.replace('T', ' '))}` : ''}</div>
    <div>PNCP: <b>${N(s.base_pncp)}</b> contratos${m.pncp ? ` · CNPJ ${esc(m.pncp.cnpj)} desde ${DATA(m.pncp.desde)} · sincronizado em ${esc(m.pncp.sincronizado_em.replace('T', ' '))}` : ''}</div>`;
}

// ---------------------------------------------------------------- início ---
(async () => { await carregarStatus(); await carregarPainel(); })();
