// SDGC-307 (HU-023): mensajes de confirmación, error y aviso de la edición de agenda.
// Cada mensaje: { id, tipo: "exito" | "error" | "advertencia" | "info", titulo, detalles[] }.

let contador = 0;

function crearMensaje(tipo, titulo, detalles = []) {
  contador += 1;
  return { id: contador, tipo, titulo, detalles };
}

// CA-173: se informa el guardado exitoso.
export function mensajeGuardadoExitoso(descripcion) {
  return crearMensaje(
    "exito",
    "Los cambios se guardaron correctamente.",
    descripcion ? [descripcion] : [],
  );
}

export function mensajeInformativo(titulo, detalles = []) {
  return crearMensaje("info", titulo, detalles);
}

export function mensajeAdvertencia(titulo, detalles = []) {
  return crearMensaje("advertencia", titulo, detalles);
}

// Aplana la respuesta de error de DRF en una lista de textos.
function aplanarDetalles(datos) {
  if (!datos) return [];
  if (typeof datos === "string") return [datos];
  if (Array.isArray(datos)) return datos.flatMap(aplanarDetalles);
  if (typeof datos === "object") return Object.values(datos).flatMap(aplanarDetalles);
  return [String(datos)];
}

// CA-170 y CA-172: errores del backend traducidos a un mensaje para el comité.
//  - 400 con { agenda: [...] } -> conflictos detectados: no se guardó nada.
//  - 401 / 403 -> sesión vencida o usuario sin permiso.
//  - sin respuesta -> problema de conexión.
export function mensajeDeError(error, accion = "guardar el cambio") {
  const estado = error?.estadoHttp;
  const campos = error?.erroresCampos ?? {};

  if (Array.isArray(campos.agenda) && campos.agenda.length > 0) {
    return crearMensaje(
      "error",
      "No se guardó el cambio: genera conflictos en la agenda.",
      aplanarDetalles(campos.agenda),
    );
  }
  if (estado === 401) {
    return crearMensaje("error", "Tu sesión ha vencido. Inicia sesión nuevamente.");
  }
  if (estado === 403) {
    return crearMensaje(
      "error",
      "No tienes permiso para editar la agenda.",
      ["Solo los miembros autorizados del comité pueden hacerlo."],
    );
  }
  if (estado === 400 || estado === 409 || estado === 422) {
    const detalles = aplanarDetalles(campos);
    return crearMensaje(
      "error",
      `No se pudo ${accion}.`,
      detalles.length ? detalles : [error.message],
    );
  }
  return crearMensaje(
    "error",
    error?.message || `No se pudo ${accion}. Inténtalo de nuevo.`,
  );
}
