/* Do Step Inn — shared behaviour: languages, header, parallax, reveal-on-scroll, map with logo markers. */
(function(){
  var V='10';
  var doc=document, root=doc.documentElement;
  var LANGS=['de','en','es','fr','it','pt','nl','pl','cs','sk','hu','ro','hr','ru','uk','tr','zh','ja','ko','ar'];
  var RTL=['ar'];
  var page=doc.body.getAttribute('data-page')||'index';

  /* the booking tool reads its language once, when it starts: set it before its script runs (German or English only) */
  doc.querySelectorAll('ibe-up').forEach(function(el){el.setAttribute('language',(window.__dsiLang||'de')==='de'?'de':'en');});

  var y=doc.getElementById('yr');if(y)y.textContent=new Date().getFullYear();

  /* ---------- houses ---------- */
  function route(addr){return 'https://www.google.com/maps/dir/?api=1&destination='+encodeURIComponent(addr);}
  /* Pin positions are approximate (by district); the route buttons use the exact address. */
  var HOUSES=[
    {key:'home',name:'Do Step Inn — Home',color:'#a8846c',lat:48.19713,lng:16.33420,addr:'Felberstraße 20, 1150 Wien',sub:'gegenüber Westbahnhof',web:'https://dostepinnhome.com',down:true},
    {key:'central',name:'Do Step Inn — Central',color:'#F08A0B',lat:48.18664,lng:16.37260,addr:'Südtiroler Platz 3, 1040 Wien',sub:'am Hauptbahnhof',web:'https://dostepinncentral.at'},
    {key:'living',name:'Do Step Inn — Living',color:'#1fa37e',lat:48.17177,lng:16.33301,addr:'Wurmbstraße 36, 1120 Wien',sub:'Meidling',web:'https://dostepinn-living.at'},
    {key:'befree',name:'Be Free Hostel',color:'#9a4fd0',lat:48.19822,lng:16.33266,addr:'Beingasse 13, 1150 Wien',sub:'nahe Westbahnhof',web:'https://befree-hostel.com'}
  ];
  HOUSES.forEach(function(h){h.route=route(h.addr);h.logo='/assets/img/logos/'+h.key+'.png';});

  var rl=doc.getElementById('routelist');
  if(rl){
    rl.innerHTML=HOUSES.map(function(h){
      return '<div class="routecard" data-k="'+h.key+'" style="--c:'+h.color+'">'+
        '<div class="rh"><span class="logochip"><img src="'+h.logo+'" alt="'+h.name+'" loading="lazy" /></span><small data-t="x.'+h.key+'.sub">'+h.sub+'</small></div>'+
        '<address>'+h.addr+'</address>'+
        '<div class="ra"><a class="btn btn--p" href="'+h.route+'" target="_blank" rel="noopener" data-t="c.route">Route planen →</a>'+
        '<a class="btn btn--o" href="'+h.web+'" target="_blank" rel="noopener" data-t="c.web">Website ↗</a></div>'+
      '</div>';
    }).join('');
  }

  /* ---------- languages ---------- */
  var dict=null, cur='de';
  var deTitle=doc.title, metaDesc=doc.querySelector('meta[name=description]'), deDesc=metaDesc?metaDesc.content:'';
  function T(key,fallback){return dict&&dict[key]!=null?dict[key]:fallback;}
  function plain(html){var d=doc.createElement('div');d.innerHTML=html;return d.textContent;}
  function applyLang(){
    doc.querySelectorAll('[data-t]').forEach(function(el){
      if(el._de==null)el._de=el.innerHTML;
      var v=dict?dict[el.getAttribute('data-t')]:null;
      el.innerHTML=v!=null?v:el._de;
    });
    doc.title=plain(T('title.'+page,deTitle));
    if(metaDesc)metaDesc.content=plain(T('desc.'+page,deDesc));
    root.lang=cur;root.dir=RTL.indexOf(cur)>-1?'rtl':'ltr';
    doc.querySelectorAll('.lang__cur').forEach(function(el){el.textContent=cur.toUpperCase();});
    doc.querySelectorAll('[data-lang]').forEach(function(b){if(b.getAttribute('data-lang')===cur)b.setAttribute('aria-current','true');else b.removeAttribute('aria-current');});
    ibeLanguage(cur==='de'?'de':'en');
    root.classList.remove('i18n-wait');
    requestParallax();
  }
  function setLang(l,save){
    if(LANGS.indexOf(l)<0)l='de';
    if(save){try{localStorage.setItem('dsi-lang',l);}catch(e){}}
    if(l==='de'){dict=null;cur='de';applyLang();return;}
    fetch('/stepinn/i18n/'+l+'.json?v='+V).then(function(r){if(!r.ok)throw 0;return r.json();})
      .then(function(d){dict=d;cur=l;applyLang();})
      .catch(function(){dict=null;cur='de';applyLang();});
  }
  setTimeout(function(){root.classList.remove('i18n-wait');},1800);
  setLang(window.__dsiLang||'de',false);

  var langBtn=doc.querySelector('.lang__btn'), langMenu=doc.querySelector('.lang__menu');
  function closeLang(){if(langMenu){langMenu.hidden=true;langBtn.setAttribute('aria-expanded','false');}}
  if(langBtn&&langMenu){
    langBtn.addEventListener('click',function(e){e.stopPropagation();var open=langMenu.hidden;langMenu.hidden=!open;langBtn.setAttribute('aria-expanded',String(open));});
    langMenu.addEventListener('click',function(e){var b=e.target.closest('[data-lang]');if(!b)return;setLang(b.getAttribute('data-lang'),true);closeLang();});
    doc.addEventListener('click',function(e){if(!e.target.closest('.lang'))closeLang();});
    doc.addEventListener('keydown',function(e){if(e.key==='Escape'){closeLang();closeNav();}});
  }

  /* ---------- booking tool ----------
     It offers German and English only; every other language gets English. Once it has started it
     no longer listens to the language attribute: a custom element is swapped for a fresh copy,
     otherwise the page reloads once (the chosen language is saved, so it starts in that language). */
  function ibeLanguage(want){
    doc.querySelectorAll('ibe-up').forEach(function(el){
      if(el.getAttribute('language')===want)return;
      var started=el.childElementCount>0||!!el.shadowRoot;
      if(!started){el.setAttribute('language',want);return;}
      if(window.customElements&&customElements.get('ibe-up')){
        var fresh=doc.createElement('ibe-up');
        [].forEach.call(el.attributes,function(a){fresh.setAttribute(a.name,a.value);});
        fresh.setAttribute('language',want);el.parentNode.replaceChild(fresh,el);return;
      }
      try{if(sessionStorage.getItem('dsi-ibe-reload')===want)return;sessionStorage.setItem('dsi-ibe-reload',want);}catch(e){return;}
      location.reload();
    });
  }
  /* When the booking tool moves to its next step (room chosen, guest details …) it jumps to the very
     top of the page. Right after a click inside the tool, such a jump goes to the top of the booking
     box instead, so the guest stays where they are booking. */
  var ibeT=0, _scrollTo=window.scrollTo, _scroll=window.scroll;
  function ibeRecent(){return Date.now()-ibeT<2500;}
  function ibeAim(){
    var w=doc.querySelector('ibe-up');if(!w)return;
    var box=w.closest('.bookmount')||w, r=box.getBoundingClientRect(), bar=(top?top.offsetHeight:0)+12;
    if(r.top<bar-2||r.top>window.innerHeight*0.5)_scrollTo.call(window,0,Math.max(0,window.scrollY+r.top-bar));
  }
  function toTop(a,b){var y=a&&typeof a==='object'?a.top:b;return y===0||y==='0';}
  window.scrollTo=function(a,b){if(ibeRecent()&&toTop(a,b)){ibeAim();return;}return _scrollTo.apply(window,arguments);};
  window.scroll=function(a,b){if(ibeRecent()&&toTop(a,b)){ibeAim();return;}return _scroll.apply(window,arguments);};
  doc.addEventListener('click',function(e){if(e.target.closest&&e.target.closest('ibe-up'))ibeT=Date.now();},true);
  window.addEventListener('hashchange',function(){
    var m=/^#\/([^\/]*)/.exec(location.hash);
    if(m&&['','index','haeuser','historie','impressum','datenschutz','agb'].indexOf(m[1])<0)ibeT=Date.now();
  });
  ['wheel','touchmove','keydown'].forEach(function(ev){window.addEventListener(ev,function(e){if(!(e.target.closest&&e.target.closest('ibe-up')))ibeT=0;},{passive:true});});
  /* also catch a jump made another way (scrollTop = 0, possibly animated): as soon as the box drops away below */
  var lastY=window.scrollY;
  window.addEventListener('scroll',function(){
    var up=window.scrollY<lastY-40;lastY=window.scrollY;
    if(!up||!ibeRecent())return;
    var w=doc.querySelector('ibe-up');if(!w)return;
    var box=w.closest('.bookmount')||w;
    if(box.getBoundingClientRect().top>window.innerHeight*0.6){ibeT=Date.now();ibeAim();}
  },{passive:true});

  /* ---------- header ---------- */
  var top=doc.getElementById('top'), burger=doc.querySelector('.burger');
  function closeNav(){root.classList.remove('nav-open');if(burger)burger.setAttribute('aria-expanded','false');}
  if(burger){
    burger.addEventListener('click',function(){var o=root.classList.toggle('nav-open');burger.setAttribute('aria-expanded',String(o));});
    doc.querySelectorAll('.nav a').forEach(function(a){a.addEventListener('click',closeNav);});
  }

  /* ---------- reveal ---------- */
  if('IntersectionObserver' in window){
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}});},{threshold:.08,rootMargin:'0px 0px -6% 0px'});
    doc.querySelectorAll('.reveal').forEach(function(el){io.observe(el);});
  }else{
    doc.querySelectorAll('.reveal').forEach(function(el){el.classList.add('in');});
  }

  /* ---------- parallax ----------
     data-speed="0.2"   moves the element vertically, relative to its parent's distance from the viewport centre
     data-speed-x="-0.3" moves it horizontally instead
     Images inside a frame are clamped so they never uncover the frame's edge. */
  var reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var pxEls=[].slice.call(doc.querySelectorAll('[data-speed],[data-speed-x]'));
  var ticking=false;
  function frame(){
    ticking=false;
    if(top)top.classList.toggle('is-stuck',window.scrollY>30);
    if(reduce)return;
    var vh=window.innerHeight, narrow=window.innerWidth<700;
    for(var i=0;i<pxEls.length;i++){
      var el=pxEls[i], host=el.parentElement, r=host.getBoundingClientRect();
      if(r.bottom<-300||r.top>vh+300)continue;
      var d=r.top+r.height/2-vh/2;
      if(el.hasAttribute('data-speed-x')){
        var sx=parseFloat(el.getAttribute('data-speed-x'))*(root.dir==='rtl'?-1:1);
        el.style.transform='translate3d('+(d*sx).toFixed(1)+'px,0,0)';
      }else{
        if(narrow&&el.tagName!=='IMG'){el.style.transform='';continue;}
        var ty=d*parseFloat(el.getAttribute('data-speed'));
        var max=(el.offsetHeight-host.offsetHeight)/2;
        if(el.tagName==='IMG'&&max>0)ty=Math.max(-max,Math.min(max,ty));
        el.style.transform='translate3d(0,'+ty.toFixed(1)+'px,0)';
      }
    }
  }
  function requestParallax(){if(!ticking){ticking=true;requestAnimationFrame(frame);}}
  window.addEventListener('scroll',requestParallax,{passive:true});
  window.addEventListener('resize',requestParallax);
  window.addEventListener('load',requestParallax);
  requestParallax();

  /* ---------- map ---------- */
  window.initMap=function(){
    var el=doc.getElementById('dsi-map');
    if(typeof L==='undefined'||!el||el._dsi)return;
    el._dsi=true;
    var map=L.map(el,{scrollWheelZoom:false,zoomSnap:0.25});
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}).addTo(map);
    var pts=[];
    HOUSES.forEach(function(h){
      /* Home and Be Free are neighbours (Be Free ~150 m north): Home's logo hangs below its point so the two never overlap. */
      var icon=L.divIcon({className:'logopin-wrap',iconSize:[0,0],iconAnchor:[0,0],popupAnchor:[0,h.down?4:-62],
        html:'<div class="logopin'+(h.down?' logopin--down':'')+'" style="--c:'+h.color+'"><img src="'+h.logo+'" alt="'+h.name+'" /></div>'});
      var m=L.marker([h.lat,h.lng],{icon:icon,title:h.name,riseOnHover:true}).addTo(map);
      m.bindPopup(function(){
        return '<div class="pop"><img src="'+h.logo+'" alt="'+h.name+'" /><address>'+h.addr+' · '+T('x.'+h.key+'.sub',h.sub)+'</address>'+
          '<div class="pa"><a href="'+h.route+'" target="_blank" rel="noopener">'+T('c.route','Route planen →')+'</a>'+
          '<a href="'+h.web+'" target="_blank" rel="noopener">'+T('c.web','Website ↗')+'</a></div></div>';
      });
      h._m=m;pts.push([h.lat,h.lng]);
    });
    map.fitBounds(pts,{padding:el.clientWidth<520?[48,64]:[80,80]});
    doc.querySelectorAll('.routecard').forEach(function(c){
      c.addEventListener('click',function(e){
        if(e.target.closest('a'))return;
        var h=HOUSES.filter(function(x){return x.key===c.getAttribute('data-k');})[0];
        if(h&&h._m){map.setView([h.lat,h.lng],15);h._m.openPopup();}
      });
    });
  };
  if(typeof L!=='undefined')window.initMap();
})();
