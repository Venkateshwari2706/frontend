async function api(url, options={}) {
  const response = await fetch(url, {headers: {'Content-Type':'application/json'}, ...options});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Something went wrong');
  return data;
}
function safe(value) { return String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
function duration(seconds) { const s=Number(seconds||0); return `${Math.floor(s/60)} min ${s%60} sec`; }
function statusTag(status) {
  const cls = String(status).toLowerCase().includes('complete') ? 'success' :
    (String(status).toLowerCase().includes('deliver') ? 'success' :
    (String(status).toLowerCase().includes('fail') || String(status).toLowerCase().includes('miss') ? 'danger' : 'pending'));
  return `<span class="status ${cls}">${safe(status)}</span>`;
}
async function loadStats() {
  try {
    const d=await api('/api/stats');
    const set=(id,v)=>{const el=document.getElementById(id);if(el)el.textContent=v;};
    set('totalCitizens',d.total_citizens);set('totalCalls',d.total_calls);set('completedCalls',d.completed_calls);
    set('smsDelivered',d.sms_delivered);set('smsTotal',d.sms_total);set('legendCompleted',d.completed_calls);
    set('legendPending',d.pending_calls);set('legendFailed',d.failed_calls);set('totalDuration',duration(d.total_duration));
    const pct=d.total_calls?Math.round(d.completed_calls/d.total_calls*100):0;
    set('achievementPercent',pct+'%');
    const bar=document.getElementById('achievementBar');if(bar)bar.style.width=pct+'%';
  } catch(e) { console.error(e); }
}
let citizenCache=[];
async function loadCitizens() {
  try {
    citizenCache=await api('/api/citizens');
    renderCitizens(citizenCache);
    const select=document.getElementById('callCitizen');
    if(select) select.innerHTML='<option value="">Select a consented citizen</option>'+citizenCache.filter(c=>c.consent).map(c=>`<option value="${c.id}">${safe(c.citizen_code)} — ${safe(c.name)}</option>`).join('');
  } catch(e) { console.error(e); }
}
function renderCitizens(rows) {
  const body=document.getElementById('citizenRows'); if(!body)return;
  body.innerHTML=rows.length?rows.map(c=>`<tr><td><b>${safe(c.citizen_code)}</b></td><td>${safe(c.name)}</td><td>${safe(c.phone)}</td><td>${safe(c.age)}</td><td>${safe(c.village)}</td><td>${safe(c.language)}</td><td>${c.consent?'Yes':'No'}</td></tr>`).join(''):'<tr><td colspan="7">No citizens registered yet.</td></tr>';
}
function filterCitizens(e) { const q=e.target.value.toLowerCase();renderCitizens(citizenCache.filter(c=>[c.citizen_code,c.name,c.phone,c.village].some(v=>String(v||'').toLowerCase().includes(q)))); }
async function registerCitizen(e) {
  e.preventDefault(); const form=e.target; const f=new FormData(form);
  const payload={name:f.get('name'),phone:f.get('phone'),age:f.get('age'),village:f.get('village'),occupation:f.get('occupation'),language:f.get('language'),consent:form.elements.consent.checked};
  const msg=document.getElementById('formMessage');
  try { const d=await api('/api/citizens',{method:'POST',body:JSON.stringify(payload)});msg.textContent=`Registered successfully. Citizen ID: ${d.citizen_code}`;msg.className='form-message good';form.reset();await loadCitizens(); }
  catch(err){msg.textContent=err.message;msg.className='form-message bad';}
}
async function loadCalls() {
  const body=document.getElementById('callRows');if(!body)return;
  try { const rows=await api('/api/calls');body.innerHTML=rows.length?rows.map(c=>`<tr><td><b>${safe(c.call_code)}</b></td><td>${safe(c.citizen_code)}</td><td>${safe(c.name)}</td><td>${safe(c.phone)}</td><td>${safe(c.started_at)}</td><td>${duration(c.duration_seconds)}</td><td>${statusTag(c.status)}</td><td>${c.status==='Pending (demo)'?`<button class="btn tiny primary" onclick="completeDemo(${c.id})">Complete demo</button>`:'—'}</td></tr>`).join(''):'<tr><td colspan="8">No calls recorded yet.</td></tr>'; }
  catch(e){body.innerHTML=`<tr><td colspan="8">${safe(e.message)}</td></tr>`;}
}
async function loadCallPage(){await loadCitizens();await loadCalls();}
async function createDemoCall(e){e.preventDefault();const msg=document.getElementById('callMessage');try{const d=await api('/api/calls',{method:'POST',body:JSON.stringify({citizen_id:document.getElementById('callCitizen').value})});msg.textContent=d.message+' '+d.call_code;await loadCalls();await loadStats();}catch(err){msg.textContent=err.message;}}
async function completeDemo(id){try{const d=await api(`/api/demo-complete-call/${id}`,{method:'POST'});alert(d.message);await loadCalls();await loadStats();}catch(e){alert(e.message);}}
async function loadSchemes(){const box=document.getElementById('schemeCards');try{const rows=await api('/api/schemes');box.innerHTML=rows.map(s=>`<article class="panel scheme-card"><span class="tag">SAMPLE RECORD</span><h3>${safe(s.name)}</h3><p>${safe(s.description)}</p><h4>Eligibility</h4><p>${safe(s.eligibility)}</p><h4>Required documents</h4><p>${safe(s.documents)}</p><h4>Where to visit</h4><p>${safe(s.office)}</p><h4>Official source</h4><p>${safe(s.source)}</p></article>`).join('');}catch(e){box.textContent=e.message;}}
async function loadSummaries(){const box=document.getElementById('summaryCards');try{const rows=await api('/api/summaries');box.innerHTML=rows.length?rows.map(s=>`<article class="panel"><div class="panel-heading"><div><h3>${safe(s.citizen_code)} · ${safe(s.name)}</h3><p class="muted">${safe(s.call_code)}</p></div>${statusTag('Summary saved')}</div><h4>Conversation summary</h4><p>${safe(s.summary)}</p><h4>Citizen interest</h4><p>${safe(s.interest)}</p><h4>Follow-up</h4><p>${safe(s.follow_up)}</p></article>`).join(''):'<div class="panel empty">No call summaries yet. Complete a demo call to create one.</div>';}catch(e){box.textContent=e.message;}}
async function loadSms(){const body=document.getElementById('smsRows');try{const rows=await api('/api/sms');body.innerHTML=rows.length?rows.map(s=>`<tr><td><b>${safe(s.sms_code)}</b></td><td>${safe(s.citizen_code)}</td><td>${safe(s.name)}</td><td>${safe(s.call_code||'—')}</td><td class="message-cell">${safe(s.message)}</td><td>${safe(s.created_at)}</td><td>${statusTag(s.status)}</td></tr>`).join(''):'<tr><td colspan="7">No SMS records yet.</td></tr>';}catch(e){body.innerHTML=`<tr><td colspan="7">${safe(e.message)}</td></tr>`;}}
