"""Priorización: impacto (horas recuperables) vs. esfuerzo (complejidad)."""
import pandas as pd

from .schemas import MapaEmpresa


def _acotar(x: int) -> int:
    return max(1, min(5, int(x)))


def tabla_oportunidades(mapa: MapaEmpresa) -> pd.DataFrame:
    filas = []
    for o in mapa.oportunidades:
        potencial, complejidad = _acotar(o.potencial_ia), _acotar(o.complejidad)
        horas_mes = round(o.horas_semana_total * 4.3, 1)
        # Horas que la IA podría recuperar realmente (potencial 5 ≈ 80%, potencial 1 ≈ 16%)
        horas_recuperables = round(horas_mes * potencial / 5 * 0.8, 1)
        filas.append(
            {
                "Oportunidad": o.titulo,
                "Áreas": ", ".join(o.areas),
                "Roles": len(o.roles_afectados),
                "Horas/mes hoy": horas_mes,
                "Horas/mes recuperables": horas_recuperables,
                "Potencial IA": potencial,
                "Complejidad": complejidad,
                "Prioridad": round(horas_recuperables / complejidad, 1),
                "Quick win": complejidad <= 2 and potencial >= 4,
                "Primer paso": o.primer_paso,
            }
        )
    df = pd.DataFrame(filas)
    if not df.empty:
        df = df.sort_values("Prioridad", ascending=False).reset_index(drop=True)
        df.index = df.index + 1
    return df
