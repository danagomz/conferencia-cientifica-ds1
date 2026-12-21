import { useState } from "react";
import { Link } from "react-router-dom";
import { useAutenticacion } from "../autenticacion/useAutenticacion";
import { registrarConferencia } from "../autenticacion/solicitudes";
import { Marca } from "../components/Marca";

const FORMULARIO_INICIAL = {
  nombre: "",
  edicion: "",
  descripcion: "",
  fecha_inicio: "",
  fecha_fin: "",
  zona_horaria: "",
};

const CAMPOS = [
  ["nombre", "Nombre de la conferencia"],
  ["edicion", "Edición"],
  ["descripcion", "Descripción"],
  ["fecha_inicio", "Fecha de inicio"],
  ["fecha_fin", "Fecha de fin"],
  ["zona_horaria", "Zona horaria"],
];

const CLASE_CAMPO =
  "mt-2 min-h-12 w-full rounded-lg border border-slate-300 bg-white px-4 text-sm text-[#02111B] outline-none transition placeholder:text-[#989C94] hover:border-slate-400 focus:border-[#5D737E] focus:ring-2 focus:ring-[#5D737E]/20";
const CLASE_ERROR = "mt-1 block text-sm font-medium text-red-800";
const ZONAS_HORARIAS_FALLBACK = [
  "America/Bogota",
  "America/Mexico_City",
  "America/New_York",
  "America/Los_Angeles",
  "Europe/London",
  "Europe/Madrid",
  "UTC",
];

function listarZonasHorarias() {
  const zonas =
    typeof Intl.supportedValuesOf === "function"
      ? Intl.supportedValuesOf("timeZone")
      : ZONAS_HORARIAS_FALLBACK;
  return [...new Set([...zonas, "UTC"])].sort((a, b) => a.localeCompare(b));
}

const ZONAS_HORARIAS = listarZonasHorarias();

function validarFormulario(formulario) {
  const errores = {};
  for (const [campo, etiqueta] of CAMPOS) {
    if (!String(formulario[campo] ?? "").trim()) {
      errores[campo] = `${etiqueta} es obligatorio.`;
    }
  }

  if (
    formulario.nombre.trim().length > 200 &&
    !errores.nombre
  ) {
    errores.nombre = "El nombre no puede superar los 200 caracteres.";
  }
  if (
    formulario.edicion.trim().length > 50 &&
    !errores.edicion
  ) {
    errores.edicion = "La edición no puede superar los 50 caracteres.";
  }
  if (
    formulario.fecha_inicio &&
    formulario.fecha_fin &&
    formulario.fecha_fin < formulario.fecha_inicio
  ) {
    errores.fecha_fin =
      "La fecha de fin debe ser igual o posterior a la fecha de inicio.";
  }
  if (
    formulario.zona_horaria &&
    !ZONAS_HORARIAS.includes(formulario.zona_horaria)
  ) {
    errores.zona_horaria = "Selecciona una zona horaria válida.";
  }

  return errores;
}

function textosDe(valor) {
  if (typeof valor === "string" && valor.trim()) return [valor.trim()];
  if (Array.isArray(valor)) return valor.flatMap(textosDe);
  if (valor && typeof valor === "object")
    return Object.values(valor).flatMap(textosDe);
  return [];
}

function normalizarErroresServidor(error) {
  const campos = {};
  const datos = error?.erroresCampos;

  if (datos && typeof datos === "object" && !Array.isArray(datos)) {
    for (const [campo, valor] of Object.entries(datos)) {
      const mensajes = [...new Set(textosDe(valor))];
      if (CAMPOS.some(([nombre]) => nombre === campo)) {
        campos[campo] = mensajes;
      }
    }
  }

  return campos;
}

function mensajesDeCampo(valor) {
  return Array.isArray(valor) ? valor.join(" ") : valor;
}

