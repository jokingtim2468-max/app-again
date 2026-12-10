/* Sample client dashboard: overview, help tickets with a guided question flow, plan switching, and the studio's inbox.
   Everything the client types is shown with textContent, never as HTML. Tickets live in this browser only (sample). */
const PLANS={starter:{n:'Starter',s:225,m:35,e:'1',fast:false},plus:{n:'Plus',s:325,m:55,e:'3',fast:false},pro:{n:'Pro',s:400,m:69,e:'Unlimited',fast:true}};
const BIZ='Bayside Lawn Co.';
let plan='starter';
const $=id=>document.getElementById(id),$$=s=>[...document.querySelectorAll(s)];
function el(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e;}

/* ---------- ticket ids: client name + random code, so numbers can't be counted or guessed ---------- */
const ABC='ABCDEFGHJKMNPQRSTUVWXYZ23456789';
function code(n){const a=new Uint32Array(n);crypto.getRandomValues(a);return [...a].map(x=>ABC[x%ABC.length]).join('');}
function prefix(name){return name.replace(/[^A-Za-z ]/g,'').trim().split(/\s+/)[0].toUpperCase().slice(0,8);}
function newId(name){return prefix(name)+'-'+code(4)+'-'+code(4);}

/* ---------- storage (sample only) ---------- */
const KEY='gs-sample-tickets';
function load(){try{const t=JSON.parse(localStorage.getItem(KEY));if(Array.isArray(t))return t;}catch(e){}
  const h=3600e3,now=Date.now();
  return [
    {id:newId(BIZ),biz:BIZ,plan:'starter',at:now-6*24*h,status:'Closed',subject:'Change words or photos: Services',ans:[['What do you need?','Change words or photos'],['Which part of the site?','Services'],['What should change?','Add "palm trimming" to the list'],['How soon?','This week']],thread:[['Gulfside Studio','Done. "Palm trimming" is now on your services page.']]},
    {id:newId('Seagrape Haul & Clear'),biz:'Seagrape Haul & Clear',plan:'pro',at:now-25*60e3,status:'Open',subject:"Something's broken: Booking form",ans:[],thread:[]},
    {id:newId('Cypress Line Plumbing'),biz:'Cypress Line Plumbing',plan:'plus',at:now-5*h,status:'Open',subject:'Add something new: Home page',ans:[],thread:[]},
    {id:newId('Cypress Line Plumbing'),biz:'Cypress Line Plumbing',plan:'plus',at:now-2*24*h,status:'Closed',subject:'Billing or plan',ans:[],thread:[]},
    {id:newId('Gulf Glaze Coatings'),biz:'Gulf Glaze Coatings',plan:'pro',at:now-50*60e3,status:'Open',subject:'Change words or photos: Home page',ans:[],thread:[]}];}
/* Real mode never reads localStorage: only the sample does. */
let REAL=false;
let T=load();let save=function(){try{localStorage.setItem(KEY,JSON.stringify(T));}catch(e){}}

