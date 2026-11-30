(() => {
  "use strict";
  const doc = document;
  const root = doc.documentElement;
  const ok = (v) => v === "en" || v === "pt";
  const $$ = (s) => doc.querySelectorAll(s);
  const apply = (lang) => {
    $$("[data-lang]").forEach((el) => {
      el.hidden = el.dataset.lang !== lang;
    });
    root.lang = lang === "pt" ? "pt-BR" : "en";
    doc.title = (lang === "pt" && root.dataset.titlePt) || root.dataset.titleEn || doc.title;
    $$("[data-set-lang]").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.setLang === lang));
    });
    $$(".lang-toggle").forEach((t) => {
      t.hidden = false;
    });
  };
  let lang = new URLSearchParams(location.search).get("lang");
  if (!ok(lang)) {
    try {
      lang = localStorage.getItem("lang");
    } catch (e) {
      lang = null;
    }
  }
  if (!ok(lang)) lang = "en";
  apply(lang);
  $$("[data-set-lang]").forEach((b) => {
    b.addEventListener("click", () => {
      const next = b.dataset.setLang;
      apply(next);
      try {
        localStorage.setItem("lang", next);
      } catch (e) {}
      const url = new URL(location.href);
      if (next === "pt") url.searchParams.set("lang", "pt");
      else url.searchParams.delete("lang");
      history.replaceState(null, "", url);
    });
  });
  if (lang === "pt" && location.hash.length > 1) {
    const el = doc.getElementById(location.hash.slice(1) + "-pt");
    if (el) el.scrollIntoView();
  }
})();
