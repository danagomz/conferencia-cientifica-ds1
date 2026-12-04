export function validarFormularioEvaluacion({
  calificaciones,
  comentarios,
  decision,
  dimensiones,
}) {
  const errores = {};

  const dimensionesSinCalificar = dimensiones.filter((dimension) => {
    const valor = Number(calificaciones[dimension]);
    return !Number.isInteger(valor) || valor < 1 || valor > 5;
  });

  if (dimensionesSinCalificar.length > 0) {
    errores.calificaciones =
      "Debe calificar todas las dimensiones con un valor de 1 a 5.";
  }

  if (!String(comentarios ?? "").trim()) {
    errores.comentarios = "Los comentarios generales son obligatorios.";
  }

  if (!["ACEPTAR", "RECHAZAR"].includes(decision)) {
    errores.decision = "Debe seleccionar aceptar o rechazar.";
  }

  return errores;
}
