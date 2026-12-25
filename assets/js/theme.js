/* Theme switch: follows the system until the visitor picks, then remembers (when storage allows). */
(function(){const b=document.getElementById('themeBtn'),R=document.documentElement;
  if(!b)return;
  const label=()=>b.setAttribute('aria-label',R.dataset.theme==='dark'?'Switch to light theme':'Switch to dark theme');label();
  /* no colour fades on the switch: transitions are off while the new colours are applied */
  const set=t=>{R.classList.add('theme-switching');R.dataset.theme=t;getComputedStyle(R).color;R.offsetWidth;R.classList.remove('theme-switching');label();
    dispatchEvent(new CustomEvent('themechange',{detail:t}));};
  b.addEventListener('click',()=>{const t=R.dataset.theme==='dark'?'light':'dark';try{localStorage.setItem('theme',t)}catch(e){}set(t);});
  /* Back and Forward can show a page as it was left (persisted), so look again: another page may have changed the choice since */
  addEventListener('pageshow',e=>{if(!e.persisted)return;let t;try{t=localStorage.getItem('theme')}catch(_){}
    if((t==='light'||t==='dark')&&t!==R.dataset.theme)set(t);});})();
