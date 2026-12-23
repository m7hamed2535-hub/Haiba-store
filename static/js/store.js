/* HAIBA BRAND storefront. No libraries. The server calculates every amount;
   this file only keeps the list of chosen variants and draws the results. */
(() => {
  "use strict";
  document.documentElement.classList.add("js");
  const S = JSON.parse(document.getElementById("strings").textContent);
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const fine = matchMedia("(hover: hover) and (pointer: fine)").matches;
  const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, k) => values[k]);

  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else if (key === "class") node.className = value;
      else if (value !== false && value != null) node.setAttribute(key, value === true ? "" : value);
    }
    node.append(...children.filter((c) => c != null && c !== false));
    return node;
  }

  /* ----- cart storage ----- */
  const store = {
    memory: {},
    get(key, fallback) {
      try { const v = localStorage.getItem(key); return v == null ? fallback : JSON.parse(v); }
      catch { return key in this.memory ? this.memory[key] : fallback; }
    },
    set(key, value) {
      this.memory[key] = value;
      try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* private mode */ }
    },
  };
  const cart = () => {
    const items = store.get("haiba-cart", []);
    return Array.isArray(items) ? items.filter((i) => i && Number.isInteger(i.v) && i.q > 0) : [];
  };
  function saveCart(items) {
    store.set("haiba-cart", items);
    paintCount();
    refresh();
  }
  function paintCount(bump) {
    const n = cart().reduce((sum, i) => sum + i.q, 0);
    $$("[data-cart-count]").forEach((node) => {
      node.textContent = n;
      if (bump) { node.classList.remove("bump"); void node.offsetWidth; node.classList.add("bump"); }
    });
  }
  function setQty(v, q) {
    saveCart(cart().map((i) => (i.v === v ? { v, q } : i)).filter((i) => i.q > 0));
  }

  /* ----- quote from the server ----- */
  const checkout = $("[data-checkout]");
  const form = checkout && $("form", checkout);
  let quote = null;
  let request = 0;

  async function refresh() {
    const views = $$("[data-cart-view]");
    const mine = ++request;
    if (form) $("[type=submit]", form).disabled = true;
    try {
      const response = await fetch("/api/cart/quote", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items: cart(), code: form ? form.code.value : "", zone: form ? form.zone.value || null : null }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || `${S.error} (${response.status})`);
      }
      if (mine !== request) return;
      quote = data;
      // keep storage in step with what the shop can actually supply
      store.set("haiba-cart", data.lines.map((l) => ({ v: l.v, q: l.q })));
      paintCount();
      views.forEach((view) => drawCart(view, data));
      if (form) drawCheckout(data);
    } catch (err) {
      if (mine !== request) return;
      console.error("HAIBA cart refresh failed", err);
      const detail = err && err.message ? err.message : S.error;
      const message = detail === "Failed to fetch"
        ? `${S.error} — تعذر الوصول إلى الخادم.`
        : `${S.error} — ${detail}`;
      views.forEach((view) => view.replaceChildren(
        el("p", { class: "form-error", role: "alert" }, message),
        el("button", { type: "button", class: "btn btn-line", onclick: refresh }, S.retry)));
    }
  }

  function totalsRows(q) {
    const row = (label, value, cls, extra) =>
      el("div", { class: cls }, el("dt", {}, label), el("dd", {}, value, extra && el("small", {}, extra)));
    return [
      row(S.subtotal, q.text.subtotal),
      row(S.delivery, q.text.delivery),
      row(S.discount + (q.discount_label ? ` (${q.discount_label})` : ""), q.text.discount),
      row(S.total, q.text.total, "grand", q.delivery === null ? S.plusDelivery : null),
    ];
  }

  function drawCart(view, q) {
    const plain = view.hasAttribute("data-plain");
    const notes = q.notices.map((n) => el("p", { class: "cart-note" }, n));
    if (!q.lines.length) {
      view.replaceChildren(...notes, el("div", { class: "cart-empty" }, el("p", {}, S.empty),
        el("a", { class: "btn btn-dark", href: S.shopUrl }, S.discover)));
      return;
    }
    const lines = el("ul", { class: "lines" }, ...q.lines.map((l) =>
      el("li", { class: "line" },
        el("img", { src: l.image, alt: "" }),
        el("div", {},
          el("h3", {}, l.name),
          el("p", {}, `${S.size}: `, el("bdi", {}, l.size), document.dir === "rtl" ? "، " : ", ", `${S.color}: ${l.color}`),
          el("p", {}, `${l.unit_text} ${S.each}`),
          el("div", { class: "line-foot" },
            el("div", { class: "stepper" },
              el("button", { type: "button", "aria-label": `${S.decrease}: ${l.name}`, onclick: () => setQty(l.v, l.q - 1), disabled: l.q <= 1 }, "−"),
              el("input", { type: "number", value: l.q, min: 1, max: l.max, inputmode: "numeric", "aria-label": `${S.quantity}: ${l.name}`,
                onchange: (e) => setQty(l.v, Math.max(1, Math.min(l.max, parseInt(e.target.value, 10) || 1))) }),
              el("button", { type: "button", "aria-label": `${S.increase}: ${l.name}`, onclick: () => setQty(l.v, l.q + 1), disabled: l.q >= l.max }, "+")),
            el("strong", {}, l.total_text),
            el("button", { type: "button", class: "link", onclick: () => setQty(l.v, 0) }, S.remove))))));
    const extra = plain ? [] : [
      el("dl", { class: "totals" }, ...totalsRows(q)),
      el("div", { class: "cart-actions" }, el("a", { class: "btn btn-dark", href: S.checkoutUrl }, S.review)),
    ];
    view.replaceChildren(...notes, lines, ...extra);
  }

  function drawCheckout(q) {
    const field = $("[data-zone-field]", form);
    const select = form.zone;
    if (q.zones.length > 1) {
      const chosen = select.value;
      select.replaceChildren(el("option", { value: "" }, S.zonePick),
        ...q.zones.map((z) => el("option", { value: z.id }, `${z.name} (${z.fee_text})`)));
      select.value = chosen;
      field.hidden = false;
    } else {
      field.hidden = true;
    }
    $("[data-code-state]", form).textContent =
      q.code_state === "ok" ? S.codeOk : q.code_state === "invalid" ? S.codeBad : "";
    $("[data-totals]", checkout).replaceChildren(...totalsRows(q));
    $("[type=submit]", form).disabled = !q.lines.length;
  }

  if (form) {
    $("[data-apply-code]", form).addEventListener("click", refresh);
    form.code.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); refresh(); } });
    form.zone.addEventListener("change", refresh);
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const error = $("[data-error]", form);
      const button = $("[type=submit]", form);
      if (button.disabled || !quote) return;
      error.textContent = "";
      button.disabled = true;
      button.textContent = S.sending;
      try {
        const response = await fetch("/api/orders", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            key: checkout.dataset.key, items: cart(), name: form.elements.name.value,
            phone: form.phone.value, notes: form.notes.value, code: form.code.value,
            zone: form.zone.value || null, expected_total: quote.total,
          }),
        });
        const data = await response.json().catch(() => ({}));
        if (response.ok) {
          // show the order page first, so "back" from WhatsApp lands on it
          history.replaceState(null, "", data.order_url);
          location.assign(data.whatsapp_url);
          setTimeout(() => location.replace(data.order_url), 1500);
          return;
        }
        error.textContent = data.error || S.failed;
        if (data.field) form.elements[data.field]?.focus();
        if (response.status === 409) refresh();
      } catch {
        error.textContent = S.failed;
      }
      button.textContent = S.button;
      button.disabled = false;
    });
  }

  $$("[data-wa-open]").forEach((link) => link.addEventListener("click", () => {
    fetch(`/api/orders/${encodeURIComponent(link.dataset.waOpen)}/opened`, {
      method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true }).catch(() => {});
  }));
  $("[data-clear-cart]")?.addEventListener("click", (e) => {
    saveCart([]);
    e.target.replaceWith(el("p", { role: "status" }, S.cleared));
  });

  /* ----- dialogs ----- */
  const drawer = $("#cart-drawer");
  const productDialog = $("#product-dialog");
  const openDialog = (d) => { if (!d.open) d.showModal(); };
  $$("dialog").forEach((d) => d.addEventListener("click", (e) => {
    if (e.target === d || e.target.closest("[data-close]")) d.close();
  }));
  $('[data-open="menu"]')?.addEventListener("click", () => openDialog($("#menu")));
  $("[data-cart-open]")?.addEventListener("click", (e) => {
    if (checkout || location.pathname === "/cart") return;
    e.preventDefault();
    openDialog(drawer);
    refresh();
  });

  /* Product-card colour selector: switch the listing photo without opening the product. */
  document.addEventListener("click", (e) => {
    const swatch = e.target.closest("[data-card-swatch]");
    if (!swatch) return;
    e.preventDefault();
    e.stopPropagation();
    const card = swatch.closest(".card");
    const main = card && $("[data-card-main]", card);
    if (!main) return;
    const image = swatch.dataset.image;
    main.src = image;
    const alternate = $("[data-card-alt]", card);
    if (alternate) alternate.src = image;
    $("[data-card-swatch]", card).forEach((button) =>
      button.setAttribute("aria-pressed", button === swatch ? "true" : "false"));
  });

  /* product window: fetch the same markup the product page uses */
  let opener = null;
  document.addEventListener("click", async (e) => {
    const link = e.target.closest("a[data-product]");
    if (!link || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return;
    e.preventDefault();
    opener = link;
    try {
      const response = await fetch(`${link.pathname}?partial=1`);
      if (!response.ok) throw new Error();
      const slot = $("[data-product-slot]", productDialog);
      slot.innerHTML = await response.text(); // our own server-rendered, escaped HTML
      setupProduct($("[data-product-view]", slot));
      openDialog(productDialog);
      productDialog.scrollTop = 0;
      history.pushState({ product: true }, "", link.pathname);
    } catch {
      location.assign(link.href);
    }
  });
  productDialog.addEventListener("close", () => {
    if (history.state?.product) history.back();
    opener?.focus({ preventScroll: true });
  });
  addEventListener("popstate", () => { if (productDialog.open) productDialog.close(); });

  /* ----- product view: gallery, options, add to cart ----- */
  function setupProduct(view) {
    if (!view) return;
    const variants = JSON.parse(view.dataset.variants);
    const addForm = $("[data-add-form]", view);
    const stage = $("[data-stage]", view);
    const images = $$("img", stage);
    const thumbs = $$("[data-thumb]", view);
    const stockLine = $("[data-stock]", view);
    const submit = $("[type=submit]", addForm);
    let index = 0;

    function show(i) {
      index = (i + images.length) % images.length;
      stage.classList.remove("zoomed");
      images.forEach((img, n) => { img.classList.toggle("on", n === index); if (n === index) img.loading = "eager"; });
      thumbs.forEach((b, n) => b.toggleAttribute("aria-current", n === index));
    }
    thumbs.forEach((b) => b.addEventListener("click", () => show(Number(b.dataset.thumb))));
    $$("[data-step]", view).forEach((b) => b.addEventListener("click", (e) => {
      e.stopPropagation(); show(index + Number(b.dataset.step)); }));
    let startX = null, swiped = false;
    stage.addEventListener("pointerdown", (e) => { startX = e.clientX; swiped = false; });
    stage.addEventListener("pointerup", (e) => {
      if (startX !== null && Math.abs(e.clientX - startX) > 45) {
        swiped = true;
        const forward = (e.clientX < startX) === (document.dir !== "rtl");
        show(index + (forward ? 1 : -1));
      }
      startX = null;
    });
    stage.addEventListener("click", (e) => {
      if (!swiped && !e.target.closest("button")) stage.classList.toggle("zoomed");
    });
    stage.addEventListener("pointermove", (e) => {
      const box = stage.getBoundingClientRect();
      stage.style.setProperty("--zx", `${((e.clientX - box.left) / box.width) * 100}%`);
      stage.style.setProperty("--zy", `${((e.clientY - box.top) / box.height) * 100}%`);
    });

    const chosenColor = () => Number(addForm.querySelector("[name=color]:checked")?.value);
    const chosenSize = () => addForm.querySelector("[name=size]:checked")?.value;
    const variant = () => variants.find((v) => v.color_id === chosenColor() && v.size === chosenSize());

    function sync(colorChanged) {
      const color = chosenColor();
      $$("[name=size]", addForm).forEach((input) => {
        const v = variants.find((x) => x.color_id === color && x.size === input.value);
        input.disabled = !v || v.stock < 1;
        if (input.disabled && input.checked) input.checked = false;
      });
      $("[data-color-name]", view).textContent = addForm.querySelector("[name=color]:checked")?.dataset.name || "";
      if (colorChanged) {
        const match = images.findIndex((img) => Number(img.dataset.color) === color);
        if (match >= 0) show(match);
      }
      const v = variant();
      const anyStock = variants.some((x) => x.color_id === color && x.stock > 0);
      stockLine.classList.remove("attention");
      stockLine.textContent = !anyStock ? S.soldOut : !v ? S.chooseSize
        : v.stock <= 3 ? fill(S.lowStock, { count: v.stock }) : S.inStock;
      submit.disabled = !anyStock;
      submit.textContent = anyStock ? S.add : S.soldOut;
      const qty = addForm.elements.qty;
      qty.max = v ? Math.min(v.stock, 20) : 20;
      if (Number(qty.value) > Number(qty.max)) qty.value = qty.max;
    }
    addForm.addEventListener("change", (e) => sync(e.target.name === "color"));
    $$("[data-qty]", addForm).forEach((b) => b.addEventListener("click", () => {
      const qty = addForm.elements.qty;
      qty.value = Math.max(1, Math.min(Number(qty.max), (Number(qty.value) || 1) + Number(b.dataset.qty)));
    }));
    addForm.addEventListener("submit", (e) => {
      e.preventDefault();
      const v = variant();
      if (!v) {
        stockLine.textContent = S.chooseSize;
        stockLine.classList.add("attention");
        addForm.querySelector("[name=size]:not(:disabled)")?.focus();
        return;
      }
      const qty = Math.max(1, Math.min(v.stock, 20, parseInt(addForm.elements.qty.value, 10) || 1));
      const items = cart();
      const line = items.find((i) => i.v === v.id);
      if (line) line.q = Math.min(v.stock, 20, line.q + qty);
      else items.push({ v: v.id, q: qty });
      const source = images[index];
      if (productDialog.open) productDialog.close();
      saveCart(items);
      fly(source);
      toast(S.added);
    });
    sync(true);
  }

  function fly(source) {
    const target = $(".cart-btn");
    if (calm || !source || !target) return paintCount(true);
    let from = source.getBoundingClientRect();
    if (!from.width) from = { left: innerWidth / 2 - 80, top: innerHeight / 2 - 100, width: 160, height: 200 };
    const to = target.getBoundingClientRect();
    const ghost = el("img", { src: source.src, alt: "", class: "fly" });
    Object.assign(ghost.style, { left: `${from.left}px`, top: `${from.top}px`, width: `${from.width}px`, height: `${from.height}px` });
    document.body.append(ghost);
    const dx = to.left + to.width / 2 - (from.left + from.width / 2);
    const dy = to.top + to.height / 2 - (from.top + from.height / 2);
    ghost.animate([
      { transform: "none", opacity: 1 },
      { transform: `translate(${dx * 0.4}px, ${dy * 0.7}px) scale(.35) rotate(-6deg)`, opacity: 0.95, offset: 0.55 },
      { transform: `translate(${dx}px, ${dy}px) scale(.04)`, opacity: 0.2 },
    ], { duration: 800, easing: "cubic-bezier(.5,0,.2,1)" }).onfinish = () => { ghost.remove(); paintCount(true); };
  }

  const toastBox = $("[data-toast]");
  let toastTimer;
  function toast(text) {
    $("[data-toast-text]", toastBox).textContent = text;
    toastBox.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { toastBox.hidden = true; }, 7000);
  }
  $("[data-toast-close]").addEventListener("click", () => { toastBox.hidden = true; });
  $("[data-toast-cart]").addEventListener("click", () => {
    toastBox.hidden = true;
    if (checkout || location.pathname === "/cart") return;
    openDialog(drawer);
    refresh();
  });

  /* ----- motion ----- */
  if ("IntersectionObserver" in window && !calm) {
    const seen = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (entry.isIntersecting || entry.boundingClientRect.top < 0) { entry.target.classList.add("in"); seen.unobserve(entry.target); }
    }), { rootMargin: "0px 0px -6% 0px" });
    $$(".reveal").forEach((node) => seen.observe(node));
  } else {
    $$(".reveal").forEach((node) => node.classList.add("in"));
  }

  if (!calm && fine) {
    // 3D tilt: product photos and the hero mark lean towards the pointer
    document.addEventListener("pointermove", (e) => {
      const card = e.target.closest?.("[data-tilt]");
      if (!card) return;
      const media = $(".card-media", card), box = media.getBoundingClientRect();
      media.style.setProperty("--ry", `${((e.clientX - box.left) / box.width - 0.5) * 7}deg`);
      media.style.setProperty("--rx", `${((e.clientY - box.top) / box.height - 0.5) * -7}deg`);
      card.onpointerleave = () => { media.style.removeProperty("--rx"); media.style.removeProperty("--ry"); };
    });
    const hero = $(".hero");
    hero?.addEventListener("pointermove", (e) => {
      const x = e.clientX / innerWidth - 0.5, y = e.clientY / innerHeight - 0.5;
      $$("[data-depth]", hero).forEach((img) => {
        img.style.setProperty("--px", `${x * img.dataset.depth}px`);
        img.style.setProperty("--py", `${y * Math.abs(img.dataset.depth)}px`);
      });
      const mark = $(".assemble .mark", hero);
      mark.style.setProperty("--ry", `${x * 22}deg`);
      mark.style.setProperty("--rx", `${y * -18}deg`);
    });
  }
  const bands = $$(".campaign[data-parallax] > img");
  if (bands.length && !calm) {
    let queued = false;
    const move = () => {
      queued = false;
      bands.forEach((img) => {
        const box = img.parentElement.getBoundingClientRect();
        if (box.bottom < 0 || box.top > innerHeight) return;
        const progress = (box.top + box.height / 2 - innerHeight / 2) / (innerHeight + box.height);
        img.style.setProperty("--py", `${progress * -2 * img.dataset.depth}px`);
      });
    };
    addEventListener("scroll", () => { if (!queued) { queued = true; requestAnimationFrame(move); } }, { passive: true });
    move();
  }

  /* ----- start ----- */
  $$("[data-autosubmit]").forEach((s) => s.addEventListener("change", () => s.form.submit()));
  $$("[data-product-view]").forEach(setupProduct);
  paintCount();
  if ($("[data-cart-view]:not(#cart-drawer [data-cart-view])")) refresh();
  addEventListener("pageshow", (e) => { if (e.persisted) { paintCount(); refresh(); } });
  addEventListener("storage", () => { paintCount(); refresh(); });
})();
