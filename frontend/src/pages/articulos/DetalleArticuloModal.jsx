import { useEffect, useState } from "react";
import { infoEstado } from "../../articulos/estados";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import {
  obtenerArticulo,
  obtenerEvaluadoresAsignados,
} from "../../articulos/solicitudes";
import { consultarRevisionFinal } from "../../evaluaciones/solicitudes";
import { obtenerEstadoEntregaFinal } from "../../articulos/entregaFinal";
import {
  AGENDA_NO_PUBLICADA,
  ARTICULO_NO_DISPONIBLE,
  ESTADOS_NO_DISPONIBLE,
  ESTADOS_SIN_ACCESO,
  PROGRAMADA,
  TEXTOS_NO_PROGRAMADO,
  consultarProgramacionArticulo,
  estadoProgramacion,
  formatearFechaProgramacion,
  formatearHora,
} from "../../articulos/programacion";

// Roles que pueden consultar el detalle (y por tanto la programación) del artículo.
const ROLES_CON_PROGRAMACION = ["ADMIN", "COMITE", "AUTOR"];

const ESTADOS_CON_ENTREGA_FINAL = [
  "CON AVAL PARA PRESENTACIÓN",
  "CON AVAL PARA PUBLICACIÓN",
];

function formatearFecha(valor) {
  if (!valor) return "Sin fecha registrada";

  const fecha = new Date(valor.length === 10 ? `${valor}T00:00:00` : valor);

  return fecha.toLocaleDateString("es-CO", {
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

function formatearTamano(bytes) {
  if (!Number.isFinite(bytes)) return "Tamaño no disponible";
  if (bytes < 1024) return `${bytes} bytes`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;

  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function ListaAutores({ autores }) {
  if (!Array.isArray(autores) || autores.length === 0) {
    return <p className="text-sm text-muted">No hay autores registrados.</p>;
  }

  return (
    <div className="divide-y divide-line border-y border-line">
      {autores.map((autor, indice) => (
        <div
          key={`${autor.email ?? autor.nombre}-${indice}`}
          className="grid gap-1 px-4 py-4 sm:grid-cols-[1fr_auto]"
        >
          <div>
            <p className="font-semibold text-fg">{autor.nombre}</p>
            <p className="mt-1 text-sm text-muted">
              {autor.institucion || "Institución no registrada"}
            </p>
          </div>

          <p className="text-sm text-muted">{autor.email}</p>
        </div>
      ))}
    </div>
  );
}

function ListaVersiones({ versiones }) {
  if (!Array.isArray(versiones) || versiones.length === 0) {
    return (
      <p className="text-sm text-muted">
        No hay versiones registradas para este artículo.
      </p>
    );
  }

  return (
    <div className="divide-y divide-line border-y border-line">
      {versiones.map((version) => (
        <article
          key={version.id}
          className="grid gap-3 px-4 py-4 sm:grid-cols-[1fr_auto]"
        >
          <div>
            <p className="font-semibold text-fg">
              Versión {version.numero_version} · {version.tipo_version}
            </p>

            <p className="mt-1 text-sm text-muted">{version.nombre_archivo}</p>

            {version.observaciones && (
              <p className="mt-2 text-sm text-muted">{version.observaciones}</p>
            )}
          </div>

          <div className="text-sm text-muted sm:text-right">
            <p>{formatearTamano(version.tamano_bytes)}</p>
            <p className="mt-1">{formatearFecha(version.fecha_carga)}</p>
          </div>
        </article>
      ))}
    </div>
  );
}

function ResultadoEntregaFinal({
  articulo,
  idArticulo,
  token,
  rolActivo,
  correoUsuario,
}) {
  const [resultado, establecerResultado] = useState(null);

  const correoActual = correoUsuario?.trim().toLowerCase();
  const esAutor = (articulo.autores ?? []).some(
    (autor) =>
      typeof autor.email === "string" &&
      autor.email.trim().toLowerCase() === correoActual,
  );

  const autorizado =
    rolActivo === "COMITE" && Boolean(correoActual) && !esAutor;

  useEffect(() => {
    if (!autorizado) return undefined;

    let activo = true;

    consultarRevisionFinal(token, rolActivo, idArticulo)
      .then((respuesta) => {
        if (activo) {
          establecerResultado({
            idArticulo: Number(idArticulo),
            datos: respuesta,
            error: "",
          });
        }
      })
      .catch((errorConsulta) => {
        if (activo) {
          establecerResultado({
            idArticulo: Number(idArticulo),
            datos: null,
            error:
              errorConsulta instanceof Error
                ? errorConsulta.message
                : "No se pudo consultar la entrega final.",
          });
        }
      });

    return () => {
      activo = false;
    };
  }, [autorizado, idArticulo, rolActivo, token]);

  if (!autorizado) return null;

  const resultadoActual =
    resultado?.idArticulo === Number(idArticulo) ? resultado : null;
  const datosActuales = resultadoActual?.datos;
  const entrega = datosActuales?.ultima_entrega;
  const aval = datosActuales?.avales_finales?.[0];
  const esPublicacionAprobada = articulo.estado === "CON AVAL PARA PUBLICACIÓN";
  const error = resultadoActual?.error ?? "";
  const mostrandoCarga = !error && !datosActuales;

  return (
    <section className="mt-6 border border-line bg-panel p-5">
      <h3 className="font-display text-lg font-bold">
        Entrega y revisión de publicación
      </h3>

      {mostrandoCarga ? (
        <p role="status" className="mt-3 text-sm text-muted">
          Consultando documentos y resultado…
        </p>
      ) : error ? (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {error}
        </p>
      ) : (
        <>
          {esPublicacionAprobada && (
            <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-5 text-emerald-950">
              <h4 className="text-xl font-bold">
                Resultado de la revisión final
              </h4>

              {aval ? (
                <div className="mt-3 space-y-2.5 text-base">
                  <p>
                    <span className="font-semibold">Decisión:</span>{" "}
                    {aval.decision_aval === "FAVORABLE"
                      ? "Favorable"
                      : "No favorable"}
                  </p>

                  <div>
                    <p>
                      <span className="font-semibold">Revisor:</span>{" "}
                      {aval.revisor}
                    </p>
                    <p className="text-sm text-emerald-800/80">
                      {formatearFecha(aval.fecha_aval)}
                    </p>
                  </div>

                  <p className="whitespace-pre-wrap pt-1">
                    <span className="font-semibold">Comentarios:</span>{" "}
                    {aval.comentarios || "Sin comentarios."}
                  </p>
                </div>
              ) : (
                <p role="alert" className="mt-2 text-base">
                  No se encontró el resultado de la revisión final.
                </p>
              )}
            </div>
          )}

          {entrega ? (
            <>
              <p className="mt-4 text-sm text-muted">
                Entrega {entrega.numero_entrega} ·{" "}
                {formatearFecha(entrega.fecha_entrega)}
              </p>

              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <article className="border border-line p-4">
                  <h4 className="font-semibold">Versión final</h4>
                  <p className="mt-1 break-words text-sm text-muted">
                    {entrega.nombre_version_final || "Documento sin nombre"}
                  </p>
                  {entrega.url_version_final ? (
                    <a
                      href={entrega.url_version_final}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-3 inline-flex rounded-full bg-[#02111B] px-4 py-2 text-sm font-semibold text-white"
                    >
                      Abrir PDF
                    </a>
                  ) : (
                    <p role="alert" className="mt-2 text-sm text-red-700">
                      No se pudo obtener el enlace al PDF.
                    </p>
                  )}
                </article>

                <article className="border border-line p-4">
                  <h4 className="font-semibold">Cesión de derechos firmada</h4>
                  <p className="mt-1 break-words text-sm text-muted">
                    {entrega.nombre_cesion || "Documento sin nombre"}
                  </p>
                  {entrega.url_cesion_firmada ? (
                    <a
                      href={entrega.url_cesion_firmada}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-3 inline-flex rounded-full bg-[#02111B] px-4 py-2 text-sm font-semibold text-white"
                    >
                      Abrir PDF
                    </a>
                  ) : (
                    <p role="alert" className="mt-2 text-sm text-red-700">
                      No se pudo obtener el enlace al documento firmado.
                    </p>
                  )}
                </article>
              </div>
            </>
          ) : (
            <p className="mt-3 text-sm text-muted">
              Aún no hay una entrega final registrada.
            </p>
          )}
        </>
      )}
    </section>
  );
}

function EntregasFinalesAutor({ idArticulo, token }) {
  const [consulta, establecerConsulta] = useState(null);

  useEffect(() => {
    let activo = true;

    obtenerEstadoEntregaFinal(token, idArticulo)
      .then((respuesta) => {
        if (activo) {
          establecerConsulta({
            idArticulo: Number(idArticulo),
            respuesta,
            error: "",
          });
        }
      })
      .catch((errorConsulta) => {
        if (activo) {
          establecerConsulta({
            idArticulo: Number(idArticulo),
            respuesta: null,
            error:
              errorConsulta instanceof Error
                ? errorConsulta.message
                : "No se pudo consultar el historial de entregas finales.",
          });
        }
      });

    return () => {
      activo = false;
    };
  }, [idArticulo, token]);

  const consultaActual =
    consulta?.idArticulo === Number(idArticulo) ? consulta : null;
  const error = consultaActual?.error ?? "";
  const datos = consultaActual?.respuesta;
  const entregas = datos?.entregas ?? [];

  return (
    <section className="mt-6 border border-line bg-panel p-5">
      <h3 className="font-display text-lg font-bold">Mis entregas finales</h3>

      {!consultaActual ? (
        <p role="status" className="mt-3 text-sm text-muted">
          Consultando tus entregas…
        </p>
      ) : error ? (
        <p role="alert" className="mt-3 text-sm text-red-700">
          {error}
        </p>
      ) : entregas.length === 0 ? (
        <p className="mt-3 text-sm text-muted">
          Aún no has enviado una entrega final.
        </p>
      ) : (
        <div className="mt-3 divide-y divide-line border-y border-line">
          {entregas.map((entrega) => (
            <article key={entrega.id_entrega} className="py-4">
              <p className="font-semibold">
                Entrega {entrega.numero_entrega} ·{" "}
                {formatearFecha(entrega.fecha_entrega)}
              </p>

              <p className="mt-2 text-sm text-muted">
                Versión final: {entrega.nombre_version_final}
              </p>
              <p className="mt-1 text-sm text-muted">
                Cesión firmada: {entrega.nombre_cesion}
              </p>

              <p className="mt-1 text-xs text-muted">
                {formatearTamano(entrega.tamano_version_final)} ·{" "}
                {formatearTamano(entrega.tamano_cesion)}
              </p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

// SDGC-330 (HU-025): el artículo existe pero no tiene presentación para mostrar.
// Distingue "agenda aún no publicada" (aviso) de "sin presentación programada" (neutro).
function EstadoNoProgramado({ estado, mensaje }) {
  const textos = TEXTOS_NO_PROGRAMADO[estado];
  const agendaNoPublicada = estado === AGENDA_NO_PUBLICADA;

  return (
    <div
      role="status"
      data-testid="programacion-articulo-mensaje"
      data-estado={estado}
      className={`mt-5 rounded-lg border p-4 ${
        agendaNoPublicada
          ? "border-pending-line bg-pending text-pending-fg"
          : "border-line bg-page text-muted"
      }`}
    >
      <p
        className={`text-sm font-bold ${agendaNoPublicada ? "" : "text-fg"}`}
      >
        {textos.titulo}
      </p>
      <p className="mt-1 text-sm">{mensaje || textos.descripcion}</p>
      <p className="mt-2 text-xs">{textos.ayuda}</p>
    </div>
  );
}

// SDGC-326 (HU-025): muestra cuándo y dónde se presenta el artículo según la agenda publicada.
// Los permisos los decide el backend: si responde 403 la sección no se muestra, para no
// dar pistas de artículos a los que el usuario no tiene acceso. Con 404 (artículo
// deshabilitado) se informa que no hay programación.
function ProgramacionArticulo({ idArticulo, token, rolActivo }) {
  const [consulta, establecerConsulta] = useState(null);

  useEffect(() => {
    let activo = true;

    consultarProgramacionArticulo(token, idArticulo, rolActivo)
      .then((datos) => {
        if (activo) {
          establecerConsulta({
            idArticulo: Number(idArticulo),
            datos,
            error: "",
            sinAcceso: false,
            noDisponible: false,
          });
        }
      })
      .catch((errorConsulta) => {
        if (activo) {
          establecerConsulta({
            idArticulo: Number(idArticulo),
            datos: null,
            error:
              errorConsulta instanceof Error
                ? errorConsulta.message
                : "No fue posible consultar la programación del artículo.",
            sinAcceso: ESTADOS_SIN_ACCESO.includes(errorConsulta?.estadoHttp),
            noDisponible: ESTADOS_NO_DISPONIBLE.includes(errorConsulta?.estadoHttp),
          });
        }
      });

    return () => {
      activo = false;
    };
  }, [idArticulo, token, rolActivo]);

  const consultaActual =
    consulta?.idArticulo === Number(idArticulo) ? consulta : null;

  if (consultaActual?.sinAcceso) {
    return null;
  }

  const datos = consultaActual?.datos;
  const programacion = datos?.programacion;
  const estado = estadoProgramacion(datos);
  const estaProgramado = estado === PROGRAMADA;

  return (
    <section
      aria-labelledby="titulo-programacion-articulo"
      className="mt-8 rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-7"
    >
      <div>
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
          Información de presentación
        </p>

        <h3
          id="titulo-programacion-articulo"
          className="mt-1 font-display text-xl font-bold text-fg"
        >
          Programación en la agenda
        </h3>

        <p className="mt-2 text-sm text-muted">
          Consulta el día, horario y lugar asignados para la presentación de
          este artículo.
        </p>
      </div>

      {!consultaActual ? (
        <p
          role="status"
          className="mt-5 rounded-lg border border-line bg-page p-4 text-sm text-muted"
        >
          Consultando la programación del artículo…
        </p>
      ) : consultaActual.noDisponible ? (
        <EstadoNoProgramado estado={ARTICULO_NO_DISPONIBLE} />
      ) : consultaActual.error ? (
        <p
          role="alert"
          className="mt-5 rounded-lg border border-line bg-page p-4 text-sm text-red-700"
        >
          {consultaActual.error}
        </p>
      ) : estaProgramado ? (
        <dl
          data-testid="programacion-articulo"
          className="mt-5 grid gap-3 sm:grid-cols-2"
        >
          <div className="rounded-lg border border-line bg-page p-4">
            <dt className="text-xs font-bold uppercase tracking-wider text-muted">
              Día de presentación
            </dt>
            <dd className="mt-2 text-sm font-semibold text-fg">
              Día {programacion.dia?.orden ?? "-"}
              <span className="mt-1 block font-normal">
                {formatearFechaProgramacion(programacion.dia?.fecha)}
              </span>
            </dd>
          </div>

          <div className="rounded-lg border border-line bg-page p-4">
            <dt className="text-xs font-bold uppercase tracking-wider text-muted">
              Horario de presentación
            </dt>
            <dd className="mt-2 text-sm font-semibold tabular-nums text-fg">
              {formatearHora(programacion.hora_inicio)} –{" "}
              {formatearHora(programacion.hora_fin)}
            </dd>
          </div>

          <div className="rounded-lg border border-line bg-page p-4">
            <dt className="text-xs font-bold uppercase tracking-wider text-muted">
              Sala asignada
            </dt>
            <dd className="mt-2 text-sm font-semibold text-fg">
              {programacion.sala?.nombre || "Sala no disponible"}
            </dd>
          </div>

          <div className="rounded-lg border border-line bg-page p-4">
            <dt className="text-xs font-bold uppercase tracking-wider text-muted">
              Sesión
            </dt>
            <dd className="mt-2 text-sm font-semibold tabular-nums text-fg">
              {formatearHora(programacion.sesion?.hora_inicio)} –{" "}
              {formatearHora(programacion.sesion?.hora_fin)}
            </dd>
          </div>

          <div className="rounded-lg border border-line bg-page p-4 sm:col-span-2">
            <dt className="text-xs font-bold uppercase tracking-wider text-muted">
              Línea temática
            </dt>
            <dd className="mt-2 text-sm font-semibold text-fg">
              {programacion.linea_tematica?.nombre || "Línea no disponible"}
            </dd>
          </div>
        </dl>
      ) : (
        <EstadoNoProgramado estado={estado} mensaje={datos?.mensaje} />
      )}
    </section>
  );
}

function EstadoDetalle({
  cargando,
  error,
  articulo,
  evaluadoresAsignados,
  cargandoAsignados,
  errorAsignados,
  rolActivo,
  idArticulo,
  token,
  correoUsuario,
}) {
  if (cargando) {
    return (
      <div role="status" className="space-y-4">
        <span className="sr-only">Cargando detalle del artículo…</span>
        <div className="h-8 w-3/4 animate-pulse rounded bg-soft" />
        <div className="h-4 w-1/2 animate-pulse rounded bg-soft" />
        <div className="h-32 animate-pulse rounded bg-soft" />
      </div>
    );
  }

  if (error) {
    return (
      <div role="alert" className="py-10 text-center">
        <p className="text-sm font-semibold text-fg">
          No se pudo consultar el artículo
        </p>
        <p className="mt-2 text-sm text-muted">{error}</p>
      </div>
    );
  }

  if (!articulo) {
    return null;
  }

  const estado = infoEstado(articulo.estado);
  const esFlujoFinalComite =
    rolActivo === "COMITE" &&
    ESTADOS_CON_ENTREGA_FINAL.includes(articulo.estado);

  const correoActual = correoUsuario?.trim().toLowerCase();
  const autorResponsable = (articulo.autores ?? []).find(
    (autor) => autor.es_responsable,
  );
  const esFlujoFinalAutor =
    rolActivo === "AUTOR" &&
    ESTADOS_CON_ENTREGA_FINAL.includes(articulo.estado) &&
    Boolean(correoActual) &&
    autorResponsable?.email?.trim().toLowerCase() === correoActual;
  return (
    <>
      <div className="flex flex-col gap-4 border-b border-line pb-6 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest text-brand">
            {articulo.conferencia || "Conferencia científica"}
          </p>

          <h2
            id="titulo-detalle-articulo"
            className="mt-2 text-2xl font-bold tracking-tight text-fg"
          >
            {articulo.titulo}
          </h2>
        </div>

        <span
          className={`inline-flex w-fit items-center border-y border-r border-l-6 px-3 py-1 text-xs font-bold uppercase tracking-wider ${estado.clases}`}
        >
          {estado.etiqueta}
        </span>
      </div>

      {esFlujoFinalComite ? (
        <ResultadoEntregaFinal
          articulo={articulo}
          idArticulo={idArticulo}
          token={token}
          rolActivo={rolActivo}
          correoUsuario={correoUsuario}
        />
      ) : esFlujoFinalAutor ? (
        <EntregasFinalesAutor idArticulo={idArticulo} token={token} />
      ) : null}

      <div className="mt-6 grid gap-6 sm:grid-cols-2">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-muted">
            Línea temática
          </p>
          <p className="mt-2 text-sm font-semibold text-fg">
            {articulo.linea || "Sin línea temática registrada"}
          </p>
        </div>

        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-muted">
            Fecha de postulación
          </p>
          <p className="mt-2 text-sm font-semibold text-fg">
            {formatearFecha(articulo.fecha)}
          </p>
        </div>
      </div>

      <section className="mt-8">
        <h3 className="text-lg font-bold text-fg">Resumen</h3>
        <p className="mt-3 whitespace-pre-line text-sm leading-7 text-muted">
          {articulo.resumen || "No hay resumen registrado."}
        </p>
      </section>

      <section className="mt-8">
        <h3 className="text-lg font-bold text-fg">Palabras clave</h3>
        <p className="mt-3 text-sm text-muted">
          {articulo.palabras_clave || "No hay palabras clave registradas."}
        </p>
      </section>

      <section className="mt-8">
        <h3 className="text-lg font-bold text-fg">Autores</h3>
        <div className="mt-3">
          <ListaAutores autores={articulo.autores} />
        </div>
      </section>

      {["ADMIN", "COMITE"].includes(rolActivo) && (
        <section className="mt-8">
          <h3 className="text-lg font-bold text-fg">Evaluadores asignados</h3>

          {cargandoAsignados ? (
            <p className="mt-3 text-sm text-muted">
              Cargando evaluadores asignados…
            </p>
          ) : errorAsignados ? (
            <p role="alert" className="mt-3 text-sm text-red-800">
              {errorAsignados}
            </p>
          ) : evaluadoresAsignados.length === 0 ? (
            <p className="mt-3 text-sm text-muted">
              Este artículo todavía no tiene evaluadores asignados.
            </p>
          ) : (
            <div className="mt-3 divide-y divide-line border-y border-line">
              {evaluadoresAsignados.map((evaluador) => (
                <article
                  key={evaluador.id_asignacion ?? evaluador.id}
                  className="px-4 py-4"
                >
                  <p className="font-semibold text-fg">
                    {evaluador.nombre || "Evaluador"}
                  </p>

                  {evaluador.correo && (
                    <p className="mt-1 text-sm text-muted">
                      {evaluador.correo}
                    </p>
                  )}

                  {evaluador.fecha_asignacion && (
                    <p className="mt-1 text-xs text-muted">
                      Asignado el: {formatearFecha(evaluador.fecha_asignacion)}
                    </p>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {ROLES_CON_PROGRAMACION.includes(rolActivo) && (
        <ProgramacionArticulo
          idArticulo={idArticulo}
          token={token}
          rolActivo={rolActivo}
        />
      )}

      <section className="mt-8">
        <h3 className="text-lg font-bold text-fg">Versiones y documentos</h3>
        <div className="mt-3">
          <ListaVersiones versiones={articulo.versiones} />
        </div>
      </section>

      {!esFlujoFinalComite && !esFlujoFinalAutor && (
        <section className="mt-8 border-t border-line pt-6">
          <h3 className="text-lg font-bold text-fg">Cesión de derechos</h3>

          <p className="mt-2 text-sm text-muted">
            {articulo.cesion?.cargada
              ? `Documento cargado el ${formatearFecha(articulo.cesion.fecha)}.`
              : "No hay documento de cesión cargado."}
          </p>
        </section>
      )}

      {Array.isArray(articulo.evaluaciones) && (
        <section className="mt-8 border-t border-line pt-6">
          <h3 className="text-lg font-bold text-fg">Evaluaciones</h3>

          <p className="mt-2 text-sm text-muted">
            Las evaluaciones se mostrarán según los permisos del usuario.
          </p>
        </section>
      )}
    </>
  );
}

export function DetalleArticuloModal({ idArticulo, alCerrar }) {
  const { sesion } = useAutenticacion();
  const [articulo, establecerArticulo] = useState(null);
  const [cargando, establecerCargando] = useState(Boolean(idArticulo));
  const [error, establecerError] = useState("");
  const [evaluadoresAsignados, establecerEvaluadoresAsignados] = useState([]);
  const [cargandoAsignados, establecerCargandoAsignados] = useState(false);
  const [errorAsignados, establecerErrorAsignados] = useState("");

  useEffect(() => {
    if (!idArticulo) {
      return undefined;
    }

    let activo = true;

    obtenerArticulo(sesion?.tokenAcceso, idArticulo)
      .then((datos) => {
        if (activo) {
          establecerArticulo(datos);
        }
      })
      .catch((errorSolicitud) => {
        if (activo) {
          establecerError(
            errorSolicitud instanceof Error
              ? errorSolicitud.message
              : "No se pudo consultar el artículo.",
          );
        }
      })
      .finally(() => {
        if (activo) {
          establecerCargando(false);
        }
      });

    return () => {
      activo = false;
    };
  }, [idArticulo, sesion?.tokenAcceso]);

  useEffect(() => {
    if (!idArticulo) return undefined;

    const puedeConsultar = ["ADMIN", "COMITE"].includes(sesion?.rolActivo);

    if (!puedeConsultar) return undefined;

    let activo = true;

    obtenerEvaluadoresAsignados(sesion?.tokenAcceso, idArticulo)
      .then((datos) => {
        if (activo) {
          establecerEvaluadoresAsignados(datos.evaluadores);
        }
      })
      .catch((errorSolicitud) => {
        if (activo) {
          establecerErrorAsignados(
            errorSolicitud instanceof Error
              ? errorSolicitud.message
              : "No fue posible consultar los evaluadores.",
          );
        }
      })
      .finally(() => {
        if (activo) {
          establecerCargandoAsignados(false);
        }
      });

    return () => {
      activo = false;
    };
  }, [idArticulo, sesion?.tokenAcceso, sesion?.rolActivo]);

  if (!idArticulo) return null;

  return (
    <div
      className="modal modal-open"
      role="dialog"
      aria-modal="true"
      aria-labelledby="titulo-detalle-articulo"
      onMouseDown={(evento) => {
        if (evento.target === evento.currentTarget) {
          alCerrar();
        }
      }}
    >
      <div className="modal-box max-w-4xl rounded-none border border-line bg-panel p-0 shadow-2xl">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-panel px-5 py-4">
          <p className="text-sm font-bold text-fg">Detalle del artículo</p>

          <button
            type="button"
            onClick={alCerrar}
            aria-label="Cerrar detalle del artículo"
            className="btn btn-sm btn-circle btn-ghost text-lg text-fg hover:bg-soft"
          >
            ×
          </button>
        </div>

        <div className="max-h-[78vh] overflow-y-auto px-5 py-6 sm:px-8">
          <EstadoDetalle
            cargando={cargando}
            error={error}
            articulo={articulo}
            evaluadoresAsignados={evaluadoresAsignados}
            cargandoAsignados={cargandoAsignados}
            errorAsignados={errorAsignados}
            rolActivo={sesion?.rolActivo}
            idArticulo={idArticulo}
            token={sesion?.tokenAcceso}
            correoUsuario={sesion?.usuario?.correo}
          />
        </div>
      </div>
    </div>
  );
}
