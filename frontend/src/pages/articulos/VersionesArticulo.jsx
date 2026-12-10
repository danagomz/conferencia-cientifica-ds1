import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Marca } from "../../components/Marca";
import { IconoPdf } from "../../components/IconoPdf";
import { formatearTamano } from "../../articulos/formatearTamano";
import { validarArchivoPdf } from "../../articulos/validarArchivoPdf";
import { EntregaVersionCorregida } from "./EntregaVersionCorregida";
import { EntregaVersionFinal } from "./EntregaVersionFinal";
import { infoEstado } from "../../articulos/estados";
import {
  cargarVersionArticulo,
  obtenerHistorialVersiones,
  obtenerPlazoPostulacion,
} from "../../articulos/solicitudes";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import { ROLES_DISPONIBLES } from "../../autenticacion/roles";

const TIPOS_VERSION = {
  ORIGINAL: "Original",
  CORREGIDA: "Corregida",
};

function formatearFechaHora(valor) {
  if (!valor) return "Sin fecha registrada";
  const fecha = new Date(valor.length === 10 ? `${valor}T00:00:00` : valor);
  return fecha.toLocaleString("es-CO", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatearFechaLimite(valor) {
  if (!valor) return "";
  return new Date(`${valor}T00:00:00`).toLocaleDateString("es-CO", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

// Solo el autor responsable puede cargar versiones (lo exige el servidor).
// Si el detalle no trae correos para comparar, se deja decidir al servidor.
function esAutorResponsable(articulo, correoSesion) {
  if (!correoSesion || !Array.isArray(articulo?.autores)) return true;
  const responsable = articulo.autores.find((autor) => autor.es_responsable);
  if (!responsable?.email) return true;
  return responsable.email.toLowerCase() === correoSesion.toLowerCase();
}

const ESTILOS_NOTIFICACION = {
  exito:
    "border-emerald-200 border-l-emerald-600 bg-emerald-50 text-emerald-900",
  error: "border-red-200 border-l-red-700 bg-red-50 text-red-900",
  aviso: "border-pending-line bg-pending text-pending-fg",
};

const TITULOS_NOTIFICACION = {
  exito: "Versión cargada",
  error: "No se pudo cargar la versión",
  aviso: "No pudimos confirmar la carga",
};

const TITULOS_ENTREGA = {
  exito: "Versión corregida entregada",
  error: "No se pudo entregar la versión corregida",
  aviso: "No pudimos confirmar la entrega",
};

// Mensaje de resultado de la carga (CA-097 éxito · CA-098 error).
// Al aparecer se desplaza a la vista y recibe el foco para que el autor
// siempre lo note. Solo existe una notificación a la vez.
function Notificacion({ tipo, titulo, mensaje, alCerrar }) {
  const referencia = useRef(null);
  const esError = tipo === "error";

  useEffect(() => {
    const elemento = referencia.current;
    if (!elemento) return;
    const reducirMovimiento = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    elemento.scrollIntoView({
      behavior: reducirMovimiento ? "auto" : "smooth",
      block: "center",
    });
    elemento.focus({ preventScroll: true });
  }, []);

  return (
    <div
      ref={referencia}
      tabIndex={-1}
      role={esError ? "alert" : "status"}
      aria-live={esError ? "assertive" : "polite"}
      aria-atomic="true"
      className={`mt-4 flex items-start gap-3 border border-l-4 px-4 py-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-highlight ${ESTILOS_NOTIFICACION[tipo]}`}
    >
      <div className="min-w-0 flex-1">
        <p className="font-bold">{titulo}</p>
        <p className="mt-0.5 font-medium">{mensaje}</p>
      </div>

      <button
        type="button"
        onClick={alCerrar}
        aria-label="Cerrar mensaje"
        className="-mr-1 grid h-7 w-7 shrink-0 place-items-center rounded-full text-lg leading-none transition-colors hover:bg-black/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight"
      >
        ×
      </button>
    </div>
  );
}

function AvisoPlazo({ plazo, cargaBloqueada }) {
  if (!plazo) return null;

  if (!plazo.abierto) {
    return (
      <div
        role="status"
        className="mt-6 border border-l-4 border-pending-line bg-pending px-4 py-3 text-sm text-pending-fg"
      >
        <p className="font-bold">El plazo de postulación está cerrado</p>
        <p className="mt-1">
          {plazo.fechaLimite
            ? `La fecha límite fue el ${formatearFechaLimite(plazo.fechaLimite)}. `
            : ""}
          {cargaBloqueada
            ? "Ya no es posible cargar la primera versión del artículo."
            : "Las versiones corregidas se validan en el servidor al enviarlas."}
        </p>
      </div>
    );
  }

  return (
    <p className="mt-6 text-xs text-muted">
      Plazo de postulación abierto
      {plazo.fechaLimite
        ? ` hasta el ${formatearFechaLimite(plazo.fechaLimite)}`
        : ""}
      .
    </p>
  );
}

function FormularioCarga({
  archivo,
  cargando,
  deshabilitado,
  motivoDeshabilitado,
  entradaArchivo,
  alSeleccionar,
  alQuitar,
  alEnviar,
}) {
  return (
    <form onSubmit={alEnviar} noValidate className="mt-4">
      <label
        htmlFor="archivo-version"
        className="mb-2 block text-xs font-bold uppercase tracking-wider text-fg"
      >
        Archivo PDF de la nueva versión
      </label>

      <input
        ref={entradaArchivo}
        id="archivo-version"
        type="file"
        accept="application/pdf,.pdf"
        disabled={deshabilitado || cargando}
        onChange={alSeleccionar}
        aria-describedby="ayuda-archivo-version"
        className="file-input file-input-bordered h-12 w-full max-w-xl rounded-2xl border !border-slate-300 bg-slate-100 p-1.5 text-slate-600 transition hover:!border-slate-400 focus:!border-brand focus:bg-white file:mr-3.5 file:h-full file:rounded-xl file:border file:!border-slate-300 file:!bg-white file:px-4 file:text-xs file:font-semibold file:text-slate-800 file:shadow-2xs hover:file:!bg-slate-50"
      />

      <p id="ayuda-archivo-version" className="mt-2 text-xs text-muted">
        {motivoDeshabilitado ||
          "Solo se admiten archivos PDF de máximo 10 MB. Las versiones anteriores se conservan."}
      </p>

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
              {formatearTamano(archivo.size)} · listo para cargar
            </p>
          </div>
          <button
            type="button"
            onClick={alQuitar}
            disabled={cargando}
            className="rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-fg transition-colors hover:bg-soft disabled:cursor-not-allowed disabled:opacity-60"
          >
            Quitar
          </button>
        </div>
      )}

      <button
        type="submit"
        disabled={deshabilitado || cargando}
        className="btn mt-5 h-10 min-h-10 rounded-full border border-brand bg-brand px-5 text-sm font-semibold text-brand-fg shadow-xs transition hover:border-brand-hover hover:bg-brand-hover hover:text-brand-hover-fg disabled:cursor-not-allowed disabled:border-line disabled:bg-soft disabled:text-muted disabled:opacity-70"
      >
        {cargando && (
          <span
            aria-hidden="true"
            className="loading loading-spinner loading-sm"
          />
        )}
        {cargando ? "Cargando versión…" : "Cargar nueva versión"}
      </button>
    </form>
  );
}

function HistorialEsqueleto() {
  return (
    <div role="status" className="divide-y divide-line">
      <span className="sr-only">Cargando historial de versiones…</span>
      {Array.from({ length: 3 }, (_, i) => (
        <div key={i} aria-hidden="true" className="space-y-2 px-6 py-4">
          <div className="h-4 w-1/3 animate-pulse rounded bg-soft" />
          <div className="h-4 w-3/5 animate-pulse rounded bg-soft" />
        </div>
      ))}
    </div>
  );
}

function HistorialVacio() {
  return (
    <div
      role="status"
      className="flex flex-col items-center gap-2 px-6 py-14 text-center"
    >
      <p className="text-sm font-semibold text-fg">
        Este artículo todavía no tiene versiones cargadas
      </p>
      <p className="max-w-xs text-xs text-muted">
        Cuando cargues un PDF, aparecerá aquí con su número de versión.
      </p>
    </div>
  );
}

function ListaHistorial({ versiones }) {
  // El historial completo se conserva: se ordena de la más reciente a la más antigua.
  const ordenadas = [...versiones].sort(
    (a, b) => b.numero_version - a.numero_version,
  );
  const numeroActual = ordenadas[0]?.numero_version;

  return (
    <ol className="divide-y divide-line">
      {ordenadas.map((version) => {
        const esActual = version.numero_version === numeroActual;

        return (
          <li
            key={version.id ?? version.numero_version}
            className={`grid gap-3 px-6 py-4 sm:grid-cols-[1fr_auto] ${esActual ? "bg-soft/40" : ""}`}
          >
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <p className="text-sm font-bold text-fg">
                  Versión {version.numero_version}
                </p>

                <span className="inline-flex items-center rounded-sm border border-line bg-panel px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-muted">
                  {TIPOS_VERSION[version.tipo_version] ?? version.tipo_version}
                </span>

                {esActual && (
                  <span className="inline-flex items-center rounded border-brand bg-brand px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-brand-fg">
                    Versión actual
                  </span>
                )}
              </div>

              <p
                title={version.nombre_archivo}
                className="mt-1 text-sm text-muted sm:truncate"
              >
                {version.nombre_archivo}
              </p>

              {version.observaciones && (
                <p className="mt-2 whitespace-pre-line border-l-2 border-highlight pl-3 text-xs text-muted">
                  <span className="font-semibold text-fg">Comentarios: </span>
                  {version.observaciones}
                </p>
              )}
            </div>

            <div className="text-xs tabular-nums text-muted sm:text-right">
              <p>{formatearFechaHora(version.fecha_carga)}</p>
              <p className="mt-1">{formatearTamano(version.tamano_bytes)}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}

export function VersionesArticulo() {
  const { id } = useParams();
  const { sesion } = useAutenticacion();
  const token = sesion?.tokenAcceso;
  const correoSesion = sesion?.usuario?.correo;

  const rutaInicioRol = sesion?.rolActivo
    ? ROLES_DISPONIBLES[sesion.rolActivo]?.rutaInicio
    : null;

  const entradaArchivo = useRef(null);
  const hayArticuloRef = useRef(false);
  const contadorNotificaciones = useRef(0);
  const seleccionActual = useRef(0);
  // Título del éxito ya confirmado, por si después falla el refresco.
  const exitoConfirmado = useRef("");

  const [articulo, setArticulo] = useState(null);
  const [plazo, setPlazo] = useState(null);
  const [cargandoDatos, setCargandoDatos] = useState(true);
  const [errorDatos, setErrorDatos] = useState("");
  const [intento, setIntento] = useState(0);

  const [archivo, setArchivo] = useState(null);
  const [enviando, setEnviando] = useState(false);
  const [validando, setValidando] = useState(false);
  const [errorArchivo, setErrorArchivo] = useState("");
  // Una sola a la vez: { id, tipo: "exito" | "error" | "aviso", titulo, mensaje }.
  const [notificacion, setNotificacion] = useState(null);

  useEffect(() => {
    let activo = true;

    obtenerHistorialVersiones(token, id)
      .then(async (datos) => {
        // Si el plazo no se puede consultar, la carga sigue y decide el servidor.
        const plazoConferencia = await obtenerPlazoPostulacion(
          token,
          datos.id_conferencia,
        ).catch(() => null);

        if (!activo) return;
        hayArticuloRef.current = true;
        setArticulo(datos);
        setPlazo(plazoConferencia);
        setErrorDatos("");
      })
      .catch((error) => {
        if (!activo) return;
        const mensaje =
          error instanceof Error
            ? error.message
            : "No se pudo cargar el artículo. Intenta de nuevo.";

        if (!hayArticuloRef.current) {
          setErrorDatos(mensaje);
        } else if (exitoConfirmado.current) {
          // Refresco tras una carga confirmada: no se presenta como fallo de carga.
          notificar(
            "exito",
            `La versión se cargó, pero no se pudo actualizar el historial. ${mensaje}`,
            exitoConfirmado.current,
          );
        }
        // Sin confirmación se conserva el aviso que ya está en pantalla.
      })
      .finally(() => {
        if (activo) setCargandoDatos(false);
      });

    return () => {
      activo = false;
    };
  }, [id, token, intento]);

  function reintentar() {
    setErrorDatos("");
    setCargandoDatos(true);
    setIntento((n) => n + 1);
  }

  function notificar(tipo, mensaje, titulo = TITULOS_NOTIFICACION[tipo]) {
    contadorNotificaciones.current += 1;
    setNotificacion({
      id: contadorNotificaciones.current,
      tipo,
      titulo,
      mensaje,
    });
  }

  function cerrarNotificacion() {
    setNotificacion(null);
  }

  function limpiarArchivo() {
    // Descarta también una validación que siga en curso.
    seleccionActual.current += 1;
    setValidando(false);
    setErrorArchivo("");
    setArchivo(null);
    if (entradaArchivo.current) entradaArchivo.current.value = "";
  }

  async function seleccionarArchivo(evento) {
    const entrada = evento.target;
    const elegido = entrada.files?.[0] ?? null;
    // Al elegir otro archivo se descarta cualquier mensaje anterior.
    setNotificacion(null);

    if (!elegido) {
      limpiarArchivo();
      return;
    }

    seleccionActual.current += 1;
    const seleccion = seleccionActual.current;
    setArchivo(null);
    setErrorArchivo("");
    setValidando(true);

    const motivo = await validarArchivoPdf(elegido);
    // Si entretanto se eligió o se quitó otro archivo, este resultado ya no vale.
    if (seleccion !== seleccionActual.current) return;
    setValidando(false);

    if (!motivo) {
      setArchivo(elegido);
      return;
    }

    entrada.value = "";
    // La entrega corregida señala el error junto al campo.
    if (esEntregaCorregida) setErrorArchivo(motivo);
    else notificar("error", motivo);
  }

  async function enviarVersion(evento) {
    evento.preventDefault();
    if (enviando || validando) return;

    // Cada intento parte sin alertas previas.
    setNotificacion(null);

    if (!archivo) {
      notificar(
        "error",
        "No ha seleccionado ningún archivo. Elija el PDF de la nueva versión antes de cargarla.",
      );
      return;
    }

    setEnviando(true);
    exitoConfirmado.current = "";
    const titulos = esEntregaCorregida ? TITULOS_ENTREGA : TITULOS_NOTIFICACION;

    try {
      const respuesta = await cargarVersionArticulo(token, id, archivo);
      const numero = respuesta?.numero_version;
      const nombre = respuesta?.nombre_archivo || archivo.name;

      const registrada = numero ? `la versión ${numero}` : "una nueva versión";
      notificar(
        "exito",
        esEntregaCorregida
          ? `Tu documento quedó registrado como ${registrada} (archivo: ${nombre}). Las versiones anteriores se conservan.`
          : numero
            ? `La versión ${numero} del artículo se cargó correctamente (archivo: ${nombre}). Es ahora la versión actual.`
            : `La nueva versión del artículo se cargó correctamente (archivo: ${nombre}).`,
        titulos.exito,
      );
      exitoConfirmado.current = titulos.exito;
      limpiarArchivo();
      // Refresca el historial sin reemplazar la pantalla por el esqueleto.
      setIntento((n) => n + 1);
    } catch (error) {
      const motivo =
        error instanceof Error
          ? error.message
          : "No fue posible cargar la versión. Intente de nuevo.";

      if (error?.sinConfirmacion) {
        notificar(
          "aviso",
          `${motivo}. Antes de reintentar, revise el historial de versiones.`,
          titulos.aviso,
        );
        // Si la versión sí llegó, aparecerá en el historial.
        setIntento((n) => n + 1);
      } else {
        notificar("error", motivo, titulos.error);
      }
    } finally {
      setEnviando(false);
    }
  }

  const versiones = articulo?.versiones ?? [];
  const estado = articulo ? infoEstado(articulo.estado) : null;

  const esResponsable = esAutorResponsable(articulo, correoSesion);
  // El servidor solo valida el plazo en la primera versión (SDGC-202); la
  // interfaz bloquea exactamente en ese caso y deja el resto al servidor.
  const plazoCerrado = plazo?.abierto === false;
  const cargaBloqueadaPorPlazo = plazoCerrado && versiones.length === 0;
  const esPublicacionAprobada =
    articulo?.estado === "CON AVAL PARA PUBLICACIÓN";
  const esEntregaVersionFinal =
    articulo?.estado === "CON AVAL PARA PRESENTACIÓN" || esPublicacionAprobada;

  let motivoDeshabilitado = "";
  if (!esResponsable) {
    motivoDeshabilitado =
      "Solo el autor responsable puede cargar versiones del artículo.";
  } else if (cargaBloqueadaPorPlazo) {
    motivoDeshabilitado = "El plazo de postulación está cerrado.";
  }
  const formularioDeshabilitado = Boolean(motivoDeshabilitado);
  // SDGC-230: un artículo aceptado entrega su versión corregida (HU-018).
  const esEntregaCorregida = articulo?.estado === "ACEPTADO";

  return (
    <div className="relative min-h-screen bg-page font-sans text-fg antialiased selection:bg-brand selection:text-brand-fg">
      <div className="fixed inset-x-0 top-0 z-50 h-1 bg-gradient-to-r from-brand via-highlight to-brand" />
      <div className="pointer-events-none fixed inset-0 -z-10 bg-[radial-gradient(ellipse_at_top,var(--color-soft)_0%,transparent_60%)] opacity-60" />

      <header className="sticky top-1 z-40 border-b border-line bg-panel/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Marca compacta />
          <div className="hidden items-center gap-2 text-xs text-muted sm:flex">
            <span className="relative flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-brand opacity-40" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-brand" />
            </span>
            <span className="font-medium text-fg">Versiones</span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-6 py-10">
        <nav
          aria-label="Ruta de navegación"
          className="mb-6 flex flex-wrap items-center gap-1.5 text-xs text-muted"
        >
          {rutaInicioRol ? (
            <Link
              to={rutaInicioRol}
              className="transition-colors hover:text-fg"
            >
              Mi espacio
            </Link>
          ) : (
            <span>Mi espacio</span>
          )}
          <span aria-hidden="true">›</span>
          <Link
            to="/autor/articulos"
            className="transition-colors hover:text-fg"
          >
            Artículos
          </Link>
          <span aria-hidden="true">›</span>
          <span className="font-medium text-fg">Versiones</span>
        </nav>

        <section className="mb-8">
          <p className="text-xs font-bold uppercase tracking-widest text-brand">
            Autor
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-brand">
            {esPublicacionAprobada
              ? "Versión final aprobada"
              : esEntregaVersionFinal
                ? "Entrega de versión final"
                : "Versiones del artículo"}
          </h1>
          <div className="mt-3 h-1 w-12 rounded-full bg-brand" />
          <p className="mt-3 max-w-2xl text-sm text-muted">
            {esPublicacionAprobada
              ? "Consulta el historial de los documentos entregados para publicación."
              : esEntregaVersionFinal
                ? "Entrega los documentos finales y consulta el historial de versiones conservadas."
                : "Carga una nueva versión en PDF y consulta el historial completo de versiones conservadas."}
          </p>
        </section>

        {cargandoDatos ? (
          <section className="overflow-hidden bg-panel shadow-md">
            <div className="h-1 w-full bg-gradient-to-r from-brand via-highlight to-brand" />
            <HistorialEsqueleto />
          </section>
        ) : errorDatos ? (
          <section
            role="alert"
            className="flex flex-col items-center gap-3 bg-panel px-6 py-12 text-center shadow-md"
          >
            <p className="text-sm font-medium text-fg">{errorDatos}</p>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={reintentar}
                className="rounded-md border border-line px-4 py-2 text-xs font-semibold transition-colors hover:bg-soft"
              >
                Reintentar
              </button>
              <Link
                to="/autor/articulos"
                className="rounded-md border border-line px-4 py-2 text-xs font-semibold transition-colors hover:bg-soft"
              >
                Volver a mis artículos
              </Link>
            </div>
          </section>
        ) : (
          <>
            {/* Datos del artículo */}
            <section className="overflow-hidden bg-panel shadow-md">
              <div className="h-1 w-full bg-gradient-to-r from-brand via-highlight to-brand" />
              <div className="flex flex-col gap-3 px-6 py-5 sm:flex-row sm:items-start sm:justify-between">
                <div className="min-w-0">
                  <p className="text-xs font-bold uppercase tracking-widest text-muted">
                    {articulo.conferencia || "Conferencia científica"}
                  </p>
                  <h2 className="mt-1 text-xl font-bold tracking-tight text-fg">
                    {articulo.titulo}
                  </h2>
                  {articulo.linea && (
                    <span className="mt-2 inline-flex items-center rounded-sm border border-line bg-soft/40 px-2 py-1 text-[10px] font-medium text-fg">
                      {articulo.linea}
                    </span>
                  )}
                </div>

                {estado && (
                  <span
                    className={`inline-flex w-fit shrink-0 items-center border-y border-r border-l-6 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider ${estado.clases}`}
                  >
                    {estado.etiqueta}
                  </span>
                )}
              </div>
            </section>

            {esEntregaVersionFinal ? (
              <EntregaVersionFinal
                idArticulo={id}
                idConferencia={articulo.id_conferencia}
                token={token}
                esResponsable={esResponsable}
                soloLectura={esPublicacionAprobada}
              />
            ) : (
              /* Carga de nueva versión o entrega de la versión corregida */
              <section
                aria-labelledby="titulo-carga-version"
                className="mt-6 overflow-hidden bg-panel shadow-md"
              >
                <div className="h-1 w-full bg-gradient-to-r from-brand via-highlight to-brand" />
                <div className="px-6 py-6">
                  <h2
                    id="titulo-carga-version"
                    className="text-lg font-bold text-fg"
                  >
                    {esEntregaCorregida
                      ? "Entregar versión corregida"
                      : "Cargar nueva versión"}
                  </h2>

                  {esEntregaCorregida ? (
                    <EntregaVersionCorregida
                      archivo={archivo}
                      enviando={enviando}
                      validando={validando}
                      errorArchivo={errorArchivo}
                      motivoDeshabilitado={motivoDeshabilitado}
                      entradaArchivo={entradaArchivo}
                      alSeleccionar={seleccionarArchivo}
                      alQuitar={limpiarArchivo}
                      alEnviar={enviarVersion}
                    />
                  ) : (
                    <>
                      <AvisoPlazo
                        plazo={plazo}
                        cargaBloqueada={cargaBloqueadaPorPlazo}
                      />

                      <FormularioCarga
                        archivo={archivo}
                        cargando={enviando}
                        deshabilitado={formularioDeshabilitado || validando}
                        motivoDeshabilitado={motivoDeshabilitado}
                        entradaArchivo={entradaArchivo}
                        alSeleccionar={seleccionarArchivo}
                        alQuitar={limpiarArchivo}
                        alEnviar={enviarVersion}
                      />
                    </>
                  )}

                  {notificacion && (
                    <Notificacion
                      key={notificacion.id}
                      tipo={notificacion.tipo}
                      titulo={notificacion.titulo}
                      mensaje={notificacion.mensaje}
                      alCerrar={cerrarNotificacion}
                    />
                  )}
                </div>
              </section>
            )}

            {/* Historial */}
            <section
              aria-labelledby="titulo-historial"
              className="mt-6 overflow-hidden bg-panel shadow-md"
            >
              <div className="h-1 w-full bg-gradient-to-r from-brand via-highlight to-brand" />
              <div className="flex items-center justify-between border-b border-line px-6 py-4">
                <h2 id="titulo-historial" className="text-lg font-bold text-fg">
                  Historial de versiones
                </h2>
                <span className="text-xs text-muted" aria-live="polite">
                  {versiones.length === 1
                    ? "1 versión"
                    : `${versiones.length} versiones`}
                </span>
              </div>

              {versiones.length === 0 ? (
                <HistorialVacio />
              ) : (
                <ListaHistorial versiones={versiones} />
              )}
            </section>
          </>
        )}

        <div className="mt-8">
          <Link
            to="/autor/articulos"
            className="inline-flex min-h-9 items-center rounded-md border border-line bg-panel px-4 py-2 text-xs font-semibold text-fg transition-colors hover:bg-soft"
          >
            ← Volver a mis artículos
          </Link>
        </div>
      </main>
    </div>
  );
}
