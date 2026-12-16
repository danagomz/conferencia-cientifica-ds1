export function organizarAgendaPorDiasYSesiones(agenda) {
  if (!Array.isArray(agenda?.dias)) return [];

  return agenda.dias.map((dia, indice) => ({
    ...dia,
    numero_dia: dia.orden ?? indice + 1,
    sesiones: Array.isArray(dia.sesiones) ? dia.sesiones : [],
  }));
}
