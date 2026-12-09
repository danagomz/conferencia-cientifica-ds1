import axios from "axios";

const URL_API = import.meta.env.VITE_API_URL ?? "/api";
const ROL_AUTOR = "AUTOR";

function cabecerasAutor(token) {
  return {
    Authorization: `Bearer ${token}`,
    "X-Rol-Activo": ROL_AUTOR,
  };
}

function extraerMensaje(datos) {
  if (typeof datos === "string") return datos.trim();
  if (!datos || typeof datos !== "object") return "";

  for (const valor of Object.values(datos)) {
    if (typeof valor === "string" && valor.trim()) return valor.trim();
    if (Array.isArray(valor)) {
      const mensaje = valor.find(
        (elemento) => typeof elemento === "string" && elemento.trim(),
      );
      if (mensaje) return mensaje.trim();
    }
  }
  return "";
}

function traducirErrorFormato(error) {
  if (!axios.isAxiosError(error)) throw error;

  const estado = error.response?.status;
  const mensaje = extraerMensaje(error.response?.data);

  if (!error.response) {
    return "No fue posible conectar para descargar el formato. Intente de nuevo.";
  }
  if (estado === 401) return "Su sesión caducó. Inicie sesión nuevamente.";
  if (estado === 403) {
    return mensaje || "No tiene permiso para descargar este formato.";
  }
  if (estado === 404) {
    return mensaje || "El formato oficial aún no está disponible.";
  }
  if (estado >= 500) {
    return mensaje || "No fue posible preparar la descarga. Intente más tarde.";
  }
  return mensaje || "No fue posible descargar el formato oficial.";
}

function extraerErrorCampo(datos, campo) {
  const valor = datos?.[campo];
  if (typeof valor === "string" && valor.trim()) return valor.trim();
  if (Array.isArray(valor)) {
    const mensaje = valor.find(
      (elemento) => typeof elemento === "string" && elemento.trim(),
    );
    if (mensaje) return mensaje.trim();
  }
  return "";
}

function traducirErrorEntrega(error, accion) {
  if (!axios.isAxiosError(error)) throw error;

  const estado = error.response?.status;
  const datos = error.response?.data;
  const mensaje = extraerMensaje(datos);
  const fallo = new Error("", { cause: error });
  fallo.campos = {
    versionFinal: extraerErrorCampo(datos, "version_final"),
    cesionFirmada: extraerErrorCampo(datos, "cesion_firmada"),
  };
  fallo.sinConfirmacion = !error.response || estado === 504;

  if (!error.response) {
    fallo.message =
      "No se recibió respuesta del servidor. Consulta el historial antes de intentar nuevamente.";
  } else if (estado === 401) {
    fallo.message = "Su sesión caducó. Inicie sesión nuevamente.";
  } else if (estado === 403) {
    fallo.message = mensaje || "Solo el autor responsable puede hacer esta entrega.";
  } else if (estado === 404) {
    fallo.message = mensaje || "El artículo o el formato solicitado no existe.";
  } else if (estado === 413) {
    fallo.message = "Uno de los archivos supera el tamaño máximo permitido.";
  } else if (estado === 400 || estado === 422) {
    fallo.message = mensaje || `Revise los documentos para ${accion}.`;
  } else if (estado === 502) {
    fallo.message =
      mensaje || "No fue posible almacenar los documentos. Intente más tarde.";
  } else if (estado === 504) {
    fallo.message =
      "La solicitud tardó demasiado. Consulta el historial antes de intentar nuevamente.";
  } else if (estado >= 500) {
    fallo.message = mensaje || `No fue posible ${accion}. Intente más tarde.`;
  } else {
    fallo.message = mensaje || `No fue posible ${accion}.`;
  }

  return fallo;
}

export async function obtenerUrlFormatoTransferencia(token, idConferencia) {
  if (!token) throw new Error("Inicie sesión para descargar el formato.");
  if (!idConferencia) {
    throw new Error("No se indicó la conferencia del artículo.");
  }

  let respuesta;
  try {
    respuesta = await axios.get(
      `${URL_API}/conferencias/${idConferencia}/formato-transferencia/`,
      { headers: cabecerasAutor(token) },
    );
  } catch (error) {
    throw new Error(traducirErrorFormato(error), { cause: error });
  }

  const url = respuesta.data?.url;
  if (typeof url !== "string" || !url.trim()) {
    throw new Error("El servidor no devolvió la URL del formato oficial.");
  }

  let urlDescarga;
  try {
    urlDescarga = new URL(url);
  } catch (error) {
    throw new Error("El servidor devolvió una URL de descarga inválida.", {
      cause: error,
    });
  }

  if (!["http:", "https:"].includes(urlDescarga.protocol)) {
    throw new Error("El servidor devolvió una URL de descarga inválida.");
  }

  return {
    url: urlDescarga.href,
    nombreArchivo:
      typeof respuesta.data.nombre_archivo === "string"
        ? respuesta.data.nombre_archivo
        : "formato-transferencia.pdf",
  };
}

export async function obtenerEstadoEntregaFinal(token, idArticulo) {
  if (!token) throw new Error("Inicie sesión para consultar la entrega final.");
  if (!idArticulo) throw new Error("No se indicó el artículo.");

  let respuesta;
  try {
    respuesta = await axios.get(
      `${URL_API}/articulos/${idArticulo}/entrega-final/`,
      { headers: cabecerasAutor(token) },
    );
  } catch (error) {
    throw new Error(traducirErrorEntrega(error, "consultar la entrega final"), {
      cause: error,
    });
  }

  const datos = respuesta.data;
  if (
    !datos ||
    typeof datos.habilitado !== "boolean" ||
    typeof datos.formato_transferencia_disponible !== "boolean" ||
    typeof datos.plazo_entrega_final?.abierto !== "boolean" ||
    !Array.isArray(datos.entregas)
  ) {
    throw new Error("El servidor devolvió un estado de entrega final inválido.");
  }

  return datos;
}

export async function registrarEntregaFinal(
  token,
  idArticulo,
  versionFinal,
  cesionFirmada,
) {
  if (!token) throw new Error("Inicie sesión para entregar los documentos.");
  if (!idArticulo) throw new Error("No se indicó el artículo.");
  if (!versionFinal || !cesionFirmada) {
    throw new Error("Adjunta los dos documentos requeridos.");
  }

  const formulario = new FormData();
  formulario.append("version_final", versionFinal);
  formulario.append("cesion_firmada", cesionFirmada);

  let respuesta;
  try {
    respuesta = await axios.post(
      `${URL_API}/articulos/${idArticulo}/entrega-final/`,
      formulario,
      {
        headers: {
          ...cabecerasAutor(token),
          "Content-Type": "multipart/form-data",
        },
      },
    );
  } catch (error) {
    throw traducirErrorEntrega(error, "registrar la entrega final");
  }

  const entrega = respuesta.data?.entrega;
  if (
    respuesta.status !== 201 ||
    !entrega?.id_entrega ||
    !entrega?.numero_entrega
  ) {
    const error = new Error(
      "El servidor no confirmó el registro. Consulta el historial antes de intentar nuevamente.",
    );
    error.sinConfirmacion = true;
    throw error;
  }

  return respuesta.data;
}
