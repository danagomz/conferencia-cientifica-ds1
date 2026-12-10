// SDGC-212 (HU-016, CA-106 Y 107); Solicitudes del evaluador al backend
//  - GET  /api/evaluador/asignaciones/?estado=ASIGNADA|ACEPTADA
//  - GET  /api/articulos/<id>/
//  - POST /api/articulos/<id>/evaluaciones/aceptar/
//  - GET  /api/articulos/<id>/versiones/<id_version>/pdf/  → { url, nombre_archivo, expira_en_segundos }
// SDGC-223 (HU-017) revisión de evaluaciones y decisión del comité

import axios from "axios";

const URL_API = import.meta.env.VITE_API_URL ?? "/api";
const URL_ASIGNACIONES = `${URL_API}/evaluador/asignaciones/`;
const URL_ARTICULOS = `${URL_API}/articulos/`;

export const ESTADO_ASIGNADA = "ASIGNADA";
export const ESTADO_ACEPTADA = "ACEPTADA";

function cabeceras(token, rolActivo) {
  return {
    Authorization: `Bearer ${token}`,
    ...(rolActivo ? { "X-Rol-Activo": rolActivo } : {}),
  };
}

// Saca el primer texto legible de una respuesta de error de DRF:
// { detail: "..." } o { estado: ["..."] } o { plazo: ["..."] }.
function primerMensaje(datos) {
  if (!datos) return "";
  if (typeof datos === "string") return datos;
  if (Array.isArray(datos)) return datos.map(primerMensaje).find(Boolean) ?? "";
  if (typeof datos === "object") {
    return Object.values(datos).map(primerMensaje).find(Boolean) ?? "";
  }
  return "";
}

// Convierte un error de axios en un Error con mensaje en español.
function crearError(error, accion) {
  if (!axios.isAxiosError(error)) return error;

  const estado = error.response?.status;
  const detalle = primerMensaje(error.response?.data);
  let mensaje;

  if (!error.response) {
    mensaje =
      "No fue posible conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.";
  } else if (estado === 401) {
    mensaje = "Tu sesión caducó. Inicia sesión nuevamente.";
  } else if (estado >= 500 && estado !== 503) {
    mensaje = `El servidor no pudo ${accion}. Inténtalo más tarde.`;
  } else {
    mensaje = detalle || `No fue posible ${accion}.`;
  }

  const errorSolicitud = new Error(mensaje, { cause: error });
  errorSolicitud.estadoHttp = estado;
  return errorSolicitud;
}

/**
 * Asignaciones del evaluador autenticado
 * estado para todas, o ASIGNADA / ACEPTADA.
 * Cada una trae: id_asignacion, estado_asignacion, fecha_asignacion,
 * articulo { id, titulo }, version { id, numero_version, tipo_version, nombre_archivo } | null,
 * plazo_evaluacion { fecha_inicio, fecha_fin, abierto } | null, ya_evaluo.
 */
export async function listarMisAsignaciones(token, rolActivo, estado = "") {
  if (!token) throw new Error("Inicia sesión para consultar tus asignaciones.");

  try {
    const respuesta = await axios.get(URL_ASIGNACIONES, {
      headers: cabeceras(token, rolActivo),
      params: estado ? { estado } : {},
    });
    return Array.isArray(respuesta.data?.asignaciones)
      ? respuesta.data.asignaciones
      : [];
  } catch (error) {
    throw crearError(error, "cargar tus asignaciones");
  }
}

/**
 * Información del artículo (título, línea temática, resumen, palabras clave, versiones...).
 * Se usa solo para los artículos que el evaluador ya aceptó evaluar.
 */
export async function consultarArticuloAsignado(token, rolActivo, idArticulo) {
  if (!token) throw new Error("Inicia sesión para consultar el artículo.");

  try {
    const respuesta = await axios.get(`${URL_ARTICULOS}${idArticulo}/`, {
      headers: cabeceras(token, rolActivo),
    });
    return respuesta.data;
  } catch (error) {
    throw crearError(error, "cargar la información del artículo");
  }
}

