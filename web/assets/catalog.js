(() => {
  "use strict";
  const search = document.querySelector("#search");
  const language = document.querySelector("#language");
  const securityType = document.querySelector("#security-type");
  const registerType = document.querySelector("#register-type");
  const registerTables = [...document.querySelectorAll("#security-evidence table")].map(table => {
    const empty = document.createElement("p");
    empty.textContent = "No entries of this type in this table.";
    table.after(empty);
    return { table, empty, rows: [...table.querySelectorAll("tbody tr")] };
  });
  const reset = document.querySelector("#reset");
  const buttons = [...document.querySelectorAll("button[data-section]")];
  const projectList = document.querySelector("#project-list");
  const groups = [...projectList.querySelectorAll(".project-group")];
  const collections = new Map([...document.querySelectorAll(".collection-note")].map(note => [note.id, note]));
  const normalize = value => value.toLowerCase().normalize("NFKC").replace(/[‐‑–—]/g, "-");
  const records = [...projectList.querySelectorAll(".record")].map(element => {
    const fields = [...element.querySelectorAll("dt")].map(dt =>
      `${dt.dataset.index === "1" ? dt.textContent : ""} ${dt.nextElementSibling.textContent}`);
    return {
      element, section: element.dataset.section, languages: element.dataset.languages.split("|"),
      evidence: [...element.querySelectorAll(".security li")].map(li => li.dataset.securityType),
      text: normalize([element.querySelector(".project-name").textContent,
        element.querySelector(".ecosystem").textContent, element.querySelector(".release").textContent,
        ...fields].join(" ")),
    };
  });
  let section = "";

  function apply(updateUrl = true) {
    const terms = normalize(search.value.trim()).split(/\s+/).filter(Boolean);
    const counts = new Map([...collections.keys()].map(key => [key, 0]));
    let visible = 0;
    for (const record of records) {
      const match = (!language.value || record.languages.includes(language.value)) &&
        (!securityType.value || record.evidence.includes(securityType.value)) &&
        terms.every(term => record.text.includes(term));
      if (match) counts.set(record.section, counts.get(record.section) + 1);
      record.element.hidden = !match || Boolean(section && record.section !== section);
      if (!record.element.hidden) visible++;
    }
    for (const group of groups) {
      const count = group.querySelectorAll(".record:not([hidden])").length;
      group.hidden = count === 0;
      group.querySelector(".record-count").textContent = `${count} release record${count === 1 ? "" : "s"}`;
    }
    for (const [key, note] of collections) {
      note.hidden = key !== section;
    }
    for (const button of buttons) {
      const key = button.dataset.section;
      button.setAttribute("aria-pressed", String(key === section));
      button.querySelector("span").textContent = key ? counts.get(key) :
        [...counts.values()].reduce((a, b) => a + b, 0);
    }
    projectList.hidden = visible === 0;
    document.querySelector("#empty").hidden = visible !== 0;
    if (registerType) registerType.value = securityType.value;
    for (const { table, empty, rows } of registerTables) {
      for (const row of rows) {
        row.hidden = Boolean(securityType.value && row.dataset.securityType !== securityType.value);
      }
      table.hidden = rows.every(row => row.hidden);
      empty.hidden = !table.hidden;
    }
    document.querySelector("#status").textContent =
      `Showing ${visible} of ${records.length} release records`;
    reset.hidden = !(terms.length || language.value || securityType.value || section);
    if (updateUrl && location.protocol !== "file:") {
      const url = new URL(location.href);
      for (const [key, value] of [["q", search.value.trim()], ["lang", language.value],
        ["evidence", securityType.value], ["section", section]]) {
        if (value) url.searchParams.set(key, value);
        else url.searchParams.delete(key);
      }
      const fragment = url.hash.slice(1);
      if (collections.has(fragment) && fragment !== section) url.hash = "";
      history.replaceState(null, "", url);
    }
  }
  function restore() {
    const params = new URLSearchParams(location.search);
    search.value = params.get("q") || "";
    language.value = [...language.options].some(o => o.value === params.get("lang")) ? params.get("lang") : "";
    securityType.value = [...securityType.options].some(o => o.value === params.get("evidence")) ? params.get("evidence") : "";
    const fragment = location.hash.slice(1);
    const selected = params.get("section");
    section = collections.has(selected) ? selected : "";
    if (collections.has(fragment)) section = fragment;
    apply(false);
  }
  function clear() {
    search.value = "";
    language.value = "";
    securityType.value = "";
    section = "";
    apply();
  }
  function reveal(id) {
    const target = document.getElementById(id);
    if (target?.classList.contains("guide")) target.open = true;
  }
  for (const link of document.querySelectorAll('a[href^="#"]')) {
    const id = link.getAttribute("href").slice(1);
    if (collections.has(id)) link.href = `?section=${encodeURIComponent(id)}${link.hash}`;
  }
  search.addEventListener("input", () => apply());
  language.addEventListener("change", () => apply());
  securityType.addEventListener("change", () => apply());
  if (registerType) {
    registerType.parentElement.hidden = false;
    registerType.addEventListener("change", () => { securityType.value = registerType.value; apply(); });
  }
  buttons.forEach(button => button.addEventListener("click", () => {
    section = button.dataset.section;
    apply();
  }));
  reset.addEventListener("click", () => { clear(); search.focus(); });
  document.addEventListener("keydown", event => {
    if (event.key === "/" && !event.altKey && !event.ctrlKey && !event.metaKey &&
        !event.target.closest("input, textarea, select, [contenteditable]")) {
      event.preventDefault();
      search.focus();
    }
  });
  document.addEventListener("click", event => {
    const link = event.target.closest('a[href^="#"]');
    if (link) reveal(link.hash.slice(1));
  });
  window.addEventListener("popstate", () => { restore(); reveal(location.hash.slice(1)); });
  restore();
  document.querySelector("#filters").hidden = false;
  reveal(location.hash.slice(1));
})();
