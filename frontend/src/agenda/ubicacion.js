// SDGC-298 (HU-023): cálculos auxiliares para mover una presentación de día, sala u hora.
// La validación de disponibilidad, duplicidad y cruces de autores la hace el backend;
// aquí solo se evitan envíos incompletos o claramente fuera de la sesión elegida.
import { aMinutos, recortarHora } from "./utilidades";

const aTexto = (minutos) =>
  `${String(Math.floor(minutos / 60)).padStart(2, "0")}:${String(minutos % 60).padStart(2, "0")}`;

export function duracionPresentacion(presentacion) {
  return aMinutos(presentacion.hora_fin) - aMinutos(presentacion.hora_inicio);
}

// La duración se conserva: la hora de fin sale del inicio elegido.
export function calcularHoraFin(horaInicio, duracionMin) {
  if (!/^\d{2}:\d{2}$/.test(horaInicio ?? "")) return "";
  return aTexto(aMinutos(horaInicio) + duracionMin);
}

export function etiquetaSesion(sesion) {
  return `${sesion.sala.nombre} · ${sesion.linea_tematica.nombre} · ${recortarHora(sesion.hora_inicio)}–${recortarHora(sesion.hora_fin)}`;
}

export function buscarSesion(agenda, idSesion) {
  for (const dia of agenda.dias) {
    const sesion = dia.sesiones.find((s) => String(s.id_sesion) === String(idSesion));
    if (sesion) return { dia, sesion };
  }
  return null;
}

// Devuelve la lista de problemas del formulario (vacía si se puede enviar).
export function validarFormularioUbicacion({ sesion, horaInicio, duracionMin }) {
  const problemas = [];
  if (!sesion) return ["Selecciona el día y la sala."];
  if (!/^\d{2}:\d{2}$/.test(horaInicio ?? "")) return ["Indica la hora de inicio."];

  const inicio = aMinutos(horaInicio);
  const fin = inicio + duracionMin;
  if (inicio < aMinutos(sesion.hora_inicio) || fin > aMinutos(sesion.hora_fin)) {
    problemas.push(
      `La presentación (${horaInicio}–${aTexto(fin)}) debe quedar dentro de la sesión (${recortarHora(sesion.hora_inicio)}–${recortarHora(sesion.hora_fin)}).`,
    );
  }
  return problemas;
}
