// Tutorial de bienvenida (carrusel). Se carga solo cuando se abre: no pesa en la carga inicial del mapa.
// Las ilustraciones usan elementos reales de la interfaz (chips, marcadores, botones) y la diapositiva de capas
// usa los mismos interruptores que el panel de capas, conectados al estado real del mapa.
import { esc, fmt } from "./util.js";
// Textos del tutorial: se escapan y después «**…**» pasa a negrita (solo marcas propias, nada de HTML de afuera).
const rico = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");

const TXT = {
  es: {
    region: "Tutorial de Descubrí Montevideo", paso: "Paso {n} de {t}", irA: "Ir al paso {n}: {titulo}",
    anterior: "Anterior", siguiente: "Siguiente", omitir: "Omitir tutorial", cerrar: "Cerrar el tutorial", comenzar: "Comenzar",
    explorar: "Comenzar a explorar", deNuevo: "Volver a empezar",
    s: [
      { t: "¡Descubrí Montevideo!", d: "Explorá **lugares increíbles**, descubrí **barrios**, conocé **playas** y organizá tus **paseos** (desde un solo mapa)." },
      { t: "Todo Montevideo en un mapa", d: "**Mové el mapa**, **acercá o alejá** la vista y **seleccioná los lugares** que te interesan (para conocer más información).",
        g: ["**Arrastrá** con un dedo (o el mouse) para moverte.", "**Pellizcá** con dos dedos (o usá + y −) para acercar o alejar.", "De lejos el mapa queda **limpio**: al acercarte van **apareciendo los lugares**.", "**Tocá un icono** para ver el lugar (foto, cómo llegar y guardar)."] },
      { t: "Encontrá lo que estás buscando", d: "Utilizá el **buscador** y las **categorías** para descubrir restaurantes, museos, playas, parques y actividades (y mucho más).",
        busca: "Ej.: Teatro Solís, Pocitos, helado…", cats: "**Tocá una categoría** para ver solo esos lugares (tocala de nuevo para quitarla)." },
      { t: "¿Qué hay cerca de vos?", d: "**Compartí tu ubicación** si querés conocer **lugares cercanos** (restaurantes, cafeterías, atracciones y más).",
        opc: "**Es opcional** (tu navegador te va a pedir permiso). La ubicación se usa **solo en tu dispositivo**: no se guarda ni se envía.",
        boton: "Explorar cerca de mí", ok: "Listo: ya ves lo que tenés cerca en «Cerca de vos».", no: "No diste permiso. Podés usar el mapa igual." },
      { t: "Armá tu propio paseo", d: "Elegí **cuánto tiempo tenés**, **qué querés conocer** y **cómo preferís trasladarte**. Descubrí recorridos para disfrutar Montevideo (a tu ritmo).",
        g: ["En la ficha de un lugar, tocá **«Guardar»** para tenerlo en tus favoritos (♡ arriba).", "Tocá **«Agregar a mi recorrido»** para sumarlo a tu paseo.", "En **«Armá tu recorrido»** elegís tiempo, intereses y cómo te movés (después podés cambiar el orden)."],
        tiempo: "Medio día", int: "Historia", modo: "Caminando", guardar: "Guardar", agregar: "Agregar a mi recorrido" },
      { t: "Activá las herramientas que necesitás", d: "El mapa tiene **diferentes capas de información**. Podés **activar o desactivar** cada servicio (para mostrar solamente lo que te interesa).",
        combinar: "Podés combinar diferentes capas para ver **la información que necesitás**.", aplica: "Los cambios se ven en el mapa **al momento** (y quedan guardados en este dispositivo).",
        reset: "Restablecer configuración" },
      { t: "¡Montevideo te espera!", d: "Ahora ya conocés **las funciones principales**. Explorá la ciudad y **descubrí nuevos lugares**.",
        volver: "Podés volver a ver esta guía cuando quieras (desde el menú: **«¿Cómo se usa?»**)." },
    ],
  },
  en: {
    region: "Discover Montevideo tutorial", paso: "Step {n} of {t}", irA: "Go to step {n}: {titulo}",
    anterior: "Previous", siguiente: "Next", omitir: "Skip tutorial", cerrar: "Close the tutorial", comenzar: "Start",
    explorar: "Start exploring", deNuevo: "Start over",
    s: [
      { t: "Discover Montevideo!", d: "Explore **amazing places**, discover **neighbourhoods**, visit **beaches** and plan your **outings** (from a single map)." },
      { t: "All of Montevideo on one map", d: "**Move the map**, **zoom in or out** and **select the places** you are interested in (to learn more).",
        g: ["**Drag** with one finger (or the mouse) to move around.", "**Pinch** with two fingers (or use + and −) to zoom in or out.", "Zoomed out the map stays **clean**: **places appear** as you zoom in.", "**Tap an icon** to see the place (photo, directions and save)."] },
      { t: "Find what you are looking for", d: "Use the **search box** and the **categories** to discover restaurants, museums, beaches, parks and activities (and much more).",
        busca: "E.g. Teatro Solís, Pocitos, ice cream…", cats: "**Tap a category** to see only those places (tap it again to remove it)." },
      { t: "What is near you?", d: "**Share your location** if you want to find **places nearby** (restaurants, cafés, sights and more).",
        opc: "**It is optional** (your browser will ask for permission). Your location is used **only on your device**: it is not stored or sent.",
        boton: "Explore near me", ok: "Done: you can now see what is nearby in “Near you”.", no: "You did not give permission. You can still use the map." },
      { t: "Plan your own outing", d: "Choose **how much time you have**, **what you want to see** and **how you prefer to get around**. Discover routes to enjoy Montevideo (at your own pace).",
        g: ["On a place's page, tap **“Save”** to keep it in your favourites (♡ at the top).", "Tap **“Add to my route”** to include it in your outing.", "In **“Plan your route”** you choose time, interests and how you get around (then you can change the order)."],
        tiempo: "Half a day", int: "History", modo: "Walking", guardar: "Save", agregar: "Add to my route" },
      { t: "Turn on the tools you need", d: "The map has **different layers of information**. You can **turn each service on or off** (to show only what you are interested in).",
        combinar: "You can combine different layers to see **the information you need**.", aplica: "Changes show on the map **straight away** (and are saved on this device).",
        reset: "Reset settings" },
      { t: "Montevideo is waiting for you!", d: "Now you know **the main features**. Explore the city and **discover new places**.",
        volver: "You can see this guide again at any time (from the menu: **“How does it work?”**)." },
    ],
  },
  pt: {
    region: "Tutorial do Descubra Montevidéu", paso: "Passo {n} de {t}", irA: "Ir para o passo {n}: {titulo}",
    anterior: "Anterior", siguiente: "Próximo", omitir: "Pular tutorial", cerrar: "Fechar o tutorial", comenzar: "Começar",
    explorar: "Começar a explorar", deNuevo: "Recomeçar",
    s: [
      { t: "Descubra Montevidéu!", d: "Explore **lugares incríveis**, descubra **bairros**, conheça **praias** e organize seus **passeios** (em um só mapa)." },
      { t: "Toda Montevidéu em um mapa", d: "**Mova o mapa**, **aproxime ou afaste** a vista e **selecione os lugares** que lhe interessam (para saber mais).",
        g: ["**Arraste** com um dedo (ou o mouse) para se mover.", "**Faça pinça** com dois dedos (ou use + e −) para aproximar ou afastar.", "De longe o mapa fica **limpo**: ao aproximar, **os lugares vão aparecendo**.", "**Toque num ícone** para ver o lugar (foto, como chegar e salvar)."] },
      { t: "Encontre o que procura", d: "Use a **busca** e as **categorias** para descobrir restaurantes, museus, praias, parques e atividades (e muito mais).",
        busca: "Ex.: Teatro Solís, Pocitos, sorvete…", cats: "**Toque numa categoria** para ver só esses lugares (toque de novo para tirá-la)." },
      { t: "O que há perto de você?", d: "**Compartilhe sua localização** se quiser conhecer **lugares próximos** (restaurantes, cafés, atrações e mais).",
        opc: "**É opcional** (seu navegador vai pedir permissão). A localização é usada **só no seu dispositivo**: não é guardada nem enviada.",
        boton: "Explorar perto de mim", ok: "Pronto: você já vê o que tem perto em «Perto de você».", no: "Você não deu permissão. Pode usar o mapa assim mesmo." },
      { t: "Monte seu próprio passeio", d: "Escolha **quanto tempo tem**, **o que quer conhecer** e **como prefere se deslocar**. Descubra roteiros para aproveitar Montevidéu (no seu ritmo).",
        g: ["Na ficha de um lugar, toque em **«Salvar»** para tê-lo nos favoritos (♡ em cima).", "Toque em **«Adicionar ao meu roteiro»** para incluí-lo no passeio.", "Em **«Monte seu roteiro»** você escolhe tempo, interesses e como se desloca (depois pode mudar a ordem)."],
        tiempo: "Meio dia", int: "História", modo: "A pé", guardar: "Salvar", agregar: "Adicionar ao meu roteiro" },
      { t: "Ative as ferramentas de que precisa", d: "O mapa tem **diferentes camadas de informação**. Você pode **ativar ou desativar** cada serviço (para mostrar só o que lhe interessa).",
        combinar: "Você pode combinar diferentes camadas para ver **a informação de que precisa**.", aplica: "As mudanças aparecem no mapa **na hora** (e ficam salvas neste dispositivo).",
        reset: "Restaurar configuração" },
      { t: "Montevidéu espera por você!", d: "Agora você já conhece **as funções principais**. Explore a cidade e **descubra novos lugares**.",
        volver: "Você pode ver este guia de novo quando quiser (no menu: **«Como usar?»**)." },
    ],
  },
};

