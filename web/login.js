document.querySelector('#login-form').addEventListener('submit',async e=>{
 e.preventDefault();const button=e.target.querySelector('button');button.disabled=true;
 try{const response=await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json','X-Vigil-Local':'1'},body:JSON.stringify({password:new FormData(e.target).get('password')})});const result=await response.json();if(!response.ok)throw Error(result.detail||'Unable to sign in');e.target.reset();location.replace('/');}
 catch(error){document.querySelector('#login-message').textContent=error.message;}
 finally{button.disabled=false;}
});
