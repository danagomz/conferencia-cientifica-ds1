// SDGC-387 (HU-024): datos públicos de una presentación de la agenda publicada.
//
// Solo se exponen datos aptos para el público: título, nombres de los autores,
// horario, sala y línea temática. Nunca se leen correos, evaluaciones ni
// cualquier otro dato interno (CA-181A), aunque el servidor los envíe.

function normalizarTexto(valor) {
  return typeof valor === "string" ? valor.trim() : "";
}

// Acepta { nombre } (agenda pública) y { nombres, apellidos } (agenda de edición).
export function nombrePublicoAutor(autor) {
  const nombreCompleto = normalizarTexto(autor?.nombre);
  if (nombreCompleto) return nombreCompleto;

  return [normalizarTexto(autor?.nombres), normalizarTexto(autor?.apellidos)]
    .filter(Boolean)
    .join(" ");
}

export function nombresPublicosAutores(articulo) {
  if (!Array.isArray(articulo?.autores)) return [];
  return articulo.autores.map(nombrePublicoAutor).filter(Boolean);
}

export function horarioPublico(presentacion) {
  const inicio = normalizarTexto(presentacion?.hora_inicio).slice(0, 5);
  const fin = normalizarTexto(presentacion?.hora_fin).slice(0, 5);
  if (inicio && fin) return `${inicio} – ${fin}`;
  return inicio || fin || "";
}
