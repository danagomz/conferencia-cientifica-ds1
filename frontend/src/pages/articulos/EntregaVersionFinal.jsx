import { useEffect, useRef, useState } from "react";
import { formatearTamano } from "../../articulos/formatearTamano";
import {
  obtenerEstadoEntregaFinal,
  obtenerUrlFormatoTransferencia,
  registrarEntregaFinal,
} from "../../articulos/entregaFinal";
import { validarArchivoPdf } from "../../articulos/validarArchivoPdf";
import { validarDocumentosEntregaFinal } from "../../articulos/validarEntregaFinal";
import { FormularioEntregaVersionFinal } from "./FormularioEntregaVersionFinal";

function formatearFecha(valor) {
  if (!valor) return "Fecha no disponible";
  const fecha = new Date(valor.length === 10 ? `${valor}T00:00:00` : valor);
  if (Number.isNaN(fecha.getTime())) return "Fecha no disponible";
  return fecha.toLocaleString("es-CO", {
    day: "2-digit",
    month: "long",
    year: "numeric",
    hour: valor.length === 10 ? undefined : "2-digit",
    minute: valor.length === 10 ? undefined : "2-digit",
  });
}

function mensajePlazoCerrado(plazo) {
  if (!plazo?.fecha_inicio || !plazo?.fecha_fin) {
    return "El plazo de entrega final todavía no está configurado.";
  }

  const inicio = new Date(plazo.fecha_inicio);
  const fin = new Date(plazo.fecha_fin);
  const ahora = Date.now();

  if (Number.isNaN(inicio.getTime()) || Number.isNaN(fin.getTime())) {
    return "No se pudo determinar el periodo de entrega final.";
  }
  if (ahora < inicio.getTime()) {
    return `El plazo de entrega final todavía no se abre. Inicia el ${formatearFecha(plazo.fecha_inicio)}.`;
  }
  if (ahora > fin.getTime()) {
    return `El plazo de entrega final ya finalizó el ${formatearFecha(plazo.fecha_fin)}.`;
  }

  return "El plazo de entrega final no está abierto en este momento.";
}

