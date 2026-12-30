// Zonas de la guía. Hoy se publica solo Montevideo. Para sumar otra: preparar sus datos con scripts/preparar_zona.py,
// revisarlos, copiarlos a app/data/ y recién ahí poner activa: true (ver «Zonas» en CLAUDE.md).
//  · limites: [sur, oeste], [norte, este]   · puntos: lugares conocidos para mirar «qué hay cerca» sin usar la ubicación
export const ZONAS = [
  { id: "montevideo", nombre: "Montevideo", activa: true, limites: [[-35.12, -56.46], [-34.68, -55.98]], centro: [-34.905, -56.18], lugares: "data/lugares.json",
    puntos: [
      { id: "ciudad-vieja", nombre: "Ciudad Vieja", en: [-34.9065, -56.1998] },
      { id: "puerto", nombre: "Puerto", en: [-34.9012, -56.2117] },
      { id: "centro", nombre: "Tres Cruces", en: [-34.8941, -56.1664] },
      { id: "pocitos", nombre: "Pocitos", en: [-34.9129, -56.1500] },
      { id: "parque-rodo", nombre: "Parque Rodó", en: [-34.9126, -56.1666] },
      { id: "prado", nombre: "Prado", en: [-34.8590, -56.2010] },
      { id: "carrasco", nombre: "Carrasco", en: [-34.8890, -56.0580] },
    ] },
  { id: "maldonado", nombre: "Maldonado", activa: false, limites: [[-35.03, -55.40], [-34.40, -54.55]], centro: [-34.9447, -54.9360], lugares: "data/lugares_maldonado.json",
    puntos: [
      { id: "punta-del-este", nombre: "Punta del Este", en: [-34.9620, -54.9440] },
      { id: "maldonado-centro", nombre: "Maldonado", en: [-34.9087, -54.9582] },
      { id: "piriapolis", nombre: "Piriápolis", en: [-34.8640, -55.2750] },
      { id: "la-barra", nombre: "La Barra", en: [-34.9170, -54.8650] },
      { id: "jose-ignacio", nombre: "José Ignacio", en: [-34.8430, -54.6350] },
    ] },
];
export const ACTIVAS = ZONAS.filter((z) => z.activa);
export const enZona = (z, [lat, lon]) => lat >= z.limites[0][0] && lat <= z.limites[1][0] && lon >= z.limites[0][1] && lon <= z.limites[1][1];
export const zonaDe = (pos) => ZONAS.find((z) => enZona(z, pos)) || null;
