(function () {
  "use strict";

  const modal = document.getElementById("gorra-modal");
  if (!modal) {
    return;
  }

  const FETCH_TIMEOUT_MS = 8000;
  const MAX_FOTOS = 50;
  const HOSTS_WHATSAPP = new Set(["wa.me", "api.whatsapp.com"]);
  const SELECTOR_ENFOCABLES =
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  const dialogo = modal.querySelector(".gorra-modal-dialogo");
  const visor = modal.querySelector(".gorra-modal-visor");
  const cargandoEl = document.getElementById("gorra-modal-cargando");
  const imagen = document.getElementById("gorra-modal-img");
  const titulo = document.getElementById("gorra-modal-titulo");
  const precio = document.getElementById("gorra-modal-precio");
  const whatsapp = document.getElementById("gorra-modal-whatsapp");
  const miniaturasCont = document.getElementById("gorra-modal-miniaturas");
  const contador = document.getElementById("gorra-modal-contador");
  const btnPrev = modal.querySelector(".gorra-modal-prev");
  const btnNext = modal.querySelector(".gorra-modal-next");
  const btnCerrar = modal.querySelector(".gorra-modal-cerrar");
  const carritoModal = document.getElementById("gorra-carrito-modal");
  const toastEl = document.getElementById("gorra-carrito-toast");

  const cacheFotos = new Map();
  let fotosActuales = [];
  let indiceActual = 0;
  let nombreActual = "";
  let ultimoFoco = null;
  let solicitudActiva = 0;
  let controladorActivo = null;
  let toqueInicioX = null;
  let toqueInicioY = null;

  function esUrlMismoOrigenSegura(valor) {
    if (typeof valor !== "string") {
      return false;
    }
    const limpia = valor.trim();
    if (!limpia || limpia.startsWith("//")) {
      return false;
    }
    try {
      const parsed = new URL(limpia, window.location.origin);
      return (
        parsed.origin === window.location.origin &&
        (parsed.protocol === "http:" || parsed.protocol === "https:") &&
        parsed.pathname.startsWith("/")
      );
    } catch (_err) {
      return false;
    }
  }

  function esUrlWhatsappSegura(valor) {
    if (typeof valor !== "string") {
      return false;
    }
    try {
      const parsed = new URL(valor.trim());
      return parsed.protocol === "https:" && HOSTS_WHATSAPP.has(parsed.hostname);
    } catch (_err) {
      return false;
    }
  }

  function sanearFoto(item) {
    if (!item || typeof item !== "object") {
      return null;
    }
    const url = esUrlMismoOrigenSegura(item.url) ? item.url.trim() : "";
    if (!url) {
      return null;
    }
    const miniatura = esUrlMismoOrigenSegura(item.miniatura)
      ? item.miniatura.trim()
      : url;
    return { url, miniatura };
  }

  function obtenerEnfocables(contenedor) {
    if (!contenedor) {
      return [];
    }
    return Array.from(contenedor.querySelectorAll(SELECTOR_ENFOCABLES)).filter(
      (el) => !el.hidden && el.offsetParent !== null
    );
  }

  function manejarTrampaFoco(evento) {
    if (evento.key !== "Tab" || modal.hidden) {
      return;
    }
    const enfocables = obtenerEnfocables(dialogo);
    if (!enfocables.length) {
      return;
    }
    const primero = enfocables[0];
    const ultimo = enfocables[enfocables.length - 1];
    if (evento.shiftKey && document.activeElement === primero) {
      evento.preventDefault();
      ultimo.focus();
    } else if (!evento.shiftKey && document.activeElement === ultimo) {
      evento.preventDefault();
      primero.focus();
    }
  }

  function mostrarFoto(indice) {
    if (!fotosActuales.length) {
      return;
    }
    const total = fotosActuales.length;
    indiceActual = ((indice % total) + total) % total;
    const foto = fotosActuales[indiceActual];
    if (esUrlMismoOrigenSegura(foto.url)) {
      imagen.src = foto.url;
    }
    imagen.alt = `${nombreActual} — foto ${indiceActual + 1} de ${total}`;

    const varias = total > 1;
    btnPrev.hidden = !varias;
    btnNext.hidden = !varias;
    contador.hidden = !varias;
    miniaturasCont.hidden = !varias;
    if (varias) {
      contador.textContent = `${indiceActual + 1} / ${total}`;
      const botones = miniaturasCont.querySelectorAll(".gorra-modal-miniatura");
      botones.forEach((btn, idx) => {
        const activa = idx === indiceActual;
        btn.classList.toggle("gorra-modal-miniatura-activa", activa);
        btn.setAttribute("aria-pressed", activa ? "true" : "false");
      });
    }
  }

  function renderizarMiniaturas() {
    miniaturasCont.replaceChildren();
    if (fotosActuales.length <= 1) {
      miniaturasCont.hidden = true;
      return;
    }
    fotosActuales.forEach((foto, idx) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gorra-modal-miniatura";
      btn.setAttribute("aria-label", `Ver foto ${idx + 1} de ${fotosActuales.length}`);
      btn.setAttribute("aria-pressed", idx === 0 ? "true" : "false");

      const img = document.createElement("img");
      img.src = foto.miniatura || foto.url;
      img.alt = "";
      img.width = 64;
      img.height = 64;
      img.loading = "lazy";
      img.decoding = "async";
      img.className = "gorra-modal-miniatura-img";
      btn.appendChild(img);

      btn.addEventListener("click", () => mostrarFoto(idx));
      miniaturasCont.appendChild(btn);
    });
  }

  async function cargarFotos(url, respaldo) {
    if (!esUrlMismoOrigenSegura(url)) {
      return [respaldo];
    }
    if (cacheFotos.has(url)) {
      return cacheFotos.get(url);
    }
    if (controladorActivo) {
      controladorActivo.abort();
    }
    const controlador = new AbortController();
    controladorActivo = controlador;
    const temporizador = window.setTimeout(() => controlador.abort(), FETCH_TIMEOUT_MS);

    try {
      const respuesta = await fetch(url, {
        headers: { Accept: "application/json" },
        signal: controlador.signal,
        credentials: "same-origin",
      });
      if (!respuesta.ok) {
        return [respaldo];
      }
      const datos = await respuesta.json();
      const crudas = Array.isArray(datos && datos.fotos)
        ? datos.fotos.slice(0, MAX_FOTOS)
        : [];
      const limpias = crudas.map(sanearFoto).filter(Boolean);
      const lista = limpias.length ? limpias : [respaldo];
      cacheFotos.set(url, lista);
      return lista;
    } finally {
      window.clearTimeout(temporizador);
      if (controladorActivo === controlador) {
        controladorActivo = null;
      }
    }
  }

  async function abrirModal(tarjeta) {
    ultimoFoco = document.activeElement;
    solicitudActiva += 1;
    const miSolicitud = solicitudActiva;

    nombreActual = (tarjeta.dataset.gorraNombre || "").slice(0, 120);
    modal.dataset.gorraSlug = (tarjeta.dataset.gorraSlug || "").slice(0, 140);
    const miniaturaRaw = tarjeta.dataset.gorraMiniatura || "";
    const miniatura = esUrlMismoOrigenSegura(miniaturaRaw) ? miniaturaRaw.trim() : "";
    const fotosUrl = tarjeta.dataset.gorraFotosUrl || "";
    const whatsappUrl = esUrlWhatsappSegura(tarjeta.dataset.gorraWhatsapp || "")
      ? tarjeta.dataset.gorraWhatsapp.trim()
      : "https://wa.me/";

    titulo.textContent = nombreActual;
    precio.textContent = (tarjeta.dataset.gorraPrecio || "").slice(0, 40);
    whatsapp.href = whatsappUrl;

    const respaldo = { url: miniatura, miniatura: miniatura };
    fotosActuales = miniatura ? [respaldo] : [];
    renderizarMiniaturas();
    mostrarFoto(0);

    modal.hidden = false;
    if (toastEl) {
      toastEl.hidden = true;
    }
    document.body.classList.add("gorra-sin-scroll");
    modal.dispatchEvent(new CustomEvent("gorra:modal-abierto", { bubbles: true }));
    if (btnCerrar) {
      btnCerrar.focus();
    }

    if (!fotosUrl || !esUrlMismoOrigenSegura(fotosUrl)) {
      return;
    }
    if (cargandoEl) {
      cargandoEl.hidden = false;
    }
    try {
      const fotos = await cargarFotos(fotosUrl, respaldo);
      if (miSolicitud !== solicitudActiva || modal.hidden) {
        return;
      }
      const validas = fotos.filter((f) => f && esUrlMismoOrigenSegura(f.url));
      if (validas.length) {
        fotosActuales = validas;
        renderizarMiniaturas();
        mostrarFoto(0);
      }
    } catch (_err) {
      // Mantiene la miniatura de respaldo si falla la red o expira el timeout.
    } finally {
      if (cargandoEl && miSolicitud === solicitudActiva) {
        cargandoEl.hidden = true;
      }
    }
  }

  function cerrarModal() {
    if (modal.hidden) {
      return;
    }
    if (controladorActivo) {
      controladorActivo.abort();
      controladorActivo = null;
    }
    if (cargandoEl) {
      cargandoEl.hidden = true;
    }
    modal.hidden = true;
    if (!carritoModal || carritoModal.hidden) {
      document.body.classList.remove("gorra-sin-scroll");
    }
    if (ultimoFoco && typeof ultimoFoco.focus === "function") {
      ultimoFoco.focus();
    }
    ultimoFoco = null;
  }

  document.addEventListener("click", (evento) => {
    const heroDisparador = evento.target.closest("[data-gorra-hero-slug]");
    if (heroDisparador) {
      const heroSlug = heroDisparador.dataset.gorraHeroSlug || "";
      const tarjetaHero = Array.from(document.querySelectorAll(".gorra-card")).find(
        (el) => el.dataset.gorraSlug === heroSlug
      );
      if (tarjetaHero) {
        abrirModal(tarjetaHero);
      }
      return;
    }

    const disparador = evento.target.closest(
      ".gorra-card-media, .gorra-card-abrir, .gorra-card-titulo"
    );
    if (!disparador) {
      return;
    }
    const tarjeta = disparador.closest(".gorra-card");
    if (tarjeta) {
      abrirModal(tarjeta);
    }
  });

  if (visor) {
    visor.addEventListener(
      "touchstart",
      (evento) => {
        if (evento.touches.length !== 1) {
          toqueInicioX = null;
          toqueInicioY = null;
          return;
        }
        toqueInicioX = evento.touches[0].clientX;
        toqueInicioY = evento.touches[0].clientY;
      },
      { passive: true }
    );

    visor.addEventListener(
      "touchend",
      (evento) => {
        if (
          toqueInicioX === null ||
          toqueInicioY === null ||
          fotosActuales.length <= 1 ||
          !evento.changedTouches.length
        ) {
          toqueInicioX = null;
          toqueInicioY = null;
          return;
        }
        const deltaX = evento.changedTouches[0].clientX - toqueInicioX;
        const deltaY = evento.changedTouches[0].clientY - toqueInicioY;
        toqueInicioX = null;
        toqueInicioY = null;
        if (Math.abs(deltaX) > 40 && Math.abs(deltaX) > Math.abs(deltaY)) {
          mostrarFoto(deltaX < 0 ? indiceActual + 1 : indiceActual - 1);
        }
      },
      { passive: true }
    );
  }

  btnCerrar.addEventListener("click", cerrarModal);
  btnPrev.addEventListener("click", () => mostrarFoto(indiceActual - 1));
  btnNext.addEventListener("click", () => mostrarFoto(indiceActual + 1));

  modal.addEventListener("click", (evento) => {
    if (evento.target === modal) {
      cerrarModal();
    }
  });

  document.addEventListener("keydown", (evento) => {
    if (modal.hidden) {
      return;
    }
    if (evento.key === "Escape") {
      cerrarModal();
    } else if (evento.key === "Tab") {
      manejarTrampaFoco(evento);
    } else if (evento.key === "ArrowLeft" && fotosActuales.length > 1) {
      mostrarFoto(indiceActual - 1);
    } else if (evento.key === "ArrowRight" && fotosActuales.length > 1) {
      mostrarFoto(indiceActual + 1);
    }
  });
})();
