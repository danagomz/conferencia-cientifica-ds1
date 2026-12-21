// SDGC-293 (HU-023): pantalla de edición de la agenda del evento para el comité.
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useAutenticacion } from "../../autenticacion/useAutenticacion";
import { obtenerConferenciasConfigurables } from "../../autenticacion/solicitudes";
import { consultarAgendaEdicion } from "../../agenda/solicitudesEdicionAgenda";
import { buscarPresentacion, contarPresentaciones } from "../../agenda/utilidades";
import { CAMPO, ETIQUETA } from "../../agenda/estilos";
import { Marca } from "../../components/Marca";
import { AgendaEditable } from "../../components/agenda/AgendaEditable";
import { ResumenPresentacion } from "../../components/agenda/ResumenPresentacion";
import { MensajesAgenda } from "../../components/agenda/MensajesAgenda";
import { mensajeDeError, mensajeGuardadoExitoso } from "../../agenda/mensajes";
import { PanelArticuloPresentacion } from "../../components/agenda/PanelArticuloPresentacion";
import { PanelUbicacionPresentacion } from "../../components/agenda/PanelUbicacionPresentacion";

export function EditarAgenda() {
  const { sesion } = useAutenticacion();
  const [conferencias, setConferencias] = useState([]);
  const [idConferencia, setIdConferencia] = useState("");
  const [cargandoConferencias, setCargandoConferencias] = useState(true);
  const [resultadoAgenda, setResultadoAgenda] = useState(null);
  const [seleccionadaId, setSeleccionadaId] = useState(null);
  const [mensajes, setMensajes] = useState([]);
  const [versionAgenda, setVersionAgenda] = useState(0);
  const [idsModificadas, setIdsModificadas] = useState([]);

  const claveAgenda = idConferencia ? `${idConferencia}:${versionAgenda}` : "";

  useEffect(() => {
    let vigente = true;
    obtenerConferenciasConfigurables(sesion.tokenAcceso)
      .then((datos) => {
        if (!vigente) return;
        setConferencias(datos);
        setIdConferencia(String(datos[0]?.id_conferencia ?? ""));
      })
      .catch((error) => {
        if (vigente) setMensajes((m) => [mensajeDeError(error, "cargar las conferencias"), ...m]);
      })
      .finally(() => vigente && setCargandoConferencias(false));
    return () => {
      vigente = false;
    };
  }, [sesion.tokenAcceso]);

  useEffect(() => {
    if (!claveAgenda) return;
    let vigente = true;
    consultarAgendaEdicion(idConferencia, sesion.tokenAcceso)
      .then((datos) => vigente && setResultadoAgenda({ clave: claveAgenda, datos, error: "" }))
      .catch(
        (error) =>
          vigente && setResultadoAgenda({ clave: claveAgenda, datos: null, error: error.message }),
      );
    return () => {
      vigente = false;
    };
  }, [claveAgenda, idConferencia, sesion.tokenAcceso]);

  // Mientras se recarga tras un guardado se sigue mostrando la última agenda cargada.
  const cargandoAgenda = Boolean(claveAgenda) && resultadoAgenda?.clave !== claveAgenda;
  const agenda = resultadoAgenda?.datos ?? null;
  const contexto = useMemo(
    () => buscarPresentacion(agenda, seleccionadaId),
    [agenda, seleccionadaId],
  );

  // CA-171 y CA-173: cada cambio se guarda en el backend; luego se recarga la agenda vigente.
  async function alGuardarCambio(idPresentacion, descripcion) {
    setMensajes([mensajeGuardadoExitoso(descripcion)]);
    setIdsModificadas((ids) => (ids.includes(idPresentacion) ? ids : [...ids, idPresentacion]));
    setVersionAgenda((v) => v + 1);
  }

  function alFallarCambio(error, accion) {
    setMensajes([mensajeDeError(error, accion)]);
  }

  return (
    <div className="min-h-dvh bg-page font-sans text-fg">
      <header className="border-b border-line bg-panel">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Marca compacta />
          <div className="flex items-center gap-4 text-sm">
            <span className="hidden text-muted sm:inline">{sesion.usuario.nombre}</span>
            <Link
              to="/comite"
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
          Editar agenda del evento
        </h1>
        <p className="mt-3 max-w-3xl leading-relaxed text-muted">
          Consulta la agenda vigente, selecciona una presentación y ajusta sus artículos,
          horarios y organización.
        </p>

        <div className="mt-8 max-w-xl">
          <label htmlFor="conferencia-edicion" className={ETIQUETA}>
            Conferencia
          </label>
          <select
            id="conferencia-edicion"
            value={idConferencia}
            onChange={(evento) => {
              setIdConferencia(evento.target.value);
              setResultadoAgenda(null);
              setSeleccionadaId(null);
              setIdsModificadas([]);
            }}
            disabled={cargandoConferencias || conferencias.length === 0}
            className={CAMPO}
          >
            <option value="">
              {cargandoConferencias ? "Cargando conferencias…" : "Selecciona una conferencia"}
            </option>
            {conferencias.map((conferencia) => (
              <option key={conferencia.id_conferencia} value={String(conferencia.id_conferencia)}>
                {conferencia.nombre} · {conferencia.edicion}
              </option>
            ))}
          </select>
        </div>

        {cargandoAgenda && (
          <p role="status" className="mt-8 text-sm text-muted">
            Cargando la agenda vigente…
          </p>
        )}
        {resultadoAgenda?.error && (
          <p role="alert" className="mt-8 text-sm text-red-700">
            {resultadoAgenda.error}
          </p>
        )}

        <MensajesAgenda
          mensajes={mensajes}
          alCerrar={(id) => setMensajes((actuales) => actuales.filter((m) => m.id !== id))}
        />

        {agenda && (
          <div className="mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,1.35fr)_minmax(18rem,0.65fr)]">
            <section
              aria-labelledby="titulo-agenda-actual"
              className="rounded-2xl border border-line bg-panel p-5 shadow-sm sm:p-7"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-bold uppercase tracking-[0.16em] text-highlight">
                    Agenda actual
                  </p>
                  <h2 id="titulo-agenda-actual" className="mt-1 font-display text-2xl font-bold">
                    {agenda.nombre} · {agenda.edicion}
                  </h2>
                  <p className="mt-1 text-sm text-muted">
                    {contarPresentaciones(agenda)} presentaciones programadas
                  </p>
                </div>
                <span
                  className={`inline-flex w-fit shrink-0 rounded-full border px-3 py-1.5 text-xs font-bold ${
                    agenda.agenda_publicada
                      ? "border-brand bg-brand text-brand-fg"
                      : "border-pending-line bg-pending text-pending-fg"
                  }`}
                >
                  {agenda.agenda_publicada ? "Agenda publicada" : "En preparación"}
                </span>
              </div>
              <div className="mt-6">
                <AgendaEditable
                  agenda={agenda}
                  seleccionadaId={seleccionadaId}
                  idsModificadas={idsModificadas}
                  alSeleccionar={setSeleccionadaId}
                />
              </div>
            </section>

            <div className="space-y-6 lg:sticky lg:top-6">
              <ResumenPresentacion contexto={contexto} />
              {contexto && (
                <PanelUbicacionPresentacion
                  key={`ubicacion-${contexto.presentacion.id_presentacion}-${contexto.sesion.id_sesion}-${contexto.presentacion.hora_inicio}`}
                  agenda={agenda}
                  idConferencia={idConferencia}
                  token={sesion.tokenAcceso}
                  contexto={contexto}
                  alGuardar={alGuardarCambio}
                  alFallar={alFallarCambio}
                />
              )}
              {contexto && (
                <PanelArticuloPresentacion
                  key={`articulo-${contexto.presentacion.id_presentacion}-${contexto.presentacion.articulo.id_articulo}`}
                  idConferencia={idConferencia}
                  token={sesion.tokenAcceso}
                  presentacion={contexto.presentacion}
                  alGuardar={alGuardarCambio}
                  alFallar={alFallarCambio}
                />
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