let abierto = null;
export function abrir(op) {
  if (abierto) return;
  const T = TXT[op.lang] || TXT.es, N = T.s.length, ic = op.icono;
  const previo = document.activeElement;
  let i = 0, ubic = "";
  const raiz = document.createElement("div");
  raiz.className = "tutorial";
  raiz.innerHTML = `<div class="tut-velo"></div>
    <div class="tut-caja" role="dialog" aria-modal="true" aria-labelledby="tutTitulo" aria-roledescription="carrusel" aria-label="${esc(T.region)}">
      <div class="tut-arriba"><span class="tut-paso" id="tutPaso" aria-live="polite"></span>
        <button type="button" class="tut-x" data-tut="cerrar" aria-label="${esc(T.cerrar)}" title="${esc(T.cerrar)}">×</button></div>
      <div class="tut-barra" role="progressbar" aria-valuemin="1" aria-valuemax="${N}"><i></i></div>
      <div class="tut-cuerpo" id="tutCuerpo"></div>
      <div class="tut-puntos" role="group">${T.s.map((s, k) => `<button type="button" class="tut-punto" data-tut="ir" data-i="${k}" aria-label="${esc(fmt(T.irA, { n: k + 1, titulo: s.t }))}"></button>`).join("")}</div>
      <div class="tut-pie" id="tutPie"></div>
    </div>`;
  document.body.append(raiz);
  abierto = raiz;
  const caja = raiz.querySelector(".tut-caja"), cuerpo = raiz.querySelector("#tutCuerpo"), pie = raiz.querySelector("#tutPie");

  const ilus = [
    // 1. bienvenida: la marca y lo que se ve en el mapa
    () => `<div class="tut-ilus tut-portada"><svg class="tut-logo" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="30" fill="#0f2a3d"/><path d="M14 40c6-10 12-14 18-14s12 4 18 14" fill="none" stroke="#f4b942" stroke-width="5" stroke-linecap="round"/><circle cx="32" cy="20" r="6" fill="#f4b942"/></svg>
      <div class="tut-mini-mapa">${["turismo", "cultura", "gastronomia", "naturaleza"].map((c, k) => `<span class="pdi c-${c} m${k}${k === 0 ? " dest" : ""}">${ic(c)}</span>`).join("")}<span class="pdi c-compras m4">${ic("compras")}</span></div></div>`,
    // 2. el mapa: gestos y una ficha
    () => `<div class="tut-ilus tut-gestos"><div class="tut-mini-mapa grande"><span class="pdi c-cultura dest m1">${ic("cultura")}</span><span class="pdi c-gastronomia m4">${ic("gastronomia")}</span>
        <span class="tut-zoom" aria-hidden="true"><b>+</b><b>−</b></span><span class="tut-mano" aria-hidden="true">☝</span></div>
      <ol class="tut-lista">${T.s[1].g.map((x) => `<li>${rico(x)}</li>`).join("")}</ol></div>`,
    // 3. buscador y categorías (los chips reales, sin acción)
    () => `<div class="tut-ilus"><div class="tut-busca" aria-hidden="true">${ic("buscar")}<span>${esc(T.s[2].busca)}</span></div>
      <div class="tut-chips" aria-hidden="true">${["turismo", "cultura", "gastronomia", "naturaleza", "compras", "experiencias"].map((c) => `<span class="chip c-${c}${c === "cultura" ? " sel" : ""}">${ic(c)}</span>`).join("")}</div>
      <p class="tut-nota">${rico(T.s[2].cats)}</p></div>`,
    // 4. cerca de vos (el botón funciona de verdad y solo pide permiso si la persona lo toca)
    () => `<div class="tut-ilus"><div class="tut-mini-mapa"><span class="punto-yo m2"></span><span class="tut-radio m2"></span><span class="pdi c-gastronomia m1">${ic("gastronomia")}</span><span class="pdi c-turismo m3">${ic("turismo")}</span></div>
      <p class="tut-nota">${rico(T.s[3].opc)}</p>
      <button type="button" class="btn ancho" data-tut="ubicacion">${ic("pin")}${esc(T.s[3].boton)}</button>
      ${ubic ? `<p class="tut-estado" role="status">${esc(ubic)}</p>` : ""}</div>`,
    // 5. recorridos: botones de la ficha y el formulario (representación)
    () => `<div class="tut-ilus"><div class="tut-acciones" aria-hidden="true"><span class="accion">${ic("corazon")}${esc(T.s[4].guardar)}</span><span class="accion">${ic("mas")}${esc(T.s[4].agregar)}</span><span class="tut-flecha">→</span>
        <span class="opcion sel">${esc(T.s[4].tiempo)}</span><span class="opcion sel">${esc(T.s[4].int)}</span><span class="opcion sel">${esc(T.s[4].modo)}</span></div>
      <ol class="tut-lista">${T.s[4].g.map((x) => `<li>${rico(x)}</li>`).join("")}</ol></div>`,
    // 6. capas: interruptores REALES (los mismos del panel de capas)
    // (los interruptores van antes de la nota para que en el celular se vean sin desplazar)
    () => `<div class="tut-capas"><div class="capas-serv" id="tutCapas">${op.htmlCapas()}</div>
      <p class="tut-nota">${rico(T.s[5].combinar)} ${rico(T.s[5].aplica)}</p>
      <button type="button" class="btn sec ancho" data-accion="restablecerCapas">${esc(T.s[5].reset)}</button></div>`,
    // 7. final
    () => `<div class="tut-ilus tut-portada"><svg class="tut-logo" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="30" fill="#0f2a3d"/><path d="M18 33l9 9 19-20" fill="none" stroke="#f4b942" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>
      <p class="tut-nota">${rico(T.s[6].volver)}</p></div>`,
  ];

  function pintar(foco = false) {
    const s = T.s[i];
    raiz.classList.toggle("modo-capas", i === 5);           // en la diapositiva de capas se ve el mapa detrás
    if (i === 5) op.panelMin?.();
    cuerpo.innerHTML = `<div class="tut-diapo" role="group" aria-roledescription="diapositiva" aria-label="${esc(fmt(T.paso, { n: i + 1, t: N }))}">
      <h2 id="tutTitulo" tabindex="-1">${esc(s.t)}</h2><p class="tut-desc">${rico(s.d)}</p>${ilus[i]()}</div>`;
    raiz.querySelector("#tutPaso").textContent = fmt(T.paso, { n: i + 1, t: N });
    const barra = raiz.querySelector(".tut-barra"); barra.setAttribute("aria-valuenow", i + 1); barra.setAttribute("aria-valuetext", fmt(T.paso, { n: i + 1, t: N }));
    barra.querySelector("i").style.width = Math.round(((i + 1) / N) * 100) + "%";
    raiz.querySelectorAll(".tut-punto").forEach((b, k) => { b.setAttribute("aria-current", k === i ? "step" : "false"); });
    const ult = i === N - 1;
    pie.innerHTML = (i === 0 ? `<button type="button" class="btn sec" data-tut="omitir">${esc(T.omitir)}</button><button type="button" class="btn" data-tut="sig">${esc(T.comenzar)}</button>`
      : ult ? `<button type="button" class="btn sec" data-tut="reiniciar">${esc(T.deNuevo)}</button><button type="button" class="btn" data-tut="fin">${esc(T.explorar)}</button>`
      : `<button type="button" class="btn sec" data-tut="ant">${esc(T.anterior)}</button><button type="button" class="btn" data-tut="sig">${esc(T.siguiente)}</button>`) +
      (i > 0 && !ult ? `<button type="button" class="tut-omitir" data-tut="omitir">${esc(T.omitir)}</button>` : "");
    cuerpo.scrollTop = 0;
    if (foco) raiz.querySelector("#tutTitulo").focus({ preventScroll: true });
  }
  function cerrar(estado) {
    document.removeEventListener("keydown", teclas, true);
    raiz.classList.add("saliendo");
    setTimeout(() => raiz.remove(), 160);
    abierto = null; op.alCerrar(estado);
    if (previo && previo.focus && document.contains(previo)) previo.focus();
  }
  const ir = (k) => { i = Math.max(0, Math.min(N - 1, k)); pintar(true); };

  raiz.addEventListener("click", (e) => {
    const b = e.target.closest("[data-tut]"); if (!b) return;
    const a = b.dataset.tut;
    if (a === "sig") ir(i + 1); else if (a === "ant") ir(i - 1); else if (a === "ir") ir(Number(b.dataset.i));
    else if (a === "reiniciar") ir(0); else if (a === "omitir") cerrar("omitido"); else if (a === "cerrar") cerrar(i === N - 1 ? "completo" : "cerrado");
    else if (a === "fin") cerrar("completo");
    else if (a === "ubicacion") op.pedirUbicacion(() => { ubic = T.s[3].ok; if (i === 3) pintar(); }, () => { ubic = T.s[3].no; if (i === 3) pintar(); });
  });
  function teclas(e) {
    if (!abierto) return;
    if (e.key === "Escape") { e.preventDefault(); cerrar("cerrado"); return; }
    const enControl = e.target.closest("input, select, textarea");
    if (!enControl && e.key === "ArrowRight") { e.preventDefault(); ir(i + 1); }
    if (!enControl && e.key === "ArrowLeft") { e.preventDefault(); ir(i - 1); }
    if (e.key === "Tab") {   // el foco no se escapa del diálogo
      const f = [...caja.querySelectorAll("button, input, [tabindex='-1'], a[href]")].filter((x) => !x.disabled && x.offsetParent !== null);
      const pri = f[0], ult = f[f.length - 1];
      if (e.shiftKey && document.activeElement === pri) { e.preventDefault(); ult.focus(); }
      else if (!e.shiftKey && document.activeElement === ult) { e.preventDefault(); pri.focus(); }
    }
  }
  document.addEventListener("keydown", teclas, true);
  // deslizar con el dedo para pasar de diapositiva
  let x0 = null;
  cuerpo.addEventListener("pointerdown", (e) => { if (!e.target.closest("input, button, label")) x0 = e.clientX; });
  cuerpo.addEventListener("pointerup", (e) => { if (x0 == null) return; const dx = e.clientX - x0; x0 = null; if (Math.abs(dx) > 60) ir(i + (dx < 0 ? 1 : -1)); });
  raiz.querySelector(".tut-velo").addEventListener("click", () => { if (i !== 5) cerrar("cerrado"); });
  pintar(true);
}
export const estaAbierto = () => !!abierto;