/** El evaluador acepta evaluar el artículo que le asignaron. */
export async function aceptarEvaluacion(token, rolActivo, idArticulo) {
  if (!token) throw new Error("Inicia sesión para aceptar la evaluación.");

  try {
    const respuesta = await axios.post(
      `${URL_ARTICULOS}${idArticulo}/evaluaciones/aceptar/`,
      {},
      { headers: cabeceras(token, rolActivo) },
    );
    return respuesta.data;
  } catch (error) {
    throw crearError(error, "aceptar la evaluación");
  }
}

/** Pide al backend la URL temporal firmada del PDF (dura unos 5 minutos). */
export async function obtenerUrlPdf(token, rolActivo, idArticulo, idVersion) {
  if (!token) throw new Error("Inicia sesión para abrir el PDF.");

  try {
    const respuesta = await axios.get(
      `${URL_ARTICULOS}${idArticulo}/versiones/${idVersion}/pdf/`,
      { headers: cabeceras(token, rolActivo) },
    );
    return respuesta.data;
  } catch (error) {
    throw crearError(error, "obtener el PDF");
  }
}

/**
 * Abre el PDF en una pestaña nueva.
 * La pestaña se abre al instante (dentro del clic) y después se le asigna la URL: si se llamara
 * a window.open() después del await, el navegador la bloquearía como ventana emergente.
 * La ruta del backend no se puede abrir directo en la pestaña porque el navegador no envía el token.
 */
export async function abrirPdfEnPestanaNueva(
  token,
  rolActivo,
  idArticulo,
  idVersion,
) {
  const pestana = window.open("", "_blank");
  try {
    const { url } = await obtenerUrlPdf(
      token,
      rolActivo,
      idArticulo,
      idVersion,
    );
    if (!url) throw new Error("El servidor no entregó la dirección del PDF.");
    if (pestana) {
      pestana.opener = null;
      pestana.location.href = url;
    } else {
      // El navegador bloqueó la pestaña: se abre en la actual como último recurso.
      window.location.href = url;
    }
  } catch (error) {
    if (pestana) pestana.close();
    throw error;
  }
}

// SDGC-223
export const TOTAL_EVALUACIONES_REQUERIDAS = 3;

const MENSAJE_SIN_DECISION =
  "El comité aún no ha registrado la decisión de este artículo.";

/**
 * El backend entrega evaluaciones de todas las versiones,
 * para la decisión se determina con las evaluaciones de la versión original.
 */
export async function consultarEvaluacionesComite(
  token,
  rolActivo,
  idArticulo,
) {
  if (!token) {
    throw new Error("Inicia sesión para consultar las evaluaciones.");
  }

  try {
    const respuesta = await axios.get(
      `${URL_ARTICULOS}${idArticulo}/evaluaciones/`,
      { headers: cabeceras(token, rolActivo) },
    );
    const datos = respuesta.data;

    if (!datos?.articulo || !Array.isArray(datos.evaluaciones)) {
      throw new Error("El servidor devolvió datos de evaluación incompletos.");
    }

    const evaluaciones = datos.evaluaciones.filter(
      (evaluacion) => Number(evaluacion.numero_version) === 1,
    );

    const conteo = { aceptar: 0, rechazar: 0 };

    for (const evaluacion of evaluaciones) {
      if (evaluacion.decision === "ACEPTAR") {
        conteo.aceptar += 1;
      } else if (evaluacion.decision === "RECHAZAR") {
        conteo.rechazar += 1;
      } else {
        throw new Error(
          "El servidor devolvió una decisión de evaluación inválida.",
        );
      }
    }

    return {
      articulo: datos.articulo,
      evaluaciones,
      conteo,
    };
  } catch (error) {
    throw crearError(error, "cargar las evaluaciones del artículo");
  }
}

/** Devuelve null SOLAMENTE cuando el artículo existe pero aún no tiene decisión. */
export async function consultarDecisionComite(token, rolActivo, idArticulo) {
  if (!token) {
    throw new Error("Inicia sesión para consultar la decisión.");
  }

  try {
    const respuesta = await axios.get(
      `${URL_ARTICULOS}${idArticulo}/decision-comite/`,
      { headers: cabeceras(token, rolActivo) },
    );

    if (!respuesta.data?.decision) {
      throw new Error("El servidor devolvió una decisión incompleta.");
    }

    return respuesta.data;
  } catch (error) {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 404 &&
      error.response?.data?.detail === MENSAJE_SIN_DECISION
    ) {
      return null;
    }

    throw crearError(error, "consultar la decisión del comité");
  }
}

