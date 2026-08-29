"""
Punto de entrada de la API. Por ahora solo expone un health check —
los endpoints reales del pipeline (extracción, compatibilidad, carta de
presentación, CV ATS) se agregan cuando los 4 pasos estén implementados.
"""

from fastapi import FastAPI

app = FastAPI(title="JobFit API")


@app.get("/health")
def health_check():
    return {"status": "ok"}
