import type { ProcessResult } from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") || "http://localhost:8000";

export class ProcessError extends Error {
  paso?: string;
  constructor(message: string, paso?: string) {
    super(message);
    this.name = "ProcessError";
    this.paso = paso;
  }
}

export interface ProcessInput {
  texto?: string;
  imagenes?: File[];
  generarMensajeLinkedin: boolean;
  generarCvAts: boolean;
}

export async function processOferta(input: ProcessInput): Promise<ProcessResult> {
  const form = new FormData();
  if (input.texto?.trim()) {
    form.append("texto", input.texto.trim());
  }
  for (const img of input.imagenes ?? []) {
    form.append("imagenes", img, img.name);
  }
  form.append("generar_mensaje_linkedin", String(input.generarMensajeLinkedin));
  form.append("generar_cv_ats", String(input.generarCvAts));

  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/process`, { method: "POST", body: form });
  } catch {
    throw new ProcessError(
      `No se pudo conectar con el backend en ${API_BASE}. ¿Está corriendo el servidor?`
    );
  }

  let data: unknown;
  try {
    data = await res.json();
  } catch {
    throw new ProcessError(
      `El backend respondió de forma inesperada (HTTP ${res.status}).`
    );
  }

  if (!res.ok) {
    const err = data as { error?: string; paso?: string };
    throw new ProcessError(
      err?.error || `El análisis falló (HTTP ${res.status}).`,
      err?.paso
    );
  }

  return data as ProcessResult;
}

export function downloadUrl(path: string): string {
  return `${API_BASE}${path}`;
}
