/* Compartir gráficos como imagen (PNG) para redes sociales.
   Cada bloque con [data-compartir] recibe un botón. La imagen lleva el gráfico,
   el delito y el municipio elegidos, la fuente y la dirección del sitio. */
(function(){
  // Ícono de compartir al estilo iOS: flecha que sale de una caja abierta.
  var ICONO='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2.8v11.4M8.3 6.4 12 2.8l3.7 3.6M8.6 9.6H7a2 2 0 0 0-2 2v7.6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7.6a2 2 0 0 0-2-2h-1.6"/></svg>';
  var lib=null,tactil=window.matchMedia&&window.matchMedia("(pointer:coarse)").matches;

  function cargar(){
    if(window.htmlToImage)return Promise.resolve(window.htmlToImage);
    if(lib)return lib;
    lib=new Promise(function(ok,mal){var s=document.createElement("script");s.src="html-to-image.js";s.onload=function(){ok(window.htmlToImage)};s.onerror=function(){lib=null;mal(new Error("no cargó la librería"))};document.head.appendChild(s)});
    return lib;
  }
  function contexto(b){var C=window.OBAQ&&OBAQ.captura;return b.getAttribute("data-contexto")||(C?C.contexto():"")}
  // Dirección que va en el pie de cada imagen. Vacía por ahora: se pondrá el dominio propio
  // (observatoriobq.com) cuando esté comprado.
  var DOMINIO="";
  function sitio(){return DOMINIO}
  function slug(t){return t.normalize("NFD").replace(/[̀-ͯ]/g,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"").replace(/^(.{0,90})-.*$/,function(t,a){return t.length>90?a:t})}

  // Formato: vertical (1080 × 1350) desde el celular, para WhatsApp e historias;
  // horizontal desde el computador. Las tablas anchas siempre van en horizontal.
  function armar(bloque,vertical){
    var C=window.OBAQ&&OBAQ.captura,caja=document.createElement("div");caja.className="captura"+(vertical?" vertical":"");
    var logo=document.querySelector(".logo svg");
    caja.innerHTML='<div class="cap-top"><span class="cap-marca">'+(logo?logo.outerHTML:"")+'Observatorio <b>BAQ</b></span><span class="cap-ctx"></span></div><div class="cap-flag"></div>';
    caja.querySelector(".cap-ctx").textContent=contexto(bloque);
    var copia=bloque.cloneNode(true);
    var svg=copia.querySelector("#serie");if(svg&&C&&C.serie)svg.innerHTML=C.serie(984);
    [].forEach.call(copia.querySelectorAll(".comp,.como"),function(e){e.remove()});
    [].forEach.call(copia.querySelectorAll("[id]:not(pattern)"),function(e){e.removeAttribute("id")});
    copia.removeAttribute("data-compartir");copia.style.margin="0";
    // En la imagen no sirven los enlaces de ayuda, y la fuente ya va en el pie.
    [].forEach.call(copia.querySelectorAll(".porque,[data-sin-captura]"),function(e){e.remove()});
    caja.appendChild(copia);
    // Los gráficos se vuelven a dibujar al ancho de la imagen: dibujados al ancho del
    // celular y luego ampliados, los textos salían enormes.
    var orig=bloque.querySelectorAll(".chart"),dest=copia.querySelectorAll(".chart");
    [].forEach.call(orig,function(o,i){if(!o._barras||!dest[i]||!window.OBAQ||!OBAQ.barrasMes)return;
      var t=document.createElement("div");t.id="cap-"+(o.id||i);t.style.width=vertical?"620px":"984px";caja.appendChild(t);
      var op={};for(var k in o._barras[2])op[k]=o._barras[2][k];if(vertical)op.alto=320;
      OBAQ.barrasMes(t,o._barras[0],o._barras[1],op);dest[i].innerHTML=t.innerHTML;t.remove()});
    var pie=document.createElement("div");pie.className="cap-pie";
    pie.innerHTML="<span></span><b></b>";var fte=bloque.getAttribute("data-fuente")||(C?C.fuente:"");pie.firstChild.textContent=fte+(/no oficial/.test(fte)?"":" Cifras provisionales.");pie.lastChild.textContent=sitio();
    caja.appendChild(pie);
    document.body.appendChild(caja);
    var ancho=1080;if(!vertical)[].forEach.call(caja.querySelectorAll(".tablewrap"),function(t){ancho=Math.max(ancho,t.scrollWidth+96)});
    caja.style.width=Math.min(ancho,2400)+"px";
    return caja;
  }

  function entregar(blob,nombre,titulo){
    var file=null;try{file=new File([blob],nombre,{type:"image/png"})}catch(e){}
    if(tactil&&file&&navigator.canShare&&navigator.canShare({files:[file]}))
      return navigator.share({files:[file],title:titulo,text:titulo+" · "+location.href}).catch(function(e){if(e&&e.name!=="AbortError")bajar(blob,nombre)});
    bajar(blob,nombre);
  }
  function bajar(blob,nombre){var u=URL.createObjectURL(blob),a=document.createElement("a");a.href=u;a.download=nombre;document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(u)},4000)}

  function compartir(bloque,btn){
    var h=bloque.querySelector("h1,h2,h3"),titulo=h?h.textContent.replace(/\s+/g," ").trim():"Gráfico",ctx=contexto(bloque);
    var nombre="observatorio-baq-"+slug(titulo+(ctx?"-"+ctx:""))+".png";
    btn.disabled=true;btn.setAttribute("aria-busy","true");
    var caja=null;
    cargar().then(function(H){
      caja=armar(bloque,tactil&&!bloque.querySelector(".tablewrap"));
      var bg=getComputedStyle(caja).backgroundColor,opc={pixelRatio:2,backgroundColor:bg,style:{position:"static",left:"0",top:"0"}};
      return H.toBlob(caja,opc).catch(function(){opc.skipFonts=true;return H.toBlob(caja,opc)});
    }).then(function(blob){if(!blob)throw new Error("imagen vacía");return entregar(blob,nombre,titulo)})
    .catch(function(e){aviso("No se pudo crear la imagen ("+e.message+").")})
    .then(function(){if(caja)caja.remove();btn.disabled=false;btn.removeAttribute("aria-busy")});
  }
  function aviso(m){var p=document.createElement("div");p.className="comp-aviso";p.setAttribute("role","status");p.textContent=m;document.body.appendChild(p);setTimeout(function(){p.remove()},5000)}

  function preparar(b){
    if(b.querySelector(":scope > .comp"))return;
    var btn=document.createElement("button");btn.type="button";btn.className="comp";
    var et=tactil?"Compartir este gráfico como imagen":"Descargar este gráfico como imagen";
    btn.innerHTML=ICONO;btn.title=et;btn.setAttribute("aria-label",et);
    btn.onclick=function(){compartir(b,btn)};
    b.classList.add("con-comp");b.insertBefore(btn,b.firstChild);
  }
  [].forEach.call(document.querySelectorAll("[data-compartir]"),preparar);
  // Para bloques que se arman después de cargar los datos (por ejemplo, la ficha de un barrio).
  window.OBAQ=window.OBAQ||{};OBAQ.compartible=preparar;
})();
