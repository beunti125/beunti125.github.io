/* Handy-Feinschliff (12/2026) */
(function(){
  var d=document,html=d.documentElement,lang=(html.lang||'de').slice(0,2);
  var T={de:{more:'Mehr erfahren',next:'Weiter:'},en:{more:'Learn more',next:'Next:'},tr:{more:'Devamını oku',next:'Sonraki:'}}[lang]||{more:'Mehr erfahren',next:'Weiter:'};
  var navLinks=[].slice.call(d.querySelectorAll('header .nav a'));
  function label(a){var l=a.querySelector('.nl');return (l?l.textContent:a.textContent).trim();}

  /* 1) Säulen-Karten: sichtbarer Hinweis, dass man sie antippen kann */
  d.querySelectorAll('article.card[data-open] .shaft').forEach(function(s){
    if(s.querySelector('.more'))return;
    var m=d.createElement('span');m.className='more';m.setAttribute('aria-hidden','true');m.textContent=T.more+' \u2192';s.appendChild(m);
  });

  /* 2) Startseite bekommt am Ende ebenfalls die Buchen-Box */
  var start=d.getElementById('start'),firstNext=d.querySelector('.tab-panel .next');
  if(start&&firstNext&&!start.querySelector('.next')){
    var w=d.createElement('div');w.className='wrap';w.appendChild(firstNext.cloneNode(true));start.appendChild(w);
  }

  /* 3) Unter jeder Buchen-Box ein Link zum nächsten Thema */
  var order=navLinks.map(function(a){return a.getAttribute('href').slice(1);});
  d.querySelectorAll('.tab-panel').forEach(function(p){
    var i=order.indexOf(p.id),nx=p.querySelector('.next');
    if(i<0||i>=order.length-1||!nx||nx.parentNode.querySelector('.next-link'))return;
    var a=navLinks[i+1],div=d.createElement('p');div.className='next-link';
    var l=d.createElement('a');l.href=a.getAttribute('href');l.textContent=T.next+' '+label(a)+' \u2192';
    div.appendChild(l);nx.parentNode.appendChild(div);
  });

  /* 4) Kopfleiste auf dem Handy beim Runterscrollen einklappen */
  var mq=window.matchMedia('(max-width:800px)'),last=window.scrollY,acc=0;
  function onScroll(){
    var y=window.scrollY,dy=y-last;last=y;
    if(!mq.matches||y<140||d.querySelector('dialog[open]')){html.classList.remove('hdr-up');acc=0;return;}
    acc=(dy>0)===(acc>0)?acc+dy:dy;
    if(acc>24)html.classList.add('hdr-up');else if(acc<-24)html.classList.remove('hdr-up');
  }
  window.addEventListener('scroll',onScroll,{passive:true});
  window.addEventListener('hashchange',function(){html.classList.remove('hdr-up');last=0;acc=0;});
})();
