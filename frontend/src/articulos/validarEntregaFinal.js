import { validarArchivoPdf } from "./validarArchivoPdf";

export async function validarDocumentosEntregaFinal({
  versionFinal,
  cesionFirmada,
}) {
  const [errorVersionFinal, errorCesionFirmada] = await Promise.all([
    versionFinal
      ? validarArchivoPdf(versionFinal)
      : Promise.resolve("Adjunta el PDF de la versión final del artículo."),
    cesionFirmada
      ? validarArchivoPdf(cesionFirmada)
      : Promise.resolve("Adjunta el formato de derechos firmado."),
  ]);

  return {
    versionFinal: errorVersionFinal,
    cesionFirmada: errorCesionFirmada,
  };
}
