"""Tests de la API sin llamar al modelo: cada paso del pipeline se reemplaza."""

import pytest
from fastapi.testclient import TestClient

import main
from pipeline.compatibility import AnalisisCompatibilidad
from pipeline.cover_letter import CoverLetterError, MensajeLinkedIn
from pipeline.extract import ExtractionError, Fuente, Modalidad, OfertaExtraida, Salario

OFERTA = OfertaExtraida(
    puesto="Desarrollador Python",
    modalidad=Modalidad(),
    salario=Salario(figura=False),
    fuente=Fuente(tipo="texto"),
)
ANALISIS = AnalisisCompatibilidad(
    resumen="Encaja.", fortalezas=[], brechas=[], aspectos_a_destacar=[], riesgos_o_dudas=[]
)


@pytest.fixture
def client(monkeypatch, tmp_path):
    perfil = tmp_path / "profile.txt"
    perfil.write_text("Perfil de prueba.", encoding="utf-8")
    monkeypatch.setattr(main, "PROFILE_PATH", perfil)
    monkeypatch.setattr(main, "OUTPUTS_DIR", tmp_path / "outputs")
    monkeypatch.setattr(main, "extract_job_offer", lambda **_: OFERTA)
    monkeypatch.setattr(main, "compare_compatibility", lambda **_: ANALISIS)
    return TestClient(main.app)


def test_sin_texto_ni_imagen_devuelve_400(client):
    res = client.post("/api/process", data={"texto": "   "})
    assert res.status_code == 400
    assert res.json()["paso"] == "extraccion"


def test_formato_de_imagen_no_soportado_devuelve_400(client):
    res = client.post("/api/process", files={"imagenes": ("oferta.pdf", b"x", "application/pdf")})
    assert res.status_code == 400


def test_procesa_texto_sin_pasos_opcionales(client):
    res = client.post("/api/process", data={"texto": "Buscamos dev Python"})
    body = res.json()
    assert res.status_code == 200
    assert body["oferta"]["puesto"] == "Desarrollador Python"
    assert body["mensaje_linkedin"] is None
    assert body["errores"] == []


def test_genera_mensaje_de_linkedin(client, monkeypatch):
    mensaje = MensajeLinkedIn(mensaje="Hola", fortaleza_elegida="Python", justificacion_eleccion="x")
    monkeypatch.setattr(main, "generate_linkedin_message", lambda **_: mensaje)
    res = client.post("/api/process", data={"texto": "x", "generar_mensaje_linkedin": "true"})
    assert res.json()["mensaje_linkedin"]["mensaje"] == "Hola"


def test_un_paso_opcional_que_falla_no_pierde_el_analisis(client, monkeypatch):
    def falla(**_):
        raise CoverLetterError("sin conexión")

    monkeypatch.setattr(main, "generate_linkedin_message", falla)
    res = client.post("/api/process", data={"texto": "x", "generar_mensaje_linkedin": "true"})
    assert res.status_code == 200
    assert res.json()["analisis"]["resumen"] == "Encaja."
    assert res.json()["errores"][0]["paso"] == "mensaje_linkedin"


def test_error_del_modelo_devuelve_500(client, monkeypatch):
    def falla(**_):
        raise ExtractionError("Límite de rate excedido")

    monkeypatch.setattr(main, "extract_job_offer", falla)
    assert client.post("/api/process", data={"texto": "x"}).status_code == 500


def test_descarga_solo_pdfs_de_outputs(client):
    main.OUTPUTS_DIR.mkdir()
    (main.OUTPUTS_DIR / "cv.pdf").write_bytes(b"%PDF")
    (main.OUTPUTS_DIR / "notas.txt").write_text("privado")
    assert client.get("/api/download-cv/cv.pdf").status_code == 200
    assert client.get("/api/download-cv/notas.txt").status_code == 404
    assert client.get("/api/download-cv/..%2Fprofile.txt").status_code == 404
