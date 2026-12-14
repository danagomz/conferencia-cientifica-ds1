import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useAutenticacion } from "../autenticacion/useAutenticacion";
import { Marca } from "../components/Marca";
import {
  generarPropuestaAgenda,
  obtenerConferenciasConfigurables,
  consultarAgenda,
  publicarAgenda,
} from "../autenticacion/solicitudes";
import { VistaAgendaPropuesta } from "../components/VistaAgendaPropuesta";

const FECHAS_INICIALES = [
  { id: 1, fecha: "2027-05-10" },
  { id: 2, fecha: "2027-05-11" },
];

const SALAS_INICIALES = [
  { id: 3, nombre: "Auditorio principal" },
  { id: 4, nombre: "Sala de conferencias 2" },
];

const DESCANSOS_INICIALES = [{ id: 5, hora: "10:30", duracion: "20" }];

const CAMPO =
  "input input-bordered mt-2 min-h-11 w-full rounded-md border border-[#A8B4BA] bg-panel px-3 text-fg outline-none transition-colors hover:border-[#788C96] focus:border-highlight focus:ring-2 focus:ring-highlight/20";
const ETIQUETA = "text-sm font-semibold text-fg";
const BOTON_SECUNDARIO =
  "inline-flex min-h-9 items-center justify-center rounded-full border border-line bg-panel px-4 py-2 text-xs font-semibold text-fg transition-colors hover:border-brand hover:bg-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight";

function actualizarElemento(setter, id, campo, valor) {
  setter((actuales) =>
    actuales.map((elemento) =>
      elemento.id === id ? { ...elemento, [campo]: valor } : elemento,
    ),
  );
}

function CampoTexto({ id, etiqueta, valor, tipo = "text", alCambiar, ayuda }) {
  return (
    <div>
      <label htmlFor={id} className={ETIQUETA}>
        {etiqueta}
      </label>
      <input
        id={id}
        type={tipo}
        value={valor}
        onChange={alCambiar}
        className={CAMPO}
      />
      {ayuda && <p className="mt-1 text-xs text-muted">{ayuda}</p>}
    </div>
  );
}

