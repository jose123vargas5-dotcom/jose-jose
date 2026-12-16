(function () {
  "use strict";

  const formulario = document.getElementById("carga-multiple-form");
  const inputArchivos = document.getElementById("id_archivos");
  const botonEnviar = document.getElementById("carga-multiple-submit");

  if (!formulario || !inputArchivos || !botonEnviar) {
    return;
  }

  const maxArchivos = Number.parseInt(formulario.dataset.maxArchivos || "10", 10) || 10;
  let enviando = false;

  inputArchivos.addEventListener("change", () => {
    const cantidad = inputArchivos.files ? inputArchivos.files.length : 0;
    if (cantidad > maxArchivos) {
      inputArchivos.setCustomValidity(
        `Puedes seleccionar un máximo de ${maxArchivos} fotos por envío.`
      );
    } else {
      inputArchivos.setCustomValidity("");
    }
  });

  formulario.addEventListener("submit", (evento) => {
    if (enviando) {
      evento.preventDefault();
      return;
    }
    const cantidad = inputArchivos.files ? inputArchivos.files.length : 0;
    if (cantidad > maxArchivos) {
      inputArchivos.setCustomValidity(
        `Puedes seleccionar un máximo de ${maxArchivos} fotos por envío.`
      );
      inputArchivos.reportValidity();
      evento.preventDefault();
      return;
    }
    inputArchivos.setCustomValidity("");
    if (!formulario.checkValidity()) {
      evento.preventDefault();
      return;
    }
    enviando = true;
    botonEnviar.disabled = true;
    botonEnviar.value = "Cargando fotos...";
  });
})();
