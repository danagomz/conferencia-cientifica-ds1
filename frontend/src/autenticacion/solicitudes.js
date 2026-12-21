import axios from "axios";

// ════════════════════════════════════════════════════════════════
//  CAPA DE SOLICITUDES HTTP  ·  único lugar que conoce el backend
// ════════════════════════════════════════════════════════════════
//
//  CONTRATO (coincide con backend/usuarios/autenticacion.py, SDGC-98 / SDGC-99):
//
//    POST {API}/auth/login/
//      body:  { email, password, captcha_token }
//      200:   { access, refresh, usuario: { id, email, first_name, last_name, institucion, roles: ['AUTOR', 'COMITE'] } }
//      401:   { detail: 'Correo o contraseña incorrectos.' }
//      400:   { email: [...], password: [...] }   (campos faltantes o correo mal formado)
//
//  Los nombres en inglés dentro de las solicitudes corresponden al contrato del backend.
//
// ════════════════════════════════════════════════════════════════

const URL_API = import.meta.env.VITE_API_URL ?? "/api";

const RUTA_INICIO_SESION = `${URL_API}/auth/login/`;
const RUTA_CREAR_USUARIO = `${URL_API}/usuarios/`;
const RUTA_REGISTRO_AUTOR = `${URL_API}/auth/registro-autor/`;
const RUTA_SOLICITAR_RECUPERACION = `${URL_API}/auth/recuperar-contrasena/`;
const RUTA_RESTABLECER_CONTRASENA = `${URL_API}/auth/restablecer-contrasena/`;
const RUTA_CONTEXTO_ARTICULOS = `${URL_API}/articulos/contexto/`;
const RUTA_REGISTRAR_ARTICULO = `${URL_API}/articulos/`;
const RUTA_CONFERENCIAS = `${URL_API}/conferencias/`;
const RUTA_CONSULTAR_USUARIOS = `${URL_API}/usuarios/`;

export async function crearUsuario({
  token,
  nombre,
  apellido,
  correo,
  institucion,
  contrasena,
  roles,
}) {
  try {
    const respuesta = await axios.post(
      RUTA_CREAR_USUARIO,
      {
        first_name: nombre.trim(),
        last_name: apellido.trim(),
        email: correo.trim().toLowerCase(),
        institucion: institucion.trim(),
        password: contrasena,
        roles,
      },
      {
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
      },
    );
    return respuesta.data;
  } catch (error) {
    if (!axios.isAxiosError(error)) throw error;

    const estado = error.response?.status;
    const datos = error.response?.data;
    const { erroresCampo, erroresGenerales } =
      extraerErroresCrearUsuario(datos);
    let mensaje;

    if (!error.response) {
      mensaje =
        "No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.";
    } else if (estado === 401) {
      mensaje =
        "Tu sesión no es válida o ha vencido. Inicia sesión con una cuenta autorizada para crear usuarios.";
    } else if (estado === 403) {
      mensaje =
        "No tienes permisos para crear usuarios. Se requiere el rol de Administrador o Comité científico.";
    } else if (estado >= 500) {
      mensaje =
        "El servidor no pudo completar la creación del usuario. Inténtalo más tarde.";
    } else {
      mensaje =
        erroresGenerales.join(" ") ||
        (Object.keys(erroresCampo).length
          ? "El servidor rechazó algunos datos. Revisa los campos indicados."
          : "No se pudo crear el usuario. Revisa los datos e inténtalo de nuevo.");
    }

    const errorSolicitud = new Error(mensaje, { cause: error });
    errorSolicitud.erroresCampo = erroresCampo;
    errorSolicitud.erroresGenerales = erroresGenerales;
    errorSolicitud.estadoHttp = estado;
    throw errorSolicitud;
  }
}

