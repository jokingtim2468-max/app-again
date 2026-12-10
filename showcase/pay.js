const P={starter:{n:'Starter',r:450,s:225,m:35},plus:{n:'Plus',r:650,s:325,m:55},pro:{n:'Pro',r:800,s:400,m:69}};
const $=id=>document.getElementById(id),f=n=>'$'+n.toFixed(2);
document.querySelectorAll('.pick-opt i').forEach(i=>{const p=P[i.dataset.p];i.innerHTML=`<s>$${p.r}</s> $${p.s}<small> + $${p.m}/mo</small>`;});
let plan=new URLSearchParams(location.search).get('plan');if(!P[plan])plan='pro';
document.querySelector(`input[value=${plan}]`).checked=true;
function draw(){const p=P[plan];$('sname').textContent=p.n;$('sreg').textContent='$'+p.r;$('sset').textContent=f(p.s);$('smo').textContent=f(p.m);$('smo2').textContent='$'+p.m;$('stot').textContent=f(p.s+p.m);}
document.querySelectorAll('input[name=plan]').forEach(r=>r.onchange=()=>{plan=r.value;draw();});
$('ok').onchange=()=>{$('go').disabled=!$('ok').checked};
draw();

/* Real mode: the link we email has ?t=<checkout token>. The server picks the plan and price from that token;
   this page never sends a price. Without ?t= the page stays a sample. */
const token=new URLSearchParams(location.search).get('t');
const msg=t=>{const m=$('gomsg');m.textContent=t;m.className='err';m.hidden=false;};
if(token&&/^[A-Za-z0-9_-]{20,128}$/.test(token)){
  const note=document.querySelector('.sample-note');if(note)note.hidden=true;
  document.querySelectorAll('input[name=plan]').forEach(r=>{r.disabled=true;});
  $('go').onclick=async()=>{
    $('go').disabled=true;$('gomsg').hidden=true;$('go').textContent='Opening secure checkout...';
    try{
      const r=await fetch('/api/checkout',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({token}),credentials:'same-origin'});
      const d=await r.json().catch(()=>({}));
      if(r.ok&&typeof d.url==='string'&&d.url.startsWith('https://checkout.stripe.com/')){location.href=d.url;return;}
      msg(r.status===404?'This payment link has expired or was already used. Reply to our email and we will send a new one.'
        :r.status===429?'Too many tries. Please wait a few minutes and try again.'
        :r.status===503?'Payments are not switched on yet. Please reply to our email and we will sort it out.'
        :'Something went wrong on our side. Nothing was charged. Please try again in a minute.');
    }catch(e){msg('We could not reach the payment page. Check your connection and try again. Nothing was charged.');}
    $('go').textContent='Continue to secure checkout';$('go').disabled=!$('ok').checked;
  };
}else{
  $('go').onclick=()=>{$('gomsg').hidden=false};
}
