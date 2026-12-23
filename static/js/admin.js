/* Owner dashboard helpers: product form, confirmations, mobile menu. */
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  $("[data-nav]")?.addEventListener("click", () => $("#nav").classList.toggle("open"));

  // Ask before anything destructive. Works on forms and on submit buttons.
  document.addEventListener("submit", (e) => {
    const text = e.submitter?.dataset.confirm || e.target.dataset.confirm;
    if (text && !confirm(text)) e.preventDefault();
  });

  const form = $("[data-product-form]");
  if (!form) return;
  const matrix = $("[data-matrix]", form);
  const saved = JSON.parse(matrix.dataset.stock || "{}");
  const sizesInput = form.elements.sizes;

  const colors = () => $$("[data-color-row]", form).map((row) => ({
    key: $("[name=color_key]", row).value,
    label: ($("[name$='_en_name']", row)?.value || $("[name$='_name']", row)?.value || "").trim() || "New colour",
    hex: $("[type=color]", row).value,
  }));
  const sizes = () => [...new Set(sizesInput.value.split(",").map((s) => s.trim()).filter(Boolean))];

  function remember() {
    $$("input[name^='stock[']", matrix).forEach((i) => { saved[i.name.slice(6, -1)] = i.value; });
  }
  function draw() {
    remember();
    const cs = colors(), ss = sizes();
    if (!cs.length || !ss.length) { matrix.textContent = "Add at least one colour and one size to enter stock."; return; }
    const table = document.createElement("table");
    const head = table.insertRow();
    head.append(document.createElement("th"));
    ss.forEach((s) => { const th = document.createElement("th"); th.textContent = s; head.append(th); });
    cs.forEach((c) => {
      const tr = table.insertRow();
      const th = document.createElement("th"); th.scope = "row";
      const chip = document.createElement("i");
      chip.style.cssText = `display:inline-block;width:14px;height:14px;background:${c.hex};border:1px solid #999;margin-inline-end:6px;vertical-align:-2px`;
      th.append(chip, c.label); tr.append(th);
      ss.forEach((s) => {
        const key = `${c.key}|${s}`;
        const input = document.createElement("input");
        Object.assign(input, { type: "number", min: 0, max: 100000, name: `stock[${key}]`, value: saved[key] ?? 0 });
        input.setAttribute("aria-label", `Stock for ${c.label}, size ${s}`);
        const td = tr.insertCell(); td.append(input);
      });
    });
    matrix.replaceChildren(table);
    // photos can be tied to a colour
    $$("[data-image-color]", form).forEach((select) => {
      const current = select.value || select.dataset.current;
      select.replaceChildren(new Option("Any colour", ""), ...cs.filter((c) => !c.key.startsWith("n")).map((c) => new Option(c.label, c.key)));
      select.value = current;
    });
  }

  let counter = 0;
  $("[data-add-color]", form).addEventListener("click", () => {
    const html = $("#color-template").innerHTML.replaceAll("__KEY__", `n${++counter}`);
    $("[data-colors]", form).insertAdjacentHTML("beforeend", html);
    draw();
  });
  form.addEventListener("click", (e) => {
    if (e.target.closest("[data-remove-color]")) {
      if ($$("[data-color-row]", form).length < 2) return alert("A product needs at least one colour.");
      e.target.closest("[data-color-row]").remove();
      draw();
    }
  });
  form.addEventListener("input", (e) => {
    if (e.target === sizesInput || e.target.closest("[data-color-row]")) draw();
  });
  draw();
})();
