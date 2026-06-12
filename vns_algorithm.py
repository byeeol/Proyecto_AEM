"""
vns_algorithm.py
Implementación de BVNS, RVNS, SVND y SVNS para el HSTP.
"""

import time
import random
import copy

from evaluador  import evaluar, costo_total
from movimientos import generar_vecino, vecino_aleatorio_ponderado, K_MAX


# ──────────────────────────────────────────────
# Solución inicial
# ──────────────────────────────────────────────

def solucion_greedy(instancia) -> dict:
    """
    Construcción greedy: ordena eventos por número de recursos requeridos
    (más restringidos primero) y asigna el primer timeslot disponible.
    """
    ts_ids      = [t["id"] for t in instancia.timeslots]
    solucion    = {}
    uso_recurso = {}   # recurso_id -> set(ts_id)

    # Ordenar: timeslot fijo primero, luego por cantidad de recursos
    def prioridad(ev_id):
        ev = instancia.eventos[ev_id]
        tiene_fijo = 0 if ev.timeslot_fijo else 1
        return (tiene_fijo, -len(ev.recursos_req))

    eventos_ordenados = sorted(instancia.eventos.keys(), key=prioridad)

    for ev_id in eventos_ordenados:
        ev = instancia.eventos[ev_id]

        if ev.timeslot_fijo:
            solucion[ev_id] = ev.timeslot_fijo
            _registrar_uso(ev, ev.timeslot_fijo, uso_recurso)
            continue

        mejor_ts   = None
        mejor_costo = float("inf")

        for ts in ts_ids:
            conflictos = _contar_conflictos(ev, ts, uso_recurso, instancia)
            if conflictos < mejor_costo:
                mejor_costo = conflictos
                mejor_ts    = ts
                if conflictos == 0:
                    break

        solucion[ev_id] = mejor_ts
        _registrar_uso(ev, mejor_ts, uso_recurso)

    return solucion


def solucion_aleatoria(instancia) -> dict:
    """Asignación completamente aleatoria."""
    ts_ids   = [t["id"] for t in instancia.timeslots]
    solucion = {}
    for ev_id, ev in instancia.eventos.items():
        if ev.timeslot_fijo:
            solucion[ev_id] = ev.timeslot_fijo
        else:
            solucion[ev_id] = random.choice(ts_ids)
    return solucion


def _registrar_uso(ev, ts_id, uso_recurso):
    for rr in ev.recursos_req:
        rid = rr["resource_id"]
        if rid:
            uso_recurso.setdefault(rid, set()).add(ts_id)


def _contar_conflictos(ev, ts_id, uso_recurso, instancia):
    conflictos = 0
    for rr in ev.recursos_req:
        rid = rr["resource_id"]
        if rid is None:
            continue
        if ts_id in uso_recurso.get(rid, set()):
            conflictos += 1
        r_data = instancia.recursos.get(rid, {})
        if ts_id in r_data.get("unavailable", set()):
            conflictos += 2   # Penalizar más la no-disponibilidad
    return conflictos


# ──────────────────────────────────────────────
# Distancia de Hamming entre soluciones
# ──────────────────────────────────────────────

def hamming(s1: dict, s2: dict, instancia) -> int:
    """Número de eventos con diferente timeslot asignado."""
    return sum(
        1 for ev_id in instancia.eventos
        if s1.get(ev_id) != s2.get(ev_id)
    )


# ──────────────────────────────────────────────
# Búsqueda local (descenso RNA)
# ──────────────────────────────────────────────

def descenso_rna(solucion: dict, instancia, t0: float, tiempo_max: float, max_no_mejora: int = 1_000_000,
                 tiene_recursos: bool = False) -> dict:
    """
    Random Non-Ascent (RNA): acepta movimientos que no empeoran el costo.
    Se detiene tras max_no_mejora iteraciones consecutivas sin mejora, O si se acaba el tiempo.
    """
    mejor      = solucion
    mejor_cost = costo_total(instancia, mejor)
    no_mejora  = 0

    while no_mejora < max_no_mejora:
        # ─── ¡FRENO DE EMERGENCIA! ───
        # Se revisa el reloj al inicio de CADA iteración del while
        if time.time() - t0 >= tiempo_max:
            break 

        vecino      = vecino_aleatorio_ponderado(mejor, instancia, tiene_recursos)
        costo_vec   = costo_total(instancia, vecino)

        if costo_vec <= mejor_cost:
            if costo_vec < mejor_cost:
                no_mejora = 0      
            else:
                no_mejora += 1    
            
            mejor      = vecino
            mejor_cost = costo_vec
        else:
            no_mejora += 1

    return mejor


# ──────────────────────────────────────────────
# BVNS — Basic Variable Neighborhood Search
# ──────────────────────────────────────────────

def bvns(instancia, tiempo_max: float = 300.0,
         semilla: int = 42, verbose: bool = True) -> tuple[dict, list]:
    """
    Retorna (mejor_solucion, historial_costos).
    historial_costos: lista de (tiempo_seg, inf, qual).
    """
    random.seed(semilla)
    tiene_recursos = any(
        rr["resource_id"] is None
        for ev in instancia.eventos.values()
        for rr in ev.recursos_req
    )

    sol       = solucion_greedy(instancia)
    mejor     = sol
    mejor_inf, mejor_qual = evaluar(instancia, mejor)
    historial = []
    t0        = time.time()

    def log(t, inf, qual):
        historial.append((t, inf, qual))
        if verbose:
            print(f"  t={t:.1f}s  inf={inf:.0f}  qual={qual:.0f}")

    log(0.0, mejor_inf, mejor_qual)
    k = 1

    while time.time() - t0 < tiempo_max:
        t_actual = time.time() - t0

        vecino     = generar_vecino(k, mejor, instancia)
        mejorado   = descenso_rna(vecino, instancia, t0, tiempo_max, tiene_recursos=tiene_recursos)
        inf_m, q_m = evaluar(instancia, mejorado)

        if costo_total(instancia, mejorado) <= costo_total(instancia, mejor):
            mejor      = mejorado
            mejor_inf  = inf_m
            mejor_qual = q_m
            k          = 1
            log(time.time() - t0, inf_m, q_m)
        else:
            k = k % K_MAX + 1

    return mejor, historial