export async function registrarDecisionComite(
  token,
  rolActivo,
  idArticulo,
  { decision, fundamentos },
) {
  if (!token) {
    throw new Error("Inicia sesión para registrar la decisión.");
  }

  try {
    const respuesta = await axios.post(
      `${URL_ARTICULOS}${idArticulo}/decision-comite/`,
      { decision, fundamentos },
      { headers: cabeceras(token, rolActivo) },
    );

    if (!respuesta.data?.decision) {
      throw new Error("El servidor no confirmó la decisión registrada.");
    }

    return respuesta.data;
  } catch (error) {
    throw crearError(error, "registrar la decisión del comité");
  }
}

// SDGC-247 (HU-019): consulta consolidada de los avales para el comité.
export async function consultarAvalesComite(token, rolActivo, idArticulo) {
  if (!token) {
    throw new Error("Inicia sesión para consultar los avales.");
  }

  if (!idArticulo) {
    throw new Error("No se indicó el artículo.");
  }

  try {
    const respuesta = await axios.get(`${URL_ARTICULOS}${idArticulo}/avales/`, {
      headers: cabeceras(token, rolActivo),
    });

    const datos = respuesta.data;

    if (
      !datos?.articulo ||
      !Array.isArray(datos.evaluadores) ||
      !datos?.totales ||
      !datos?.plazo_aval
    ) {
      throw new Error("El servidor devolvió información de avales incompleta.");
    }

    return datos;
  } catch (error) {
    throw crearError(error, "consultar los avales del artículo");
  }
}

// SDGC-234: consultar y registrar el aval de presentación.
export async function consultarAvalPresentacion(token, rolActivo, idArticulo) {
  if (!token) throw new Error("Inicia sesión para consultar el aval.");

  try {
    const respuesta = await axios.get(`${URL_ARTICULOS}${idArticulo}/aval/`, {
      headers: cabeceras(token, rolActivo),
    });
    return respuesta.data;
  } catch (error) {
    throw crearError(error, "consultar el aval de presentación");
  }
}

export async function registrarAvalPresentacion(
  token,
  rolActivo,
  idArticulo,
  { decision_aval, comentarios },
) {
  if (!token) throw new Error("Inicia sesión para registrar el aval.");

  try {
    const respuesta = await axios.post(
      `${URL_ARTICULOS}${idArticulo}/aval/`,
      { decision_aval, comentarios },
      { headers: cabeceras(token, rolActivo) },
    );
    return respuesta.data;
  } catch (error) {
    throw crearError(error, "registrar el aval de presentación");
  }
}

// HU-021: consultar y registrar la revisión final de publicación.

export async function consultarRevisionFinal(token, rolActivo, idArticulo) {
  if (!token) {
    throw new Error("Inicia sesión para consultar la revisión final.");
  }

  try {
    const respuesta = await axios.get(
      `${URL_ARTICULOS}${idArticulo}/revision-final/`,
      {
        headers: cabeceras(token, rolActivo),
      },
    );

    const datos = respuesta.data;

    if (
      !datos?.articulo ||
      !datos?.plazo_revision_final ||
      !Array.isArray(datos.avales_finales)
    ) {
      throw new Error(
        "El servidor devolvió información de revisión final incompleta.",
      );
    }

    return datos;
  } catch (error) {
    throw crearError(error, "consultar la revisión final");
  }
}

export async function registrarRevisionFinal(
  token,
  rolActivo,
  idArticulo,
  { decision_aval, comentarios },
) {
  if (!token) {
    throw new Error("Inicia sesión para registrar la revisión final.");
  }

  try {
    const respuesta = await axios.post(
      `${URL_ARTICULOS}${idArticulo}/revision-final/`,
      {
        decision_aval,
        comentarios,
      },
      {
        headers: cabeceras(token, rolActivo),
      },
    );

    if (!respuesta.data?.aval) {
      throw new Error(
        "El servidor no confirmó el registro de la revisión final.",
      );
    }

    return respuesta.data;
  } catch (error) {
    throw crearError(error, "registrar la revisión final");
  }
}
