(async()=>{
 try{
  const state=await api('/auth/status');const panel=document.createElement('div');panel.className='notice';
  if(state.configured){panel.innerHTML='<span>Local password protection enabled.</span> <button id="lock-workspace">Lock workspace</button>';}
  else{panel.textContent='Local password protection is not configured. Run Configure-Access.cmd in the VigilAI folder to set your password privately. Active files remain unencrypted.';}
  document.querySelector('header').after(panel);
  const button=document.querySelector('#lock-workspace');if(button){
   const lock=async()=>{try{await post('/auth/logout',{});}finally{location.replace('/login');}};
   button.onclick=lock;
   let idle;
   const reset=()=>{clearTimeout(idle);idle=setTimeout(lock,state.idle_minutes*60*1000);};
   for(const name of ['pointerdown','keydown','touchstart'])document.addEventListener(name,reset,{passive:true});
   window.addEventListener('pageshow',event=>{if(event.persisted)location.reload();});
   reset();
  }
 }catch(error){toast(error.message,true);}
})();
