(function () {
  "use strict";

  const CLAVE_COOKIES = "gorra_cookies_v1";
  const banner = document.getElementById("gorra-cookies-banner");
  const btnAceptar = document.getElementById("gorra-cookies-aceptar");

  if (!banner || !btnAceptar) {
    return;
  }

  function yaAceptado() {
    try {
      return window.localStorage.getItem(CLAVE_COOKIES) === "aceptado";
    } catch (_err) {
      return false;
    }
  }

  function guardarAceptacion() {
    try {
      window.localStorage.setItem(CLAVE_COOKIES, "aceptado");
    } catch (_err) {
      // Si el navegador bloquea localStorage, oculta el aviso en la sesión actual.
    }
  }

  if (!yaAceptado()) {
    banner.hidden = false;
  }

  btnAceptar.addEventListener("click", () => {
    guardarAceptacion();
    banner.hidden = true;
  });
})();