function extraerErroresCrearUsuario(datos) {
  const campos = {
    first_name: "nombre",
    nombre: "nombre",
    last_name: "apellido",
    apellido: "apellido",
    email: "correo",
    username: "correo",
    correo: "correo",
    institucion: "institucion",
    password: "contrasena",
    contrasena: "contrasena",
    roles: "roles",
  };
  const errores = {};
  const generales = [];

  function recopilar(valor, destino = []) {
    if (typeof valor === "string" && valor.trim()) {
      destino.push(valor.trim());
    } else if (Array.isArray(valor)) {
      valor.forEach((elemento) => recopilar(elemento, destino));
    } else if (valor && typeof valor === "object") {
      Object.values(valor).forEach((elemento) => recopilar(elemento, destino));
    }
    return destino;
  }

  if (typeof datos === "string" || Array.isArray(datos)) {
    generales.push(...recopilar(datos));
  } else if (datos && typeof datos === "object") {
    for (const [campo, valor] of Object.entries(datos)) {
      const mensajes = recopilar(valor);
      const campoFormulario = campos[campo];
      if (campoFormulario) {
        errores[campoFormulario] = [
          ...new Set([...(errores[campoFormulario] ?? []), ...mensajes]),
        ];
      } else {
        generales.push(...mensajes);
      }
    }
  }

  return {
    erroresCampo: errores,
    erroresGenerales: [...new Set(generales)],
  };
}

function crearErrorConferencia(error, mensajePredeterminado) {
  if (!axios.isAxiosError(error)) throw error;
  const estado = error.response?.status;
  const datos = error.response?.data;
  const detalle = mensajeErrorApi(datos, "");
  let mensaje = detalle || mensajePredeterminado;

  if (!error.response) {
    mensaje =
      "No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.";
  } else if (estado === 401) {
    mensaje = "Tu sesión ha vencido. Inicia sesión nuevamente.";
  } else if (estado === 403) {
    mensaje = detalle || "No tienes permisos para configurar conferencias.";
  } else if (estado >= 500) {
    mensaje =
      "El servidor no pudo completar la solicitud. Inténtalo más tarde.";
  }

  const errorSolicitud = new Error(mensaje, { cause: error });
  errorSolicitud.estadoHttp = estado;
  errorSolicitud.erroresCampos =
    datos && typeof datos === "object" ? datos : {};
  throw errorSolicitud;
}

function opcionesAutenticadas(token) {
  return { headers: { Authorization: `Bearer ${token}` } };
}

export async function obtenerConferenciasConfigurables(token) {
  try {
    const respuesta = await axios.get(
      RUTA_CONFERENCIAS,
      opcionesAutenticadas(token),
    );
    const conferencias = Array.isArray(respuesta.data)
      ? respuesta.data
      : (respuesta.data.results ?? []);
    return conferencias.filter(
      (conferencia) => conferencia.estado === "ACTIVA",
    );
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudieron cargar las conferencias activas.",
    );
  }
}

export async function obtenerConferenciasParaConfiguracion(token) {
  try {
    const respuesta = await axios.get(
      RUTA_CONFERENCIAS,
      opcionesAutenticadas(token),
    );
    const conferencias = Array.isArray(respuesta.data)
      ? respuesta.data
      : (respuesta.data.results ?? []);
    return conferencias.filter((conferencia) =>
      ["BORRADOR", "ACTIVA"].includes(conferencia.estado),
    );
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudieron cargar las conferencias disponibles para configuración.",
    );
  }
}

export async function registrarConferencia(datos, token, rolActivo) {
  if (!token) {
    throw new Error("Inicia sesión para registrar una conferencia.");
  }
  if (!["ADMIN", "COMITE"].includes(rolActivo)) {
    throw new Error(
      "Solo Administración o el Comité científico pueden registrar conferencias.",
    );
  }

  try {
    const respuesta = await axios.post(RUTA_CONFERENCIAS, datos, {
      headers: {
        Authorization: `Bearer ${token}`,
        "X-Rol-Activo": rolActivo,
      },
    });
    if (
      !respuesta.data ||
      !respuesta.data.id_conferencia ||
      typeof respuesta.data.nombre !== "string" ||
      typeof respuesta.data.edicion !== "string"
    ) {
      throw new Error(
        "El servidor devolvió una confirmación inesperada. Verifica la lista de conferencias antes de volver a intentarlo.",
      );
    }
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudo registrar la conferencia. Revisa los datos e inténtalo de nuevo.",
    );
  }
}

export async function obtenerConfiguracionConferencia(idConferencia, token) {
  const base = `${RUTA_CONFERENCIAS}${idConferencia}/`;
  try {
    const [plazos, lineas] = await Promise.all([
      axios.get(`${base}plazos/`, opcionesAutenticadas(token)),
      axios.get(`${base}lineas-tematicas/`, opcionesAutenticadas(token)),
    ]);
    return {
      plazos: Array.isArray(plazos.data)
        ? plazos.data
        : (plazos.data.results ?? []),
      lineas: Array.isArray(lineas.data)
        ? lineas.data
        : (lineas.data.results ?? []),
    };
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudo cargar la configuración de esta conferencia.",
    );
  }
}

