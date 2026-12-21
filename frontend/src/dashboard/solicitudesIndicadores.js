import axios from "axios";

const URL_API = import.meta.env.VITE_API_URL ?? "/api";

function mensajeErrorIndicadores(error) {
  if (!axios.isAxiosError(error)) {
    return error instanceof Error
      ? error.message
      : "No fue posible consultar los indicadores.";
  }

  const estado = error.response?.status;
  const detalle = error.response?.data?.detail;

  if (!error.response) {
    return "No fue posible conectarse con el servidor para consultar los indicadores.";
  }
  if (estado === 401) {
    return "Tu sesión venció. Inicia sesión nuevamente.";
  }
  if (estado === 403) {
    return typeof detalle === "string"
      ? detalle
      : "Solo el administrador o el comité científico pueden consultar estos indicadores.";
  }
  if (estado >= 500) {
    return "El servidor no pudo consultar los indicadores. Inténtalo más tarde.";
  }
  if (typeof detalle === "string" && detalle.length > 0) {
    return detalle;
  }

  return "No fue posible consultar los indicadores.";
}

export async function consultarIndicadoresConferencia({
  token,
  rolActivo,
  idConferencia,
}) {
  if (!token || !rolActivo || !idConferencia) {
    throw new Error(
      "Se requiere una sesión autorizada y una conferencia para consultar los indicadores.",
    );
  }

  const configuracion = {
    headers: {
      Authorization: `Bearer ${token}`,
      "X-Rol-Activo": rolActivo,
    },
    params: { conferencia: idConferencia },
  };

  try {
    const [respuestaUsuarios, respuestaArticulos, respuestaRevision] =
      await Promise.all([
        axios.get(`${URL_API}/dashboard/usuarios/`, configuracion),
        axios.get(`${URL_API}/dashboard/articulos/`, configuracion),
        axios.get(`${URL_API}/dashboard/revision/`, configuracion),
      ]);

    const revisionConferencia = (
      respuestaRevision.data.conferencias ?? []
    ).find((fila) => String(fila.id_conferencia) === String(idConferencia));

    return {
      usuarios: respuestaUsuarios.data.usuarios,
      participacion: respuestaUsuarios.data.participacion,
      articulos: respuestaArticulos.data,
      revision: revisionConferencia ?? null,
    };
  } catch (error) {
    if (!axios.isAxiosError(error)) throw error;

    throw new Error(mensajeErrorIndicadores(error), { cause: error });
  }
}
