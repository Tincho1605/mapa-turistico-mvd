// Sorpresa para Paulita 💛
// Se abre al escribir «Paulita» (o «Pauli») en el buscador. Este archivo solo se descarga en ese momento.
// Para cambiar el mensaje, editá MENSAJE (cada elemento de «texto» es un párrafo).
import { esc } from "./util.js";

const MENSAJE = {
  titulo: "Para Paulita",
  texto: [
    "Hice esta guía para descubrir cada rincón de Montevideo…",
    "pero mi lugar favorito de la ciudad siempre va a ser al lado tuyo.",
    "Gracias por acompañarme en todo. Te quiero mucho.",
  ],
  firma: "Tincho",
  boton: "Te quiero 💛",
};

const CORAZON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7.5-4.6-9.6-9.1C.9 8.6 2.9 5 6.4 5c2 0 3.4 1.1 4.1 2.3h3C14.2 6.1 15.6 5 17.6 5c3.5 0 5.5 3.6 4 6.9C19.5 16.4 12 21 12 21z"/></svg>';

export function mostrar({ reducido = false, alCerrar } = {}) {
  const anterior = document.activeElement;
  const capa = document.createElement("div");
  capa.className = "sorpresa";
  capa.innerHTML = `<div class="sorpresa-velo"></div>
    ${reducido ? "" : `<div class="sorpresa-corazones" aria-hidden="true">${Array.from({ length: 14 }, () => `<span>${CORAZON}</span>`).join("")}</div>`}
    <div class="sorpresa-caja" role="dialog" aria-modal="true" aria-labelledby="sorpresaTit">
      <div class="sorpresa-icono">${CORAZON}</div>
      <h2 id="sorpresaTit" tabindex="-1">${esc(MENSAJE.titulo)}</h2>
      ${MENSAJE.texto.map((p) => `<p>${esc(p)}</p>`).join("")}
      <p class="sorpresa-firma">— ${esc(MENSAJE.firma)}</p>
      <button type="button" class="btn ancho" data-sorpresa="cerrar">${esc(MENSAJE.boton)}</button>
    </div>`;
  // corazones que suben una sola vez (posición, tamaño y demora distintos para cada uno)
  capa.querySelectorAll(".sorpresa-corazones span").forEach((c, i) => {
    c.style.left = `${(i * 7.1 + 3) % 96}%`;
    c.style.animationDelay = `${(i % 7) * 0.35}s`;
    c.style.width = c.style.height = `${18 + (i * 5) % 22}px`;
  });
  document.body.appendChild(capa);
  const cerrar = () => {
    document.removeEventListener("keydown", teclas, true);
    capa.remove(); alCerrar?.(); if (!alCerrar) anterior?.focus?.();
  };
  const teclas = (e) => {
    if (e.key === "Escape") { e.stopPropagation(); cerrar(); }
    if (e.key === "Tab") { e.preventDefault(); capa.querySelector("[data-sorpresa]").focus(); }   // el foco queda en la sorpresa
  };
  document.addEventListener("keydown", teclas, true);
  capa.addEventListener("click", (e) => { if (e.target.closest("[data-sorpresa]") || e.target.classList.contains("sorpresa-velo")) cerrar(); });
  capa.querySelector("#sorpresaTit").focus();
}
