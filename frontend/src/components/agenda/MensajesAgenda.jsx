// SDGC-307 (HU-023): muestra los mensajes de confirmación, error y aviso.
const ESTILOS = {
  exito: "border-brand bg-soft text-fg",
  error: "border-red-300 bg-red-50 text-red-800",
  advertencia: "border-pending-line bg-pending text-pending-fg",
  info: "border-line bg-panel text-fg",
};

export function MensajesAgenda({ mensajes, alCerrar }) {
  if (mensajes.length === 0) return null;

  return (
    <div className="mt-6 space-y-3" aria-live="polite">
      {mensajes.map((mensaje) => (
        <div
          key={mensaje.id}
          role={mensaje.tipo === "error" ? "alert" : "status"}
          className={`flex items-start justify-between gap-4 rounded-xl border px-4 py-3 text-sm ${ESTILOS[mensaje.tipo]}`}
        >
          <div>
            <p className="font-semibold">{mensaje.titulo}</p>
            {mensaje.detalles.length > 0 && (
              <ul className="mt-1 list-disc space-y-0.5 pl-5">
                {mensaje.detalles.map((detalle, indice) => (
                  <li key={indice}>{detalle}</li>
                ))}
              </ul>
            )}
          </div>
          <button
            type="button"
            onClick={() => alCerrar(mensaje.id)}
            aria-label="Cerrar mensaje"
            className="shrink-0 rounded-full px-2 text-lg leading-none transition hover:bg-black/5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight"
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