export function CrearConferencia() {
  const { sesion } = useAutenticacion();
  const [formulario, establecerFormulario] = useState(FORMULARIO_INICIAL);
  const [erroresCampo, establecerErroresCampo] = useState({});
  const [erroresServidor, establecerErroresServidor] = useState({});
  const [mensajeError, establecerMensajeError] = useState("");
  const [mensajeExito, establecerMensajeExito] = useState("");
  const [enviando, establecerEnviando] = useState(false);

  const erroresVisibles = { ...erroresServidor, ...erroresCampo };

  function actualizarCampo(evento) {
    const { name, value } = evento.target;
    establecerFormulario((actual) => ({ ...actual, [name]: value }));
    establecerErroresCampo((actuales) => {
      const nuevos = { ...actuales };
      delete nuevos[name];
      if (name === "fecha_inicio") delete nuevos.fecha_fin;
      return nuevos;
    });
    establecerErroresServidor((actuales) => {
      const nuevos = { ...actuales };
      delete nuevos[name];
      if (name === "fecha_inicio") delete nuevos.fecha_fin;
      return nuevos;
    });
    establecerMensajeError("");
    establecerMensajeExito("");
  }

  function validarCampo(campo) {
    const errores = validarFormulario(formulario);
    establecerErroresCampo((actuales) => {
      const nuevos = { ...actuales };
      if (errores[campo]) nuevos[campo] = errores[campo];
      else delete nuevos[campo];
      if (campo === "fecha_inicio" && errores.fecha_fin)
        nuevos.fecha_fin = errores.fecha_fin;
      return nuevos;
    });
  }

  async function enviarFormulario(evento) {
    evento.preventDefault();
    if (enviando) return;

    establecerMensajeError("");
    establecerMensajeExito("");
    establecerErroresServidor({});

    const errores = validarFormulario(formulario);
    establecerErroresCampo(errores);
    if (Object.keys(errores).length > 0) {
      establecerMensajeError("Revisa los campos indicados antes de continuar.");
      return;
    }

    establecerEnviando(true);
    try {
      const conferencia = await registrarConferencia(
        {
          nombre: formulario.nombre.trim(),
          edicion: formulario.edicion.trim(),
          descripcion: formulario.descripcion.trim(),
          fecha_inicio: formulario.fecha_inicio,
          fecha_fin: formulario.fecha_fin,
          zona_horaria: formulario.zona_horaria,
        },
        sesion.tokenAcceso,
        sesion.rolActivo,
      );
      establecerFormulario(FORMULARIO_INICIAL);
      establecerErroresCampo({});
      establecerMensajeExito(
        `La conferencia «${conferencia.nombre} - ${conferencia.edicion}» se registró correctamente como borrador.`,
      );
    } catch (errorSolicitud) {
      establecerErroresServidor(normalizarErroresServidor(errorSolicitud));
      establecerMensajeError(
        errorSolicitud instanceof Error
          ? errorSolicitud.message
          : "No se pudo registrar la conferencia. Inténtalo nuevamente.",
      );
    } finally {
      establecerEnviando(false);
    }
  }

  const rutaPanel = sesion.rolActivo === "ADMIN" ? "/admin" : "/comite";

  return (
    <div className="min-h-dvh bg-[#FCFCFC] text-[#02111B]">
      <header className="border-b border-[#BDC2BF] bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-4 sm:px-8">
          <Link to={rutaPanel} aria-label="Volver al panel">
            <Marca compacta />
          </Link>
          <div className="flex items-center gap-4 text-sm">
            <span className="hidden text-[#3F4045] sm:inline">
              {sesion.usuario.nombre}
            </span>
            <Link
              to={rutaPanel}
              className="rounded-full border border-[#5D737E] px-4 py-2 font-semibold transition hover:bg-[#E6E49F]/40"
            >
              Volver al panel
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-4xl px-5 py-8 sm:px-8 sm:py-12">
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-[#5D737E]">
          Gestión de conferencias
        </p>
        <h1 className="mt-2 font-display text-3xl font-extrabold">
          Crear conferencia
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-[#3F4045]">
          Registra la información principal. La conferencia quedará como
          borrador y podrás continuar su configuración después.
        </p>

        {mensajeExito && (
          <div
            role="status"
            aria-live="polite"
            className="mt-6 border border-emerald-300 bg-emerald-50 px-4 py-4 text-sm text-emerald-950"
          >
            <p className="font-semibold">{mensajeExito}</p>
            <Link
              to="/configuracion-conferencia"
              className="mt-3 inline-flex font-semibold underline underline-offset-2"
            >
              Continuar con la configuración
            </Link>
          </div>
        )}

        {mensajeError && (
          <div
            role="alert"
            aria-live="assertive"
            className="mt-6 border border-red-300 bg-red-50 px-4 py-4 text-sm text-red-950"
          >
            <p className="font-semibold">{mensajeError}</p>
            {Object.entries(erroresVisibles).length > 0 && (
              <ul className="mt-2 list-inside list-disc space-y-1">
                {Object.entries(erroresVisibles).flatMap(([campo, valor]) =>
                  (Array.isArray(valor) ? valor : [valor]).map(
                    (mensaje, indice) => (
                      <li key={`${campo}-${indice}`}>
                        {CAMPOS.find(([nombre]) => nombre === campo)?.[1] ??
                          "Formulario"}
                        : {mensaje}
                      </li>
                    ),
                  ),
                )}
              </ul>
            )}
          </div>
        )}

        <form
          noValidate
          onSubmit={enviarFormulario}
          className="mt-7 space-y-6 rounded-2xl border border-[#D2DADD] bg-white p-5 shadow-sm sm:p-8"
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <label
              htmlFor="conferencia-nombre"
              className="block text-sm font-semibold sm:col-span-2"
            >
              Nombre <span className="text-[#5D737E]">*</span>
              <input
                id="conferencia-nombre"
                name="nombre"
                type="text"
                maxLength={200}
                autoComplete="organization"
                value={formulario.nombre}
                onChange={actualizarCampo}
                onBlur={() => validarCampo("nombre")}
                aria-invalid={Boolean(erroresVisibles.nombre)}
                aria-describedby={
                  erroresVisibles.nombre ? "conferencia-nombre-error" : undefined
                }
                className={`${CLASE_CAMPO} ${erroresVisibles.nombre ? "border-red-700 focus:border-red-700 focus:ring-red-700/20" : ""}`}
              />
              {erroresVisibles.nombre && (
                <span id="conferencia-nombre-error" className={CLASE_ERROR}>
                  {mensajesDeCampo(erroresVisibles.nombre)}
                </span>
              )}
            </label>

            <label
              htmlFor="conferencia-edicion"
              className="block text-sm font-semibold"
            >
              Edición <span className="text-[#5D737E]">*</span>
              <input
                id="conferencia-edicion"
                name="edicion"
                type="text"
                maxLength={50}
                value={formulario.edicion}
                onChange={actualizarCampo}
                onBlur={() => validarCampo("edicion")}
                aria-invalid={Boolean(erroresVisibles.edicion)}
                aria-describedby={
                  erroresVisibles.edicion
                    ? "conferencia-edicion-error"
                    : undefined
                }
                className={`${CLASE_CAMPO} ${erroresVisibles.edicion ? "border-red-700 focus:border-red-700 focus:ring-red-700/20" : ""}`}
                placeholder="2027"
              />
              {erroresVisibles.edicion && (
                <span id="conferencia-edicion-error" className={CLASE_ERROR}>
                  {mensajesDeCampo(erroresVisibles.edicion)}
                </span>
              )}
            </label>

            <label
              htmlFor="conferencia-zona-horaria"
              className="block text-sm font-semibold"
            >
              Zona horaria <span className="text-[#5D737E]">*</span>
              <select
                id="conferencia-zona-horaria"
                name="zona_horaria"
                value={formulario.zona_horaria}
                onChange={actualizarCampo}
                onBlur={() => validarCampo("zona_horaria")}
                aria-invalid={Boolean(erroresVisibles.zona_horaria)}
                aria-describedby={
                  erroresVisibles.zona_horaria
                    ? "conferencia-zona-horaria-error"
                    : undefined
                }
                className={`${CLASE_CAMPO} ${erroresVisibles.zona_horaria ? "border-red-700 focus:border-red-700 focus:ring-red-700/20" : ""}`}
              >
                <option value="">Selecciona una zona horaria</option>
                {ZONAS_HORARIAS.map((zona) => (
                  <option key={zona} value={zona}>
                    {zona}
                  </option>
                ))}
              </select>
              {erroresVisibles.zona_horaria && (
                <span
                  id="conferencia-zona-horaria-error"
                  className={CLASE_ERROR}
                >
                  {mensajesDeCampo(erroresVisibles.zona_horaria)}
                </span>
              )}
            </label>

            <label
              htmlFor="conferencia-fecha-inicio"
              className="block text-sm font-semibold"
            >
              Fecha de inicio <span className="text-[#5D737E]">*</span>
              <input
                id="conferencia-fecha-inicio"
                name="fecha_inicio"
                type="date"
                value={formulario.fecha_inicio}
                onChange={actualizarCampo}
                onBlur={() => validarCampo("fecha_inicio")}
                aria-invalid={Boolean(erroresVisibles.fecha_inicio)}
                aria-describedby={
                  erroresVisibles.fecha_inicio
                    ? "conferencia-fecha-inicio-error"
                    : undefined
                }
                className={`${CLASE_CAMPO} ${erroresVisibles.fecha_inicio ? "border-red-700 focus:border-red-700 focus:ring-red-700/20" : ""}`}
              />
              {erroresVisibles.fecha_inicio && (
                <span
                  id="conferencia-fecha-inicio-error"
                  className={CLASE_ERROR}
                >
                  {mensajesDeCampo(erroresVisibles.fecha_inicio)}
                </span>
              )}
            </label>

            <label
              htmlFor="conferencia-fecha-fin"
              className="block text-sm font-semibold"
            >
              Fecha de fin <span className="text-[#5D737E]">*</span>
              <input
                id="conferencia-fecha-fin"
                name="fecha_fin"
                type="date"
                min={formulario.fecha_inicio || undefined}
                value={formulario.fecha_fin}
                onChange={actualizarCampo}
                onBlur={() => validarCampo("fecha_fin")}
                aria-invalid={Boolean(erroresVisibles.fecha_fin)}
                aria-describedby={
                  erroresVisibles.fecha_fin
                    ? "conferencia-fecha-fin-error"
                    : undefined
                }
                className={`${CLASE_CAMPO} ${erroresVisibles.fecha_fin ? "border-red-700 focus:border-red-700 focus:ring-red-700/20" : ""}`}
              />
              {erroresVisibles.fecha_fin && (
                <span id="conferencia-fecha-fin-error" className={CLASE_ERROR}>
                  {mensajesDeCampo(erroresVisibles.fecha_fin)}
                </span>
              )}
            </label>

            <label
              htmlFor="conferencia-descripcion"
              className="block text-sm font-semibold sm:col-span-2"
            >
              Descripción <span className="text-[#5D737E]">*</span>
              <textarea
                id="conferencia-descripcion"
                name="descripcion"
                rows={5}
                value={formulario.descripcion}
                onChange={actualizarCampo}
                onBlur={() => validarCampo("descripcion")}
                aria-invalid={Boolean(erroresVisibles.descripcion)}
                aria-describedby={
                  erroresVisibles.descripcion
                    ? "conferencia-descripcion-error"
                    : undefined
                }
                className={`${CLASE_CAMPO} py-3 ${erroresVisibles.descripcion ? "border-red-700 focus:border-red-700 focus:ring-red-700/20" : ""}`}
                placeholder="Describe el propósito y alcance de la conferencia."
              />
              {erroresVisibles.descripcion && (
                <span
                  id="conferencia-descripcion-error"
                  className={CLASE_ERROR}
                >
                  {mensajesDeCampo(erroresVisibles.descripcion)}
                </span>
              )}
            </label>
          </div>

          <p className="text-xs text-[#3F4045]">
            Los campos marcados con * son obligatorios. La conferencia se
            guardará como borrador, sin publicar la agenda.
          </p>

          <button
            type="submit"
            disabled={enviando}
            className="inline-flex min-h-12 w-full items-center justify-center rounded-lg bg-[#02111B] px-6 text-sm font-bold text-white transition hover:bg-[#5D737E] disabled:cursor-wait disabled:opacity-60 sm:w-auto"
          >
            {enviando ? "Registrando..." : "Registrar conferencia"}
          </button>
        </form>
      </main>
    </div>
  );
}
