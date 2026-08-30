"use client";

import { useState } from "react";
import { downloadUrl } from "@/lib/api";
import type { ProcessResult } from "@/lib/types";

function Seccion({
  titulo,
  children,
}: {
  titulo: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-xl border border-borde bg-surface p-5">
      <h3 className="mb-3 font-display text-lg font-semibold text-texto">
        {titulo}
      </h3>
      {children}
    </section>
  );
}

function TipoBadge({ tipo }: { tipo: string }) {
  const obligatorio = tipo.toLowerCase() === "obligatorio";
  return (
    <span
      className={`rounded font-mono text-[11px] uppercase tracking-wide px-1.5 py-0.5 ${
        obligatorio
          ? "bg-acento/15 text-acento"
          : "bg-violeta/15 text-violeta"
      }`}
    >
      {tipo}
    </span>
  );
}

export function Resultados({ data }: { data: ProcessResult }) {
  const { oferta, analisis, mensaje_linkedin, cv_pdf_url, errores } = data;
  const [copiado, setCopiado] = useState(false);

  async function copiar() {
    if (!mensaje_linkedin) return;
    try {
      await navigator.clipboard.writeText(mensaje_linkedin.mensaje);
      setCopiado(true);
      setTimeout(() => setCopiado(false), 2000);
    } catch {
      setCopiado(false);
    }
  }

  return (
    <div className="space-y-5">
      {errores.length > 0 && (
        <div className="rounded-xl border border-acento/40 bg-acento/10 p-4 text-sm text-texto">
          <p className="mb-1 font-medium">
            El análisis de compatibilidad se completó, pero algunos extras
            fallaron:
          </p>
          <ul className="list-disc space-y-0.5 pl-5 text-texto-muted">
            {errores.map((e, i) => (
              <li key={i}>
                <span className="font-mono text-xs">{e.paso}</span>: {e.error}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="rounded-xl border border-borde bg-surface-alt p-5">
        <p className="font-mono text-xs uppercase tracking-wide text-texto-muted">
          oferta detectada
        </p>
        <h2 className="mt-1 font-display text-xl font-semibold text-texto">
          {oferta.puesto}
          {oferta.empresa ? (
            <span className="text-texto-muted"> · {oferta.empresa}</span>
          ) : null}
        </h2>
        <p className="mt-1 font-mono text-xs text-texto-muted">
          {[
            oferta.seniority,
            oferta.modalidad.tipo,
            oferta.modalidad.ubicacion,
          ]
            .filter(Boolean)
            .join(" · ") || "sin metadatos de modalidad/seniority"}
        </p>
      </div>

      <Seccion titulo="Resumen">
        <p className="whitespace-pre-line text-sm leading-relaxed text-texto">
          {analisis.resumen}
        </p>
      </Seccion>

      <Seccion titulo="Fortalezas">
        <ul className="space-y-4">
          {analisis.fortalezas.map((f, i) => (
            <li key={i} className="border-l-2 border-violeta/40 pl-3">
              <p className="text-sm font-medium text-texto">{f.requisito}</p>
              <p className="mt-1 text-sm leading-relaxed text-texto-muted">
                <span className="font-mono text-[11px] uppercase tracking-wide text-texto-muted">
                  evidencia ·{" "}
                </span>
                {f.evidencia_perfil}
              </p>
              {f.comentario && (
                <p className="mt-1 text-sm italic leading-relaxed text-texto-muted">
                  {f.comentario}
                </p>
              )}
            </li>
          ))}
        </ul>
      </Seccion>

      <Seccion titulo="Brechas">
        {analisis.brechas.length === 0 ? (
          <p className="text-sm text-texto-muted">
            No se identificaron brechas frente a los requisitos de la oferta.
          </p>
        ) : (
          <ul className="space-y-4">
            {analisis.brechas.map((b, i) => (
              <li key={i} className="border-l-2 border-acento/40 pl-3">
                <div className="flex items-center gap-2">
                  <p className="text-sm font-medium text-texto">{b.requisito}</p>
                  <TipoBadge tipo={b.tipo} />
                </div>
                <p className="mt-1 text-sm leading-relaxed text-texto-muted">
                  {b.comentario}
                </p>
              </li>
            ))}
          </ul>
        )}
      </Seccion>

      {analisis.aspectos_a_destacar.length > 0 && (
        <Seccion titulo="Aspectos a destacar">
          <ul className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-texto">
            {analisis.aspectos_a_destacar.map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        </Seccion>
      )}

      {analisis.riesgos_o_dudas.length > 0 && (
        <Seccion titulo="Riesgos o dudas">
          <ul className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-texto">
            {analisis.riesgos_o_dudas.map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        </Seccion>
      )}

      {mensaje_linkedin && (
        <Seccion titulo="Mensaje para LinkedIn">
          <div className="rounded-lg border border-borde bg-surface-alt p-4">
            <p className="whitespace-pre-line text-sm leading-relaxed text-texto">
              {mensaje_linkedin.mensaje}
            </p>
          </div>
          <button
            type="button"
            onClick={copiar}
            className="mt-3 rounded-lg bg-violeta px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90"
          >
            {copiado ? "¡Copiado!" : "Copiar"}
          </button>
        </Seccion>
      )}

      {cv_pdf_url && (
        <Seccion titulo="CV en formato ATS">
          <a
            href={downloadUrl(cv_pdf_url)}
            target="_blank"
            rel="noreferrer"
            className="inline-block rounded-lg bg-acento px-4 py-2 text-sm font-medium text-white transition-opacity hover:opacity-90"
          >
            Descargar CV en PDF
          </a>
        </Seccion>
      )}
    </div>
  );
}