export async function generarPropuestaAgenda(idConferencia, token) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/generar-agenda/`;

  try {
    const respuesta = await axios.post(url, {}, opcionesAutenticadas(token));
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(error, "No se pudo generar la propuesta de agenda.");
  }
}

export async function consultarAgenda(idConferencia, token) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/agenda/`;
  try {
    const respuesta = await axios.get(url, opcionesAutenticadas(token));
    if (
      !Array.isArray(respuesta.data?.dias) ||
      !Array.isArray(respuesta.data?.articulos_pendientes) ||
      !Array.isArray(respuesta.data?.problemas)
    ) {
      throw new Error(
        "El servidor no devolvió el detalle esperado de la agenda.",
      );
    }
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudo consultar la agenda de la conferencia.",
    );
  }
}

export async function consultarConfiguracionAgenda(idConferencia, token) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/configuracion-agenda/`;
  try {
    const respuesta = await axios.get(url, opcionesAutenticadas(token));
    if (
      !Array.isArray(respuesta.data?.dias) ||
      !Array.isArray(respuesta.data?.salas) ||
      !Array.isArray(respuesta.data?.descansos)
    ) {
      throw new Error(
        "El servidor no devolvió la configuración esperada de la agenda.",
      );
    }
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudo consultar la configuración de la agenda.",
    );
  }
}

export async function guardarConfiguracionAgenda(
  idConferencia,
  configuracion,
  token,
) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/configuracion-agenda/`;
  try {
    const respuesta = await axios.put(url, configuracion, opcionesAutenticadas(token));
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudo guardar la configuración de la agenda.",
    );
  }
}

export async function regenerarSesionesAgenda(
  idConferencia,
  reemplazarPropuesta,
  token,
) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/configuracion-agenda/regenerar-sesiones/`;
  try {
    const respuesta = await axios.post(
      url,
      reemplazarPropuesta ? { reemplazar_propuesta: true } : {},
      opcionesAutenticadas(token),
    );
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudieron regenerar las sesiones de la agenda.",
    );
  }
}

export async function publicarAgenda(idConferencia, token) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/publicar-agenda/`;

  try {
    const respuesta = await axios.post(url, {}, opcionesAutenticadas(token));
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(error, "No se pudo aprobar y publicar la agenda.");
  }
}

