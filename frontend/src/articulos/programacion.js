import axios from "axios";

// SDGC-326 (HU-025): programación del artículo en la agenda publicada.
//
// CONTRATO (backend SDGC-325, ProgramacionArticuloView)
//   GET /api/articulos/{id}/programacion/
//   Permisos: igual que el detalle del artículo.
//     - ADMIN y COMITE: cualquier artículo habilitado.
//     - AUTOR: solo sus artículos (403 si no está asociado).
//     - Artículo deshabilitado o inexistente: 404 para todos.
//   200: {
//     id_articulo, titulo, id_conferencia,
//     estado_programacion: "PROGRAMADA" | "SIN_PROGRAMACION" | "AGENDA_NO_PUBLICADA",
//     mensaje,
//     programacion: null | {
//       id_presentacion, orden,
//       dia: { id_dia, fecha, orden },
//       hora_inicio, hora_fin,
//       sesion: { id_sesion, hora_inicio, hora_fin },
//       sala: { id_sala, nombre },
//       linea_tematica: { id_linea, nombre }
//     }
//   }

const URL_API = import.meta.env.VITE_API_URL ?? "/api";

export const PROGRAMADA = "PROGRAMADA";
export const SIN_PROGRAMACION = "SIN_PROGRAMACION";
export const AGENDA_NO_PUBLICADA = "AGENDA_NO_PUBLICADA";
// Estado solo del frontend: el backend responde 404 si el artículo está deshabilitado.
export const ARTICULO_NO_DISPONIBLE = "ARTICULO_NO_DISPONIBLE";

// SDGC-330 (HU-025): artículos sin presentación programada.
// Normaliza la respuesta del backend a uno de tres estados que la interfaz sabe mostrar.
// Si llega PROGRAMADA sin datos de presentación, o un estado desconocido, se trata como
// SIN_PROGRAMACION para no mostrar un bloque de programación vacío ni datos inventados.
export function estadoProgramacion(datos) {
  if (datos?.estado_programacion === AGENDA_NO_PUBLICADA) return AGENDA_NO_PUBLICADA;
  if (datos?.estado_programacion === PROGRAMADA && datos?.programacion) return PROGRAMADA;
  return SIN_PROGRAMACION;
}

// Textos por defecto; si el backend envía `mensaje` se usa ese como descripción.
export const TEXTOS_NO_PROGRAMADO = {
  [ARTICULO_NO_DISPONIBLE]: {
    titulo: "Artículo no disponible",
    descripcion:
      "El artículo está deshabilitado o ya no existe, por lo que no tiene programación.",
    ayuda: "Los artículos deshabilitados no aparecen en la agenda de la conferencia.",
  },
  [SIN_PROGRAMACION]: {
    titulo: "Presentación aún no programada",
    descripcion: "Este artículo todavía no tiene una presentación programada.",
    ayuda:
      "Cuando el comité lo incluya en la agenda publicada, aquí verá el día, el horario y la sala.",
  },
  [AGENDA_NO_PUBLICADA]: {
    titulo: "Agenda no publicada",
    descripcion: "La agenda de la conferencia aún no ha sido publicada.",
    ayuda:
      "La programación de este artículo estará disponible cuando se publique la agenda.",
  },
};

// Error en el que la sección de programación no se muestra: el usuario no está asociado
// al artículo (403), y no se dan pistas sobre él.
export const ESTADOS_SIN_ACCESO = [403];
// Artículo deshabilitado o inexistente (404): se informa que no tiene programación.
export const ESTADOS_NO_DISPONIBLE = [404];

function mensajeError(error) {
  const estado = error.response?.status;
  const detalle = error.response?.data?.detail;

  if (!error.response) {
    return "No fue posible conectarse con el servidor para consultar la programación.";
  }
  if (estado === 401) {
    return "Su sesión caducó. Inicie sesión nuevamente.";
  }
  if (estado >= 500) {
    return "El servidor no pudo consultar la programación. Intente más tarde.";
  }
  if (typeof detalle === "string" && detalle.length > 0) {
    return detalle;
  }
  return "No fue posible consultar la programación del artículo.";
}

export async function consultarProgramacionArticulo(token, idArticulo, rolActivo) {
  if (!token || !idArticulo) {
    throw new Error("No se indicó el artículo para consultar su programación.");
  }

  const cabeceras = { Authorization: `Bearer ${token}` };
  if (rolActivo) {
    cabeceras["X-Rol-Activo"] = rolActivo;
  }

  try {
    const respuesta = await axios.get(
      `${URL_API}/articulos/${idArticulo}/programacion/`,
      { headers: cabeceras },
    );
    return respuesta.data;
  } catch (error) {
    if (!axios.isAxiosError(error)) throw error;

    const errorConsulta = new Error(mensajeError(error), { cause: error });
    errorConsulta.estadoHttp = error.response?.status;
    throw errorConsulta;
  }
}

// Fecha "2026-12-18" → "jueves, 18 de diciembre de 2026".
export function formatearFechaProgramacion(fechaIso) {
  if (!fechaIso) return "Fecha no disponible";

  const partes = String(fechaIso).split("-").map(Number);
  if (partes.length !== 3 || partes.some(Number.isNaN)) {
    return String(fechaIso);
  }

  const [anio, mes, dia] = partes;
  const fecha = new Date(anio, mes - 1, dia);

  return fecha.toLocaleDateString("es-CO", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
}

export function formatearHora(valor) {
  return typeof valor === "string" && valor.length >= 5 ? valor.slice(0, 5) : "--:--";
}
