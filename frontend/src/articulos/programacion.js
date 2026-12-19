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

// Errores en los que la sección de programación simplemente no se muestra:
// el usuario no tiene acceso al artículo o el artículo ya no está disponible.
export const ESTADOS_SIN_ACCESO = [403, 404];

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
