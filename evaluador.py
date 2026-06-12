"""
evaluador.py
Función de costo interna (rápida) + wrapper para hseval oficial.
"""

import re
import subprocess


# ──────────────────────────────────────────────
# Evaluador interno (simplificado)
# ──────────────────────────────────────────────

def evaluar(instancia, solucion: dict) -> tuple[float, float]:
    """
    Retorna (costo_infactibilidad, costo_calidad).
    Implementación simplificada de las restricciones más comunes.
    """
    inf_cost  = 0.0
    qual_cost = 0.0

    # Índice inverso: timeslot_id -> lista de evento_ids asignados
    ts_a_eventos: dict[str, list] = {}
    for ev_id, ts_id in solucion.items():
        if ts_id is None:
            continue
        ts_a_eventos.setdefault(ts_id, []).append(ev_id)

    # Índice recurso -> timeslots en uso
    recurso_ts: dict[str, set] = {}
    for ev_id, ts_id in solucion.items():
        if ts_id is None:
            continue
        ev = instancia.eventos[ev_id]
        for rr in ev.recursos_req:
            rid = rr["resource_id"]
            if rid is None:
                continue
            recurso_ts.setdefault(rid, set())
            # AVOID CLASHES: mismo recurso en mismo timeslot
            if ts_id in recurso_ts[rid]:
                inf_cost += 1
            recurso_ts[rid].add(ts_id)

    # AVOID UNAVAILABLE TIMES
    for ev_id, ts_id in solucion.items():
        if ts_id is None:
            continue
        ev = instancia.eventos[ev_id]
        for rr in ev.recursos_req:
            rid = rr["resource_id"]
            if rid is None:
                continue
            r_data = instancia.recursos.get(rid, {})
            if ts_id in r_data.get("unavailable", set()):
                inf_cost += 1

    # ASSIGN TIME: penalizar eventos sin asignación
    for ev_id in instancia.eventos:
        if solucion.get(ev_id) is None:
            inf_cost += 10

    # Costo de calidad: huecos (idle times) — estimación simple
    # Contar timeslots sin uso entre el primero y el último para cada recurso
    ts_index = {t["id"]: t["index"] for t in instancia.timeslots}
    for rid, ts_set in recurso_ts.items():
        indices = sorted(ts_index.get(t, 0) for t in ts_set)
        if len(indices) > 1:
            gaps = sum(
                indices[i+1] - indices[i] - 1
                for i in range(len(indices) - 1)
            )
            qual_cost += gaps

    return inf_cost, qual_cost


def costo_total(instancia, solucion: dict) -> float:
    """Un único número para comparar soluciones (inf tiene prioridad)."""
    inf, qual = evaluar(instancia, solucion)
    return inf * 1_000_000 + qual


# ──────────────────────────────────────────────
# Wrapper para hseval (validador oficial)
# ──────────────────────────────────────────────

def evaluar_con_hseval(instancia_xml: str, solucion_xml: str) -> tuple[int, float]:
    """
    Llama al validador oficial hseval y retorna (inf_cost, qual_cost).
    Requiere que hseval esté en el PATH (Linux/WSL).
    """
    cmd    = f"hseval {instancia_xml} {solucion_xml}"
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    output = result.stdout.strip()

    match = re.search(r"Cost:\s*(\d+)/([\d\.]+)", output)
    if match:
        return int(match.group(1)), float(match.group(2))

    # Intentar formato alternativo
    match2 = re.search(r"(\d+)\s*/\s*([\d\.]+)", output)
    if match2:
        return int(match2.group(1)), float(match2.group(2))

    print(f"[hseval] Salida no reconocida:\n{output}")
    raise ValueError("No se pudo parsear la salida de hseval")
