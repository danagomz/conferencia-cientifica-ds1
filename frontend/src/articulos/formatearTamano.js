export function formatearTamano(bytes) {
  if (!Number.isFinite(bytes)) return "Tamaño no disponible";
  if (bytes < 1024) return `${bytes} bytes`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
