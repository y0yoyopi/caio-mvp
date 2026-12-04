"""Estructuras de datos que el LLM debe devolver (salida estructurada en JSON)."""
from pydantic import BaseModel, Field


class Tarea(BaseModel):
    nombre: str = Field(description="Nombre corto de la tarea, en verbo infinitivo. Ej: 'Conciliar pagos de clientes'")
    descripcion: str = Field(description="Qué hace la persona en esta tarea, en 1-2 frases")
    frecuencia: str = Field(description="Una de: diaria, semanal, mensual, eventual")
    horas_semana: float = Field(description="Horas por semana estimadas que la persona dedica a esta tarea")
    herramientas: list[str] = Field(description="Herramientas que usa hoy (Excel, WhatsApp, SAP, correo, papel...)")
    dolor: str = Field(description="Qué le molesta o qué falla de esta tarea, en palabras de la persona")
    potencial_ia: int = Field(description="Potencial de automatizar o asistir con IA, de 1 (nulo) a 5 (muy alto)")
    tipo_solucion: str = Field(description="Categoría: extracción de documentos, asistente/chatbot, automatización de flujo, reporte automático, clasificación, redacción asistida, otro")
    solucion_sugerida: str = Field(description="Solución concreta con IA en 1-2 frases")
    complejidad: int = Field(description="Complejidad de implementar la solución, de 1 (muy fácil) a 5 (muy difícil)")
    cita: str = Field(description="Frase textual corta de la entrevista que respalda esta tarea")


class AnalisisEntrevista(BaseModel):
    rol: str = Field(description="Puesto de la persona entrevistada")
    area: str = Field(description="Área de la empresa (Finanzas, Ventas, Operaciones, RR.HH., Atención al cliente, ...)")
    resumen: str = Field(description="Resumen del trabajo de la persona en 2-3 frases")
    tareas: list[Tarea]
    preocupaciones: list[str] = Field(description="Preocupaciones o miedos que expresó (ej. sobre perder su puesto, privacidad)")


class Oportunidad(BaseModel):
    titulo: str = Field(description="Nombre de la oportunidad de IA")
    descripcion: str = Field(description="Qué problema resuelve y para quién")
    areas: list[str]
    roles_afectados: list[str] = Field(description="Roles entrevistados que se beneficiarían")
    horas_semana_total: float = Field(description="Suma de horas/semana de las tareas que agrupa esta oportunidad")
    potencial_ia: int = Field(description="1 a 5")
    complejidad: int = Field(description="1 a 5")
    solucion: str = Field(description="Cómo se implementaría con IA, concreto")
    primer_paso: str = Field(description="Primer paso para un piloto de 2 semanas")


class MapaEmpresa(BaseModel):
    resumen_ejecutivo: str = Field(description="3-5 frases para el gerente general: dónde está la mayor oportunidad y por qué")
    oportunidades: list[Oportunidad]
    riesgos_adopcion: list[str] = Field(description="Riesgos de adopción detectados (miedo al recorte, datos sensibles, etc.)")
