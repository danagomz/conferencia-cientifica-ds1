import axios from "axios";

const URL_API = import.meta.env.VITE_API_URL ?? "/api";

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

export async function obtenerUrlFormatoTransferencia(token, idConferencia) {
  if (!token) throw new Error("Inicie sesión para descargar el formato.");
  if (!idConferencia) {
    throw new Error("No se indicó la conferencia del artículo.");
  }

  let respuesta;
  try {
    respuesta = await axios.get(
      `${URL_API}/conferencias/${idConferencia}/formato-transferencia/`,
      { headers: { Authorization: `Bearer ${token}` } },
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
