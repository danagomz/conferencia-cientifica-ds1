// SDGC-237 · Validaciones del PDF que se pueden resolver en el navegador (HU-018).
// No reemplazan las del servidor: la autoría, el estado del artículo y el plazo
// solo se pueden comprobar allí.

// Mismo límite y mismos criterios que el servidor (articulos/validacion_pdf.py).
export const TAMANO_MAXIMO_MB = 10;
const TAMANO_MAXIMO_BYTES = TAMANO_MAXIMO_MB * 1024 * 1024;
const MARCA_PDF = "%PDF-";

/** Devuelve el motivo por el que el archivo no sirve, o "" si cumple. */
export async function validarArchivoPdf(archivo) {
  if (!archivo) return "Debe seleccionar un archivo PDF.";

  const nombre = `El archivo "${archivo.name}"`;

  if (!archivo.name.toLowerCase().endsWith(".pdf")) {
    return `${nombre} no es un PDF. Seleccione un archivo con extensión .pdf.`;
  }

  // Algunos sistemas no informan el tipo; si lo hacen, debe ser PDF.
  if (archivo.type && archivo.type !== "application/pdf") {
    return `${nombre} no es un PDF: su tipo de archivo no corresponde.`;
  }

  if (archivo.size === 0) {
    return `${nombre} está vacío. Seleccione un PDF con contenido.`;
  }

  if (archivo.size > TAMANO_MAXIMO_BYTES) {
    return `${nombre} supera el tamaño máximo permitido de ${TAMANO_MAXIMO_MB} MB. Seleccione un PDF más pequeño.`;
  }

  let cabecera;
  try {
    cabecera = await archivo.slice(0, 1024).text();
  } catch {
    return `No fue posible leer ${archivo.name}. Selecciónelo de nuevo.`;
  }

  if (!cabecera.includes(MARCA_PDF)) {
    return `${nombre} no contiene un PDF válido, aunque tenga extensión .pdf.`;
  }

  return "";
}
