(function () {
  "use strict";

  const CLAVE_STORAGE = "gorra_carrito_v1";
  const MAX_ITEMS_CARRITO = 50;
  const MAX_CANTIDAD_ITEM = 50;
  const MAX_PRECIO_CLP = 999999999;
  const SLUG_RE = /^[a-zA-Z0-9_-]{1,140}$/;
  const CONTROL_RE = /[\x00-\x1f\x7f-\x9f]/g;
  const HOSTS_WHATSAPP = new Set(["wa.me", "api.whatsapp.com"]);
  const SELECTOR_ENFOCABLES =
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

  const carritoModal = document.getElementById("gorra-carrito-modal");
  const listaEl = document.getElementById("gorra-carrito-lista");
  const vacioEl = document.getElementById("gorra-carrito-vacio");
  const resumenEl = document.getElementById("gorra-carrito-resumen");
  const cantidadEl = document.getElementById("gorra-carrito-cantidad");
  const totalEl = document.getElementById("gorra-carrito-total");
  const whatsappEl = document.getElementById("gorra-carrito-whatsapp");
  const btnVaciar = document.getElementById("gorra-carrito-vaciar");
  const btnCerrar = document.querySelector(".gorra-carrito-cerrar");
  const btnAviso = document.getElementById("gorra-carrito-boton-aviso");
  const contadorAviso = document.getElementById("gorra-carrito-contador-aviso");
  const btnFlotante = document.getElementById("gorra-carrito-flotante");
  const contadorFlotante = document.getElementById("gorra-carrito-contador-flotante");
  const toastEl = document.getElementById("gorra-carrito-toast");
  const galeriaModal = document.getElementById("gorra-modal");
  const btnModalCarrito = document.getElementById("gorra-modal-agregar-carrito");

  if (!carritoModal || !listaEl) {
    return;
  }

  const dialogoCarrito = carritoModal.querySelector(".gorra-carrito-dialogo");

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

  function esUrlImagenSegura(valor) {
    if (typeof valor !== "string") {
      return false;
    }
    const limpia = valor.trim();
    if (!limpia || limpia.startsWith("//")) {
      return false;
    }
    try {
      const parsed = new URL(limpia, window.location.origin);
      if (
        parsed.origin !== window.location.origin ||
        (parsed.protocol !== "http:" && parsed.protocol !== "https:")
      ) {
        return false;
      }
      return (
        parsed.pathname.startsWith("/media/") ||
        parsed.pathname.startsWith("/static/")
      );
    } catch (_err) {
      return false;
    }
  }

  const whatsappBaseRaw = carritoModal.dataset.whatsappBase || "https://wa.me/";
  const whatsappBase = esUrlWhatsappSegura(whatsappBaseRaw)
    ? whatsappBaseRaw.trim()
    : "https://wa.me/";

  function sanearEntero(valor, minimo, maximo, respaldo) {
    const num = Number(valor);
    if (!Number.isFinite(num)) {
      return respaldo;
    }
    const entero = Math.floor(num);
    return Math.min(maximo, Math.max(minimo, entero));
  }

  function sanearItem(raw) {
    if (!raw || typeof raw !== "object") {
      return null;
    }
    const slug = typeof raw.slug === "string" ? raw.slug.trim() : "";
    if (!SLUG_RE.test(slug)) {
      return null;
    }
    const nombreBruto = typeof raw.nombre === "string" ? raw.nombre : "";
    const nombre = nombreBruto.replace(CONTROL_RE, " ").trim().slice(0, 120);
    if (!nombre) {
      return null;
    }
    const precioNum = sanearEntero(raw.precioNum, 0, MAX_PRECIO_CLP, 0);
    const cantidad = sanearEntero(raw.cantidad, 1, MAX_CANTIDAD_ITEM, 1);
    const miniatura = esUrlImagenSegura(raw.miniatura) ? raw.miniatura.trim() : "";
    return {
      slug,
      nombre,
      precioNum,
      miniatura,
      cantidad,
    };
  }

  let items = cargarDesdeStorage();
  let ultimoFoco = null;
  let timerToast = null;

  function mostrarToast(mensaje) {
    if (!toastEl || !mensaje) {
      return;
    }
    toastEl.textContent = mensaje;
    toastEl.hidden = false;
    if (timerToast) {
      window.clearTimeout(timerToast);
    }
    timerToast = window.setTimeout(() => {
      toastEl.hidden = true;
      timerToast = null;
    }, 2200);
  }

  function cargarDesdeStorage() {
    try {
      const crudo = window.localStorage.getItem(CLAVE_STORAGE);
      if (!crudo) {
        return [];
      }
      const parsed = JSON.parse(crudo);
      if (!Array.isArray(parsed)) {
        return [];
      }
      const vistos = new Set();
      const resultado = [];
      for (const entrada of parsed) {
        if (resultado.length >= MAX_ITEMS_CARRITO) {
          break;
        }
        const limpio = sanearItem(entrada);
        if (limpio && !vistos.has(limpio.slug)) {
          vistos.add(limpio.slug);
          resultado.push(limpio);
        }
      }
      return resultado;
    } catch (_err) {
      return [];
    }
  }

  function guardarEnStorage() {
    try {
      window.localStorage.setItem(CLAVE_STORAGE, JSON.stringify(items));
    } catch (_err) {
      // Si el navegador restringe localStorage, opera en memoria.
    }
  }

  function formatearClp(valor) {
    const entero = sanearEntero(valor, 0, Number.MAX_SAFE_INTEGER, 0);
    return "$" + String(entero).replace(/\B(?=(\d{3})+(?!\d))/g, ".") + " CLP";
  }

  function parsearPrecio(texto) {
    const soloDigitos = String(texto || "").replace(/[^\d]/g, "");
    return sanearEntero(soloDigitos, 0, MAX_PRECIO_CLP, 0);
  }

  function datosDesdeTarjeta(tarjeta) {
    return sanearItem({
      slug: tarjeta.dataset.gorraSlug || "",
      nombre: tarjeta.dataset.gorraNombre || "",
      precioNum: parsearPrecio(tarjeta.dataset.gorraPrecioNum),
      miniatura: tarjeta.dataset.gorraMiniatura || "",
      cantidad: 1,
    });
  }

  function buscarIndice(slug) {
    return items.findIndex((item) => item.slug === slug);
  }

  function alternarGorra(datos) {
    if (!datos || !datos.slug) {
      return;
    }
    const idx = buscarIndice(datos.slug);
    let mensaje = "";
    if (idx >= 0) {
      items.splice(idx, 1);
      mensaje = `COD. ${datos.nombre} quitada de tu consulta.`;
    } else if (items.length < MAX_ITEMS_CARRITO) {
      items.push(datos);
      mensaje = `COD. ${datos.nombre} agregada a tu consulta.`;
    }
    guardarEnStorage();
    sincronizarUI();
    if (mensaje) {
      mostrarToast(mensaje);
    }
  }

  function cambiarCantidad(slug, delta) {
    const idx = buscarIndice(slug);
    if (idx < 0) {
      return;
    }
    const nueva = sanearEntero(items[idx].cantidad, 1, MAX_CANTIDAD_ITEM, 1) + delta;
    if (nueva <= 0) {
      items.splice(idx, 1);
    } else {
      items[idx].cantidad = Math.min(MAX_CANTIDAD_ITEM, nueva);
    }
    guardarEnStorage();
    sincronizarUI();
  }

  function quitarItem(slug) {
    const idx = buscarIndice(slug);
    if (idx < 0) {
      return;
    }
    items.splice(idx, 1);
    guardarEnStorage();
    sincronizarUI();
  }

  function construirEnlaceWhatsapp(totalEstimado) {
    if (!items.length) {
      return whatsappBase;
    }
    const lineas = ["Hola, me interesan las siguientes gorras del catálogo:"];
    items.forEach((item) => {
      const cant = sanearEntero(item.cantidad, 1, MAX_CANTIDAD_ITEM, 1);
      const subtotal = sanearEntero(item.precioNum, 0, MAX_PRECIO_CLP, 0) * cant;
      lineas.push(
        `- COD. ${item.nombre} (x${cant}) — ${formatearClp(subtotal)}`
      );
    });
    lineas.push(`Total estimado: ${formatearClp(totalEstimado)}`);
    const enlace = `${whatsappBase}?text=${encodeURIComponent(lineas.join("\n"))}`;
    return esUrlWhatsappSegura(enlace) ? enlace : "https://wa.me/";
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
    if (evento.key !== "Tab" || carritoModal.hidden) {
      return;
    }
    const enfocables = obtenerEnfocables(dialogoCarrito);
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

  function actualizarBotonModalGaleria() {
    if (!btnModalCarrito || !galeriaModal) {
      return;
    }
    const slug = galeriaModal.dataset.gorraSlug || "";
    const enCarrito = Boolean(slug && buscarIndice(slug) >= 0);
    btnModalCarrito.textContent = enCarrito
      ? "✓ En tu consulta"
      : "+ Agregar a consulta";
    btnModalCarrito.classList.toggle("gorra-card-carrito-activo", enCarrito);
    btnModalCarrito.setAttribute("aria-pressed", enCarrito ? "true" : "false");
  }

  function actualizarBotonesTarjetas() {
    const tarjetas = document.querySelectorAll(".gorra-card");
    tarjetas.forEach((tarjeta) => {
      const slug = tarjeta.dataset.gorraSlug || "";
      const boton = tarjeta.querySelector(".gorra-card-carrito");
      if (!boton) {
        return;
      }
      const nombre = tarjeta.dataset.gorraNombre || "";
      const enCarrito = Boolean(slug && buscarIndice(slug) >= 0);
      boton.textContent = enCarrito
        ? "✓ En tu consulta"
        : "Añadir a mi consulta";
      boton.setAttribute(
        "aria-label",
        enCarrito
          ? `En tu consulta: ${nombre}`
          : `Añadir a mi consulta: ${nombre}`
      );
      boton.classList.toggle("gorra-card-carrito-activo", enCarrito);
      boton.setAttribute("aria-pressed", enCarrito ? "true" : "false");
    });
  }

  function renderizarListaModal() {
    listaEl.replaceChildren();
    const tieneItems = items.length > 0;
    vacioEl.hidden = tieneItems;
    listaEl.hidden = !tieneItems;
    resumenEl.hidden = !tieneItems;

    let totalUnidades = 0;
    let totalClp = 0;

    items.forEach((item) => {
      const cant = sanearEntero(item.cantidad, 1, MAX_CANTIDAD_ITEM, 1);
      const precioUnit = sanearEntero(item.precioNum, 0, MAX_PRECIO_CLP, 0);
      totalUnidades += cant;
      totalClp += precioUnit * cant;

      const li = document.createElement("li");
      li.className = "gorra-carrito-item";

      if (esUrlImagenSegura(item.miniatura)) {
        const img = document.createElement("img");
        img.src = item.miniatura;
        img.alt = item.nombre;
        img.width = 56;
        img.height = 56;
        img.loading = "lazy";
        img.decoding = "async";
        img.className = "gorra-carrito-item-img";
        li.appendChild(img);
      }

      const info = document.createElement("div");
      info.className = "gorra-carrito-item-info";

      const nombre = document.createElement("p");
      nombre.className = "gorra-carrito-item-nombre";
      nombre.textContent = `COD. ${item.nombre}`;
      info.appendChild(nombre);

      const precio = document.createElement("p");
      precio.className = "gorra-carrito-item-precio";
      precio.textContent = `${formatearClp(precioUnit)} c/u`;
      info.appendChild(precio);
      li.appendChild(info);

      const controles = document.createElement("div");
      controles.className = "gorra-carrito-item-controles";

      const btnRestar = document.createElement("button");
      btnRestar.type = "button";
      btnRestar.className = "gorra-boton gorra-carrito-btn-cant";
      btnRestar.textContent = "-";
      btnRestar.setAttribute("aria-label", `Disminuir cantidad de ${item.nombre}`);
      btnRestar.dataset.carritoRestar = item.slug;

      const spanCant = document.createElement("span");
      spanCant.className = "gorra-carrito-item-cant";
      spanCant.textContent = String(cant);

      const btnSumar = document.createElement("button");
      btnSumar.type = "button";
      btnSumar.className = "gorra-boton gorra-carrito-btn-cant";
      btnSumar.textContent = "+";
      btnSumar.setAttribute("aria-label", `Aumentar cantidad de ${item.nombre}`);
      btnSumar.dataset.carritoSumar = item.slug;

      const btnQuitar = document.createElement("button");
      btnQuitar.type = "button";
      btnQuitar.className = "gorra-boton gorra-carrito-btn-cant";
      btnQuitar.textContent = "×";
      btnQuitar.setAttribute("aria-label", `Quitar ${item.nombre} de la consulta`);
      btnQuitar.dataset.carritoQuitar = item.slug;

      controles.appendChild(btnRestar);
      controles.appendChild(spanCant);
      controles.appendChild(btnSumar);
      controles.appendChild(btnQuitar);
      li.appendChild(controles);

      listaEl.appendChild(li);
    });

    if (contadorAviso) {
      contadorAviso.textContent = String(totalUnidades);
    }
    if (contadorFlotante) {
      contadorFlotante.textContent = String(totalUnidades);
    }
    if (btnFlotante) {
      btnFlotante.hidden = totalUnidades === 0;
    }
    if (cantidadEl) {
      cantidadEl.textContent =
        totalUnidades === 1 ? "1 gorra" : `${totalUnidades} gorras`;
    }
    if (totalEl) {
      totalEl.textContent = formatearClp(totalClp);
    }
    if (whatsappEl) {
      whatsappEl.href = construirEnlaceWhatsapp(totalClp);
    }
  }

  function sincronizarUI() {
    actualizarBotonesTarjetas();
    actualizarBotonModalGaleria();
    renderizarListaModal();
  }

  function abrirCarrito() {
    ultimoFoco = document.activeElement;
    if (toastEl) {
      toastEl.hidden = true;
    }
    renderizarListaModal();
    carritoModal.hidden = false;
    document.body.classList.add("gorra-sin-scroll");
    if (btnCerrar) {
      btnCerrar.focus();
    }
  }

  function cerrarCarrito() {
    if (carritoModal.hidden) {
      return;
    }
    carritoModal.hidden = true;
    if (!galeriaModal || galeriaModal.hidden) {
      document.body.classList.remove("gorra-sin-scroll");
    }
    if (ultimoFoco && typeof ultimoFoco.focus === "function") {
      ultimoFoco.focus();
    }
    ultimoFoco = null;
  }

  document.addEventListener("click", (evento) => {
    const btnCard = evento.target.closest(".gorra-card-carrito");
    if (btnCard) {
      const tarjeta = btnCard.closest(".gorra-card");
      if (tarjeta) {
        alternarGorra(datosDesdeTarjeta(tarjeta));
      }
      return;
    }

    const restar = evento.target.closest("[data-carrito-restar]");
    if (restar) {
      cambiarCantidad(restar.dataset.carritoRestar, -1);
      return;
    }

    const sumar = evento.target.closest("[data-carrito-sumar]");
    if (sumar) {
      cambiarCantidad(sumar.dataset.carritoSumar, 1);
      return;
    }

    const quitar = evento.target.closest("[data-carrito-quitar]");
    if (quitar) {
      quitarItem(quitar.dataset.carritoQuitar);
    }
  });

  if (btnModalCarrito && galeriaModal) {
    btnModalCarrito.addEventListener("click", () => {
      const slug = galeriaModal.dataset.gorraSlug || "";
      if (!slug) {
        return;
      }
      const tarjeta = Array.from(document.querySelectorAll(".gorra-card")).find(
        (el) => el.dataset.gorraSlug === slug
      );
      if (tarjeta) {
        alternarGorra(datosDesdeTarjeta(tarjeta));
      }
    });
    galeriaModal.addEventListener("gorra:modal-abierto", actualizarBotonModalGaleria);
  }

  if (btnAviso) {
    btnAviso.addEventListener("click", abrirCarrito);
  }
  if (btnFlotante) {
    btnFlotante.addEventListener("click", abrirCarrito);
  }
  if (btnCerrar) {
    btnCerrar.addEventListener("click", cerrarCarrito);
  }
  if (btnVaciar) {
    btnVaciar.addEventListener("click", () => {
      items = [];
      guardarEnStorage();
      sincronizarUI();
    });
  }

  carritoModal.addEventListener("click", (evento) => {
    if (evento.target === carritoModal) {
      cerrarCarrito();
    }
  });

  document.addEventListener("keydown", (evento) => {
    if (carritoModal.hidden) {
      return;
    }
    if (evento.key === "Escape") {
      cerrarCarrito();
    } else if (evento.key === "Tab") {
      manejarTrampaFoco(evento);
    }
  });

  window.addEventListener("storage", (evento) => {
    if (evento.key === CLAVE_STORAGE) {
      items = cargarDesdeStorage();
      sincronizarUI();
    }
  });

  sincronizarUI();
})();
