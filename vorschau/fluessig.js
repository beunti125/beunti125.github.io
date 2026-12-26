/* Flüssig (12/2026): Schrift im drehenden Kreis auf eine eigene Ebene legen, damit die Grafikkarte sie dreht. */
(function(){
  var alt=document.querySelector('.gg svg.ring'),text=alt&&alt.querySelector('text'),defs=alt&&alt.querySelector('defs');
  if(!text||!defs)return;
  var huelle=document.createElement('span');
  huelle.className='ring';huelle.setAttribute('aria-hidden','true');
  var dreh=alt.cloneNode(false);
  dreh.setAttribute('class','ring-dreh');
  alt.removeAttribute('class');
  alt.parentNode.insertBefore(huelle,alt);
  dreh.appendChild(defs);dreh.appendChild(text);
  huelle.appendChild(alt);huelle.appendChild(dreh);

  /* Mit der Maus darauf: sanft anhalten, danach sanft weiter (wie bisher) */
  var gg=huelle.parentNode,rid=0;
  if(!dreh.getAnimations)return;
  function sanft(ziel){
    var an=dreh.getAnimations()[0];if(!an)return;
    var von=an.playbackRate,t0=performance.now(),dauer=ziel?900:700;
    cancelAnimationFrame(rid);
    rid=requestAnimationFrame(function schritt(t){
      var k=Math.max(0,Math.min(1,(t-t0)/dauer));
      an.playbackRate=von+(ziel-von)*(1-Math.pow(1-k,3));
      if(k<1)rid=requestAnimationFrame(schritt);
    });
  }
  gg.addEventListener('pointerenter',function(e){if(e.pointerType==='mouse')sanft(0);});
  gg.addEventListener('pointerleave',function(e){if(e.pointerType==='mouse')sanft(1);});
})();
