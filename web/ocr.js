const originalDocumentViewer=viewDocument;
viewDocument=async function(id,p=1){
 await originalDocumentViewer(id,p);
 const d=await api(`/documents/${id}?page=${p}`);
 if(!/\.(pdf|png|jpe?g)$/i.test(d.name))return;
 const tools=document.createElement('section');tools.className='panel';
 const langs=(await api('/ocr/languages')).languages;
 tools.innerHTML=`<h3>Read this scanned page</h3><p class="small">OCR runs locally. It can misread names, dates and legal sections. Compare and correct the proposal before accepting it.</p><label>OCR language<select id="ocr-language">${langs.map(x=>`<option ${x==='eng'?'selected':''}>${esc(x)}</option>`).join('')}</select></label><button id="ocr-run">Extract page text</button><div id="ocr-review"></div>`;
 $('#modal-body').append(tools);
 $('#ocr-run').onclick=async()=>{
  const button=$('#ocr-run');button.disabled=true;button.textContent='Reading page locally...';
  try{
   const r=await post(`/documents/${id}/pages/${p}/ocr`,{languages:[$('#ocr-language').value]});
   $('#ocr-review').innerHTML=`<img src="/api/documents/${id}/pages/${p}/image" alt="Original document page ${p}" class="original-page-preview"><label>Corrected transcript<textarea id="ocr-text" rows="14">${esc(r.candidate)}</textarea></label><label class="check"><input type="checkbox" id="ocr-compared">I compared this transcript with the original page.</label><div class="actions"><button id="ocr-accept">Accept reviewed transcript</button><button id="ocr-reject">Reject proposal</button></div>`;
   for(const decision of ['accepted','rejected'])$('#ocr-'+(decision==='accepted'?'accept':'reject')).onclick=async()=>{
    try{await post(`/documents/${id}/ocr-reviews/${r.id}`,{decision,text:$('#ocr-text').value,compared_with_original:$('#ocr-compared').checked});toast(decision==='accepted'?'Transcript saved. Existing plans and drafts need review.':'Proposal rejected.');await viewDocument(id,p);}catch(e){toast(e.message,true);}
   };
  }catch(e){toast(e.message,true);}finally{button.disabled=false;button.textContent='Extract page text';}
 };
};
