(function () {
  "use strict";

  const UMBRAL_SCROLL = 360;
  const boton = document.getElementById("gorra-subir");
  if (!boton) {
    return;
  }

  function actualizarVisibilidad() {
    boton.hidden = window.scrollY <= UMBRAL_SCROLL;
  }

  boton.addEventListener("click", function () {
    const reducirMovimiento =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({
      top: 0,
      behavior: reducirMovimiento ? "auto" : "smooth",
    });
  });

  window.addEventListener("scroll", actualizarVisibilidad, { passive: true });
  actualizarVisibilidad();
})();
