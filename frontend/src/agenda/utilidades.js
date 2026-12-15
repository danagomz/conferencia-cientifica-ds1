// Funciones puras de presentación y búsqueda para la edición de agenda.

export function formatearFecha(fecha) {
  const valor = new Date(`${fecha}T00:00:00`);
  if (Number.isNaN(valor.getTime())) return fecha;
  const texto = valor.toLocaleDateString("es-CO", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

// El backend envía horas como "08:30:00"; la interfaz muestra "08:30".
export function recortarHora(hora) {
  return typeof hora === "string" ? hora.slice(0, 5) : "";
}

export function aMinutos(hora) {
  const [h, m] = recortarHora(hora).split(":").map(Number);
  return h * 60 + m;
}

export function nombreAutor(autor) {
  return `${autor.nombres ?? ""} ${autor.apellidos ?? ""}`.trim();
}

export function listaAutores(articulo) {
  const nombres = (articulo?.autores ?? []).map(nombreAutor).filter(Boolean);
  return nombres.length ? nombres.join(", ") : "Sin autores registrados";
}

// Localiza una presentación y el día y la sesión donde está programada.
export function buscarPresentacion(agenda, idPresentacion) {
  if (!agenda || idPresentacion == null) return null;
  for (const dia of agenda.dias) {
    for (const sesion of dia.sesiones) {
      const presentacion = sesion.presentaciones.find(
        (p) => p.id_presentacion === idPresentacion,
      );
      if (presentacion) return { dia, sesion, presentacion };
    }
  }
  return null;
}

export function contarPresentaciones(agenda) {
  return agenda.dias.reduce(
    (total, dia) =>
      total + dia.sesiones.reduce((n, s) => n + s.presentaciones.length, 0),
    0,
  );
}