export async function consultarFormatoTransferencia(idConferencia, token) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/formato-transferencia/`;

  try {
    const respuesta = await axios.get(url, opcionesAutenticadas(token));
    if (typeof respuesta.data?.url !== "string" || !respuesta.data.url) {
      throw new Error("El servidor devolvió un enlace de formato inválido.");
    }

    return {
      disponible: true,
      nombreArchivo:
        respuesta.data.nombre_archivo || "formato-transferencia.pdf",
    };
  } catch (error) {
    const datos = error?.response?.data;
    const mensaje = datos?.detail ?? datos?.mensaje;
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 404 &&
      String(mensaje) ===
        "Esta conferencia todavía no tiene un formato de transferencia disponible."
    ) {
      return { disponible: false, nombreArchivo: "" };
    }

    crearErrorConferencia(
      error,
      "No se pudo consultar el formato de transferencia.",
    );
  }
}

export async function subirFormatoTransferencia(idConferencia, archivo, token) {
  if (!archivo)
    throw new Error("Selecciona el formato de transferencia en PDF.");

  const formulario = new FormData();
  formulario.append("archivo", archivo);

  try {
    const respuesta = await axios.post(
      `${RUTA_CONFERENCIAS}${idConferencia}/formato-transferencia/`,
      formulario,
      opcionesAutenticadas(token),
    );
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(
      error,
      "No se pudo cargar el formato de transferencia.",
    );
  }
}

export async function guardarPlazoConferencia(idConferencia, plazo, token) {
  const base = `${RUTA_CONFERENCIAS}${idConferencia}/plazos/`;
  try {
    const respuesta = plazo.id_plazo
      ? await axios.patch(
          `${base}${plazo.id_plazo}/`,
          plazo,
          opcionesAutenticadas(token),
        )
      : await axios.post(base, plazo, opcionesAutenticadas(token));
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(error, "No se pudo guardar el plazo.");
  }
}

export async function guardarLineaTematica(idConferencia, linea, token) {
  const base = `${RUTA_CONFERENCIAS}${idConferencia}/lineas-tematicas/`;
  try {
    const respuesta = linea.id_linea
      ? await axios.patch(
          `${base}${linea.id_linea}/`,
          linea,
          opcionesAutenticadas(token),
        )
      : await axios.post(base, linea, opcionesAutenticadas(token));
    return respuesta.data;
  } catch (error) {
    crearErrorConferencia(error, "No se pudo guardar la línea temática.");
  }
}

export async function obtenerContextoArticulos(token) {
  try {
    const respuesta = await axios.get(RUTA_CONTEXTO_ARTICULOS, {
      headers: { Authorization: `Bearer ${token}` },
    });
    return respuesta.data;
  } catch (error) {
    if (!axios.isAxiosError(error)) throw error;
    throw new Error(
      mensajeErrorApi(
        error.response?.data,
        error.response
          ? "No se pudo cargar la información de la convocatoria."
          : "No se pudo conectar con la API. Comprueba que el backend esté ejecutándose.",
      ),
      { cause: error },
    );
  }
}

export async function registrarArticulo({
  token,
  titulo,
  resumen,
  palabrasClave,
  convocatoriaId,
  lineaTematica,
  autores,
  responsableClave,
}) {
  try {
    const respuesta = await axios({
      url: RUTA_REGISTRAR_ARTICULO,
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      data: {
        id_conferencia: Number(convocatoriaId),
        id_linea: Number(lineaTematica),
        titulo: titulo.trim(),
        resumen: resumen.trim(),
        palabras_clave: palabrasClave.trim(),
        coautores: autores
          .slice(1)
          .map(({ clave, nombres, apellidos, email, institucion }) => ({
            nombres: nombres.trim(),
            apellidos: apellidos.trim(),
            email: email.trim().toLowerCase(),
            institucion: institucion.trim(),
            es_responsable: clave === responsableClave,
          })),
      },
    });
    return respuesta.data;
  } catch (error) {
    if (!axios.isAxiosError(error)) throw error;
    const estadoHttp = error.response?.status;
    const datosError = error.response?.data;
    const erroresCampos = extraerErroresRegistroArticulo(datosError);
    const mensajeApi = mensajeErrorApi(datosError, "");
    let mensaje;

    if (!error.response) {
      mensaje =
        "No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.";
    } else if (estadoHttp === 401) {
      mensaje =
        "Tu sesión no es válida o ha vencido. Inicia sesión nuevamente.";
    } else if (estadoHttp === 403) {
      mensaje =
        mensajeApi ||
        "No tienes permisos para registrar artículos. Inicia sesión con una cuenta de autor.";
    } else if (estadoHttp >= 500) {
      mensaje =
        "Ocurrió un error inesperado en el servidor. Inténtalo de nuevo más tarde.";
    } else if (
      estadoHttp === 400 &&
      /plazo|postulaci[oó]n|venci[oó]|comenzado/i.test(mensajeApi)
    ) {
      mensaje = `El periodo de postulación está cerrado o no disponible. ${mensajeApi}`;
    } else {
      mensaje =
        mensajeApi ||
        "No se pudo registrar el artículo. Revisa los campos indicados e inténtalo de nuevo.";
    }

    const errorRegistro = new Error(mensaje, { cause: error });
    errorRegistro.erroresCampos = erroresCampos;
    errorRegistro.estadoHttp = estadoHttp;
    throw errorRegistro;
  }
}

function mensajeErrorApi(datos, predeterminado) {
  const mensajes = [];
  function recopilar(valor) {
    if (typeof valor === "string") mensajes.push(valor);
    else if (Array.isArray(valor)) valor.forEach(recopilar);
    else if (valor && typeof valor === "object")
      Object.values(valor).forEach(recopilar);
  }
  recopilar(datos);
  return mensajes.join(" ") || predeterminado;
}

function extraerErroresRegistroArticulo(datos) {
  const errores = {};
  const traduccionCampos = {
    titulo: "titulo",
    resumen: "resumen",
    palabras_clave: "palabrasClave",
    id_conferencia: "convocatoriaId",
    convocatoria: "convocatoriaId",
    id_linea: "lineaTematica",
    linea_tematica: "lineaTematica",
    responsable: "responsableClave",
    responsableClave: "responsableClave",
  };

  function mensajesDe(valor) {
    if (typeof valor === "string") return [valor];
    if (Array.isArray(valor)) return valor.flatMap(mensajesDe);
    if (
      valor &&
      typeof valor === "object" &&
      typeof valor.message === "string"
    ) {
      return [valor.message];
    }
    return [];
  }

  function agregar(clave, valor) {
    const mensajes = mensajesDe(valor);
    if (mensajes.length) {
      errores[clave] = [
        ...new Set([...(errores[clave] ?? []), ...mensajes]),
      ].join(" ");
    }
  }

  if (!datos || typeof datos !== "object" || Array.isArray(datos))
    return errores;

  for (const [campo, valor] of Object.entries(datos)) {
    if (campo === "coautores" && Array.isArray(valor)) {
      valor.forEach((erroresAutor, indice) => {
        if (
          !erroresAutor ||
          typeof erroresAutor !== "object" ||
          Array.isArray(erroresAutor)
        )
          return;
        for (const [campoAutor, errorAutor] of Object.entries(erroresAutor)) {
          if (
            ["nombres", "apellidos", "email", "institucion"].includes(
              campoAutor,
            )
          ) {
            agregar(`autores.${indice + 1}.${campoAutor}`, errorAutor);
          } else {
            agregar("autores", errorAutor);
          }
        }
      });
      continue;
    }

    const campoFormulario = traduccionCampos[campo];
    if (campoFormulario) agregar(campoFormulario, valor);
  }

  return errores;
}

export async function solicitarCodigoRecuperacion(correo) {
  let respuesta;
  try {
    respuesta = await fetch(RUTA_SOLICITAR_RECUPERACION, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: correo.trim().toLowerCase() }),
    });
  } catch {
    throw new Error(
      "No se pudo conectar con la API. Comprueba que el backend esté ejecutándose.",
    );
  }

  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    throw new Error(
      datos?.detail || "No se pudo enviar el PIN. Intenta de nuevo más tarde.",
    );
  }
  return datos;
}

export async function restablecerContrasena({ correo, pin, contrasena }) {
  let respuesta;
  try {
    respuesta = await fetch(RUTA_RESTABLECER_CONTRASENA, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: correo.trim().toLowerCase(),
        pin: pin.trim(),
        password: contrasena,
      }),
    });
  } catch {
    throw new Error(
      "No se pudo conectar con la API. Comprueba que el backend esté ejecutándose.",
    );
  }

  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    const errores =
      datos && typeof datos === "object" ? Object.values(datos).flat() : [];
    throw new Error(
      errores.join(" ") ||
        "No se pudo actualizar la contraseña. Revisa el PIN e inténtalo otra vez.",
    );
  }
  return datos;
}

export async function registrarAutor({
  nombre,
  apellido,
  correo,
  contrasena,
  institucion,
}) {
  let respuesta;

  try {
    respuesta = await fetch(RUTA_REGISTRO_AUTOR, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        first_name: nombre.trim(),
        last_name: apellido.trim(),
        email: correo.trim().toLowerCase(),
        password: contrasena,
        institucion: institucion.trim(),
      }),
    });
  } catch {
    throw new Error(
      "No se pudo conectar con la API. Comprueba que el backend esté ejecutándose.",
    );
  }

  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    throw crearErrorRegistro(datos, respuesta.status);
  }

  return datos;
}

function crearErrorRegistro(datos, estadoHttp) {
  const nombresCampo = {
    first_name: "nombre",
    last_name: "apellido",
    email: "correo",
    password: "contrasena",
    institucion: "institucion",
  };
  const erroresCampo = {};
  const mensajesGenerales = [];

  if (datos && typeof datos === "object" && !Array.isArray(datos)) {
    for (const [campo, errores] of Object.entries(datos)) {
      const mensaje = convertirErroresATexto(errores);
      const nombreCampo = nombresCampo[campo];
      if (nombreCampo) {
        erroresCampo[nombreCampo] = [erroresCampo[nombreCampo], mensaje]
          .filter(Boolean)
          .join(" ");
      } else {
        mensajesGenerales.push(mensaje);
      }
    }
  }

  const mensaje =
    mensajesGenerales.join(" ") ||
    Object.values(erroresCampo).join(" ") ||
    (estadoHttp >= 500
      ? "El servidor no pudo completar el registro. Intenta de nuevo más tarde."
      : "No se pudo crear la cuenta. Revisa los datos e intenta de nuevo.");
  const errorSolicitud = new Error(mensaje);
  errorSolicitud.erroresCampo = erroresCampo;
  return errorSolicitud;
}

function convertirErroresATexto(valor) {
  if (Array.isArray(valor)) {
    return valor.map(convertirErroresATexto).filter(Boolean).join(" ");
  }
  if (valor && typeof valor === "object") {
    return Object.values(valor)
      .map(convertirErroresATexto)
      .filter(Boolean)
      .join(" ");
  }
  return String(valor ?? "");
}

export async function iniciarSesion({ correo, contrasena, tokenCaptcha }) {
  const correoNormalizado = correo.trim().toLowerCase();
  let respuesta;
  try {
    respuesta = await fetch(RUTA_INICIO_SESION, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: correoNormalizado,
        password: contrasena,
        captcha_token: tokenCaptcha,
      }),
    });
  } catch {
    throw new Error(
      "No se pudo conectar con la API. Comprueba que el backend esté ejecutándose.",
    );
  }

  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    throw new Error(mensajeDeError(respuesta.status, datos));
  }
  return leerUsuario(datos ?? {});
}

// Mensajes del inicio de sesión según lo que responda el backend (CA-040 y CA-041).
function mensajeDeError(estadoHttp, datos) {
  if (datos === null || estadoHttp >= 500) {
    return "El servidor no está disponible. Intenta de nuevo más tarde.";
  }
  if (datos.captcha_token || datos.captcha) {
    return "El CAPTCHA no es válido. Márcalo de nuevo e inténtalo otra vez.";
  }
  if (estadoHttp === 400) {
    if (datos.email) return "Ingresa un correo electrónico válido.";
    if (datos.password) return "Ingresa tu contraseña.";
  }
  if (estadoHttp === 429)
    return "Demasiados intentos. Espera un momento e inténtalo de nuevo.";
  return datos.detail || "Correo o contraseña incorrectos.";
}

// Traduce la respuesta del backend al formato interno.
function leerUsuario(datos) {
  const usuarioApi = datos.usuario ?? {};
  return {
    tokenAcceso: datos.access,
    tokenRenovacion: datos.refresh,
    usuario: {
      id: usuarioApi.id,
      correo: usuarioApi.email,
      nombre:
        [usuarioApi.first_name, usuarioApi.last_name]
          .filter(Boolean)
          .join(" ") || usuarioApi.email,
    },
    roles: usuarioApi.roles ?? [],
  };
}

function mensajeErrorConsultaUsuarios(error) {
  if (!axios.isAxiosError(error)) throw error;

  const estado = error.response?.status;
  const detalle = error.response?.data?.detail;

  if (!error.response) {
    return "No fue posible conectarse al servidor.";
  }

  if (estado === 401) {
    return "Tu sesión ha vencido, inicia sesión nuevamente";
  }

  if (estado === 403) {
    return detalle || "No tienes permiso para realizar esta consulta";
  }

  if (estado === 500) {
    return "No se pudo completar la consulta, inténtalo más tarde";
  }

  return detalle || "No fue posible cargar el listado de usuarios";
}

export async function obtenerUsuarios(token, rolActivo, filtros = {}) {
  if (!token) {
    throw new Error("Inicia sesión para consultar usuarios");
  }

  if (!rolActivo) {
    throw new Error("Selecciona un rol activo antes de consultar usuarios");
  }

  const params = {};

  if (filtros.nombre?.trim()) {
    params.nombre = filtros.nombre.trim();
  }

  if (filtros.rol) {
    params.rol = filtros.rol;
  }

  try {
    const respuesta = await axios.get(RUTA_CONSULTAR_USUARIOS, {
      headers: {
        Authorization: `Bearer ${token}`,
        "X-Rol-Activo": rolActivo,
      },
      params,
    });

    if (!Array.isArray(respuesta.data)) {
      throw new Error(
        "El servidor no devolvio una respuesta de usuarios válida",
      );
    }

    return respuesta.data;
  } catch (error) {
    if (error instanceof Error && !axios.isAxiosError(error)) {
      throw error;
    }

    throw new Error(mensajeErrorConsultaUsuarios(error), { cause: error });
  }
}

function extraerMensajeEliminacion(datos) {
  if (typeof datos === "string") return datos.trim();
  if (Array.isArray(datos)) {
    return datos.map(extraerMensajeEliminacion).filter(Boolean).join(" ");
  }
  if (datos && typeof datos === "object") {
    const mensaje = datos.mensaje ?? datos.detail ?? datos.error;
    if (mensaje) return extraerMensajeEliminacion(mensaje);
    return Object.values(datos)
      .map(extraerMensajeEliminacion)
      .filter(Boolean)
      .join(" ");
  }
  return "";
}

function crearErrorEliminacionUsuario(error, operacion) {
  if (!axios.isAxiosError(error)) throw error;

  const estado = error.response?.status;
  const datos = error.response?.data;
  const detalle = extraerMensajeEliminacion(datos);
  let mensaje = detalle || `No se pudo ${operacion}.`;

  if (!error.response) {
    mensaje =
      "No fue posible conectarse al servidor. Comprueba tu conexión e inténtalo nuevamente.";
  } else if (estado === 401) {
    mensaje = "Tu sesión ha vencido. Inicia sesión nuevamente.";
  } else if (estado === 403) {
    mensaje = detalle || "No tienes permiso para eliminar esta cuenta.";
  } else if (estado === 404) {
    mensaje = "La cuenta ya no existe o no está disponible.";
  } else if (estado >= 500) {
    mensaje = "El servidor no pudo completar la operación. Inténtalo más tarde.";
  }

  const errorSolicitud = new Error(mensaje, { cause: error });
  errorSolicitud.estadoHttp = estado;
  errorSolicitud.codigo = datos?.codigo;
  errorSolicitud.datosRespuesta = datos;
  throw errorSolicitud;
}

export async function consultarPrevisionEliminacionUsuario({
  id,
  token,
  rolActivo,
}) {
  if (!id) throw new Error("No se indicó la cuenta que se desea eliminar.");
  if (!token) throw new Error("Inicia sesión para consultar esta operación.");
  if (!rolActivo) {
    throw new Error("Selecciona un rol activo antes de consultar usuarios.");
  }

  try {
    const respuesta = await axios.get(
      `${RUTA_CONSULTAR_USUARIOS}${encodeURIComponent(id)}/eliminacion/`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
          "X-Rol-Activo": rolActivo,
        },
      },
    );
    if (typeof respuesta.data?.puede_continuar !== "boolean") {
      throw new Error(
        "El servidor no devolvió la previsión de eliminación esperada.",
      );
    }
    return respuesta.data;
  } catch (error) {
    if (error instanceof Error && !axios.isAxiosError(error)) throw error;
    crearErrorEliminacionUsuario(error, "consultar la eliminación de la cuenta");
  }
}

export async function eliminarCuentaUsuario({ id, token, rolActivo }) {
  if (!id) throw new Error("No se indicó la cuenta que se desea eliminar.");
  if (!token) throw new Error("Inicia sesión para eliminar esta cuenta.");
  if (!rolActivo) {
    throw new Error("Selecciona un rol activo antes de eliminar usuarios.");
  }

  try {
    const respuesta = await axios.delete(
      `${RUTA_CONSULTAR_USUARIOS}${encodeURIComponent(id)}/`,
      {
        headers: {
          Authorization: `Bearer ${token}`,
          "X-Rol-Activo": rolActivo,
        },
      },
    );
    return respuesta.data;
  } catch (error) {
    crearErrorEliminacionUsuario(error, "eliminar o desactivar la cuenta");
  }
}

function crearErrorEdicionUsuario(error, operacion) {
  if (!axios.isAxiosError(error)) {
    throw error;
  }

  const estado = error.response?.status;
  const datos = error.response?.data;

  const { erroresCampo, erroresGenerales } = extraerErroresCrearUsuario(datos);

  traducirErroresEdicion(erroresCampo);
  traducirErroresEdicion(erroresGenerales);

  let mensaje;

  if (!error.response) {
    mensaje =
      "No fue posible conectarse al servidor. Comprueba tu conexión e inténtalo nuevamente.";
  } else if (estado === 401) {
    mensaje = "Tu sesión no es válida o ha vencido. Inicia sesión nuevamente.";
  } else if (estado === 403) {
    mensaje = `No tienes permisos para ${operacion}.`;
  } else if (estado === 404) {
    mensaje =
      "El usuario que intentas consultar o editar no existe o ya no está disponible.";
  } else if (estado >= 500) {
    mensaje =
      "El servidor no pudo completar la operación. Inténtalo más tarde.";
  } else {
    mensaje =
      erroresGenerales.join(" ") ||
      (Object.keys(erroresCampo).length > 0
        ? "El servidor rechazó algunos datos. Revisa los campos indicados."
        : `No se pudo ${operacion}. Revisa los datos e inténtalo nuevamente.`);
  }

  const errorSolicitud = new Error(mensaje, {
    cause: error,
  });

  errorSolicitud.erroresCampo = erroresCampo;
  errorSolicitud.erroresGenerales = erroresGenerales;
  errorSolicitud.estadoHttp = estado;

  return errorSolicitud;
}

function traducirErroresEdicion(errores) {
  const traducciones = {
    "This field may not be blank.": "Este campo no puede estar vacío.",
    "This field is required.": "Este campo es obligatorio.",
    "Enter a valid email address.": "Ingresa un correo electrónico válido.",
    "Not a valid string.": "Ingresa un texto válido.",
    "Not a valid list.": "Selecciona una lista válida de roles.",
  };

  for (const [campo, mensajes] of Object.entries(errores)) {
    errores[campo] = mensajes.map(
      (mensaje) => traducciones[mensaje] ?? mensaje,
    );
  }
}

export async function obtenerUsuarioPorId({ id, token, rolActivo }) {
  if (!id) {
    throw new Error("No se indicó el usuario que se desea consultar.");
  }

  if (!token) {
    throw new Error("Inicia sesión para consultar esta cuenta.");
  }

  if (!rolActivo) {
    throw new Error(
      "No se pudo determinar el rol de acceso para consultar esta cuenta.",
    );
  }

  try {
    const respuesta = await axios.get(
      `${RUTA_CONSULTAR_USUARIOS}${encodeURIComponent(id)}/`,
      {
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
          "X-Rol-Activo": rolActivo,
        },
      },
    );

    return respuesta.data;
  } catch (error) {
    throw crearErrorEdicionUsuario(error, "consultar los datos del usuario");
  }
}

export async function actualizarUsuario({
  id,
  idUsuarioSesion,
  token,
  rolActivo,
  nombre,
  apellido,
  correo,
  institucion,
  contrasena,
  roles,
}) {
  if (!id) {
    throw new Error("No se indicó el usuario que se desea actualizar.");
  }

  if (!token) {
    throw new Error("Inicia sesión para actualizar esta cuenta.");
  }

  if (!rolActivo) {
    throw new Error(
      "No se pudo determinar el rol de acceso para actualizar esta cuenta.",
    );
  }

  // Construye únicamente los campos personales permitidos.
  const datosActualizacion = {
    first_name: nombre.trim(),
    last_name: apellido.trim(),
    email: correo.trim().toLowerCase(),
    institucion: institucion.trim(),
  };

  // Nunca se envía una contraseña vacía.
  if (contrasena?.trim()) {
    datosActualizacion.password = contrasena;
  }

  const editaOtraCuenta =
    idUsuarioSesion !== undefined &&
    idUsuarioSesion !== null &&
    String(id) !== String(idUsuarioSesion);

  const puedeAsignarRoles = ["ADMIN", "COMITE"].includes(rolActivo);

  /*
   * CA-028:
   * Los roles únicamente pueden incluirse si:
   * 1. Se está editando otra cuenta.
   * 2. El rol activo es ADMIN o COMITE.
   *
   * Si se edita la cuenta propia, roles no se agrega
   * al objeto enviado mediante PATCH.
   */
  if (editaOtraCuenta && puedeAsignarRoles && Array.isArray(roles)) {
    datosActualizacion.roles = roles;
  }

  try {
    const respuesta = await axios.patch(
      `${RUTA_CONSULTAR_USUARIOS}${encodeURIComponent(id)}/`,
      datosActualizacion,
      {
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
          "X-Rol-Activo": rolActivo,
        },
      },
    );

    return respuesta.data;
  } catch (error) {
    throw crearErrorEdicionUsuario(error, "actualizar los datos del usuario");
  }
}
