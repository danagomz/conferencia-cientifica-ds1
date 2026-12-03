// SDGC-212: pequeñas ayudas compartidas por las pantallas del evaluador.

// Formulario de captura; el detalle de la asignación ofrece el acceso cuando procede.
export function rutaRegistrarEvaluacion(idArticulo) {
  return `/comite/evaluaciones/${idArticulo}/evaluar`;
}

export function rutaDetalleAsignacion(idArticulo) {
  return `/comite/evaluaciones/${idArticulo}`;
}

export function formatearFecha(valor) {
  if (!valor) return "—";
  const fecha = new Date(valor);
  if (Number.isNaN(fecha.getTime())) return "—";
  return fecha.toLocaleString("es-CO", {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function textoVersion(version) {
  if (!version) return "Sin versión";
  const tipo = version.tipo_version
    ? ` · ${version.tipo_version.toLowerCase()}`
    : "";
  return `v${version.numero_version}${tipo}`;
}
