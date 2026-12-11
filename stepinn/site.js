/* Do Step Inn — shared behaviour: reveal-on-scroll, route list, interactive map with logo markers. */
(function(){
  var y=document.getElementById('yr');if(y)y.textContent=new Date().getFullYear();

  if('IntersectionObserver' in window){
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}});},{threshold:.1,rootMargin:'0px 0px -5% 0px'});
    document.querySelectorAll('.reveal').forEach(function(el){io.observe(el);});
  }else{
    document.querySelectorAll('.reveal').forEach(function(el){el.classList.add('in');});
  }

  function route(addr){return 'https://www.google.com/maps/dir/?api=1&destination='+encodeURIComponent(addr);}
  /* Pin positions are approximate (by district); the route buttons use the exact address. */
  var HOUSES=[
    {key:'home',name:'Do Step Inn — Home',color:'#a8846c',lat:48.1969,lng:16.3330,addr:'Felberstraße 20, 1150 Wien',sub:'gegenüber Westbahnhof',web:'https://dostepinnhome.com'},
    {key:'central',name:'Do Step Inn — Central',color:'#F08A0B',lat:48.1861,lng:16.3752,addr:'Südtiroler Platz 3, 1040 Wien',sub:'am Hauptbahnhof',web:'https://dostepinncentral.at'},
    {key:'living',name:'Do Step Inn — Living',color:'#1fa37e',lat:48.1773,lng:16.3340,addr:'Wurmbstraße 36, 1120 Wien',sub:'Meidling',web:'https://dostepinn-living.at'},
    {key:'befree',name:'Be Free Hostel',color:'#9a4fd0',lat:48.1951,lng:16.3290,addr:'Beingasse 13, 1150 Wien',sub:'nahe Westbahnhof',web:'https://befree-hostel.com',down:true}
  ];
  HOUSES.forEach(function(h){h.route=route(h.addr);h.logo='/assets/img/logos/'+h.key+'.png';});

  var rl=document.getElementById('routelist');
  if(rl){
    rl.innerHTML=HOUSES.map(function(h){
      return '<div class="routecard" data-k="'+h.key+'" style="--c:'+h.color+'">'+
        '<div class="rh"><img src="'+h.logo+'" alt="'+h.name+'" loading="lazy" /><small>'+h.sub+'</small></div>'+
        '<address>'+h.addr+'</address>'+
        '<div class="ra"><a class="btn btn--p" href="'+h.route+'" target="_blank" rel="noopener">Route planen →</a>'+
        '<a class="btn btn--g" href="'+h.web+'" target="_blank" rel="noopener">Website ↗</a></div>'+
      '</div>';
    }).join('');
  }

  window.initMap=function(){
    var el=document.getElementById('dsi-map');
    if(typeof L==='undefined'||!el||el._dsi)return;
    el._dsi=true;
    var map=L.map(el,{scrollWheelZoom:false});
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}).addTo(map);
    var pts=[];
    HOUSES.forEach(function(h){
      /* Home and Be Free are neighbours: Be Free's logo hangs below its point so the two never overlap. */
      var icon=L.divIcon({className:'logopin-wrap',iconSize:[0,0],iconAnchor:[0,0],popupAnchor:[0,h.down?4:-58],
        html:'<div class="logopin'+(h.down?' logopin--down':'')+'" style="--c:'+h.color+'"><img src="'+h.logo+'" alt="'+h.name+'" /></div>'});
      var m=L.marker([h.lat,h.lng],{icon:icon,title:h.name,riseOnHover:true}).addTo(map);
      m.bindPopup('<div class="pop"><img src="'+h.logo+'" alt="'+h.name+'" /><address>'+h.addr+' · '+h.sub+'</address>'+
        '<div class="pa"><a href="'+h.route+'" target="_blank" rel="noopener">Route planen →</a>'+
        '<a href="'+h.web+'" target="_blank" rel="noopener">Website ↗</a></div></div>');
      h._m=m;pts.push([h.lat,h.lng]);
    });
    map.fitBounds(pts,{padding:[70,70]});
    document.querySelectorAll('.routecard').forEach(function(c){
      c.addEventListener('click',function(e){
        if(e.target.closest('a'))return;
        var h=HOUSES.filter(function(x){return x.key===c.getAttribute('data-k');})[0];
        if(h&&h._m){map.setView([h.lat,h.lng],15);h._m.openPopup();}
      });
    });
  };
  if(typeof L!=='undefined')window.initMap();
})();
