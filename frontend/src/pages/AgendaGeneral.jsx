import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  listarConferenciasAgendaGeneral,
  consultarAgendaGeneralPublicada,
} from "../agenda/solicitudesConsultaAgenda";
import { TARJETA_CLARA, ETIQUETA_CAMPO, CAMPO_TEXTO } from "../agenda/estilos";
import { useAutenticacion } from "../autenticacion/useAutenticacion";
import { rutaInicial } from "../autenticacion/roles";
import { Marca } from "../components/Marca";
import { organizarAgendaPorDiasYSesiones } from "../agenda/organizarAgendaPublicada";
import { AgendaPublicadaDiasSesiones } from "../components/agenda/AgendaPublicadaDiasSesiones";

export function AgendaGeneral() {
  const { sesion } = useAutenticacion();
  const [conferencias, establecerConferencias] = useState([]);
  const [conferenciasCargadas, establecerConferenciasCargadas] =
    useState(false);
  const [idConferencia, establecerIdConferencia] = useState("");
  const [agenda, establecerAgenda] = useState(null);
  const [idAgendaCargada, establecerIdAgendaCargada] = useState("");
  const [error, establecerError] = useState("");

  const token = sesion?.tokenAcceso ?? "";
  const rutaRetorno = sesion ? rutaInicial(sesion) : "/login";
  const textoRetorno = sesion ? "Volver al panel" : "Iniciar sesión";

  useEffect(() => {
    let activo = true;

    listarConferenciasAgendaGeneral(token)
      .then((lista) => {
        if (!activo) return;
        establecerConferencias(lista);
        if (lista.length > 0) {
          const primeraId = String(lista[0].id_conferencia ?? "");
          establecerIdConferencia((actual) => actual || primeraId);
        }
      })
      .catch((err) => {
        if (!activo) return;
        establecerError(
          err?.message || "No fue posible cargar las conferencias.",
        );
      })
      .finally(() => {
        if (activo) establecerConferenciasCargadas(true);
      });

    return () => {
      activo = false;
    };
  }, [token]);

  useEffect(() => {
    if (!idConferencia) return undefined;

    let activo = true;

    consultarAgendaGeneralPublicada({ token, idConferencia })
      .then((agendaPublicada) => {
        if (!activo) return;
        establecerAgenda(agendaPublicada);
      })
      .catch((err) => {
        if (!activo) return;
        establecerError(
          err?.message ||
            "No fue posible consultar la agenda general publicada.",
        );
        establecerAgenda(null);
      })
      .finally(() => {
        if (activo) establecerIdAgendaCargada(idConferencia);
      });

    return () => {
      activo = false;
    };
  }, [idConferencia, token]);

  const conferenciaActual = useMemo(
    () =>
      conferencias.find(
        (conf) => String(conf.id_conferencia) === String(idConferencia),
      ) ?? null,
    [conferencias, idConferencia],
  );

  const cargandoConferencias = !conferenciasCargadas;
  const cargandoAgenda =
    Boolean(idConferencia) && idAgendaCargada !== String(idConferencia);
  const cargando = cargandoConferencias || cargandoAgenda;
  const agendaVisible = idConferencia ? agenda : null;
  const diasOrganizados = useMemo(
    () => organizarAgendaPorDiasYSesiones(agendaVisible),
    [agendaVisible],
  );

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Link to={rutaRetorno} aria-label="Ir al inicio">
            <Marca compacta />
          </Link>

          <div className="flex items-center gap-4 text-sm">
            {sesion?.usuario?.nombre && (
              <span className="hidden text-muted sm:inline">
                {sesion.usuario.nombre}
              </span>
            )}
            <Link
              to={rutaRetorno}
              className="rounded-full border border-line px-4 py-2 font-semibold transition hover:border-highlight hover:bg-[#E6E49F]/35 hover:text-[#02111B]"
            >
              {textoRetorno}
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-highlight">
              Programación académica oficial
            </p>
            <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-brand sm:text-5xl">
              Agenda general del evento
            </h1>
            <p className="mt-3 max-w-3xl leading-relaxed text-muted">
              Consulta las presentaciones programadas, días, franjas horarias,
              salas y líneas temáticas de la agenda oficialmente publicada.
            </p>
          </div>

          {agendaVisible && (
            <span className="inline-flex items-center gap-2 rounded-full border border-emerald-300 bg-emerald-50 px-4 py-1.5 text-xs font-bold uppercase tracking-wider text-emerald-900">
              <span className="h-2 w-2 rounded-full bg-emerald-600" />
              Agenda publicada vigente
            </span>
          )}
        </div>

        {conferencias.length > 0 && (
          <section
            aria-label="Selección de conferencia"
            className={`mt-8 ${TARJETA_CLARA}`}
          >
            <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-4">
              <label
                htmlFor="selector-conferencia-agenda-general"
                className={`shrink-0 ${ETIQUETA_CAMPO}`}
              >
                Conferencia
              </label>
              <select
                id="selector-conferencia-agenda-general"
                value={idConferencia}
                onChange={(evento) => {
                  establecerError("");
                  establecerIdConferencia(evento.target.value);
                }}
                disabled={cargando}
                className={`select select-bordered flex-1 sm:max-w-2xl ${CAMPO_TEXTO}`}
              >
                {conferencias.map((conf) => {
                  const valor = String(conf.id_conferencia);
                  return (
                    <option key={valor} value={valor}>
                      {conf.nombre}
                    </option>
                  );
                })}
              </select>
            </div>
          </section>
        )}

        {cargando ? (
          <section
            role="status"
            aria-live="polite"
            className={`mt-8 text-center ${TARJETA_CLARA}`}
          >
            <span className="loading loading-spinner loading-lg text-highlight" />
            <p className="mt-4 text-sm font-semibold text-muted">
              Consultando la programación publicada…
            </p>
          </section>
        ) : error ? (
          <section
            role="alert"
            className="mt-8 rounded-2xl border border-red-200 bg-red-50 p-6 text-red-950"
          >
            <h2 className="font-display text-lg font-bold">
              No se pudo cargar la agenda
            </h2>
            <p className="mt-2 text-sm leading-relaxed">{error}</p>
          </section>
        ) : !agendaVisible ? (
          <section
            role="status"
            aria-live="polite"
            className={`mt-8 sm:p-10 ${TARJETA_CLARA}`}
          >
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
              Programación en preparación
            </p>
            <h2 className="mt-2 font-display text-2xl font-bold text-fg">
              Aún no hay una agenda publicada para esta conferencia
            </h2>
            <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted">
              {conferenciaActual
                ? `La conferencia «${conferenciaActual.nombre}» todavía no cuenta con una agenda oficial publicada por el comité científico.`
                : "Cuando el comité científico apruebe y publique la programación oficial del evento, podrás consultar aquí los días, sesiones, horarios, salas y presentaciones."}
            </p>
          </section>
        ) : (
          <section
            aria-label="Contenido de la agenda publicada"
            className="mt-8"
          >
            <AgendaPublicadaDiasSesiones dias={diasOrganizados} />
          </section>
        )}
      </main>
    </div>
  );
}
