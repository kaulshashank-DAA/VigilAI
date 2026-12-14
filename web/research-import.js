const originalShowBrief=showBrief;
showBrief=async function(b){
 await originalShowBrief(b);
 const panel=document.createElement('section');panel.className='panel';
 panel.innerHTML=`<h2>Bring back an answer from your browser AI session</h2><p class="small">Paste the response from your chosen provider. VigilAI checks whether structured references such as [D:1:p1] identify known records and appeared in the supplied brief. This does not verify legal conclusions or quotations.</p><form id="import-answer"><label>Response<textarea name="body" rows="12" required></textarea></label><button type="submit">Check references and save for review</button></form><div id="import-review"></div>`;
 $('#brief-result').append(panel);
 wireForm('#import-answer',async f=>{
  const r=await post(`/cases/${activeCase}/research-import`,{body:f.get('body'),prompt:$('#prompt').value});
  $('#import-review').innerHTML=`<h3>Saved as unverified research</h3><p>${r.review.references.length} structured references checked. Legal verification has not been performed.</p><ul>${r.review.issues.map(x=>`<li>${esc(x)}</li>`).join('')}</ul><p class="small">${esc(r.review.limitations.join(' '))}</p>`;
  toast('Response and reference-check results saved in drafts.');
 });
};
