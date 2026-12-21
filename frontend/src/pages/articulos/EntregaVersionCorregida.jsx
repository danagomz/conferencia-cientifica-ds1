import { IconoPdf } from "../../components/IconoPdf";
import { formatearTamano } from "../../articulos/formatearTamano";
import { TAMANO_MAXIMO_MB } from "../../articulos/validarArchivoPdf";

// SDGC-230 · Interfaz para entregar la versión corregida (HU-018).
// Solo presenta: la selección y el envío los maneja VersionesArticulo.

const CONDICIONES = [
  {
    titulo: "Documento PDF",
    detalle: "Un solo archivo con todas las correcciones.",
  },
  {
    titulo: "Dentro del plazo",
    detalle: "La conferencia no concede prórroga automática.",
  },
  {
    titulo: "Historial intacto",
    detalle: "Las versiones anteriores no se reemplazan.",
  },
];

export function EntregaVersionCorregida({
  archivo,
  enviando,
  validando,
  errorArchivo,
  motivoDeshabilitado,
  entradaArchivo,
  alSeleccionar,
  alQuitar,
  alEnviar,
}) {
  const bloqueado = Boolean(motivoDeshabilitado) || enviando;

  return (
    <form
      onSubmit={alEnviar}
      noValidate
      aria-busy={enviando}
      className="mt-2"
    >
      <p className="max-w-2xl text-sm text-muted">
        Tu artículo fue aceptado. Sube el documento corregido para que los
        evaluadores originales revisen los cambios antes de la presentación.
      </p>

      <ul className="mt-4 grid gap-3 sm:grid-cols-3">
        {CONDICIONES.map((condicion) => (
          <li
            key={condicion.titulo}
            className="border border-l-4 border-line border-l-highlight bg-soft/40 px-3 py-2.5"
          >
            <p className="text-xs font-bold uppercase tracking-wider text-fg">
              {condicion.titulo}
            </p>
            <p className="mt-1 text-xs text-muted">{condicion.detalle}</p>
          </li>
        ))}
      </ul>

      {motivoDeshabilitado && (
        <p
          id="motivo-entrega-bloqueada"
          className="mt-4 border border-l-4 border-pending-line bg-pending px-4 py-3 text-sm font-medium text-pending-fg"
        >
          {motivoDeshabilitado}
        </p>
      )}

      {/* El campo cubre toda la zona: admite clic, teclado y arrastrar. */}
      <div
        className={`relative mt-4 flex flex-col items-center gap-2 rounded-2xl border-2 border-dashed px-4 py-8 text-center transition-colors focus-within:border-brand focus-within:ring-4 focus-within:ring-highlight/25 ${
          bloqueado
            ? "border-line bg-soft/40 opacity-60"
            : errorArchivo
              ? "border-red-700 bg-red-50"
              : "border-highlight bg-panel hover:border-brand hover:bg-soft/40"
        }`}
      >
        <IconoPdf />
        <label
          htmlFor="archivo-version-corregida"
          className="text-sm font-bold text-fg"
        >
          {archivo
            ? "Cambiar el archivo seleccionado"
            : "Selecciona o arrastra tu versión corregida"}
        </label>
        <p id="ayuda-version-corregida" className="text-xs text-muted">
          Formato PDF · máximo {TAMANO_MAXIMO_MB} MB
        </p>
        <input
          ref={entradaArchivo}
          id="archivo-version-corregida"
          type="file"
          accept="application/pdf,.pdf"
          disabled={bloqueado}
          onChange={alSeleccionar}
          aria-invalid={Boolean(errorArchivo)}
          aria-describedby={`ayuda-version-corregida${motivoDeshabilitado ? " motivo-entrega-bloqueada" : ""}${errorArchivo ? " error-version-corregida" : ""}`}
          className="absolute inset-0 h-full w-full cursor-pointer opacity-0 disabled:cursor-not-allowed"
        />
      </div>

      {validando && (
        <p role="status" className="mt-3 text-sm text-muted">
          Comprobando el archivo…
        </p>
      )}

      {errorArchivo && (
        <p
          id="error-version-corregida"
          role="alert"
          className="mt-3 border border-l-4 border-red-200 border-l-red-700 bg-red-50 px-4 py-3 text-sm font-medium text-red-900"
        >
          {errorArchivo}
        </p>
      )}

      {archivo && (
        <div className="mt-4 flex items-center gap-3 border border-line bg-soft/40 px-4 py-3">
          <IconoPdf />
          <div className="min-w-0 flex-1">
            <p
              title={archivo.name}
              className="truncate text-sm font-semibold text-fg"
            >
              {archivo.name}
            </p>
            <p className="text-xs text-muted">
              {formatearTamano(archivo.size)} ·{" "}
              {enviando ? "enviando…" : "PDF verificado · pendiente de envío"}
            </p>
          </div>
          <button
            type="button"
            onClick={alQuitar}
            disabled={enviando}
            className="rounded-md border border-line bg-panel px-3 py-1.5 text-xs font-semibold text-fg transition-colors hover:bg-soft disabled:cursor-not-allowed disabled:opacity-60"
          >
            Quitar
          </button>
        </div>
      )}

      <button
        type="submit"
        disabled={bloqueado || validando || !archivo}
        className="btn mt-5 h-10 min-h-10 w-full rounded-full border border-brand bg-brand px-5 text-sm font-semibold text-brand-fg shadow-xs transition hover:border-brand-hover hover:bg-brand-hover hover:text-brand-hover-fg disabled:cursor-not-allowed disabled:border-line disabled:bg-soft disabled:text-muted disabled:opacity-70 sm:w-auto"
      >
        {enviando && (
          <span
            aria-hidden="true"
            className="loading loading-spinner loading-sm"
          />
        )}
        {enviando ? "Enviando versión…" : "Entregar versión corregida"}
      </button>

      {enviando && (
        <p role="status" className="mt-3 text-sm text-muted">
          Subiendo tu versión corregida. No cierres ni recargues esta página.
        </p>
      )}
    </form>
  );
}
