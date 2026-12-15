import axios from "axios";
import {
  RUTA_CONFERENCIAS,
  opcionesAutenticadas,
  crearErrorAgenda,
} from "./clienteAgenda";
import { consultarAgendaEdicion } from "./solicitudesEdicionAgenda";

export async function listarConferenciasAgendaGeneral(token) {
  try {
    const configuracion = token ? opcionesAutenticadas(token) : {};
    const { data } = await axios.get(RUTA_CONFERENCIAS, configuracion);
    if (Array.isArray(data)) return data;
    if (Array.isArray(data?.results)) return data.results;
    if (Array.isArray(data?.conferencias)) return data.conferencias;
    return [];
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 404) {
      return [];
    }
    crearErrorAgenda(
      error,
      "No fue posible cargar las conferencias disponibles.",
    );
  }
}

export async function consultarAgendaGeneralPublicada({
  token,
  idConferencia,
}) {
  if (!idConferencia) return null;

  try {
    const agenda = await consultarAgendaEdicion(token, idConferencia);
    if (!agenda) return null;
    const estaPublicada =
      String(agenda.estado || "").toUpperCase() === "PUBLICADA";
    return estaPublicada ? agenda : null;
  } catch (error) {
    if (error?.estadoHttp === 404) return null;
    throw error;
  }
}