function VistaPropuesta({ propuesta, publicada }) {
  return (
    <section
      aria-labelledby="titulo-propuesta"
      className="mt-8 rounded-2xl border border-highlight/50 bg-panel p-5 shadow-sm sm:p-7"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
            Propuesta generada
          </p>
          <h2
            id="titulo-propuesta"
            className="mt-1 font-display text-2xl font-bold text-fg"
          >
            Revisión de artículos programados
          </h2>
          <p className="mt-2 text-sm leading-relaxed text-muted">
            {propuesta.mensaje}
          </p>
        </div>

        <span
          className={`inline-flex w-fit shrink-0 rounded-full border px-3 py-1.5 text-xs font-bold ${
            publicada
              ? "border-brand bg-brand text-brand-fg"
              : "border-pending-line bg-pending text-pending-fg"
          }`}
        >
          {publicada ? "Agenda publicada" : "Propuesta · No publicada"}
        </span>
      </div>

      <dl className="mt-5 grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg bg-soft/40 p-3">
          <dt className="text-xs text-muted">Artículos disponibles</dt>
          <dd className="mt-1 text-lg font-bold">
            {propuesta.total_articulos_disponibles}
          </dd>
        </div>
        <div className="rounded-lg bg-soft/40 p-3">
          <dt className="text-xs text-muted">Asignados</dt>
          <dd className="mt-1 text-lg font-bold">
            {propuesta.total_asignados}
          </dd>
        </div>
        <div className="rounded-lg bg-soft/40 p-3">
          <dt className="text-xs text-muted">Pendientes</dt>
          <dd className="mt-1 text-lg font-bold">
            {propuesta.total_pendientes}
          </dd>
        </div>
      </dl>

      <div className="mt-6 grid gap-5 md:grid-cols-2">
        <section aria-labelledby="titulo-asignados">
          <h3 id="titulo-asignados" className="font-bold">
            Artículos asignados
          </h3>

          {propuesta.articulos_asignados.length === 0 ? (
            <p className="mt-2 text-sm text-muted">
              No hay artículos asignados en esta propuesta.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {propuesta.articulos_asignados.map((articulo) => (
                <li
                  key={articulo.id}
                  className="rounded-lg border border-line bg-page p-3 text-sm"
                >
                  {articulo.titulo}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="titulo-pendientes">
          <h3 id="titulo-pendientes" className="font-bold">
            Artículos pendientes
          </h3>

          {propuesta.articulos_pendientes.length === 0 ? (
            <p className="mt-2 text-sm text-muted">
              No hay artículos pendientes.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {propuesta.articulos_pendientes.map((articulo) => (
                <li
                  key={articulo.id}
                  className="rounded-lg border border-line bg-page p-3 text-sm"
                >
                  <span className="font-semibold">{articulo.titulo}</span>
                  <span className="mt-1 block text-xs text-muted">
                    {articulo.motivo}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </section>
  );
}

export function AgendaEvento() {
  const { sesion } = useAutenticacion();
  const [conferencias, setConferencias] = useState([]);
  const [idConferencia, setIdConferencia] = useState("");
  const [cargandoConferencias, setCargandoConferencias] = useState(true);
  const [errorConferencias, setErrorConferencias] = useState("");
  const [errorGeneracion, setErrorGeneracion] = useState("");
  const [errorPublicacion, setErrorPublicacion] = useState("");
  const [mensajePublicacion, setMensajePublicacion] = useState("");
  const [propuesta, setPropuesta] = useState(null);
  const siguienteId = useRef(6);

  const [dias, setDias] = useState(FECHAS_INICIALES);
  const [salas, setSalas] = useState(SALAS_INICIALES);
  const [descansos, setDescansos] = useState(DESCANSOS_INICIALES);
  const [horaInicio, setHoraInicio] = useState("08:30");
  const [horaFin, setHoraFin] = useState("17:30");
  const [apoyoInteligente, setApoyoInteligente] = useState(false);
  const [guardadoLocal, setGuardadoLocal] = useState(false);
  const [generando, setGenerando] = useState(false);
  const [publicando, setPublicando] = useState(false);

  const [versionAgenda, setVersionAgenda] = useState(0);
  const [resultadoAgenda, setResultadoAgenda] = useState(null);
  const claveAgenda = idConferencia ? `${idConferencia}:${versionAgenda}` : "";

  useEffect(() => {
    if (!claveAgenda) return;
    let vigente = true;
    consultarAgenda(idConferencia, sesion.tokenAcceso)
      .then(
        (datos) =>
          vigente &&
          setResultadoAgenda({ clave: claveAgenda, datos, error: "" }),
      )
      .catch(
        (error) =>
          vigente &&
          setResultadoAgenda({
            clave: claveAgenda,
            datos: null,
            error: error.message,
          }),
      );
    return () => {
      vigente = false;
    };
  }, [claveAgenda, idConferencia, sesion.tokenAcceso]);

  const agendaActual =
    resultadoAgenda?.clave === claveAgenda ? resultadoAgenda : null;
  const cargandoAgenda = Boolean(claveAgenda) && !agendaActual;
  const agendaPublicada = agendaActual?.datos?.agenda_publicada ?? false;

  useEffect(() => {
    let vigente = true;

    obtenerConferenciasConfigurables(sesion.tokenAcceso)
      .then((datos) => {
        if (!vigente) return;

        setConferencias(datos);
        setIdConferencia(String(datos[0]?.id_conferencia ?? ""));
      })
      .catch((error) => {
        if (vigente) setErrorConferencias(error.message);
      })
      .finally(() => {
        if (vigente) setCargandoConferencias(false);
      });

    return () => {
      vigente = false;
    };
  }, [sesion.tokenAcceso]);

  function nuevoId() {
    const id = siguienteId.current;
    siguienteId.current += 1;
    return id;
  }

  function guardarBorrador(evento) {
    evento.preventDefault();
    setGuardadoLocal(true);
  }

  async function generarPropuesta() {
    if (generando || !idConferencia) return;

    setGenerando(true);
    setErrorGeneracion("");
    setErrorPublicacion("");
    setMensajePublicacion("");
    setPropuesta(null);
    setGuardadoLocal(false);

    try {
      const resultado = await generarPropuestaAgenda(
        idConferencia,
        sesion.tokenAcceso,
      );

      if (
        !Array.isArray(resultado.articulos_asignados) ||
        !Array.isArray(resultado.articulos_pendientes)
      ) {
        throw new Error(
          "El servidor no devolvió el detalle esperado de la propuesta.",
        );
      }

      setPropuesta(resultado);
      setVersionAgenda((v) => v + 1);
    } catch (error) {
      setErrorGeneracion(error.message);
    } finally {
      setGenerando(false);
    }
  }

  async function aprobarYPublicarAgenda() {
    if (
      publicando ||
      generando ||
      !idConferencia ||
      !agendaActual?.datos?.lista_para_publicar
    ) {
      return;
    }

    const confirmar = window.confirm(
      "¿Confirmas aprobar y publicar esta agenda? Después no podrás generar otra propuesta para esta conferencia.",
    );
    if (!confirmar) return;

    setPublicando(true);
    setErrorPublicacion("");
    setMensajePublicacion("");

    try {
      const resultado = await publicarAgenda(idConferencia, sesion.tokenAcceso);
      setMensajePublicacion(
        resultado.mensaje || "La agenda se aprobó y publicó correctamente.",
      );
      setVersionAgenda((v) => v + 1);
    } catch (error) {
      setErrorPublicacion(error.message);
    } finally {
      setPublicando(false);
    }
  }

  const rutaPanel = sesion.rolActivo === "ADMIN" ? "/admin" : "/comite";

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Marca compacta />
          <div className="flex items-center gap-4 text-sm">
            <span className="hidden text-muted sm:inline">
              {sesion.usuario.nombre}
            </span>
            {sesion.rolActivo === "COMITE" && (
              <Link
                to="/gestion/agenda/editar"
                className="rounded-full border border-line px-4 py-2 font-semibold transition hover:bg-soft"
              >
                Editar agenda
              </Link>
            )}
            <Link
              to={rutaPanel}
              className="rounded-full border border-line px-4 py-2 font-semibold transition hover:bg-soft"
            >
              Volver al panel
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 sm:py-12">
        <p className="text-xs font-bold uppercase tracking-[0.18em] text-highlight">
          Gestión del evento
        </p>
        <h1 className="mt-2 font-display text-3xl font-extrabold tracking-tight sm:text-5xl">
          Configuración y generación de agenda
        </h1>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted">
          Selecciona una conferencia y pulsa “Generar propuesta de agenda”. Se
          usarán los horarios y artículos que ya están configurados para esa
          conferencia. Después podrás revisar la propuesta; no se publicará
          automáticamente.
        </p>
        <div
          role="status"
          className="mt-6 rounded-xl border border-pending-line bg-pending px-4 py-3 text-sm text-pending-fg"
        >
          Si ya hay una propuesta sin publicar, al generar otra se reemplazará.
        </div>
        <form onSubmit={guardarBorrador} className="mt-8">
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(18rem,0.65fr)]">
            <section className="rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-7">
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
                  Parámetros del evento
                </p>
                <h2 className="mt-1 font-display text-2xl font-bold">
                  Configura la agenda
                </h2>
              </div>

              <div className="mt-6">
                <label htmlFor="conferencia-agenda" className={ETIQUETA}>
                  Conferencia
                </label>

                <select
                  id="conferencia-agenda"
                  value={idConferencia}
                  onChange={(evento) => {
                    setIdConferencia(evento.target.value);
                    setPropuesta(null);
                    setErrorGeneracion("");
                    setErrorPublicacion("");
                    setMensajePublicacion("");
                  }}
                  disabled={cargandoConferencias || conferencias.length === 0}
                  className={CAMPO}
                >
                  <option value="">
                    {cargandoConferencias
                      ? "Cargando conferencias…"
                      : "Selecciona una conferencia"}
                  </option>

                  {conferencias.map((conferencia) => (
                    <option
                      key={conferencia.id_conferencia}
                      value={String(conferencia.id_conferencia)}
                    >
                      {conferencia.nombre} · {conferencia.edicion}
                    </option>
                  ))}
                </select>

                {errorConferencias && (
                  <p role="alert" className="mt-2 text-sm text-red-700">
                    {errorConferencias}
                  </p>
                )}

                {!cargandoConferencias &&
                  !errorConferencias &&
                  conferencias.length === 0 && (
                    <p className="mt-2 text-sm text-muted">
                      No hay conferencias activas disponibles.
                    </p>
                  )}
              </div>

              <section
                aria-labelledby="titulo-dias"
                className="mt-7 rounded-xl border border-line bg-page p-4 sm:p-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 id="titulo-dias" className="font-bold">
                      Días del evento
                    </h3>
                    <p className="mt-1 text-xs text-muted">
                      Añade las fechas que deseas contemplar en la propuesta.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setDias((actuales) => [
                        ...actuales,
                        { id: nuevoId(), fecha: "" },
                      ]);
                      setGuardadoLocal(false);
                    }}
                    className={BOTON_SECUNDARIO}
                  >
                    + Añadir día
                  </button>
                </div>
                <div className="mt-4 grid gap-3 sm:grid-cols-2">
                  {dias.map((dia, indice) => (
                    <div
                      key={dia.id}
                      className="rounded-lg border border-line bg-panel p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <label
                          htmlFor={`dia-evento-${dia.id}`}
                          className="text-xs font-semibold text-fg"
                        >
                          Día {indice + 1}
                        </label>
                        <button
                          type="button"
                          onClick={() => {
                            setDias((actuales) =>
                              actuales.filter((item) => item.id !== dia.id),
                            );
                            setGuardadoLocal(false);
                          }}
                          aria-label={`Quitar día ${indice + 1}`}
                          className="rounded-full px-2 py-1 text-xs font-semibold text-muted transition hover:bg-soft hover:text-fg"
                        >
                          Quitar
                        </button>
                      </div>
                      <input
                        id={`dia-evento-${dia.id}`}
                        type="date"
                        value={dia.fecha}
                        onChange={(evento) => {
                          actualizarElemento(
                            setDias,
                            dia.id,
                            "fecha",
                            evento.target.value,
                          );
                          setGuardadoLocal(false);
                        }}
                        className={CAMPO}
                      />
                    </div>
                  ))}
                </div>
              </section>

              <section
                aria-labelledby="titulo-horario"
                className="mt-5 rounded-xl border border-line bg-page p-4 sm:p-5"
              >
                <div>
                  <h3 id="titulo-horario" className="font-bold">
                    Horario general
                  </h3>
                  <p className="mt-1 text-xs text-muted">
                    Rango de referencia para cada día del evento.
                  </p>
                </div>
                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                  <CampoTexto
                    id="hora-inicio-agenda"
                    etiqueta="Hora de inicio"
                    tipo="time"
                    valor={horaInicio}
                    alCambiar={(evento) => {
                      setHoraInicio(evento.target.value);
                      setGuardadoLocal(false);
                    }}
                  />
                  <CampoTexto
                    id="hora-fin-agenda"
                    etiqueta="Hora de cierre"
                    tipo="time"
                    valor={horaFin}
                    alCambiar={(evento) => {
                      setHoraFin(evento.target.value);
                      setGuardadoLocal(false);
                    }}
                  />
                </div>
              </section>

              <section
                aria-labelledby="titulo-salas"
                className="mt-5 rounded-xl border border-line bg-page p-4 sm:p-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 id="titulo-salas" className="font-bold">
                      Salas o espacios
                    </h3>
                    <p className="mt-1 text-xs text-muted">
                      Los espacios permiten mostrar sesiones simultáneas.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setSalas((actuales) => [
                        ...actuales,
                        { id: nuevoId(), nombre: "" },
                      ]);
                      setGuardadoLocal(false);
                    }}
                    className={BOTON_SECUNDARIO}
                  >
                    + Añadir sala
                  </button>
                </div>
                <div className="mt-4 space-y-3">
                  {salas.map((sala, indice) => (
                    <div
                      key={sala.id}
                      className="flex items-end gap-3 rounded-lg border border-line bg-panel p-3"
                    >
                      <div className="min-w-0 flex-1">
                        <CampoTexto
                          id={`sala-agenda-${sala.id}`}
                          etiqueta={`Sala ${indice + 1}`}
                          valor={sala.nombre}
                          alCambiar={(evento) => {
                            actualizarElemento(
                              setSalas,
                              sala.id,
                              "nombre",
                              evento.target.value,
                            );
                            setGuardadoLocal(false);
                          }}
                        />
                      </div>
                      <button
                        type="button"
                        onClick={() => {
                          setSalas((actuales) =>
                            actuales.filter((item) => item.id !== sala.id),
                          );
                          setGuardadoLocal(false);
                        }}
                        aria-label={`Quitar sala ${indice + 1}`}
                        className="mb-1 rounded-full px-3 py-2 text-xs font-semibold text-muted transition hover:bg-soft hover:text-fg"
                      >
                        Quitar
                      </button>
                    </div>
                  ))}
                </div>
              </section>

              <section
                aria-labelledby="titulo-descansos"
                className="mt-5 rounded-xl border border-line bg-page p-4 sm:p-5"
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 id="titulo-descansos" className="font-bold">
                      Descansos
                    </h3>
                    <p className="mt-1 text-xs text-muted">
                      Define bloques de pausa como referencia para la propuesta.
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setDescansos((actuales) => [
                        ...actuales,
                        { id: nuevoId(), hora: "", duracion: "" },
                      ]);
                      setGuardadoLocal(false);
                    }}
                    className={BOTON_SECUNDARIO}
                  >
                    + Añadir descanso
                  </button>
                </div>
                <div className="mt-4 space-y-3">
                  {descansos.map((descanso, indice) => (
                    <div
                      key={descanso.id}
                      className="grid items-end gap-3 rounded-lg border border-line bg-panel p-3 sm:grid-cols-[1fr_1fr_auto]"
                    >
                      <CampoTexto
                        id={`descanso-hora-${descanso.id}`}
                        etiqueta={`Hora ${indice + 1}`}
                        tipo="time"
                        valor={descanso.hora}
                        alCambiar={(evento) => {
                          actualizarElemento(
                            setDescansos,
                            descanso.id,
                            "hora",
                            evento.target.value,
                          );
                          setGuardadoLocal(false);
                        }}
                      />
                      <CampoTexto
                        id={`descanso-duracion-${descanso.id}`}
                        etiqueta="Duración (minutos)"
                        tipo="number"
                        valor={descanso.duracion}
                        alCambiar={(evento) => {
                          actualizarElemento(
                            setDescansos,
                            descanso.id,
                            "duracion",
                            evento.target.value,
                          );
                          setGuardadoLocal(false);
                        }}
                      />
                      <button
                        type="button"
                        onClick={() => {
                          setDescansos((actuales) =>
                            actuales.filter((item) => item.id !== descanso.id),
                          );
                          setGuardadoLocal(false);
                        }}
                        aria-label={`Quitar descanso ${indice + 1}`}
                        className="mb-1 min-h-9 rounded-full px-3 py-2 text-xs font-semibold text-muted transition hover:bg-soft hover:text-fg"
                      >
                        Quitar
                      </button>
                    </div>
                  ))}
                </div>
              </section>

              <section
                aria-labelledby="titulo-apoyo"
                className="mt-5 rounded-xl border border-line bg-page p-4 sm:p-5"
              >
                <h3 id="titulo-apoyo" className="font-bold">
                  Apoyo inteligente opcional
                </h3>
                <label className="mt-3 flex cursor-pointer items-start gap-3 rounded-lg border border-line bg-panel p-4 transition-colors hover:border-highlight">
                  <input
                    type="checkbox"
                    checked={apoyoInteligente}
                    onChange={(evento) => {
                      setApoyoInteligente(evento.target.checked);
                      setGuardadoLocal(false);
                    }}
                    className="checkbox checkbox-sm mt-0.5 shrink-0 rounded-md border-2 border-highlight/60 checked:border-brand checked:bg-brand checked:text-brand-fg"
                  />
                  <span>
                    <span className="block text-sm font-semibold text-fg">
                      Considerar asistencia automatizada
                    </span>
                    <span className="mt-1 block text-xs leading-relaxed text-muted">
                      Es una preferencia visual del borrador; no ejecuta
                      servicios externos y puede dejarse desactivada.
                    </span>
                  </span>
                </label>
              </section>

              <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center">
                <button
                  type="submit"
                  className="inline-flex min-h-11 items-center justify-center rounded-full border border-brand bg-brand px-6 text-sm font-semibold text-brand-fg transition-colors hover:border-brand-hover hover:bg-brand-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-highlight"
                >
                  Guardar borrador local
                </button>
                {guardadoLocal && (
                  <p role="status" className="text-sm text-muted">
                    Borrador actualizado en esta vista; no se ha persistido.
                  </p>
                )}
              </div>
            </section>

            <aside className="space-y-6">
              <section className="rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-6">
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
                  Vista previa
                </p>
                <h2 className="mt-1 font-display text-xl font-bold">
                  Iniciar propuesta
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-muted">
                  La propuesta se genera con los artículos habilitados y con
                  aval que el servidor puede programar.
                </p>
                {errorGeneracion && (
                  <p role="alert" className="mt-3 text-sm text-red-700">
                    {errorGeneracion}
                  </p>
                )}

                <div className="mt-5 rounded-xl border border-line bg-page p-4">
                  <p className="text-xs font-bold uppercase tracking-wider text-muted">
                    Parámetros en esta vista
                  </p>
                  <dl className="mt-3 space-y-2 text-sm">
                    <div className="flex justify-between gap-3">
                      <dt className="text-muted">Días</dt>
                      <dd className="font-semibold tabular-nums">
                        {dias.length}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-3">
                      <dt className="text-muted">Salas</dt>
                      <dd className="font-semibold tabular-nums">
                        {salas.length}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-3">
                      <dt className="text-muted">Descansos</dt>
                      <dd className="font-semibold tabular-nums">
                        {descansos.length}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-3">
                      <dt className="text-muted">Apoyo inteligente</dt>
                      <dd className="font-semibold">
                        {apoyoInteligente ? "Opcional activado" : "Desactivado"}
                      </dd>
                    </div>
                  </dl>
                </div>

                <button
                  type="button"
                  onClick={generarPropuesta}
                  disabled={
                    generando || publicando || !idConferencia || agendaPublicada
                  }
                  className="mt-5 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-full border border-brand bg-brand px-5 text-sm font-semibold text-brand-fg transition-all duration-200 hover:-translate-y-0.5 hover:border-brand-hover hover:bg-brand-hover hover:shadow-md disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-70"
                >
                  {generando && (
                    <span
                      aria-hidden="true"
                      className="loading loading-spinner loading-sm"
                    />
                  )}
                  {agendaPublicada
                    ? "Agenda ya publicada"
                    : generando
                      ? "Generando propuesta…"
                      : "Generar propuesta de agenda"}
                </button>
              </section>

              <section className="rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-6">
                <h2 className="text-sm font-bold text-fg">
                  Estado de la agenda
                </h2>
                <div className="mt-3 flex items-center gap-3">
                  <span
                    className={`h-2.5 w-2.5 rounded-full ${propuesta ? "bg-highlight" : generando ? "animate-pulse bg-pending-line" : "bg-line"}`}
                    aria-hidden="true"
                  />
                  <p role="status" className="text-sm text-muted">
                    {agendaPublicada
                      ? "Agenda aprobada y publicada"
                      : propuesta
                        ? "Propuesta lista · no publicada"
                        : generando
                          ? "Generando la propuesta…"
                          : "Sin propuesta generada"}
                  </p>
                </div>
                <p className="mt-3 text-xs leading-relaxed text-muted">
                  {agendaPublicada
                    ? "El comité aprobó y publicó esta agenda."
                    : "Revisa la propuesta y publícala cuando esté lista."}
                </p>
              </section>
            </aside>
          </div>
        </form>
        {propuesta && (
          <VistaPropuesta propuesta={propuesta} publicada={agendaPublicada} />
        )}
        <VistaAgendaPropuesta
          agenda={agendaActual?.datos ?? null}
          cargando={cargandoAgenda}
          error={agendaActual?.error ?? ""}
          alPublicar={aprobarYPublicarAgenda}
          publicando={publicando}
          generando={generando}
          errorPublicacion={errorPublicacion}
          mensajePublicacion={mensajePublicacion}
        />
      </main>
    </div>
  );
}
