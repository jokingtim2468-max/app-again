// Light / dark switch, remembered per visitor. Loaded in <head> so there is no flash.
(function(){
  var KEY='gs-theme',d=document.documentElement;
  try{if(localStorage.getItem(KEY)==='dark')d.setAttribute('data-theme','dark');}catch(e){}
  document.addEventListener('DOMContentLoaded',function(){
    var nav=document.querySelector('.nav .wrap');if(!nav)return;
    var b=document.createElement('button');b.type='button';b.className='theme-btn';
    b.innerHTML='<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg><svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>';
    function label(){var dark=d.getAttribute('data-theme')==='dark';b.setAttribute('aria-label',dark?'Switch to light mode':'Switch to dark mode');b.title=b.getAttribute('aria-label');b.setAttribute('aria-pressed',dark);}
    label();
    b.onclick=function(){var dark=d.getAttribute('data-theme')!=='dark';if(dark)d.setAttribute('data-theme','dark');else d.removeAttribute('data-theme');try{localStorage.setItem(KEY,dark?'dark':'light');}catch(e){}label();};
    nav.appendChild(b);
  });
})();