function AvisoEntrega({ aviso, alCerrar }) {
  if (!aviso) return null;

  const esError = aviso.tipo === "error";
  const clases =
    aviso.tipo === "exito"
      ? "border-emerald-200 border-l-emerald-600 bg-emerald-50 text-emerald-900"
      : esError
        ? "border-red-200 border-l-red-700 bg-red-50 text-red-900"
        : "border-pending-line border-l-highlight bg-pending text-pending-fg";

  return (
    <div
      role={esError ? "alert" : "status"}
      aria-live={esError ? "assertive" : "polite"}
      className={`mt-4 flex items-start gap-3 border border-l-4 px-4 py-3 text-sm ${clases}`}
    >
      <p className="min-w-0 flex-1 font-medium">{aviso.mensaje}</p>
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

function HistorialEntregas({ entregas }) {
  if (!entregas.length) {
    return (
      <p className="mt-6 rounded-xl bg-soft/40 px-4 py-3 text-sm text-muted">
        Aún no hay entregas finales registradas.
      </p>
    );
  }

  const ordenadas = [...entregas].sort(
    (a, b) => b.numero_entrega - a.numero_entrega,
  );

  return (
    <section
      aria-labelledby="titulo-historial-entregas"
      className="mt-6 rounded-2xl border border-line"
    >
      <h3
        id="titulo-historial-entregas"
        className="border-b border-line px-4 py-3 text-sm font-bold text-fg"
      >
        Historial de entregas
      </h3>
      <ol className="divide-y divide-line">
        {ordenadas.map((entrega) => (
          <li
            key={entrega.id_entrega}
            className="grid gap-3 px-4 py-4 sm:grid-cols-[1fr_auto]"
          >
            <div className="min-w-0">
              <p className="text-sm font-semibold text-fg">
                Entrega {entrega.numero_entrega}
              </p>
              <p
                title={entrega.nombre_version_final}
                className="mt-1 truncate text-xs text-muted"
              >
                Versión final: {entrega.nombre_version_final}
              </p>
              <p
                title={entrega.nombre_cesion}
                className="mt-1 truncate text-xs text-muted"
              >
                Derechos firmados: {entrega.nombre_cesion}
              </p>
            </div>
            <div className="text-xs tabular-nums text-muted sm:text-right">
              <p>{formatearFecha(entrega.fecha_entrega)}</p>
              <p className="mt-1">
                {formatearTamano(entrega.tamano_version_final)} ·{" "}
                {formatearTamano(entrega.tamano_cesion)}
              </p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function EntregaVersionFinal({
  idArticulo,
  idConferencia,
  token,
  esResponsable,
  soloLectura = false,
}) {
  const entradaVersionFinal = useRef(null);
  const entradaCesionFirmada = useRef(null);
  const secuenciasValidacion = useRef({
    versionFinal: 0,
    cesionFirmada: 0,
  });

  const [estado, setEstado] = useState(null);
  const [cargandoEstado, setCargandoEstado] = useState(true);
  const [errorEstado, setErrorEstado] = useState("");
  const [intento, setIntento] = useState(0);
  const [versionFinal, setVersionFinal] = useState(null);
  const [cesionFirmada, setCesionFirmada] = useState(null);
  const [errores, setErrores] = useState({
    versionFinal: "",
    cesionFirmada: "",
  });
  const [validando, setValidando] = useState({
    versionFinal: false,
    cesionFirmada: false,
  });
  const [enviando, setEnviando] = useState(false);
  const [descargandoFormato, setDescargandoFormato] = useState(false);
  const [aviso, setAviso] = useState(null);

  useEffect(() => {
    let activo = true;

    if (!esResponsable) {
      setCargandoEstado(false);
      setErrorEstado("");
      return () => {
        activo = false;
      };
    }

    setCargandoEstado(true);
    setErrorEstado("");
    obtenerEstadoEntregaFinal(token, idArticulo)
      .then((datos) => {
        if (activo) setEstado(datos);
      })
      .catch((error) => {
        if (activo) {
          setErrorEstado(
            error instanceof Error
              ? error.message
              : "No se pudo consultar la entrega final.",
          );
        }
      })
      .finally(() => {
        if (activo) setCargandoEstado(false);
      });

    return () => {
      activo = false;
    };
  }, [esResponsable, idArticulo, intento, token]);

  function reintentarConsulta() {
    setEstado(null);
    setCargandoEstado(true);
    setIntento((actual) => actual + 1);
  }

  async function seleccionarDocumento(campo, evento) {
    const elegido = evento.target.files?.[0];
    if (!elegido) return;

    const secuencia = ++secuenciasValidacion.current[campo];
    setAviso(null);
    setErrores((actuales) => ({ ...actuales, [campo]: "" }));
    setValidando((actuales) => ({ ...actuales, [campo]: true }));

    const error = await validarArchivoPdf(elegido);
    if (secuencia !== secuenciasValidacion.current[campo]) return;

    setValidando((actuales) => ({ ...actuales, [campo]: false }));
    if (error) {
      evento.target.value = "";
      setErrores((actuales) => ({ ...actuales, [campo]: error }));
      if (campo === "versionFinal") setVersionFinal(null);
      else setCesionFirmada(null);
      return;
    }

    if (campo === "versionFinal") setVersionFinal(elegido);
    else setCesionFirmada(elegido);
  }

  async function descargarFormato() {
    const ventana = window.open("", "_blank");
    setDescargandoFormato(true);
    setAviso(null);

    try {
      const { url } = await obtenerUrlFormatoTransferencia(
        token,
        idConferencia,
      );
      if (ventana) {
        ventana.opener = null;
        ventana.location.href = url;
      } else {
        window.location.href = url;
      }
    } catch (error) {
      if (ventana) ventana.close();
      setAviso({
        tipo: "error",
        mensaje:
          error instanceof Error
            ? error.message
            : "No fue posible descargar el formato oficial.",
      });
    } finally {
      setDescargandoFormato(false);
    }
  }

  async function enviarEntrega(evento) {
    evento.preventDefault();
    if (enviando || Object.values(validando).some(Boolean)) return;

    setAviso(null);
    const erroresValidacion = await validarDocumentosEntregaFinal({
      versionFinal,
      cesionFirmada,
    });
    setErrores(erroresValidacion);
    if (Object.values(erroresValidacion).some(Boolean)) return;

    if (!estado?.habilitado || !estado.plazo_entrega_final.abierto) {
      setAviso({
        tipo: "error",
        mensaje: !estado?.habilitado
          ? "El artículo no está habilitado para la entrega final."
          : mensajePlazoCerrado(estado.plazo_entrega_final),
      });
      return;
    }

    if (!estado.formato_transferencia_disponible) {
      setAviso({
        tipo: "error",
        mensaje:
          "El formato oficial aún no está disponible para esta conferencia.",
      });
      return;
    }

    setEnviando(true);
    try {
      const respuesta = await registrarEntregaFinal(
        token,
        idArticulo,
        versionFinal,
        cesionFirmada,
      );
      const entrega = respuesta.entrega;
      setEstado((actual) => ({
        ...actual,
        entregas: [
          entrega,
          ...(actual?.entregas ?? []).filter(
            (anterior) => anterior.id_entrega !== entrega.id_entrega,
          ),
        ],
      }));
      setAviso({
        tipo: "exito",
        mensaje:
          respuesta.mensaje ||
          `La entrega final ${entrega.numero_entrega} quedó registrada correctamente.`,
      });
      setVersionFinal(null);
      setCesionFirmada(null);
      setErrores({ versionFinal: "", cesionFirmada: "" });
      if (entradaVersionFinal.current) entradaVersionFinal.current.value = "";
      if (entradaCesionFirmada.current) entradaCesionFirmada.current.value = "";
    } catch (error) {
      if (error?.campos) {
        setErrores((actuales) => ({
          versionFinal: error.campos.versionFinal || actuales.versionFinal,
          cesionFirmada: error.campos.cesionFirmada || actuales.cesionFirmada,
        }));
      }

      let mensaje =
        error instanceof Error
          ? error.message
          : "No fue posible registrar la entrega final.";

      if (error?.sinConfirmacion) {
        try {
          const datosActualizados = await obtenerEstadoEntregaFinal(
            token,
            idArticulo,
          );
          setEstado(datosActualizados);
        } catch (errorConsulta) {
          mensaje += ` No se pudo actualizar el historial: ${errorConsulta.message}`;
        }
        setAviso({ tipo: "aviso", mensaje });
      } else {
        setAviso({ tipo: "error", mensaje });
      }
    } finally {
      setEnviando(false);
    }
  }

  const plazo = estado?.plazo_entrega_final;
  const formatoDisponible = estado?.formato_transferencia_disponible === true;
  let motivoDeshabilitado = "";

  if (!esResponsable) {
    motivoDeshabilitado =
      "Solo el autor responsable puede consultar o entregar estos documentos.";
  } else if (estado && !estado.habilitado) {
    motivoDeshabilitado =
      "El artículo aún no está habilitado para la entrega final.";
  } else if (plazo?.abierto === false) {
    motivoDeshabilitado = mensajePlazoCerrado(plazo);
  } else if (estado && !formatoDisponible) {
    motivoDeshabilitado =
      "No se puede entregar hasta que el formato oficial esté disponible.";
  }

  return (
    <section
      aria-labelledby="titulo-entrega-final"
      className="mt-6 overflow-hidden rounded-2xl bg-panel shadow-md"
    >
      <div className="h-1 w-full bg-gradient-to-r from-brand via-highlight to-brand" />
      <div className="px-5 py-6 sm:px-6">
        <h2
          id="titulo-entrega-final"
          className="text-lg font-bold text-fg sm:text-xl"
        >
          {soloLectura ? "Versión final aprobada" : "Entregar versión final"}
        </h2>

        {cargandoEstado ? (
          <p role="status" className="mt-4 text-sm text-muted">
            Consultando habilitación y plazo de entrega…
          </p>
        ) : !esResponsable ? (
          <p
            role="status"
            className="mt-4 rounded-xl border border-pending-line bg-pending px-4 py-3 text-sm text-pending-fg"
          >
            {motivoDeshabilitado}
          </p>
        ) : errorEstado ? (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900"
          >
            <p>{errorEstado}</p>
            <button
              type="button"
              onClick={reintentarConsulta}
              className="mt-3 rounded-full border border-red-300 px-4 py-2 text-xs font-semibold transition-colors hover:bg-red-100"
            >
              Reintentar consulta
            </button>
          </div>
        ) : estado ? (
          <>
            {soloLectura ? (
              <p
                role="status"
                className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
              >
                El artículo ya tiene aval para publicación. Aquí puedes
                consultar tus entregas finales.
              </p>
            ) : (
              <>
                <p className="mt-2 text-sm text-muted">
                  Adjunta los dos documentos requeridos antes de la fecha
                  límite.
                </p>
                {plazo?.fecha_fin && plazo.abierto && (
                  <p className="mt-2 text-xs text-muted">
                    Fecha límite: {formatearFecha(plazo.fecha_fin)}
                  </p>
                )}

                <FormularioEntregaVersionFinal
                  versionFinal={versionFinal}
                  cesionFirmada={cesionFirmada}
                  errorVersionFinal={errores.versionFinal}
                  errorCesionFirmada={errores.cesionFirmada}
                  validandoVersionFinal={validando.versionFinal}
                  validandoCesionFirmada={validando.cesionFirmada}
                  enviando={enviando}
                  deshabilitado={Boolean(motivoDeshabilitado)}
                  motivoDeshabilitado={motivoDeshabilitado}
                  formatoDisponible={formatoDisponible}
                  descargandoFormato={descargandoFormato}
                  alDescargarFormato={descargarFormato}
                  alSeleccionarVersionFinal={(evento) =>
                    seleccionarDocumento("versionFinal", evento)
                  }
                  alSeleccionarCesionFirmada={(evento) =>
                    seleccionarDocumento("cesionFirmada", evento)
                  }
                  alEnviar={enviarEntrega}
                  entradaVersionFinal={entradaVersionFinal}
                  entradaCesionFirmada={entradaCesionFirmada}
                />
                <AvisoEntrega aviso={aviso} alCerrar={() => setAviso(null)} />
              </>
            )}

            <HistorialEntregas entregas={estado.entregas} />
          </>
        ) : null}
      </div>
    </section>
  );
}