# ──────────────────────────────────────────────
# RVNS — Reduced VNS (sin descenso)
# ──────────────────────────────────────────────

def rvns(instancia, tiempo_max: float = 300.0,
         semilla: int = 42, verbose: bool = True) -> tuple[dict, list]:
    random.seed(semilla)
    sol      = solucion_greedy(instancia)
    mejor    = sol
    historial = []
    t0       = time.time()
    k        = 1

    mejor_inf, mejor_qual = evaluar(instancia, mejor)
    historial.append((0.0, mejor_inf, mejor_qual))

    while time.time() - t0 < tiempo_max:
        vecino     = generar_vecino(k, mejor, instancia)
        inf_v, q_v = evaluar(instancia, vecino)

        if costo_total(instancia, vecino) < costo_total(instancia, mejor):
            mejor      = vecino
            mejor_inf  = inf_v
            mejor_qual = q_v
            k          = 1
            historial.append((time.time() - t0, inf_v, q_v))
            if verbose:
                print(f"  [RVNS] t={time.time()-t0:.1f}s  inf={inf_v:.0f}  qual={q_v:.0f}")
        else:
            k = k % K_MAX + 1

    return mejor, historial


# ──────────────────────────────────────────────
# SVND — Sequential VND
# ──────────────────────────────────────────────

def svnd(instancia, tiempo_max: float = 300.0,
         semilla: int = 42, verbose: bool = True) -> tuple[dict, list]:
    """Descenso secuencial por vecindad (cada iteración usa solo vecindad k)."""
    random.seed(semilla)
    sol      = solucion_greedy(instancia)
    mejor    = sol
    historial = []
    t0       = time.time()
    k        = 1

    mejor_inf, mejor_qual = evaluar(instancia, mejor)
    historial.append((0.0, mejor_inf, mejor_qual))

    while time.time() - t0 < tiempo_max:
        vecino     = generar_vecino(k, mejor, instancia)
        # Descenso usando sólo vecindad k
        mejorado   = _descenso_vecindad_k(vecino, instancia, k, max_iter=10_000)
        inf_m, q_m = evaluar(instancia, mejorado)

        if costo_total(instancia, mejorado) < costo_total(instancia, mejor):
            mejor      = mejorado
            mejor_inf  = inf_m
            mejor_qual = q_m
            k          = 1
            historial.append((time.time() - t0, inf_m, q_m))
            if verbose:
                print(f"  [SVND] t={time.time()-t0:.1f}s  inf={inf_m:.0f}  qual={q_m:.0f}")
        else:
            k = k % K_MAX + 1

    return mejor, historial


def _descenso_vecindad_k(solucion, instancia, k, max_iter=10_000):
    actual     = solucion
    costo_act  = costo_total(instancia, actual)
    for _ in range(max_iter):
        vecino    = generar_vecino(k, actual, instancia)
        costo_vec = costo_total(instancia, vecino)
        if costo_vec <= costo_act:
            actual    = vecino
            costo_act = costo_vec
    return actual


# ──────────────────────────────────────────────
# SVNS — Skewed VNS  ★ (mejor variante según el paper)
# ──────────────────────────────────────────────

def svns(instancia, tiempo_max: float = 300.0,
         semilla: int = 42, alpha: float = 1.0,
         verbose: bool = True) -> tuple[dict, list]:
    """
    SVNS: acepta s'' si f(s'') - alpha * hamming(s'', mejor) <= f(mejor).
    Esto permite escapar de valles grandes sin depender solo de aleatoriedad.
    """
    random.seed(semilla)
    tiene_recursos = any(
        rr["resource_id"] is None
        for ev in instancia.eventos.values()
        for rr in ev.recursos_req
    )

    sol      = solucion_greedy(instancia)
    mejor    = sol
    historial = []
    t0       = time.time()
    k        = 1

    mejor_inf, mejor_qual = evaluar(instancia, mejor)
    historial.append((0.0, mejor_inf, mejor_qual))

    if verbose:
        print(f"[SVNS] Inicio: inf={mejor_inf:.0f}  qual={mejor_qual:.0f}")

    while time.time() - t0 < tiempo_max:
        # Generar vecino aleatorio con vecindad k
        vecino   = generar_vecino(k, mejor, instancia)

        # Descenso usando vecindad k (igual que SVND)
        mejorado = _descenso_vecindad_k(vecino, instancia, k, max_iter=20_000)

        inf_m, q_m = evaluar(instancia, mejorado)
        costo_m    = costo_total(instancia, mejorado)
        costo_mej  = costo_total(instancia, mejor)
        dist       = hamming(mejorado, mejor, instancia)

        # Criterio de aceptación sesgado (skewed)
        if costo_m - alpha * dist <= costo_mej:
            mejor      = mejorado
            mejor_inf  = inf_m
            mejor_qual = q_m
            k          = 1
            historial.append((time.time() - t0, inf_m, q_m))
            if verbose:
                print(f"  [SVNS] t={time.time()-t0:.1f}s  inf={inf_m:.0f}  qual={q_m:.0f}  dist={dist}")
        else:
            k = k % K_MAX + 1

    return mejor, historial
