import axios from "axios";
import {
  RUTA_CONFERENCIAS,
  crearErrorAgenda,
  opcionesAutenticadas,
} from "./clienteAgenda";

// SDGC-296 (HU-023): modificar el artículo asignado a una presentación.
//
// CONTRATO
//   GET   /api/conferencias/{id}/articulos-disponibles-agenda/   (ya existe, SDGC-297)
//   200: [{ id, titulo, id_linea, linea, autores: [...] }]   (puede venir paginado: { results: [...] })
//
//   PATCH /api/conferencias/{id}/agenda/presentaciones/{id_presentacion}/   (SUPUESTO: a confirmar con backend)
//   body: { id_articulo }
//   200: presentación actualizada · 400: { agenda: [problemas] } · 403: sin permiso

export async function consultarArticulosDisponibles(idConferencia, token) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/articulos-disponibles-agenda/`;
  try {
    const respuesta = await axios.get(url, opcionesAutenticadas(token));
    const datos = respuesta.data;
    return Array.isArray(datos) ? datos : (datos?.results ?? []);
  } catch (error) {
    crearErrorAgenda(error, "No se pudieron consultar los artículos disponibles.");
  }
}

export async function reasignarArticuloPresentacion(
  idConferencia,
  idPresentacion,
  idArticulo,
  token,
) {
  const url = `${RUTA_CONFERENCIAS}${idConferencia}/agenda/presentaciones/${idPresentacion}/`;
  try {
    const respuesta = await axios.patch(
      url,
      { id_articulo: idArticulo },
      opcionesAutenticadas(token),
    );
    return respuesta.data;
  } catch (error) {
    crearErrorAgenda(error, "No se pudo cambiar el artículo de la presentación.");
  }
}
