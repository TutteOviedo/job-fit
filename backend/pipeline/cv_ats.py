"""
Paso 4 del pipeline: generación de CV en formato ATS-friendly.

Toma la `OfertaExtraida` (paso 1), el `AnalisisCompatibilidad` (paso 2) y el
perfil real del candidato en texto plano, y genera un CV reordenado y
priorizado para esa oferta puntual, exportado a PDF con WeasyPrint.

Regla dura: nunca se inventa experiencia, títulos ni habilidades que no
estén en el perfil real — el modelo solo reorganiza y enfatiza lo que ya es
cierto. Las "brechas" del análisis de compatibilidad (lo que el candidato NO
tiene) nunca se usan para agregar contenido al CV.

Internamente son dos sub-pasos:
  A) `generate_cv_content`: genera el contenido estructurado (CVEstructurado)
     vía la Anthropic API con salida estructurada.
  B) `render_cv_pdf`: convierte ese contenido a HTML propio (ATS-friendly) y
     lo renderiza a PDF con WeasyPrint.

Se exponen ambos sub-pasos como funciones públicas (además de
`generate_ats_cv`, que los encadena) para poder reutilizar el contenido
estructurado ya generado sin tener que volver a llamar al modelo — por
ejemplo desde un script de test que quiere inspeccionar el JSON intermedio.
"""

from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path
from typing import List, Optional

import anthropic
from pydantic import BaseModel

from pipeline.compatibility import AnalisisCompatibilidad
from pipeline.extract import OfertaExtraida

MODEL = "claude-opus-5"
MAX_TOKENS = 16000

ACCENT_COLOR = "#6C4AB6"

DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"


class CVError(Exception):
    """Error base para cualquier falla durante la generación del CV."""


class PerfilVacioError(CVError):
    """El perfil del candidato llegó vacío o en blanco."""


class ModelResponseError(CVError):
    """El modelo rechazó la solicitud o la respuesta no matcheó el schema."""


class PDFGenerationError(CVError):
    """Falló la generación del PDF (WeasyPrint no disponible o error de renderizado)."""


class Contacto(BaseModel):
    email: Optional[str] = None
    telefono: Optional[str] = None
    ubicacion: Optional[str] = None
    linkedin: Optional[str] = None


class ExperienciaItem(BaseModel):
    puesto: str
    empresa: str
    periodo: str
    responsabilidades_destacadas: List[str]


class EducacionItem(BaseModel):
    titulo: str
    institucion: str
    periodo: str


class CVEstructurado(BaseModel):
    nombre_completo: str
    titulo_profesional: str
    contacto: Contacto
    experiencia: List[ExperienciaItem]
    skills_prioritarios: List[str]
    skills_adicionales: List[str]
    educacion: List[EducacionItem]
    idiomas: List[str]


SYSTEM_PROMPT = """\
Sos un especialista en reclutamiento (recruiter) de una empresa \
multinacional, experto en sistemas ATS. Tu trabajo es tomar el perfil real \
de un candidato y reorganizarlo/priorizarlo en un CV optimizado para ATS, a \
medida de una oferta laboral puntual — aplicando el mismo criterio que \
aplicarías evaluando CVs todos los días: qué keywords importan para esta \
oferta, qué orden de la información pesa más, qué formato evita que un ATS \
descarte el documento. Usás ÚNICAMENTE información real que esté en el \
perfil que te paso — nunca inventás experiencia, títulos, ni habilidades \
que no estén ahí.

El perfil te llega como texto en prosa narrativa, no como datos tabulados: \
leelo como contexto de fondo y extraé de ahí la información real del \
candidato.

También recibís la oferta laboral ya extraída (estructurada) y un análisis \
de compatibilidad ya hecho (con fortalezas, brechas, aspectos a destacar, \
etc.), como guía de qué priorizar — pero el contenido del CV sale siempre \
del perfil, nunca del análisis ni de la oferta.

Instrucciones para completar el schema:
- "titulo_profesional": tiene que seguir SIEMPRE este formato fijo, sin \
variantes libres ni redacciones creativas: "<título profesional actual \
real del candidato, tal como figura en su experiencia laboral vigente en \
el perfil> | <puesto de la oferta laboral>", separados por " | ". Por \
ejemplo, si el candidato trabaja actualmente como "Application Support \
Engineer" y la oferta es para "AI Engineer", el campo tiene que ser \
exactamente "Application Support Engineer | AI Engineer". No inventes un \
título distinto al que figura en el perfil, ni resumas o adornes el \
puesto de la oferta.
- "experiencia": incluí TODOS los puestos reales que aparecen en el \
perfil, sin omitir ninguno. Para cada uno, reordená \
"responsabilidades_destacadas" priorizando primero lo más relevante para \
la oferta (por ejemplo, si la oferta pone foco en IA, priorizá las \
responsabilidades de ese tipo del rol actual antes que tareas genéricas de \
soporte), sin inventar responsabilidades que no estén en el perfil.
- "skills_prioritarios": skills reales del perfil que matchean con la \
oferta. Usá "tecnologias_mencionadas" y los requisitos de la oferta, y las \
"fortalezas" del análisis de compatibilidad, como guía de qué priorizar.
- "skills_adicionales": el resto de los skills reales del perfil — no \
descartes ninguno, van después de los prioritarios.
- "educacion" e "idiomas": tomalos tal cual figuran en el perfil.
- "contacto": completá cada campo únicamente si el dato real aparece en el \
perfil (email, teléfono, ubicación, LinkedIn). Si un dato no está en el \
perfil, dejalo en null — no lo inventes ni lo completes con un placeholder.

Restricciones estrictas:
- Las "brechas" del análisis de compatibilidad son cosas que el candidato \
NO tiene: nunca las uses para agregar contenido al CV, ni para completar \
skills, experiencia o educación.
- No inventes ni exageres experiencia, títulos, certificaciones ni \
habilidades que no estén respaldadas por el perfil real. Reorganizar y \
priorizar sí; inventar, no.
"""


