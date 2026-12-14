import axios from "axios";
import {
  RUTA_CONFERENCIAS,
  crearErrorAgenda,
  opcionesAutenticadas,
} from "./clienteAgenda";

// CONTRATO (backend: feature/SDGC-28-backend-editar-agenda, ConsultarAgendaEdicionView)
//
//   GET /api/conferencias/{id}/agenda/edicion/      (solo comité activo)
//   200: {
//     id_conferencia, nombre, edicion, estado, agenda_publicada, fecha_publicacion_agenda,
//     configuracion: { hora_inicio_jornada, hora_fin_jornada } | null,
//     dias: [{
//       id_dia, fecha, orden,
//       descansos: [{ id_descanso, nombre, hora_inicio, hora_fin }],
//       sesiones: [{
//         id_sesion, hora_inicio, hora_fin,
//         sala: { id_sala, nombre }, linea_tematica: { id_linea, nombre },
//         tipo_presentacion: { nombre, duracion_minutos },
//         presentaciones: [{
//           id_presentacion, orden, hora_inicio, hora_fin,
//           articulo: { id_articulo, titulo, autores: [{ nombres, apellidos, email }] }
//         }]
//       }]
//     }]
//   }
export async function consultarAgendaEdicion(idConferencia, token) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/agenda/edicion/`;
  try {
    const respuesta = await axios.get(url, opcionesAutenticadas(token));
    if (!Array.isArray(respuesta.data?.dias)) {
      throw new Error("El servidor no devolvió el detalle esperado de la agenda.");
    }
    return respuesta.data;
  } catch (error) {
    crearErrorAgenda(error, "No se pudo consultar la agenda para su edición.");
  }
}
