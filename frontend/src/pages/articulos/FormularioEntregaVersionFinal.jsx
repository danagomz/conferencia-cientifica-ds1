import { IconoPdf } from "../../components/IconoPdf";
import { formatearTamano } from "../../articulos/formatearTamano";
import { TAMANO_MAXIMO_MB } from "../../articulos/validarArchivoPdf";

function CampoDocumento({
  id,
  titulo,
  ayuda,
  referencia,
  archivo,
  error,
  validando,
  deshabilitado,
  alSeleccionar,
}) {
  return (
    <div className="rounded-2xl border border-line bg-panel p-4">
      <label
        htmlFor={id}
        className="block text-xs font-bold uppercase tracking-wider text-fg"
      >
        {titulo}
      </label>
      <p id={`${id}-ayuda`} className="mt-1 text-xs text-muted">
        {ayuda}
      </p>
      <input
        id={id}
        ref={referencia}
        type="file"
        accept="application/pdf,.pdf"
        required
        disabled={deshabilitado || validando}
        onChange={alSeleccionar}
        aria-invalid={Boolean(error)}
        aria-required="true"
        aria-describedby={`${id}-ayuda${error ? ` ${id}-error` : ""}`}
        className="file-input file-input-bordered mt-3 h-12 w-full rounded-none border border-line bg-soft/40 p-1.5 text-sm text-fg transition-colors hover:border-brand focus:border-brand disabled:cursor-not-allowed disabled:opacity-60 file:mr-3 file:h-full file:rounded-none file:border-line file:bg-panel file:px-3 file:text-xs file:font-semibold file:text-fg"
      />

      {validando && (
        <p role="status" className="mt-2 text-xs text-muted">
          Revisando el archivo…
        </p>
      )}

      {archivo && (
        <div className="mt-3 flex min-w-0 items-center gap-2 text-xs text-muted">
          <IconoPdf />
          <span title={archivo.name} className="min-w-0 flex-1 truncate">
            {archivo.name}
          </span>
          <span className="shrink-0">{formatearTamano(archivo.size)}</span>
        </div>
      )}

      {error && (
        <p
          id={`${id}-error`}
          role="alert"
          className="mt-2 text-xs font-medium text-red-800"
        >
          {error}
        </p>
      )}
    </div>
  );
}

export function FormularioEntregaVersionFinal({
  versionFinal,
  cesionFirmada,
  entradaVersionFinal,
  entradaCesionFirmada,
  errorVersionFinal,
  errorCesionFirmada,
  validandoVersionFinal,
  validandoCesionFirmada,
  enviando,
  deshabilitado,
  motivoDeshabilitado,
  formatoDisponible,
  descargandoFormato,
  alDescargarFormato,
  alSeleccionarVersionFinal,
  alSeleccionarCesionFirmada,
  alEnviar,
}) {
  const bloqueado =
    deshabilitado ||
    enviando ||
    validandoVersionFinal ||
    validandoCesionFirmada;

  return (
    <form
      onSubmit={alEnviar}
      noValidate
      aria-busy={enviando}
      className="mt-4"
    >
      <p className="max-w-2xl text-sm text-muted">
        Entrega el PDF final del artículo y el formato de transferencia de
        derechos firmado. Cada envío se conserva en el historial.
      </p>

      {motivoDeshabilitado && (
        <p
          role="status"
          className="mt-4 rounded-xl border border-pending-line bg-pending px-4 py-3 text-sm font-medium text-pending-fg"
        >
          {motivoDeshabilitado}
        </p>
      )}

      <div className="mt-4 rounded-2xl border border-line bg-soft/40 p-4 sm:flex sm:items-center sm:justify-between sm:gap-4">
        <div>
          <p className="text-sm font-semibold text-fg">
            Formato de transferencia de derechos
          </p>
          <p className="mt-1 text-xs text-muted">
            Descarga el formato oficial, complétalo y adjúntalo firmado.
          </p>
        </div>
        <button
          type="button"
          onClick={alDescargarFormato}
          disabled={!formatoDisponible || descargandoFormato}
          className="mt-3 min-h-9 shrink-0 rounded-full border border-line bg-panel px-4 py-2 text-xs font-semibold text-fg transition-colors hover:border-brand hover:bg-brand hover:text-brand-fg disabled:cursor-not-allowed disabled:opacity-60 sm:mt-0"
        >
          {descargandoFormato ? "Preparando descarga…" : "Descargar formato"}
        </button>
      </div>
      {!formatoDisponible && !deshabilitado && (
        <p role="status" className="mt-2 text-xs text-muted">
          El formato oficial aún no está disponible para esta conferencia.
        </p>
      )}

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <CampoDocumento
          id="version-final"
          titulo="Versión final del artículo"
          ayuda={`Obligatorio · PDF · máximo ${TAMANO_MAXIMO_MB} MB`}
          referencia={entradaVersionFinal}
          archivo={versionFinal}
          error={errorVersionFinal}
          validando={validandoVersionFinal}
          deshabilitado={bloqueado || !formatoDisponible}
          alSeleccionar={alSeleccionarVersionFinal}
        />
        <CampoDocumento
          id="cesion-firmada"
          titulo="Formato de derechos firmado"
          ayuda={`Obligatorio · PDF · máximo ${TAMANO_MAXIMO_MB} MB`}
          referencia={entradaCesionFirmada}
          archivo={cesionFirmada}
          error={errorCesionFirmada}
          validando={validandoCesionFirmada}
          deshabilitado={bloqueado || !formatoDisponible}
          alSeleccionar={alSeleccionarCesionFirmada}
        />
      </div>

      <button
        type="submit"
        disabled={bloqueado || !formatoDisponible}
        className="btn mt-5 h-10 min-h-10 rounded-full border border-brand bg-brand px-5 text-sm font-semibold text-brand-fg shadow-xs transition hover:border-brand-hover hover:bg-brand-hover hover:text-brand-hover-fg disabled:cursor-not-allowed disabled:border-line disabled:bg-soft disabled:text-muted disabled:opacity-70"
      >
        {enviando && (
          <span
            aria-hidden="true"
            className="loading loading-spinner loading-sm"
          />
        )}
        {enviando ? "Entregando documentos…" : "Entregar versión final"}
      </button>
    </form>
  );
}
