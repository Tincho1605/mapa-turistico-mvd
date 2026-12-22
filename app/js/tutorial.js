// Guía de bienvenida: tres pasos cortos en una tarjeta abajo (el mapa se sigue viendo).
// Se carga solo cuando se abre: no pesa en la carga inicial. La app la muestra únicamente si la persona
// todavía no empezó a usar el mapa; después se puede volver a abrir desde el menú («¿Cómo se usa?»).
import { esc, fmt } from "./util.js";
// Textos: se escapan y después «**…**» pasa a negrita (solo marcas propias, nada de HTML de afuera).
const rico = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>");

const TXT = {
  es: {
    region: "Guía de bienvenida", paso: "Paso {n} de {t}", irA: "Ir al paso {n}: {titulo}",
    anterior: "Anterior", siguiente: "Siguiente", omitir: "Saltar", cerrar: "Cerrar la guía", explorar: "Empezar",
    s: [
      { t: "Bienvenido a Montevideo", d: "**Mové y acercá el mapa**: los lugares aparecen a medida que te acercás. **Tocá un icono** para ver foto, cómo llegar y más." },
      { t: "Buscá lo que quieras", d: "Escribí en el **buscador** (un lugar, un barrio, «cajero», «taxi», «playa») o tocá una **categoría**. En el **menú ☰** están el idioma, el modo nocturno y todas las secciones." },
      { t: "Cerca tuyo, con tranquilidad", d: "Si **compartís tu ubicación**, ves qué hay cerca y te avisamos si entrás a una zona donde conviene tener más cuidado. **Es opcional** y no sale de tu teléfono.",
        boton: "Activar ubicación", ok: "Listo: ya ves lo que tenés cerca.", no: "No diste permiso. Podés usar el mapa igual." },
    ],
  },
  en: {
    region: "Welcome guide", paso: "Step {n} of {t}", irA: "Go to step {n}: {titulo}",
    anterior: "Back", siguiente: "Next", omitir: "Skip", cerrar: "Close the guide", explorar: "Start",
    s: [
      { t: "Welcome to Montevideo", d: "**Move and zoom the map**: places appear as you get closer. **Tap an icon** to see photos, directions and more." },
      { t: "Search for anything", d: "Type in the **search box** (a place, a neighbourhood, “ATM”, “taxi”, “beach”) or tap a **category**. The **☰ menu** has the language, dark mode and every section." },
      { t: "What's near you, with peace of mind", d: "If you **share your location**, you'll see what's nearby and we'll let you know when you enter an area where it's worth taking extra care. **It's optional** and never leaves your phone.",
        boton: "Turn on location", ok: "Done: you can now see what's near you.", no: "Permission not given. You can still use the map." },
    ],
  },
  pt: {
    region: "Guia de boas-vindas", paso: "Passo {n} de {t}", irA: "Ir ao passo {n}: {titulo}",
    anterior: "Anterior", siguiente: "Próximo", omitir: "Pular", cerrar: "Fechar o guia", explorar: "Começar",
    s: [
      { t: "Bem-vindo a Montevidéu", d: "**Mova e aproxime o mapa**: os lugares aparecem conforme você se aproxima. **Toque em um ícone** para ver foto, como chegar e mais." },
      { t: "Busque o que quiser", d: "Escreva na **busca** (um lugar, um bairro, “caixa eletrônico”, “táxi”, “praia”) ou toque em uma **categoria**. No **menu ☰** estão o idioma, o modo noturno e todas as seções." },
      { t: "Perto de você, com tranquilidade", d: "Se você **compartilhar sua localização**, verá o que há por perto e avisaremos se entrar em uma área onde convém ter mais cuidado. **É opcional** e não sai do seu celular.",
        boton: "Ativar localização", ok: "Pronto: você já vê o que tem por perto.", no: "Você não deu permissão. Pode usar o mapa mesmo assim." },
    ],
  },
  fr: {
    region: "Guide de bienvenue", paso: "Étape {n} sur {t}", irA: "Aller à l'étape {n} : {titulo}",
    anterior: "Précédent", siguiente: "Suivant", omitir: "Passer", cerrar: "Fermer le guide", explorar: "Commencer",
    s: [
      { t: "Bienvenue à Montevideo", d: "**Déplacez et zoomez la carte** : les lieux apparaissent à mesure que vous vous rapprochez. **Touchez une icône** pour voir la photo, l'itinéraire et plus encore." },
      { t: "Cherchez ce que vous voulez", d: "Tapez dans la **recherche** (un lieu, un quartier, « distributeur », « taxi », « plage ») ou touchez une **catégorie**. Le **menu ☰** contient la langue, le mode sombre et toutes les rubriques." },
      { t: "Autour de vous, en toute tranquillité", d: "Si vous **partagez votre position**, vous verrez ce qu'il y a autour et nous vous préviendrons si vous entrez dans une zone où il vaut mieux être plus prudent. **C'est facultatif** et rien ne quitte votre téléphone.",
        boton: "Activer la localisation", ok: "C'est fait : vous voyez ce qu'il y a autour de vous.", no: "Autorisation refusée. Vous pouvez quand même utiliser la carte." },
    ],
  },
  zh: {
    region: "欢迎指南", paso: "第 {n} 步，共 {t} 步", irA: "前往第 {n} 步：{titulo}",
    anterior: "上一步", siguiente: "下一步", omitir: "跳过", cerrar: "关闭指南", explorar: "开始",
    s: [
      { t: "欢迎来到蒙得维的亚", d: "**拖动和缩放地图**：越靠近，显示的地点越多。**点击图标**即可查看照片、路线等信息。" },
      { t: "想找什么都可以搜", d: "在**搜索框**输入（地点、街区、“取款机”、“出租车”、“海滩”），或点击一个**类别**。**☰ 菜单**里有语言、夜间模式和所有栏目。" },
      { t: "附近的地点，安心出行", d: "如果**共享你的位置**，就能看到附近有什么；当你进入需要多加小心的区域时，我们会提醒你。**这是可选的**，位置不会离开你的手机。",
        boton: "开启定位", ok: "好了：现在可以看到你附近的地点。", no: "未获得权限。你仍然可以使用地图。" },
    ],
  },
};

