"use client";

import { useEffect, useState } from "react";

// Se inyecta en <head> para fijar el tema antes del primer paint y evitar
// el flash de modo claro.
export function ThemeScript() {
  const code = `
    (function () {
      try {
        var stored = localStorage.getItem("jobfit-theme");
        var dark = stored ? stored === "dark"
          : window.matchMedia("(prefers-color-scheme: dark)").matches;
        document.documentElement.classList.toggle("dark", dark);
      } catch (e) {}
    })();
  `;
  return <script dangerouslySetInnerHTML={{ __html: code }} />;
}

export function ThemeToggle() {
  const [dark, setDark] = useState<boolean | null>(null);

  useEffect(() => {
    setDark(document.documentElement.classList.contains("dark"));
  }, []);

  function toggle() {
    const next = !document.documentElement.classList.contains("dark");
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("jobfit-theme", next ? "dark" : "light");
    } catch {}
    setDark(next);
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label="Cambiar modo claro/oscuro"
      className="rounded-lg border border-borde bg-surface px-3 py-1.5 font-mono text-xs text-texto-muted transition-colors hover:text-violeta"
    >
      {dark === null ? "tema" : dark ? "modo oscuro" : "modo claro"}
    </button>
  );
}
