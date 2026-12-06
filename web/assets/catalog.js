(() => {
  "use strict";
  const search = document.querySelector("#search");
  const language = document.querySelector("#language");
  const reset = document.querySelector("#reset");
  const buttons = [...document.querySelectorAll("button[data-section]")];
  const groups = [...document.querySelectorAll(".group")];
  const normalize = value => value.toLowerCase().normalize("NFKC").replace(/[‐‑–—]/g, "-");
  const records = [...document.querySelectorAll(".record")].map(element => {
    const fields = [...element.querySelectorAll("dt")].map(dt =>
      `${dt.dataset.index === "1" ? dt.textContent : ""} ${dt.nextElementSibling.textContent}`);
    return {
      element, group: element.closest(".group"), languages: element.dataset.languages.split("|"),
      text: normalize([element.querySelector(".identity strong").textContent,
        element.querySelector(".ecosystem").textContent, element.querySelector(".release").textContent,
        ...fields].join(" ")),
    };
  });
  let section = "";

  function apply(updateUrl = true) {
    const terms = normalize(search.value.trim()).split(/\s+/).filter(Boolean);
    const counts = new Map(groups.map(group => [group, 0]));
    let visible = 0;
    for (const record of records) {
      const match = (!language.value || record.languages.includes(language.value)) &&
        terms.every(term => record.text.includes(term));
      if (match) counts.set(record.group, counts.get(record.group) + 1);
      record.element.hidden = !match || Boolean(section && record.group.id !== section);
      if (!record.element.hidden) visible++;
    }
    for (const group of groups) {
      group.hidden = !counts.get(group) || Boolean(section && group.id !== section);
      group.querySelector(".count").textContent = counts.get(group);
    }
    for (const button of buttons) {
      const key = button.dataset.section;
      button.setAttribute("aria-pressed", String(key === section));
      button.querySelector("span").textContent = key ? counts.get(document.getElementById(key)) :
        [...counts.values()].reduce((a, b) => a + b, 0);
    }
    document.querySelector("#empty").hidden = visible !== 0;
    document.querySelector("#status").textContent =
      `Showing ${visible} of ${records.length} release records`;
    reset.hidden = !(terms.length || language.value || section);
    if (updateUrl && location.protocol !== "file:") {
      const url = new URL(location.href);
      for (const [key, value] of [["q", search.value.trim()], ["lang", language.value], ["section", section]]) {
        if (value) url.searchParams.set(key, value);
        else url.searchParams.delete(key);
      }
      history.replaceState(null, "", url);
    }
  }
  function restore() {
    const params = new URLSearchParams(location.search);
    search.value = params.get("q") || "";
    language.value = [...language.options].some(o => o.value === params.get("lang")) ? params.get("lang") : "";
    section = buttons.some(b => b.dataset.section === params.get("section")) ? params.get("section") : "";
    apply(false);
  }
  function clear() {
    search.value = "";
    language.value = "";
    section = "";
    apply();
  }
  function reveal(id) {
    const target = document.getElementById(id);
    if (target?.classList.contains("guide")) target.open = true;
    if (target?.classList.contains("group") && target.hidden) clear();
  }
  search.addEventListener("input", () => apply());
  language.addEventListener("change", () => apply());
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