let abierto = null;
export function abrir(op) {
  if (abierto) return;
  const T = TXT[op.lang] || TXT.en, N = T.s.length, ic = op.icono;
  const previo = document.activeElement;
  let i = 0, ubic = "";
  const raiz = document.createElement("div");
  raiz.className = "tutorial";
  raiz.innerHTML = `<div class="tut-velo"></div>
    <div class="tut-caja" role="dialog" aria-modal="true" aria-labelledby="tutTitulo" aria-roledescription="carrusel" aria-label="${esc(T.region)}">
      <div class="tut-arriba"><span class="tut-paso" id="tutPaso" aria-live="polite"></span>
        <button type="button" class="tut-x" data-tut="cerrar" aria-label="${esc(T.cerrar)}" title="${esc(T.cerrar)}">×</button></div>
      <div class="tut-cuerpo" id="tutCuerpo"></div>
      <div class="tut-puntos" role="group">${T.s.map((s, k) => `<button type="button" class="tut-punto" data-tut="ir" data-i="${k}" aria-label="${esc(fmt(T.irA, { n: k + 1, titulo: s.t }))}"></button>`).join("")}</div>
      <div class="tut-pie" id="tutPie"></div>
    </div>`;
  document.body.append(raiz);
  abierto = raiz;
  const caja = raiz.querySelector(".tut-caja"), cuerpo = raiz.querySelector("#tutCuerpo"), pie = raiz.querySelector("#tutPie");

  const ilus = [
    () => `<div class="tut-mini-mapa">${["turismo", "cultura", "gastronomia", "naturaleza"].map((c, k) => `<span class="pdi c-${c} m${k}${k === 0 ? " dest" : ""}">${ic(c)}</span>`).join("")}<span class="tut-mano" aria-hidden="true">☝</span></div>`,
    () => `<div class="tut-busca" aria-hidden="true"><span class="tut-menu">☰</span><span>${esc(T.s[1].t)}…</span>${ic("buscar")}</div>
      <div class="tut-chips" aria-hidden="true">${["turismo", "cultura", "gastronomia", "naturaleza", "compras"].map((c) => `<span class="chip c-${c}${c === "gastronomia" ? " sel" : ""}">${ic(c)}</span>`).join("")}</div>`,
    () => `<button type="button" class="btn ancho" data-tut="ubicacion">${ic("pin")}${esc(T.s[2].boton)}</button>
      ${ubic ? `<p class="tut-estado" role="status">${esc(ubic)}</p>` : ""}`,
  ];

  function pintar(foco = false) {
    const s = T.s[i];
    cuerpo.innerHTML = `<div class="tut-diapo" role="group" aria-roledescription="diapositiva" aria-label="${esc(fmt(T.paso, { n: i + 1, t: N }))}">
      <h2 id="tutTitulo" tabindex="-1">${esc(s.t)}</h2><p class="tut-desc">${rico(s.d)}</p><div class="tut-ilus">${ilus[i]()}</div></div>`;
    raiz.querySelector("#tutPaso").textContent = fmt(T.paso, { n: i + 1, t: N });
    raiz.querySelectorAll(".tut-punto").forEach((b, k) => { b.setAttribute("aria-current", k === i ? "step" : "false"); });
    const ult = i === N - 1;
    pie.innerHTML = (i === 0 ? `<button type="button" class="btn sec" data-tut="omitir">${esc(T.omitir)}</button>` : `<button type="button" class="btn sec" data-tut="ant">${esc(T.anterior)}</button>`) +
      (ult ? `<button type="button" class="btn" data-tut="fin">${esc(T.explorar)}</button>` : `<button type="button" class="btn" data-tut="sig">${esc(T.siguiente)}</button>`);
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
    else if (a === "omitir") cerrar("omitido"); else if (a === "cerrar") cerrar(i === N - 1 ? "completo" : "cerrado");
    else if (a === "fin") cerrar("completo");
    else if (a === "ubicacion") op.pedirUbicacion(() => { ubic = T.s[2].ok; if (i === 2) pintar(); }, () => { ubic = T.s[2].no; if (i === 2) pintar(); });
  });
  function teclas(e) {
    if (!abierto) return;
    if (e.key === "Escape") { e.preventDefault(); cerrar("cerrado"); return; }
    if (e.key === "ArrowRight") { e.preventDefault(); ir(i + 1); }
    if (e.key === "ArrowLeft") { e.preventDefault(); ir(i - 1); }
    if (e.key === "Tab") {   // el foco no se escapa del diálogo
      const f = [...caja.querySelectorAll("button, [tabindex='-1'], a[href]")].filter((x) => !x.disabled && x.offsetParent !== null);
      const pri = f[0], ult = f[f.length - 1];
      if (e.shiftKey && document.activeElement === pri) { e.preventDefault(); ult.focus(); }
      else if (!e.shiftKey && document.activeElement === ult) { e.preventDefault(); pri.focus(); }
    }
  }
  document.addEventListener("keydown", teclas, true);
  // deslizar con el dedo para pasar de paso
  let x0 = null;
  cuerpo.addEventListener("pointerdown", (e) => { if (!e.target.closest("button")) x0 = e.clientX; });
  cuerpo.addEventListener("pointerup", (e) => { if (x0 == null) return; const dx = e.clientX - x0; x0 = null; if (Math.abs(dx) > 60) ir(i + (dx < 0 ? 1 : -1)); });
  raiz.querySelector(".tut-velo").addEventListener("click", () => cerrar("cerrado"));
  pintar(true);
}
export const estaAbierto = () => !!abierto;
