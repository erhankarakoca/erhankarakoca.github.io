/* Theme switch: follows the system until the visitor picks, then remembers (when storage allows). */
(function(){const b=document.getElementById('themeBtn'),R=document.documentElement;
  if(!b)return;
  const label=()=>b.setAttribute('aria-label',R.dataset.theme==='dark'?'Switch to light theme':'Switch to dark theme');label();
  b.addEventListener('click',()=>{const t=R.dataset.theme==='dark'?'light':'dark';
    /* no colour fades on the switch: transitions are off while the new colours are applied */
    R.classList.add('theme-switching');R.dataset.theme=t;getComputedStyle(R).color;R.offsetWidth;R.classList.remove('theme-switching');try{localStorage.setItem('theme',t)}catch(e){}label();
    dispatchEvent(new CustomEvent('themechange',{detail:t}));});})();