/* ---------- plan-dependent text ---------- */
function promise(p){return PLANS[p].fast?'We answer within the hour. Your inbox is checked every hour, every day.':'We answer within 1 day.';}
function drawPlan(){const p=PLANS[plan];
  $$('.pname').forEach(e=>e.textContent=p.n);$$('.pmo').forEach(e=>e.textContent='$'+p.m);$$('.edits').forEach(e=>e.textContent=p.e);
  $$('.promise-short').forEach(e=>e.textContent=p.fast?'Within the hour':'Within 1 day');$$('.promise').forEach(e=>e.textContent=promise(plan));
  $('ppaid').textContent='$'+p.s;
  $$('#viewas button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.p===plan));
  const o=$('opts');o.replaceChildren();
  Object.keys(PLANS).filter(k=>k!==plan).forEach(k=>{const up=PLANS[k].s>p.s,b=el('button','opt');b.type='button';b.dataset.k=k;
    const s=el('span');s.append(up?'Upgrade to ':'Downgrade to ',el('b',null,PLANS[k].n));
    b.append(s,el('em',null,(up?'$'+(PLANS[k].s-p.s)+' today':'from next bill')+', then $'+PLANS[k].m+'/mo'));o.append(b);});}
$('viewas').append(...Object.keys(PLANS).map(k=>{const b=el('button',null,PLANS[k].n);b.type='button';b.dataset.p=k;b.onclick=()=>{plan=k;drawPlan();};return b;}));

/* ---------- tabs ---------- */
function tab(name){$$('.tabs button').forEach(b=>b.toggleAttribute('aria-current',b.dataset.tab===name));
  $$('[data-pane]').forEach(s=>s.hidden=s.dataset.pane!==name);if(name==='tickets')list();if(name==='studio')studio();}
$$('.tabs button').forEach(b=>b.onclick=()=>tab(b.dataset.tab));

/* ---------- ticket list (this client) ---------- */
function ago(t){const m=Math.round((Date.now()-t)/60e3);return m<60?m+' min ago':m<1440?Math.round(m/60)+' h ago':Math.round(m/1440)+' days ago';}
function list(){const box=$('tlist');box.replaceChildren();$('wiz').hidden=true;$('tview').hidden=true;box.hidden=false;
  const mine=T.filter(t=>t.biz===BIZ).sort((a,b)=>b.at-a.at);
  if(!mine.length)box.append(el('p','fine','No tickets yet.'));
  mine.forEach(t=>{const r=el('button','trow');r.type='button';r.append(el('span','mono tid',t.id),el('b',null,t.subject),el('span','st '+t.status.toLowerCase(),t.status),el('span','fine',ago(t.at)));r.onclick=()=>view(t);box.append(r);});
  $('openN').textContent=T.filter(t=>t.biz===BIZ&&t.status==='Open').length;}

/* ---------- guided questions ---------- */
const Q=[
  {k:'need',q:'What do you need?',opts:["Something's broken",'Change words or photos','Add something new','Billing or plan','Something else']},
  {k:'where',q:'Which part of the site?',opts:['Home page','Services','Booking form','The whole site','Not sure'],skip:a=>a.need==='Billing or plan'},
  {k:'what',q:a=>a.need==="Something's broken"?'What happens?':a.need==='Change words or photos'?'What should change?':'Tell us what you have in mind.',
   opts:a=>a.need==="Something's broken"?["The page won't load",'Something looks wrong',"A button or form doesn't work",'Wrong information shows']:null},
  {k:'when',q:'How soon do you need it?',opts:["Now. Customers can't reach me",'This week','Whenever you can']},
  {k:'more',q:'Anything else we should know? (optional)',text:true,optional:true}];
let A={},step=0;
function steps(){return Q.filter(s=>!(s.skip&&s.skip(A)));}
function wiz(){const S=steps(),s=S[step],box=$('wa');
  $('wstep').textContent='Step '+(step+1)+' of '+(S.length+1);$('wbar').style.width=((step+1)/(S.length+1)*100)+'%';
  box.replaceChildren();$('wback').hidden=step===0;$('wnext').hidden=true;
  if(!s){$('wq').textContent='Check your ticket';const d=el('dl','vans');answers().forEach(([q,a])=>d.append(el('dt',null,q),el('dd',null,a)));
    box.append(d,el('p','ok',promise(plan)));$('wnext').hidden=false;$('wnext').textContent='Send ticket';return;}
  $('wq').textContent=typeof s.q==='function'?s.q(A):s.q;
  const opts=typeof s.opts==='function'?s.opts(A):s.opts;
  if(opts){opts.forEach(o=>{const b=el('button','ans',o);b.type='button';if(A[s.k]===o)b.setAttribute('aria-pressed','true');b.onclick=()=>{A[s.k]=o;step++;wiz();};box.append(b);});}
  else{const t=el('textarea');t.rows=4;t.maxLength=1000;t.value=A[s.k]||'';t.setAttribute('aria-label',$('wq').textContent);t.oninput=()=>{A[s.k]=t.value;$('wnext').hidden=!s.optional&&!t.value.trim();};
    box.append(t);$('wnext').textContent=s.optional?'Next':'Next';$('wnext').hidden=!s.optional&&!(A[s.k]||'').trim();setTimeout(()=>t.focus(),0);}}
function answers(){return steps().filter(s=>A[s.k]&&String(A[s.k]).trim()).map(s=>[typeof s.q==='function'?s.q(A):s.q,String(A[s.k]).trim()]);}
function openWiz(){tab('tickets');A={};step=0;$('tlist').hidden=true;$('tview').hidden=true;$('wiz').hidden=false;wiz();}
$$('[data-new]').forEach(b=>b.onclick=openWiz);
$('wback').onclick=()=>{if(step>0){step--;wiz();}};
$('wclose').onclick=list;
$('wnext').onclick=()=>{const S=steps();if(step<S.length){step++;wiz();return;}
  const t={id:newId(BIZ),biz:BIZ,plan,at:Date.now(),status:'Open',subject:A.need+(A.where?': '+A.where:''),ans:answers(),
    thread:[['Gulfside Studio','Got it. '+(PLANS[plan].fast?"We'll answer within the hour.":"We'll answer within 1 day.")+' (Sample reply.)']]};
  T.push(t);save();view(t);$('openN').textContent=T.filter(x=>x.biz===BIZ&&x.status==='Open').length;};

/* ---------- one ticket ---------- */
function view(t){$('tlist').hidden=true;$('wiz').hidden=true;$('tview').hidden=false;
  $('vid').textContent=t.id;$('vsub').textContent=t.subject;$('vpromise').textContent=t.status==='Open'?promise(t.plan):'Closed.';
  const d=$('vans');d.replaceChildren();t.ans.forEach(([q,a])=>d.append(el('dt',null,q),el('dd',null,a)));
  const th=$('vthread');th.replaceChildren();t.thread.forEach(([who,msg])=>{const m=el('div','msg');m.append(el('b',null,who),el('p',null,msg));th.append(m);});}
$('vclose').onclick=list;

/* ---------- studio inbox: sorted by client, then newest ---------- */
function studio(){const box=$('slist');box.replaceChildren();
  const sorted=[...T].sort((a,b)=>a.biz.localeCompare(b.biz)||b.at-a.at);let cur=null,grp;
  sorted.forEach(t=>{if(t.biz!==cur){cur=t.biz;grp=el('div','sgroup');grp.append(el('h3',null,t.biz+' · '+PLANS[t.plan].n));box.append(grp);}
    const r=el('div','trow');let due='';if(t.status==='Open'){const left=(PLANS[t.plan].fast?60:1440)-Math.round((Date.now()-t.at)/60e3);due=left>0?(left<60?left+' min left':Math.round(left/60)+' h left'):'Overdue';}
    r.append(el('span','mono tid',t.id),el('b',null,t.subject),el('span','st '+t.status.toLowerCase(),t.status),el('span','fine'+(due&&PLANS[t.plan].fast?' due':''),due||ago(t.at)));grp.append(r);});}

/* ---------- plan switching ---------- */
let pick=null;
$('opts').addEventListener('click',e=>{const b=e.target.closest('.opt');if(!b)return;pick=b.dataset.k;const up=PLANS[pick].s>PLANS[plan].s;
  $('ctext').textContent=up?`Switch to ${PLANS[pick].n}. You pay $${PLANS[pick].s-PLANS[plan].s} today, the setup difference, because the $${PLANS[plan].s} you already paid counts toward it. Your monthly becomes $${PLANS[pick].m}, and this month is charged only for the days left.`:`Switch to ${PLANS[pick].n} from your next bill. Your monthly becomes $${PLANS[pick].m}. Setup already paid isn't refunded.`;
  $('cyes').textContent=up?'Pay and switch':'Switch at next bill';$('confirm').hidden=false;$('done').hidden=true;});
$('cno').onclick=()=>{$('confirm').hidden=true};
$('cyes').onclick=()=>{const up=PLANS[pick].s>PLANS[plan].s;$('done').textContent=up?`Done. You're on ${PLANS[pick].n}. (Sample: no card was charged.)`:`Done. ${PLANS[pick].n} starts at your next bill. (Sample.)`;if(up)plan=pick;$('confirm').hidden=true;$('done').hidden=false;drawPlan();};

/* ---------- sign in / out ---------- */
$('sf').onsubmit=e=>{e.preventDefault();$('sent').hidden=false;$('who').textContent=$('em').value;setTimeout(()=>{$('signin').hidden=true;$('dash').hidden=false;drawPlan();tab('home');list();tab('home');},700);};
$('out').onclick=e=>{e.preventDefault();$('dash').hidden=true;$('signin').hidden=false;$('sent').hidden=true;};

/* ---------- payment notice: ?paid=1 only means "you came back from Stripe", never "paid" ---------- */
if(new URLSearchParams(location.search).get('paid')==='1'){const n=$('paynote');
  n.textContent="Thanks. We're confirming your payment with Stripe; this page updates once it's confirmed.";n.hidden=false;}

/* ---------- payment state: shown only from the server's /api/me answer ---------- */
function drawPay(d){const st=$('paystate');
  const paid=d.paid===true,status=typeof d.status==='string'?d.status:null;
  let txt;
  if(paid&&status==='active')txt='Payment confirmed'+(d.paid_at?' on '+new Date(d.paid_at).toLocaleDateString():'')+'. Your plan is active.';
  else if(paid&&status==='canceled')txt='Your plan was canceled.';
  else if(paid&&status==='payment_failed')txt='Your last payment did not go through. Please update your card.';
  else if(status==='payment_failed')txt='Your payment did not go through. Nothing is active yet.';
  else if(status==='pending')txt="Your payment is still processing with your bank. This page updates once it's confirmed.";
  else txt='No payment confirmed yet.';
  st.textContent=txt;st.hidden=false;st.className=paid&&status==='active'?'ok':'fine';st.dataset.paid=String(paid&&status==='active');
  $('ppaidlabel').textContent=paid?'Setup paid:':'Setup: not paid yet.';$('ppaid').hidden=!paid;
  if(paid&&status==='active'){const n=$('paynote');n.hidden=true;}}

/* ---------- real mode: a signed-in client gets their own data from /api/me; otherwise the sample stays ---------- */
(async()=>{
  if(location.protocol==='file:')return;
  try{
    const r=await fetch('/api/me',{credentials:'same-origin'});
    if(r.status!==200)return;
    const d=await r.json();
    if(!d||typeof d!=='object'||!PLANS[d.plan])return;
    ['.sample-note','.viewas','.studio-tab'].forEach(s=>{const e=document.querySelector(s);if(e)e.hidden=true;});
    $('signin').hidden=true;$('dash').hidden=false;
    REAL=true;T=[];save=()=>{};
    plan=d.plan;$$('.biz').forEach(e=>e.textContent=String(d.business||''));
    if(Array.isArray(d.tickets)){T=d.tickets.filter(t=>t&&t.id).map(t=>({id:String(t.id),biz:BIZ,plan,at:+t.at||Date.now(),status:t.status==='Closed'?'Closed':'Open',subject:String(t.subject||''),ans:[],thread:[]}));save=()=>{};}
    drawPlan();drawPay(d);tab('home');list();tab('home');
    $('out').onclick=async e=>{e.preventDefault();await fetch('/api/sign-out',{method:'POST',credentials:'same-origin'}).catch(()=>{});location.reload();};
  }catch(e){/* offline or preview: keep the sample */}
})();
