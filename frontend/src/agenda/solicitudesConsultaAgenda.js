import axios from "axios";
import {
  RUTA_CONFERENCIAS,
  opcionesAutenticadas,
  crearErrorAgenda,
} from "./clienteAgenda";

// SDGC-321 (HU-024): la agenda general se consulta con la ruta pública de la agenda publicada.
//
// CONTRATO (backend SDGC-316, ConsultarAgendaPublicadaView)
//   GET /api/conferencias/{id}/agenda-publicada/      (cualquier usuario autenticado)
//   200: {
//     id_conferencia, nombre, edicion, estado: "PUBLICADA" | "NO_PUBLICADA",
//     agenda_publicada, fecha_publicacion_agenda, mensaje?,
//     dias: [{ id_dia, fecha, orden,
//       descansos: [{ id_descanso, nombre, hora_inicio, hora_fin }],
//       sesiones: [{ id_sesion, hora_inicio, hora_fin,
//         sala: { id_sala, nombre }, linea_tematica: { id_linea, nombre },
//         presentaciones: [{ id_presentacion, orden, hora_inicio, hora_fin,
//           articulo: { id_articulo, titulo, autores: [{ nombre }] } }] }] }]
//   }
//   El backend ya deja por fuera los artículos deshabilitados y los que no tienen aval
//   para presentación o publicación. Aquí se vuelve a filtrar por si llega alguno marcado
//   como deshabilitado, para que nunca se muestre en la agenda general.
const MENSAJE_ERROR_AGENDA_PUBLICADA =
  "No fue posible consultar la agenda general publicada.";

export async function listarConferenciasAgendaGeneral(token) {
  try {
    const configuracion = token ? opcionesAutenticadas(token) : {};
    const { data } = await axios.get(RUTA_CONFERENCIAS, configuracion);
    if (Array.isArray(data)) return data;
    if (Array.isArray(data?.results)) return data.results;
    if (Array.isArray(data?.conferencias)) return data.conferencias;
    return [];
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 404) {
      return [];
    }
    crearErrorAgenda(
      error,
      "No fue posible cargar las conferencias disponibles.",
    );
  }
}

export async function consultarAgendaGeneralPublicada({
  token,
  idConferencia,
}) {
  if (!idConferencia) return null;

  const url = `${RUTA_CONFERENCIAS}${idConferencia}/agenda-publicada/`;
  const configuracion = token ? opcionesAutenticadas(token) : {};

  let agenda;
  try {
    const respuesta = await axios.get(url, configuracion);
    agenda = respuesta.data;
  } catch (error) {
    // 404: la conferencia no existe. Se trata igual que "sin agenda publicada".
    if (axios.isAxiosError(error) && error.response?.status === 404) {
      return null;
    }
    crearErrorAgenda(error, MENSAJE_ERROR_AGENDA_PUBLICADA);
  }

  if (!agenda || typeof agenda !== "object") return null;

  const estaPublicada =
    agenda.agenda_publicada === true ||
    String(agenda.estado || "").toUpperCase() === "PUBLICADA";
  if (!estaPublicada) return null;

  return quitarArticulosDeshabilitados(agenda);
}

// Deja en la agenda solo las presentaciones con un artículo habilitado.
// Si el artículo no trae el campo "habilitado", se asume que el backend ya lo filtró.
function quitarArticulosDeshabilitados(agenda) {
  const dias = Array.isArray(agenda.dias) ? agenda.dias : [];

  const diasFiltrados = dias.map((dia) => {
    const sesiones = Array.isArray(dia.sesiones) ? dia.sesiones : [];

    const sesionesFiltradas = sesiones.map((sesion) => {
      const presentaciones = Array.isArray(sesion.presentaciones)
        ? sesion.presentaciones
        : [];

      const presentacionesVisibles = presentaciones.filter(
        (presentacion) =>
          presentacion?.articulo && presentacion.articulo.habilitado !== false,
      );

      return { ...sesion, presentaciones: presentacionesVisibles };
    });

    return { ...dia, sesiones: sesionesFiltradas };
  });

  return { ...agenda, dias: diasFiltrados };
}
