// SDGC-296 (HU-023): cambiar el artículo asignado a la presentación seleccionada.
// Usar con key={id_presentacion} para reiniciar el formulario al cambiar de selección.
import { useEffect, useState } from "react";
import {
  consultarArticulosDisponibles,
  reasignarArticuloPresentacion,
} from "../../agenda/solicitudesArticuloAgenda";
import { BOTON_PRIMARIO, CAMPO, ETIQUETA } from "../../agenda/estilos";

export function PanelArticuloPresentacion({
  idConferencia,
  token,
  presentacion,
  alGuardar,
  alFallar,
}) {
  const [resultado, setResultado] = useState(null);
  const [idNuevo, setIdNuevo] = useState("");
  const [guardando, setGuardando] = useState(false);

  useEffect(() => {
    let vigente = true;
    consultarArticulosDisponibles(idConferencia, token)
      .then((articulos) => vigente && setResultado({ articulos, error: "" }))
      .catch((error) => vigente && setResultado({ articulos: [], error: error.message }));
    return () => {
      vigente = false;
    };
  }, [idConferencia, token]);

  const idActual = presentacion.articulo.id_articulo;
  const opciones = (resultado?.articulos ?? []).filter((articulo) => articulo.id !== idActual);

  async function guardar(evento) {
    evento.preventDefault();
    if (!idNuevo || guardando) return;
    const elegido = opciones.find((articulo) => String(articulo.id) === idNuevo);

    setGuardando(true);
    try {
      await reasignarArticuloPresentacion(
        idConferencia,
        presentacion.id_presentacion,
        Number(idNuevo),
        token,
      );
      await alGuardar(
        presentacion.id_presentacion,
        `Ahora se presenta «${elegido?.titulo ?? "el artículo seleccionado"}» en lugar de «${presentacion.articulo.titulo}».`,
      );
    } catch (error) {
      alFallar(error, "cambiar el artículo de la presentación");
    } finally {
      setGuardando(false);
    }
  }

  return (
    <section
      aria-labelledby="titulo-cambiar-articulo"
      className="rounded-2xl border border-line bg-panel p-5 shadow-sm"
    >
      <h2 id="titulo-cambiar-articulo" className="font-display text-lg font-bold">
        Cambiar artículo asignado
      </h2>
      <form onSubmit={guardar} className="mt-3">
        <label htmlFor="articulo-nuevo" className={ETIQUETA}>
          Artículo con aval de presentación
        </label>
        <select
          id="articulo-nuevo"
          value={idNuevo}
          onChange={(evento) => setIdNuevo(evento.target.value)}
          disabled={!resultado || opciones.length === 0 || guardando}
          className={CAMPO}
        >
          <option value="">
            {!resultado ? "Cargando artículos…" : "Selecciona un artículo"}
          </option>
          {opciones.map((articulo) => (
            <option key={articulo.id} value={String(articulo.id)}>
              {articulo.titulo}
              {articulo.linea ? ` · ${articulo.linea}` : ""}
            </option>
          ))}
        </select>

        {resultado?.error && (
          <p role="alert" className="mt-2 text-sm text-red-700">
            {resultado.error}
          </p>
        )}
        {resultado && !resultado.error && opciones.length === 0 && (
          <p className="mt-2 text-xs text-muted">
            No hay otros artículos disponibles para esta conferencia.
          </p>
        )}

        <button type="submit" disabled={!idNuevo || guardando} className={`${BOTON_PRIMARIO} mt-4`}>
          {guardando ? "Guardando…" : "Cambiar artículo"}
        </button>
      </form>
    </section>
  );
}
