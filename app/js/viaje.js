// EXPERIMENTO «Mi viaje»: acompaña antes, durante y después del viaje. Todo queda en el dispositivo (dmvd:viaje).
// Textos en español, inglés y portugués; en francés y chino se muestran en inglés por ahora (experimento).
export const OFICIAL = {
  visas: "https://www.gub.uy/ministerio-relaciones-exteriores/comunicacion/publicaciones/regimen-de-visas-por-pais-1",
  consulados: "http://www.mapaconsular.mrree.gub.uy/",
};
const T = {
  es: {
    tit: "Mi viaje", exp: "Función en prueba", intro: "Organizá tu viaje antes de llegar, mientras estás y para volver. Todo queda guardado solo en este dispositivo.",
    etapa: "¿En qué etapa estás?", et: { pensando: "Pensando en viajar", preparando: "Preparando", llegando: "Llegando", destino: "En Montevideo", regresando: "Volviendo", terminado: "Terminé" },
    llegada: "Llego el", salida: "Me voy el", faltan: "Faltan {n} días para tu viaje", faltaUno: "Mañana viajás", hoy: "Hoy empieza tu viaje",
    dia: "Día {d} de {t} de tu viaje", vuelta: "Te volviste hace {n} días", progreso: "{h} de {t} tareas hechas",
    agregar: "Agregar una tarea", agregarBtn: "Agregar", borrarTarea: "Quitar", exportar: "Descargar mis datos", borrar: "Borrar todo lo de Mi viaje", borrado: "Se borró lo de Mi viaje.",
    confirmarBorrar: "Tocá de nuevo para confirmar", llegadaTit: "Acabo de llegar", llegadaTxt: "Lo primero que suele hacer falta al llegar:",
    g30: "Un mes antes", g7: "Una semana antes", g1: "El día antes", gReg: "Para volver", gMias: "Mis tareas",
    k: {
      docs: "Revisá qué documento necesitás para entrar a Uruguay (según tu nacionalidad)", menores: "Si viajás con menores, consultá los permisos que piden", seguro: "Contratá o revisá tu seguro de viaje",
      aloja: "Reservá el alojamiento y guardá la dirección", internet: "Decidí cómo vas a tener internet: roaming, chip local o eSIM (consultá a tu operadora)",
      banco: "Avisá a tu banco que viajás y preguntá las comisiones en el exterior", valija: "Mirá el pronóstico y armá la valija", instalar: "Agregá esta guía a la pantalla de inicio para usarla sin señal",
      wifi: "Abrí la guía con wifi para que quede guardada sin conexión", reservas: "Guardá tus reservas (vuelo, barco, alojamiento) en el celular", emergencia: "Anotá el 911 y el teléfono de tu embajada o consulado",
      traslado: "Decidí cómo vas a ir del aeropuerto o del puerto al alojamiento", checkin: "Confirmá el vuelo o el barco y hacé el check-in", trasladoVuelta: "Calculá con tiempo el traslado al aeropuerto o al puerto",
      roaming: "Desactivá el roaming o la eSIM si ya no la vas a usar", iva: "Revisá los beneficios de IVA y guardá tus facturas", checkout: "Confirmá la hora de salida del alojamiento",
    },
    ver: "Ver", fuente: "Fuente oficial",
  },
  en: {
    tit: "My trip", exp: "Feature in testing", intro: "Plan your trip before you arrive, while you're here and for the way back. Everything stays on this device only.",
    etapa: "Which stage are you at?", et: { pensando: "Thinking about it", preparando: "Getting ready", llegando: "Arriving", destino: "In Montevideo", regresando: "Going home", terminado: "Trip over" },
    llegada: "I arrive on", salida: "I leave on", faltan: "{n} days to go", faltaUno: "You travel tomorrow", hoy: "Your trip starts today",
    dia: "Day {d} of {t} of your trip", vuelta: "You got back {n} days ago", progreso: "{h} of {t} tasks done",
    agregar: "Add a task", agregarBtn: "Add", borrarTarea: "Remove", exportar: "Download my data", borrar: "Delete everything in My trip", borrado: "My trip was deleted.",
    confirmarBorrar: "Tap again to confirm", llegadaTit: "I just arrived", llegadaTxt: "What people usually need first when they arrive:",
    g30: "A month before", g7: "A week before", g1: "The day before", gReg: "Going home", gMias: "My tasks",
    k: {
      docs: "Check which document you need to enter Uruguay (depends on your nationality)", menores: "If you travel with minors, check the permits required", seguro: "Buy or check your travel insurance",
      aloja: "Book your accommodation and save the address", internet: "Decide how you'll get internet: roaming, local SIM or eSIM (ask your carrier)",
      banco: "Tell your bank you're travelling and ask about foreign fees", valija: "Check the forecast and pack", instalar: "Add this guide to your home screen to use it offline",
      wifi: "Open the guide on wifi so it's saved for offline use", reservas: "Save your bookings (flight, ferry, accommodation) on your phone", emergencia: "Note down 911 and your embassy or consulate number",
      traslado: "Decide how you'll get from the airport or port to your accommodation", checkin: "Confirm your flight or ferry and check in", trasladoVuelta: "Plan your trip to the airport or port with time to spare",
      roaming: "Turn off roaming or the eSIM if you won't use it", iva: "Check the VAT benefits and keep your receipts", checkout: "Confirm your check-out time",
    },
    ver: "Open", fuente: "Official source",
  },
  pt: {
    tit: "Minha viagem", exp: "Recurso em teste", intro: "Organize sua viagem antes de chegar, durante e para voltar. Tudo fica salvo só neste aparelho.",
    etapa: "Em que etapa você está?", et: { pensando: "Pensando em viajar", preparando: "Preparando", llegando: "Chegando", destino: "Em Montevidéu", regresando: "Voltando", terminado: "Terminei" },
    llegada: "Chego em", salida: "Vou embora em", faltan: "Faltam {n} dias para a viagem", faltaUno: "Você viaja amanhã", hoy: "Hoje começa sua viagem",
    dia: "Dia {d} de {t} da viagem", vuelta: "Você voltou há {n} dias", progreso: "{h} de {t} tarefas feitas",
    agregar: "Adicionar uma tarefa", agregarBtn: "Adicionar", borrarTarea: "Remover", exportar: "Baixar meus dados", borrar: "Apagar tudo de Minha viagem", borrado: "Minha viagem foi apagada.",
    confirmarBorrar: "Toque de novo para confirmar", llegadaTit: "Acabei de chegar", llegadaTxt: "O que costuma fazer falta ao chegar:",
    g30: "Um mês antes", g7: "Uma semana antes", g1: "Na véspera", gReg: "Para voltar", gMias: "Minhas tarefas",
    k: {
      docs: "Confira qual documento você precisa para entrar no Uruguai (depende da nacionalidade)", menores: "Se viajar com menores, consulte as autorizações exigidas", seguro: "Contrate ou revise seu seguro-viagem",
      aloja: "Reserve a hospedagem e salve o endereço", internet: "Decida como vai ter internet: roaming, chip local ou eSIM (consulte sua operadora)",
      banco: "Avise seu banco que vai viajar e pergunte as tarifas no exterior", valija: "Veja a previsão do tempo e faça a mala", instalar: "Adicione este guia à tela inicial para usar sem sinal",
      wifi: "Abra o guia no wi-fi para que fique salvo sem internet", reservas: "Salve suas reservas (voo, barco, hospedagem) no celular", emergencia: "Anote o 911 e o telefone da sua embaixada ou consulado",
      traslado: "Decida como vai do aeroporto ou do porto até a hospedagem", checkin: "Confirme o voo ou o barco e faça o check-in", trasladoVuelta: "Calcule com folga o trajeto até o aeroporto ou o porto",
      roaming: "Desative o roaming ou a eSIM se não for mais usar", iva: "Confira os benefícios de IVA e guarde suas notas", checkout: "Confirme o horário de saída da hospedagem",
    },
    ver: "Ver", fuente: "Fonte oficial",
  },
};
export const tv = (lang) => T[lang] || T.en;
// tareas por grupo: [clave, enlace opcional (vista de la app «#x» o URL oficial)]
export const GRUPOS = [
  ["g30", [["docs", OFICIAL.visas], ["menores", OFICIAL.visas], ["seguro"], ["aloja"]]],
  ["g7", [["internet"], ["banco"], ["valija"], ["instalar"]]],
  ["g1", [["wifi"], ["reservas"], ["emergencia", OFICIAL.consulados], ["traslado", "#transporte"]]],
  ["gReg", [["checkout"], ["checkin"], ["trasladoVuelta", "#transporte"], ["roaming"], ["iva", "#beneficios"]]],
];
export const ETAPAS = ["pensando", "preparando", "llegando", "destino", "regresando", "terminado"];
// qué grupos se muestran en cada etapa
export const GRUPOS_ETAPA = { pensando: ["g30"], preparando: ["g30", "g7", "g1"], llegando: ["g1"], destino: [], regresando: ["gReg"], terminado: [] };
export const diasEntre = (a, b) => Math.round((Date.parse(b + "T12:00:00") - Date.parse(a + "T12:00:00")) / 864e5);
export const hoyISO = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
// etapa sugerida por las fechas (la persona la puede cambiar)
export function etapaPorFechas(llega, sale, hoy = hoyISO()) {
  if (!llega) return null;
  const f = diasEntre(hoy, llega);
  if (f > 1) return "preparando";
  if (f >= 0) return "llegando";
  if (sale) { const s = diasEntre(hoy, sale); if (s < 0) return "terminado"; if (s <= 1) return "regresando"; }
  return "destino";
}