def _build_prompt(oferta_json: str, analisis_json: str, perfil_texto: str) -> str:
    return (
        "Generá el contenido estructurado del CV según el schema provisto, "
        "a partir del perfil real del candidato, priorizado para la "
        "siguiente oferta laboral (usando también el análisis de "
        "compatibilidad como guía de qué priorizar, nunca como fuente de "
        "contenido nuevo).\n\n"
        f"OFERTA LABORAL (JSON):\n{oferta_json}\n\n"
        f"ANÁLISIS DE COMPATIBILIDAD (JSON):\n{analisis_json}\n\n"
        f"PERFIL DEL CANDIDATO (texto en prosa):\n{perfil_texto}"
    )


def generate_cv_content(
    oferta: OfertaExtraida,
    analisis: AnalisisCompatibilidad,
    perfil_texto: str,
    client: Optional[anthropic.Anthropic] = None,
) -> CVEstructurado:
    """
    Sub-paso A: genera el contenido estructurado del CV (`CVEstructurado`)
    a partir de la oferta extraída, el análisis de compatibilidad y el
    perfil real del candidato, usando la Anthropic API con salida
    estructurada (JSON forzado por schema).

    Raises:
        PerfilVacioError: si `perfil_texto` está vacío o en blanco.
        ModelResponseError: si la llamada a la API falló, el modelo rechazó
            la solicitud (`stop_reason == "refusal"`), o la respuesta no
            matcheó el schema esperado.
    """
    clean_perfil = perfil_texto.strip() if perfil_texto else ""
    if not clean_perfil:
        raise PerfilVacioError("El perfil del candidato está vacío.")

    client = client or anthropic.Anthropic()
    prompt = _build_prompt(
        oferta.model_dump_json(indent=2),
        analisis.model_dump_json(indent=2),
        clean_perfil,
    )

    try:
        response = client.messages.parse(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
            output_format=CVEstructurado,
        )
    except anthropic.BadRequestError as e:
        raise ModelResponseError(f"Solicitud inválida a la API de Claude: {e.message}") from e
    except anthropic.RateLimitError as e:
        raise ModelResponseError("Límite de rate excedido en la API de Claude.") from e
    except anthropic.APIConnectionError as e:
        raise ModelResponseError("No se pudo conectar con la API de Claude.") from e
    except anthropic.APIStatusError as e:
        raise ModelResponseError(f"Error de la API de Claude ({e.status_code}): {e.message}") from e

    if response.stop_reason == "refusal":
        category = getattr(response.stop_details, "category", None)
        raise ModelResponseError(
            f"El modelo rechazó procesar la generación del CV (categoría: {category})."
        )

    parsed = response.parsed_output
    if parsed is None:
        raise ModelResponseError("La respuesta del modelo no matcheó el schema esperado.")

    return parsed


def _build_html(cv: CVEstructurado) -> str:
    contacto_partes = [
        v
        for v in (cv.contacto.email, cv.contacto.telefono, cv.contacto.ubicacion, cv.contacto.linkedin)
        if v
    ]
    contacto_html = " &nbsp;|&nbsp; ".join(escape(p) for p in contacto_partes)

    experiencia_html = ""
    for exp in cv.experiencia:
        responsabilidades = "".join(
            f"<p>– {escape(r)}</p>" for r in exp.responsabilidades_destacadas
        )
        experiencia_html += f"""
        <div class="item">
            <p class="item-period">{escape(exp.periodo)}</p>
            <p class="item-title">{escape(exp.puesto)} — {escape(exp.empresa)}</p>
            <div class="responsabilidades">{responsabilidades}</div>
        </div>
        """

    educacion_html = ""
    for edu in cv.educacion:
        educacion_html += f"""
        <div class="item">
            <p class="item-period">{escape(edu.periodo)}</p>
            <p class="item-title">{escape(edu.titulo)} — {escape(edu.institucion)}</p>
        </div>
        """

    skills_prioritarios_html = "".join(f"<p>– {escape(s)}</p>" for s in cv.skills_prioritarios)
    skills_adicionales_html = "".join(f"<p>– {escape(s)}</p>" for s in cv.skills_adicionales)
    idiomas_html = ", ".join(escape(i) for i in cv.idiomas)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>{escape(cv.nombre_completo)} — CV</title>
