import axios from "axios";

// Utilidades compartidas por las solicitudes de edición de agenda (HU-023).
// Las solicitudes en sí viven en los archivos solicitudes*Agenda.js.

export const URL_API = import.meta.env.VITE_API_URL ?? "/api";
export const RUTA_CONFERENCIAS = `${URL_API}/conferencias/`;

export function opcionesAutenticadas(token) {
  return { headers: { Authorization: `Bearer ${token}` } };
}

// Extrae un texto legible de las respuestas de error de DRF
// ({ detail }, { campo: [..] } o listas de textos).
function textoDeError(datos) {
  if (!datos) return "";
  if (typeof datos === "string") return datos;
  if (Array.isArray(datos)) return datos.map(textoDeError).filter(Boolean).join(" ");
  if (typeof datos === "object") {
    if (datos.detail) return textoDeError(datos.detail);
    return Object.values(datos).map(textoDeError).filter(Boolean).join(" ");
  }
  return String(datos);
}

// Convierte cualquier error de axios en un Error con datos útiles para la interfaz:
//   estadoHttp        código HTTP (undefined si no hubo respuesta)
//   erroresCampos     cuerpo de la respuesta (p. ej. { agenda: [...problemas] })
export function crearErrorAgenda(error, mensajePredeterminado) {
  if (!axios.isAxiosError(error)) throw error;
  const estado = error.response?.status;
  const datos = error.response?.data;
  const detalle = textoDeError(datos);
  let mensaje = detalle || mensajePredeterminado;

  if (!error.response) {
    mensaje =
      "No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.";
  } else if (estado === 401) {
    mensaje = "Tu sesión ha vencido. Inicia sesión nuevamente.";
  } else if (estado === 403) {
    mensaje = "Solo los miembros autorizados del comité pueden editar la agenda.";
  } else if (estado >= 500) {
    mensaje = "El servidor no pudo completar la solicitud. Inténtalo más tarde.";
  }

  const errorSolicitud = new Error(mensaje, { cause: error });
  errorSolicitud.estadoHttp = estado;
  errorSolicitud.erroresCampos = datos && typeof datos === "object" ? datos : {};
  throw errorSolicitud;
}
