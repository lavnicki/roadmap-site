(() => {
  "use strict";
  const doc = document;
  const root = doc.documentElement;
  /* Old URL (ADR-41): go to the new page, keeping ?lang= and the #anchor. */
  if (root.dataset.redirect) {
    location.replace(root.dataset.redirect + location.search + location.hash);
    return;
  }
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
  /* Theme (ADR-34..36): CSS follows the system; a saved choice sets <html data-theme>. */
  const SYS = "(prefers-color-scheme: light)";
  const sysLight = matchMedia(SYS);
  const metas = Array.from($$('meta[name="theme-color"]'), (m) => [m, m.content]);
  let theme = null;
  try {
    theme = localStorage.getItem("theme");
  } catch (e) {}
  if (theme !== "light" && theme !== "dark") theme = null;
  let shown;
  const applyTheme = () => {
    if (theme) root.dataset.theme = theme;
    else root.removeAttribute("data-theme");
    shown = theme || (sysLight.matches ? "light" : "dark");
    $$("[data-theme-source]").forEach((s) => {
      s.media = theme ? (theme === "light" ? "all" : "not all") : SYS;
      const a = s.closest("[data-theme-href]");
      const img = s.parentNode.querySelector("img");
      if (a && img) a.setAttribute("href", shown === "light" ? s.srcset : img.getAttribute("src"));
    });
    metas.forEach(([m, c]) => {
      m.content = theme ? metas.find(([x]) => x.media.includes(theme))[1] : c;
    });
    $$("[data-theme-toggle]").forEach((b) => {
      b.hidden = false; /* the label is chosen by CSS */
    });
  };
  applyTheme();
  sysLight.addEventListener("change", () => theme || applyTheme());
  $$("[data-theme-toggle]").forEach((b) => {
    b.addEventListener("click", () => {
      theme = shown === "dark" ? "light" : "dark";
      applyTheme();
      try {
        localStorage.setItem("theme", theme);
      } catch (e) {}
    });
  });
  /* Visit counter (ADR-40): one image request, no cookie; #toggle-count opts this browser out. */
  const count = root.dataset.count;
  let skip = null;
  try {
    skip = localStorage.getItem("skipcount");
    if (location.hash === "#toggle-count") {
      if (skip) localStorage.removeItem("skipcount");
      else localStorage.setItem("skipcount", "1");
      skip = "1";
    }
  } catch (e) {}
  if (count && !skip && !navigator.webdriver) {
    const q = (v) => encodeURIComponent(v || "");
    new Image().src = `${count}?p=${q(location.pathname)}&r=${q(doc.referrer)}&t=${q(root.dataset.titleEn)}&rnd=${Math.random()}`;
  }
  if (lang === "pt" && location.hash.length > 1) {
    const el = doc.getElementById(location.hash.slice(1) + "-pt");
    if (el) el.scrollIntoView();
  }
})();
