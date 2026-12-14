import axios from "axios";
import {
  RUTA_CONFERENCIAS,
  crearErrorAgenda,
  opcionesAutenticadas,
} from "./clienteAgenda";

// SDGC-298 (HU-023): cambiar día, horario o sala de una presentación.
// Mover a otro día o sala equivale a pasarla a otra sesión (cada sesión tiene día, sala y línea).
//
// CONTRATO (SUPUESTO: a confirmar con backend)
//   PATCH /api/conferencias/{id}/agenda/presentaciones/{id_presentacion}/
//   body: { id_sesion, hora_inicio, hora_fin }      (horas "HH:MM")
//   200: presentación actualizada
//   400: { agenda: [problemas] }  conflictos de sala, descansos, duración o autor simultáneo
//   403: usuario sin permiso
export async function moverPresentacion(
  idConferencia,
  idPresentacion,
  { idSesion, horaInicio, horaFin },
  token,
) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/agenda/presentaciones/${idPresentacion}/`;
  try {
    const respuesta = await axios.patch(
      url,
      { id_sesion: idSesion, hora_inicio: horaInicio, hora_fin: horaFin },
      opcionesAutenticadas(token),
    );
    return respuesta.data;
  } catch (error) {
    crearErrorAgenda(error, "No se pudo cambiar la programación de la presentación.");
  }
}
