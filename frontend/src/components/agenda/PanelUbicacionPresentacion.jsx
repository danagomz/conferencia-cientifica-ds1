// SDGC-298 (HU-023): cambiar día, sala u horario de la presentación seleccionada.
// Usar con key que incluya la ubicación actual para reiniciar el formulario tras guardar.
import { useState } from "react";
import { moverPresentacion } from "../../agenda/solicitudesUbicacionAgenda";
import {
  buscarSesion,
  calcularHoraFin,
  duracionPresentacion,
  etiquetaSesion,
  validarFormularioUbicacion,
} from "../../agenda/ubicacion";
import { formatearFecha, recortarHora } from "../../agenda/utilidades";
import { BOTON_PRIMARIO, CAMPO, ETIQUETA } from "../../agenda/estilos";

export function PanelUbicacionPresentacion({
  agenda,
  idConferencia,
  token,
  contexto,
  alGuardar,
  alFallar,
}) {
  const { dia: diaActual, sesion: sesionActual, presentacion } = contexto;
  const duracionMin = duracionPresentacion(presentacion);

  const [idDia, setIdDia] = useState(String(diaActual.id_dia));
  const [idSesion, setIdSesion] = useState(String(sesionActual.id_sesion));
  const [horaInicio, setHoraInicio] = useState(recortarHora(presentacion.hora_inicio));
  const [guardando, setGuardando] = useState(false);

  const dia = agenda.dias.find((d) => String(d.id_dia) === idDia);
  const sesionesDelDia = dia?.sesiones ?? [];
  const destino = buscarSesion(agenda, idSesion)?.sesion ?? null;
  const horaFin = calcularHoraFin(horaInicio, duracionMin);
  const problemas = validarFormularioUbicacion({ sesion: destino, horaInicio, duracionMin });
  const sinCambios =
    idSesion === String(sesionActual.id_sesion) &&
    horaInicio === recortarHora(presentacion.hora_inicio);

  function cambiarDia(evento) {
    const nuevoDia = agenda.dias.find((d) => String(d.id_dia) === evento.target.value);
    setIdDia(evento.target.value);
    setIdSesion(String(nuevoDia?.sesiones[0]?.id_sesion ?? ""));
  }

  async function guardar(evento) {
    evento.preventDefault();
    if (guardando || sinCambios || problemas.length > 0) return;

    setGuardando(true);
    try {
      await moverPresentacion(
        idConferencia,
        presentacion.id_presentacion,
        { idSesion: Number(idSesion), horaInicio, horaFin },
        token,
      );
      await alGuardar(
        presentacion.id_presentacion,
        `«${presentacion.articulo.titulo}» ahora está el ${formatearFecha(dia.fecha)} en ${destino.sala.nombre}, de ${horaInicio} a ${horaFin}.`,
      );
    } catch (error) {
      alFallar(error, "cambiar la programación de la presentación");
    } finally {
      setGuardando(false);
    }
  }

  return (
    <section
      aria-labelledby="titulo-cambiar-ubicacion"
      className="rounded-2xl border border-line bg-panel p-5 shadow-sm"
    >
      <h2 id="titulo-cambiar-ubicacion" className="font-display text-lg font-bold">
        Cambiar día, sala u horario
      </h2>
      <form onSubmit={guardar} className="mt-3 space-y-4">
        <div>
          <label htmlFor="ubicacion-dia" className={ETIQUETA}>
            Día
          </label>
          <select id="ubicacion-dia" value={idDia} onChange={cambiarDia} className={CAMPO}>
            {agenda.dias.map((d) => (
              <option key={d.id_dia} value={String(d.id_dia)}>
                {formatearFecha(d.fecha)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="ubicacion-sesion" className={ETIQUETA}>
            Sala y sesión
          </label>
          <select
            id="ubicacion-sesion"
            value={idSesion}
            onChange={(evento) => setIdSesion(evento.target.value)}
            disabled={sesionesDelDia.length === 0}
            className={CAMPO}
          >
            {sesionesDelDia.length === 0 && <option value="">Sin sesiones este día</option>}
            {sesionesDelDia.map((s) => (
              <option key={s.id_sesion} value={String(s.id_sesion)}>
                {etiquetaSesion(s)}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="ubicacion-hora" className={ETIQUETA}>
            Hora de inicio
          </label>
          <input
            id="ubicacion-hora"
            type="time"
            step={300}
            value={horaInicio}
            onChange={(evento) => setHoraInicio(evento.target.value)}
            className={CAMPO}
          />
          <p className="mt-1 text-xs text-muted">
            Duración: {duracionMin} min{horaFin ? ` · termina a las ${horaFin}` : ""}
          </p>
        </div>

        {!sinCambios && problemas.length > 0 && (
          <ul role="alert" className="list-disc space-y-0.5 pl-5 text-sm text-red-700">
            {problemas.map((problema) => (
              <li key={problema}>{problema}</li>
            ))}
          </ul>
        )}

        <button
          type="submit"
          disabled={guardando || sinCambios || problemas.length > 0}
          className={BOTON_PRIMARIO}
        >
          {guardando ? "Guardando…" : "Guardar programación"}
        </button>
      </form>
    </section>
  );
}
