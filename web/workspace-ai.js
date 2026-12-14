const renderManualResearch=renderResearch;
const aiState={caseId:null,provider:'openai',selected:new Map(),drafts:new Map(),timer:null,generation:0};
const aiNames={codex:'Codex',anthropic:'Claude',gemini:'Gemini',openai:'OpenAI API'};
const aiDrawer=document.createElement('section');aiDrawer.id='ai-sidebar';aiDrawer.setAttribute('aria-label','AI workspace sidebar');aiDrawer.setAttribute('role','complementary');aiDrawer.hidden=true;document.body.append(aiDrawer);
const aiToggle=document.createElement('button');aiToggle.id='toggle-ai';aiToggle.className='primary';aiToggle.textContent='AI workspace';aiToggle.setAttribute('aria-expanded','false');document.body.append(aiToggle);
aiToggle.onclick=()=>aiDrawer.hidden?openAISidebar():closeAISidebar();
function aiKey(){return `${aiState.caseId}:${aiState.provider}:${aiState.selected.get(aiState.caseId+':'+aiState.provider)||'new'}`;}
function rememberAIComposer(){if($('#ai-compose'))aiState.drafts.set(aiKey(),{text:$('#ai-message').value,consent:$('#ai-compose [name=consent]').checked,drafts:$('#ai-compose [name=allow_drafts]').checked});}
function closeAISidebar(){rememberAIComposer();clearTimeout(aiState.timer);aiDrawer.hidden=true;document.body.classList.remove('ai-open');aiToggle.setAttribute('aria-expanded','false');aiToggle.focus();}
async function openAISidebar(){
 await refresh();if(!overview.cases.length){toast('Create a matter before opening an AI session.',true);return;}
 aiState.caseId=aiState.caseId||activeCase||overview.cases[0].id;aiDrawer.hidden=false;document.body.classList.add('ai-open');aiToggle.setAttribute('aria-expanded','true');await renderAISidebar();
}
renderResearch=async function(){await openAISidebar();if(activeCase)await renderWorkspace();else renderCases();};
async function renderAISidebar(){
 clearTimeout(aiState.timer);const generation=++aiState.generation,cid=aiState.caseId;
 const [sessions,providers]=await Promise.all([api(`/cases/${cid}/ai-sessions`),api('/workspace-ai/providers')]);
 if(generation!==aiState.generation||aiDrawer.hidden)return;
 const key=cid+':'+aiState.provider,items=sessions.filter(s=>s.provider===aiState.provider);
 let sid=aiState.selected.get(key)||Number(localStorage.getItem('vigil-ai-session:'+key));
 if(!items.some(s=>s.id===sid))sid=items[0]?.id;
 if(sid){aiState.selected.set(key,sid);localStorage.setItem('vigil-ai-session:'+key,String(sid));}
 const current=items.find(s=>s.id===sid),draft=aiState.drafts.get(aiKey())||{},connection=providers.find(p=>p.id===aiState.provider),codex=aiState.provider==='codex';
 aiDrawer.innerHTML=`<div id="ai-resize" role="separator" aria-label="Resize AI sidebar" aria-orientation="vertical" tabindex="0"></div><div class="ai-heading"><h2>AI workspace</h2><button id="close-ai" aria-label="Close AI sidebar">Close</button></div><div class="ai-provider-tabs" role="tablist" aria-label="AI providers">${Object.entries(aiNames).map(([id,name])=>`<button role="tab" aria-selected="${aiState.provider===id}" data-ai-provider="${id}">${esc(name)}<span data-running-provider="${id}">${sessions.some(s=>s.provider===id&&s.running)?' •':''}</span></button>`).join('')}</div><div class="ai-controls"><label>Matter for this chat<select id="ai-case">${overview.cases.map(c=>option(c.id,c.title)).join('')}</select></label><label>Saved session<select id="ai-session">${items.length?items.map(s=>option(s.id,s.title+(s.running?' - running':''))).join(''):option('','No session yet')}</select></label><details id="new-ai-session" ${items.length?'':'open'}><summary>New ${esc(aiNames[aiState.provider])} session</summary><form id="ai-session-form">${field('Session name','title','text',true)}${codex?'':field('Model ID','model','text',true,current?.model||'')}<button type="submit">Create session</button></form></details><p class="small ai-connection">${codex?'Codex subscription connector is not implemented yet. This tab can hold session records but cannot run Codex.':connection?.configured?'API credentials configured. Separate provider billing applies.':`Not connected. Configure ${esc(connection?.credential||'provider credentials')} in the launch environment. Browser-subscription login is not implemented.`}</p><p class="small">Chat remains attached to this matter as you navigate.</p></div><div id="ai-transcript" aria-live="polite"><p>${current?'Loading conversation...':'Create a session to begin.'}</p></div><form id="ai-compose"><label class="sr-label" for="ai-message">Message ${esc(aiNames[aiState.provider])}</label><textarea id="ai-message" name="question" required placeholder="Ask about this matter...">${esc(draft.text||'')}</textarea><details><summary>Access for this request</summary><label class="check"><input type="checkbox" name="allow_drafts" ${draft.drafts?'checked':''}>Allow saving unsigned review drafts</label><label class="check"><input type="checkbox" name="consent" required ${draft.consent?'checked':''}>Allow this provider to receive retrieved text from this matter and the legal library.</label><p class="small">Context uses up to eight recent completed exchanges. Sources must be rechecked.</p></details><div class="ai-send-row"><button type="submit" class="primary" ${!current||codex||!connection?.configured||!(draft.text||'').trim()?'disabled':''}>Send</button><span id="ai-session-state" class="small"></span></div></form><button id="manual-research" class="linkbutton">Manual brief export / import</button>`;
 $('#ai-case').value=cid;$('#ai-session').value=sid||'';$('#close-ai').onclick=closeAISidebar;
 const resize=width=>{const value=Math.max(350,Math.min(620,width));const sheet=[...document.styleSheets].find(s=>s.href?.endsWith('/workspace-ai.css'));sheet.cssRules[0].style.setProperty('--ai-width',value+'px');localStorage.setItem('vigil-ai-width',String(value));};
 const savedWidth=Number(localStorage.getItem('vigil-ai-width'));if(savedWidth)resize(savedWidth);
 $('#ai-resize').onpointerdown=e=>{e.preventDefault();const move=ev=>resize(innerWidth-ev.clientX);const finish=()=>{document.removeEventListener('pointermove',move);document.removeEventListener('pointerup',finish);};document.addEventListener('pointermove',move);document.addEventListener('pointerup',finish);};
 $('#ai-resize').onkeydown=e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();resize(aiDrawer.getBoundingClientRect().width+(e.key==='ArrowLeft'?20:-20));}};
 $('.ai-provider-tabs').onkeydown=e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;const buttons=[...aiDrawer.querySelectorAll('[data-ai-provider]')],i=buttons.indexOf(document.activeElement);if(i<0)return;e.preventDefault();const n=e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowRight'?1:-1)+buttons.length)%buttons.length;buttons[n].focus();buttons[n].click();};

 $('#ai-case').onchange=async e=>{rememberAIComposer();aiState.caseId=Number(e.target.value);await renderAISidebar();};
 $('#ai-session').onchange=async e=>{rememberAIComposer();aiState.selected.set(key,Number(e.target.value));await renderAISidebar();};
 aiDrawer.querySelectorAll('[data-ai-provider]').forEach(button=>button.onclick=async()=>{rememberAIComposer();aiState.provider=button.dataset.aiProvider;await renderAISidebar();});
 $('#manual-research').onclick=async()=>{activeCase=cid;closeAISidebar();await renderManualResearch();};
 wireForm('#ai-session-form',async f=>{rememberAIComposer();const r=await post(`/cases/${cid}/ai-sessions`,{provider:aiState.provider,model:f.get('model')||'',title:f.get('title')});aiState.selected.set(key,r.id);await renderAISidebar();});
 $('#ai-message').oninput=()=>{const button=$('#ai-compose button[type=submit]');button.disabled=!current||codex||!connection?.configured||button.dataset.busy==='yes'||!$('#ai-message').value.trim();};
 $('#ai-compose').onsubmit=async e=>{e.preventDefault();if(!current||!$('#ai-message').value.trim())return;const form=e.target,f=new FormData(form),button=form.querySelector('button[type=submit]'),draftKey=aiKey();button.disabled=true;try{await post(`/cases/${cid}/workspace-ai`,{provider:current.provider,model:current.model,session_id:current.id,question:f.get('question'),consent:f.has('consent'),allow_drafts:f.has('allow_drafts')});aiState.drafts.set(draftKey,{text:'',consent:f.has('consent'),drafts:f.has('allow_drafts')});if(generation===aiState.generation&&!aiDrawer.hidden){$('#ai-message').value='';await pollAISession(cid,current.id,generation,connection?.configured);}}catch(error){if(generation===aiState.generation)button.disabled=!connection?.configured||!$('#ai-message').value.trim();toast(error.message,true);}};
 if(current)await pollAISession(cid,current.id,generation,connection?.configured);
}
async function pollAISession(cid,sid,generation,configured){
 if(generation!==aiState.generation||aiDrawer.hidden)return;
 clearTimeout(aiState.timer);const [session,sessions]=await Promise.all([api(`/cases/${cid}/ai-sessions/${sid}`),api(`/cases/${cid}/ai-sessions`)]);
 if(generation!==aiState.generation||aiDrawer.hidden)return;
 const transcript=$('#ai-transcript'),nearBottom=transcript.scrollHeight-transcript.scrollTop-transcript.clientHeight<80;
 const fingerprint=JSON.stringify(session.runs);
 if(transcript.dataset.fingerprint!==fingerprint){
 transcript.dataset.fingerprint=fingerprint;
 transcript.innerHTML=session.runs.map(r=>`<article class="ai-turn"><div class="ai-user"><strong>You</strong><div>${esc(r.question)}</div></div><div class="ai-assistant"><strong>${esc(aiNames[session.provider])}</strong><span class="tag">${esc(r.status)}</span>${r.answer?`<div class="ai-answer">${esc(r.answer)}</div>`:''}${r.error?`<p>${esc(r.error)}</p>`:''}${['running','queued'].includes(r.status)?`<button data-stop-ai="${r.id}">Stop task</button>`:''}<details data-ai-activity="${r.id}"><summary>Activity and source checks</summary><div class="ai-activity">Expand to load tool records.</div></details></div></article>`).join('')||'<p class="small">Your conversation will appear here. Sessions are saved locally.</p>';
 transcript.querySelectorAll('[data-stop-ai]').forEach(button=>button.onclick=async()=>{const r=await post(`/cases/${cid}/workspace-ai/${button.dataset.stopAi}/stop`,{});toast(r.message);});
 transcript.querySelectorAll('[data-ai-activity]').forEach(details=>details.ontoggle=async()=>{if(!details.open||details.dataset.loaded)return;try{const r=await api(`/cases/${cid}/workspace-ai/${details.dataset.aiActivity}`);details.querySelector('.ai-activity').textContent=JSON.stringify(r.events,null,2);details.dataset.loaded='yes';}catch(e){toast(e.message,true);}});
 if(nearBottom)transcript.scrollTop=transcript.scrollHeight;
 }
 const busy=session.runs.some(r=>['running','queued'].includes(r.status));$('#ai-compose button[type=submit]').dataset.busy=busy?'yes':'no';$('#ai-compose button[type=submit]').disabled=busy||!configured||!$('#ai-message').value.trim();$('#ai-session-state').textContent=busy?'Working in this session':session.model;
 for(const [id] of Object.entries(aiNames))$(`[data-running-provider="${id}"]`).textContent=sessions.some(s=>s.provider===id&&s.running)?' •':'';
 aiState.timer=setTimeout(()=>pollAISession(cid,sid,generation,configured).catch(e=>toast(e.message,true)),2500);
}
