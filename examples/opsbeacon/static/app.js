const $ = (s) => document.querySelector(s);
let incidents = [], filter = 'all';
const esc = (v = '') => String(v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const ago = (iso) => { const sec = Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 1000)); if(sec < 60) return 'just now'; if(sec < 3600) return `${Math.floor(sec/60)}m ago`; if(sec < 86400) return `${Math.floor(sec/3600)}h ago`; return `${Math.floor(sec/86400)}d ago`; };
async function api(path, options = {}) { const r = await fetch(path, {headers:{'Content-Type':'application/json'},...options}); const d = await r.json(); if(!r.ok) throw new Error(d.error || 'Request failed'); return d; }
function render() {
  const active = incidents.filter(i => i.status !== 'resolved').length;
  const critical = incidents.filter(i => i.severity === 'critical' && i.status !== 'resolved').length;
  const mitigated = incidents.filter(i => i.status === 'mitigated').length;
  $('#metrics').innerHTML = `<article class="metric"><div class="metric-label">OPEN INCIDENTS <span class="metric-icon indigo">◈</span></div><div class="metric-value">${active}<small>active</small></div><div class="metric-note">Across all monitored services</div></article><article class="metric"><div class="metric-label">CRITICAL <span class="metric-icon red">↗</span></div><div class="metric-value">${critical}<small>need immediate response</small></div><div class="metric-note ${critical?'warn':''}">${critical?'Review the response owner':'No critical incidents'}</div></article><article class="metric"><div class="metric-label">MITIGATED <span class="metric-icon amber">✓</span></div><div class="metric-value">${mitigated}<small>monitoring</small></div><div class="metric-note">Keep watch until resolved</div></article><article class="metric"><div class="metric-label">SERVICES AFFECTED <span class="metric-icon blue">⌘</span></div><div class="metric-value">${new Set(incidents.filter(i=>i.status!=='resolved').map(i=>i.service)).size}<small>services</small></div><div class="metric-note">Unique services with active incidents</div></article>`;
  $('#all-count').textContent = incidents.length;
  const term = $('#search').value.toLowerCase();
  const shown = incidents.filter(i => (filter==='all' || (filter==='active' && i.status!=='resolved') || (filter==='resolved' && i.status==='resolved')) && `${i.title} ${i.service} ${i.owner}`.toLowerCase().includes(term));
  $('#incident-rows').innerHTML = shown.map(i => `<tr><td><div class="incident-title"><span class="incident-symbol ${i.severity}">${i.severity==='critical'?'!':i.severity==='high'?'▲':'◉'}</span><span><b>${esc(i.title)}</b><small>#${esc(i.id)} · opened ${ago(i.created_at)}</small></span></div></td><td><span class="service-icon">${esc(i.service.slice(0,1).toUpperCase())}</span>${esc(i.service)}</td><td><span class="severity ${i.severity}"><i></i>${i.severity}</span></td><td><select class="status-select ${i.status}" data-id="${esc(i.id)}" aria-label="Change status for ${esc(i.title)}">${['open','investigating','mitigated','resolved'].map(s=>`<option ${i.status===s?'selected':''}>${s}</option>`).join('')}</select></td><td><span class="owner"><span class="owner-avatar">${esc(i.owner.slice(0,1).toUpperCase())}</span>${esc(i.owner)}</span></td><td class="time">${ago(i.updated_at)}</td><td><button class="row-more" data-events="${esc(i.id)}" aria-label="View incident history">•••</button></td></tr>`).join('');
  $('#empty').hidden = shown.length !== 0;
  $('.table-wrap').hidden = shown.length === 0;
  $('#showing').textContent = `Showing ${shown.length} of ${incidents.length} incidents`;
  document.querySelectorAll('.status-select').forEach(s => s.onchange = async () => { try { await api(`/api/incidents/${s.dataset.id}`,{method:'PATCH',body:JSON.stringify({status:s.value})}); await load(); } catch(e){ alert(e.message); } });
  document.querySelectorAll('[data-events]').forEach(b => b.onclick = async () => { const ev=await api(`/api/incidents/${b.dataset.events}/events`); alert(ev.map(x=>`${new Date(x.created_at).toLocaleString()} — ${x.detail}`).join('\n') || 'No activity yet'); });
}
async function load() { try { incidents=await api('/api/incidents'); $('#api-state').textContent='healthy'; $('#api-state').className='healthy'; render(); } catch(e) { $('#api-state').textContent='unavailable'; $('#api-state').className='unhealthy'; } }
document.querySelectorAll('.tab').forEach(t=>t.onclick=()=>{document.querySelectorAll('.tab').forEach(x=>x.classList.remove('selected'));t.classList.add('selected');filter=t.dataset.filter;render();});
$('#search').oninput=render;
const dialog=$('#incident-dialog');
$('#new-button').onclick=()=>dialog.showModal(); $('#close-dialog').onclick=$('#cancel-dialog').onclick=()=>dialog.close();
$('#incident-form').onsubmit=async e=>{e.preventDefault();const body=Object.fromEntries(new FormData(e.target));try{await api('/api/incidents',{method:'POST',body:JSON.stringify(body)});dialog.close();e.target.reset();$('#form-error').textContent='';await load();}catch(err){$('#form-error').textContent=err.message;}};
load(); setInterval(load,15000);
