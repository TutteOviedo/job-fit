"use client";

import { useState } from "react";
import { OfertaInput, type Modo } from "@/components/OfertaInput";
import { Resultados } from "@/components/Resultados";
import { ThemeToggle } from "@/components/ThemeToggle";
import { processOferta, ProcessError } from "@/lib/api";
import type { ProcessResult } from "@/lib/types";

export default function Home() {
  const [modo, setModo] = useState<Modo>("texto");
  const [texto, setTexto] = useState("");
  const [imagenes, setImagenes] = useState<File[]>([]);
  const [linkedin, setLinkedin] = useState(false);
  const [cvAts, setCvAts] = useState(false);

  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resultado, setResultado] = useState<ProcessResult | null>(null);

  const inputListo =
    modo === "texto" ? texto.trim().length > 0 : imagenes.length > 0;

  async function analizar() {
    setError(null);
    setResultado(null);
    setCargando(true);
    try {
      const data = await processOferta({
        texto: modo === "texto" ? texto : undefined,
        imagenes: modo === "imagenes" ? imagenes : undefined,
        generarMensajeLinkedin: linkedin,
        generarCvAts: cvAts,
      });
      setResultado(data);
    } catch (e) {
      if (e instanceof ProcessError) {
        setError(e.paso ? `[${e.paso}] ${e.message}` : e.message);
      } else {
        setError("Ocurrió un error inesperado al analizar la oferta.");
      }
    } finally {
      setCargando(false);
    }
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-10 sm:py-14">
      <header className="mb-8 flex items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-3xl font-bold text-texto">
            Job<span className="text-violeta">Fit</span>
          </h1>
          <p className="mt-1 text-sm text-texto-muted">
            Analizá una oferta contra tu perfil. Sin puntajes: solo un análisis
            cualitativo.
          </p>
        </div>
        <ThemeToggle />
      </header>

      <section className="space-y-6">
        <OfertaInput
          modo={modo}
          onModoChange={setModo}
          texto={texto}
          onTextoChange={setTexto}
          imagenes={imagenes}
          onImagenesChange={setImagenes}
          disabled={cargando}
        />

        <fieldset className="space-y-2" disabled={cargando}>
          <legend className="font-mono text-xs uppercase tracking-wide text-texto-muted">
            extras opcionales
          </legend>
          <label className="flex items-center gap-2.5 text-sm text-texto">
            <input
              type="checkbox"
              checked={linkedin}
              onChange={(e) => setLinkedin(e.target.checked)}
              className="h-4 w-4 accent-violeta"
            />
            Generar mensaje para LinkedIn
          </label>
          <label className="flex items-center gap-2.5 text-sm text-texto">
            <input
              type="checkbox"
              checked={cvAts}
              onChange={(e) => setCvAts(e.target.checked)}
              className="h-4 w-4 accent-violeta"
            />
            Generar CV en formato ATS (PDF)
          </label>
        </fieldset>

        <button
          type="button"
          onClick={analizar}
          disabled={cargando || !inputListo}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-violeta px-5 py-3 font-medium text-white transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {cargando ? (
            <>
              <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/40 border-t-white" />
              Analizando oferta… (puede tardar unos segundos)
            </>
          ) : (
            "Analizar oferta"
          )}
        </button>

        {cargando && (
          <p className="text-center font-mono text-xs text-texto-muted">
            Corriendo el pipeline: extracción → compatibilidad
            {linkedin ? " → mensaje" : ""}
            {cvAts ? " → CV" : ""}
          </p>
        )}

        {error && (
          <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-texto">
            <p className="font-medium">No se pudo completar el análisis</p>
            <p className="mt-1 text-texto-muted">{error}</p>
          </div>
        )}
      </section>

      {resultado && (
        <section className="mt-10">
          <Resultados data={resultado} />
        </section>
      )}
    </main>
  );
}
