// Espejo de los modelos Pydantic del backend (pipeline/*.py). Solo se tipa lo
// que la UI realmente consume.

export interface OfertaExtraida {
  puesto: string;
  empresa: string | null;
  seniority: string | null;
  modalidad: { tipo: string | null; ubicacion: string | null };
  salario: { figura: boolean; detalle: string | null };
  requisitos_obligatorios: string[];
  requisitos_deseables: string[];
  responsabilidades: string[];
  beneficios: string[];
  tecnologias_mencionadas: string[];
  idiomas: string[];
  fuente: { tipo: string; notas_extraccion: string | null };
}

export interface Fortaleza {
  requisito: string;
  evidencia_perfil: string;
  comentario: string | null;
}

export interface Brecha {
  requisito: string;
  tipo: string; // "obligatorio" | "deseable"
  comentario: string;
}

export interface AnalisisCompatibilidad {
  resumen: string;
  fortalezas: Fortaleza[];
  brechas: Brecha[];
  aspectos_a_destacar: string[];
  riesgos_o_dudas: string[];
}

export interface MensajeLinkedIn {
  mensaje: string;
  fortaleza_elegida: string;
  justificacion_eleccion: string;
}

export interface ProcessResult {
  oferta: OfertaExtraida;
  analisis: AnalisisCompatibilidad;
  mensaje_linkedin: MensajeLinkedIn | null;
  cv_pdf_url: string | null;
  errores: { paso: string; error: string }[];
}

export interface ApiError {
  error: string;
  paso: string;
}