<style>
    @page {{
        size: A4;
        margin: 2cm;
    }}
    body {{
        font-family: Arial, Helvetica, sans-serif;
        font-size: 10.5pt;
        line-height: 1.4;
        color: #1a1a1a;
    }}
    header {{
        margin-bottom: 16pt;
    }}
    h1 {{
        font-size: 20pt;
        font-weight: bold;
        margin: 0 0 2pt 0;
    }}
    .titulo-profesional {{
        font-size: 12pt;
        margin: 0 0 6pt 0;
    }}
    .contacto {{
        font-size: 9.5pt;
        color: #333333;
    }}
    h2 {{
        font-size: 12pt;
        font-weight: bold;
        color: {ACCENT_COLOR};
        border-bottom: 1pt solid {ACCENT_COLOR};
        padding-bottom: 2pt;
        margin: 14pt 0 8pt 0;
    }}
    .item {{
        margin-bottom: 8pt;
    }}
    .item-period {{
        font-style: italic;
        font-size: 9.5pt;
        color: #444444;
        margin-bottom: 1pt;
    }}
    .item-title {{
        font-weight: bold;
    }}
    p {{
        margin: 0;
    }}
    .responsabilidades {{
        margin-top: 4pt;
    }}
    .responsabilidades p {{
        margin-bottom: 2pt;
    }}
    .skills-label {{
        font-weight: bold;
        margin-bottom: 4pt;
    }}
    .skills-lista p {{
        margin-bottom: 2pt;
    }}
</style>
</head>
<body>
    <header>
        <h1>{escape(cv.nombre_completo)}</h1>
        <p class="titulo-profesional">{escape(cv.titulo_profesional)}</p>
        <p class="contacto">{contacto_html}</p>
    </header>

    <section>
        <h2>Experiencia</h2>
        {experiencia_html}
    </section>

    <section>
        <h2>Skills</h2>
        <p class="skills-label">Prioritarios</p>
        <div class="skills-lista">{skills_prioritarios_html}</div>
        <p class="skills-label">Adicionales</p>
        <div class="skills-lista">{skills_adicionales_html}</div>
    </section>

    <section>
        <h2>Educación</h2>
        {educacion_html}
    </section>

    <section>
        <h2>Idiomas</h2>
        <p>{idiomas_html}</p>
    </section>
</body>
</html>
"""


def render_cv_pdf(cv: CVEstructurado, output_dir: Optional[Path] = None) -> str:
    """
    Sub-paso B: convierte el `CVEstructurado` a HTML propio (ATS-friendly,
    una sola columna, sin imágenes ni tablas de layout) y lo renderiza a PDF
    con WeasyPrint.

    Returns:
        La ruta (str) al PDF generado, dentro de `output_dir` (por defecto
        `backend/outputs/`, gitignored), con nombre `cv_<timestamp>.pdf`.

    Raises:
        PDFGenerationError: si WeasyPrint no está disponible en el entorno
            (por ejemplo, faltan sus dependencias de sistema en Windows) o
            si falla el renderizado del HTML a PDF.
    """
    try:
        from weasyprint import HTML
    except (ImportError, OSError) as e:
        raise PDFGenerationError(
            "No se pudo cargar WeasyPrint. En Windows necesita las librerías "
            f"de sistema de GTK (Pango/cairo/gobject) instaladas y en el PATH: {e}"
        ) from e

    html_content = _build_html(cv)

    output_dir = output_dir or DEFAULT_OUTPUT_DIR
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = output_dir / f"cv_{timestamp}.pdf"

    try:
        HTML(string=html_content).write_pdf(str(output_path))
    except Exception as e:
        raise PDFGenerationError(f"Error al renderizar el PDF del CV: {e}") from e

    return str(output_path)


def generate_ats_cv(
    oferta: OfertaExtraida,
    analisis: AnalisisCompatibilidad,
    perfil_texto: str,
    client: Optional[anthropic.Anthropic] = None,
) -> str:
    """
    Genera un CV ATS-friendly en PDF, priorizado para una oferta laboral
    puntual, a partir de la oferta extraída (paso 1), el análisis de
    compatibilidad (paso 2) y el perfil real del candidato.

    Encadena los dos sub-pasos: `generate_cv_content` (contenido
    estructurado vía la Anthropic API) y `render_cv_pdf` (HTML + WeasyPrint).

    Returns:
        La ruta (str) al PDF generado.

    Raises:
        PerfilVacioError, ModelResponseError: ver `generate_cv_content`.
        PDFGenerationError: ver `render_cv_pdf`.
    """
    cv = generate_cv_content(oferta, analisis, perfil_texto, client)
    return render_cv_pdf(cv)
