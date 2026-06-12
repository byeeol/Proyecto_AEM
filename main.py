"""
main.py
Punto de entrada principal del solucionador HSTP.

Uso:
    python main.py --instancia datos/brazil1.xml --tiempo 300 --semilla 42 --algoritmo svns
"""

import argparse
import os
import time
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from lector_xhstt  import leer_instancia, escribir_solucion
from evaluador      import evaluar
from vns_algorithm  import bvns, rvns, svnd, svns


def parse_args():
    p = argparse.ArgumentParser(description="Solucionador HSTP con VNS")
    p.add_argument("--instancia",  required=True, help="Ruta al archivo XML de instancia")
    p.add_argument("--tiempo",     type=float, default=300.0, help="Tiempo límite en segundos")
    p.add_argument("--semilla",    type=int,   default=42,    help="Semilla aleatoria")
    p.add_argument("--algoritmo",  default="svns",
                   choices=["bvns", "rvns", "svnd", "svns"],
                   help="Algoritmo a usar (default: svns)")
    p.add_argument("--alpha",      type=float, default=1.0,   help="Parámetro alpha para SVNS")
    p.add_argument("--salida",     default=None, help="Ruta de la solución XML (opcional)")
    p.add_argument("--log",        default=None, help="Ruta del log JSON (opcional)")
    p.add_argument("--grafico",    default=None, help="Ruta del gráfico PNG (opcional)")
    return p.parse_args()


ALGORITMOS = {"bvns": bvns, "rvns": rvns, "svnd": svnd, "svns": svns}


def main():
    args = parse_args()

    # ── Nombres de salida por defecto ──────────────────────
    base     = os.path.splitext(os.path.basename(args.instancia))[0]
    salida   = args.salida  or os.path.join("soluciones", f"{base}_{args.algoritmo}_s{args.semilla}.xml")
    log_path = args.log     or os.path.join("logs",      f"{base}_{args.algoritmo}_s{args.semilla}.json")
    grafi    = args.grafico or os.path.join("graficos",  f"{base}_{args.algoritmo}_s{args.semilla}.png")

    os.makedirs("soluciones", exist_ok=True)
    os.makedirs("logs",       exist_ok=True)
    os.makedirs("graficos",   exist_ok=True)

    # ── Cargar instancia ───────────────────────────────────
    print(f"\n{'='*55}")
    print(f"  Instancia : {args.instancia}")
    print(f"  Algoritmo : {args.algoritmo.upper()}  |  Tiempo: {args.tiempo}s  |  Semilla: {args.semilla}")
    print(f"{'='*55}\n")

    instancia = leer_instancia(args.instancia)

    # ── Ejecutar algoritmo ─────────────────────────────────
    t_inicio = time.time()
    func     = ALGORITMOS[args.algoritmo]

    if args.algoritmo == "svns":
        mejor, historial = func(instancia,
                                 tiempo_max=args.tiempo,
                                 semilla=args.semilla,
                                 alpha=args.alpha,
                                 verbose=True)
    else:
        mejor, historial = func(instancia,
                                 tiempo_max=args.tiempo,
                                 semilla=args.semilla,
                                 verbose=True)

    t_total  = time.time() - t_inicio
    inf, qual = evaluar(instancia, mejor)

    # ── Resultados ─────────────────────────────────────────
    print(f"\n{'='*55}")
    print(f"  Resultado final:")
    print(f"    Costo infactibilidad : {inf:.0f}")
    print(f"    Costo calidad        : {qual:.0f}")
    print(f"    Tiempo total         : {t_total:.1f}s")
    print(f"{'='*55}\n")

    # ── Guardar solución XML ───────────────────────────────
    escribir_solucion(instancia, mejor, salida)

    # ── Guardar log ───────────────────────────────────────
    log_data = {
        "instancia":  args.instancia,
        "algoritmo":  args.algoritmo,
        "semilla":    args.semilla,
        "tiempo_max": args.tiempo,
        "alpha":      args.alpha if args.algoritmo == "svns" else None,
        "inf_final":  inf,
        "qual_final": qual,
        "tiempo_total": t_total,
        "historial":  historial
    }
    with open(log_path, "w") as f:
        json.dump(log_data, f, indent=2)
    print(f"[Log guardado] -> {log_path}")

    # ── Gráfico de convergencia ───────────────────────────
    if len(historial) > 1:
        tiempos = [h[0] for h in historial]
        costos  = [h[1] * 1_000_000 + h[2] for h in historial]

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4))
        fig.suptitle(f"{base} — {args.algoritmo.upper()} (semilla {args.semilla})")

        # Costo total
        ax1.plot(tiempos, costos, marker="o", markersize=3, linewidth=1.5)
        ax1.set_xlabel("Tiempo (s)")
        ax1.set_ylabel("Costo total")
        ax1.set_title("Convergencia — Costo total")
        ax1.grid(True, alpha=0.3)

        # Infactibilidad y calidad por separado
        infs  = [h[1] for h in historial]
        quals = [h[2] for h in historial]
        ax2.plot(tiempos, infs,  label="Infactibilidad", marker="s", markersize=3)
        ax2.plot(tiempos, quals, label="Calidad",        marker="^", markersize=3)
        ax2.set_xlabel("Tiempo (s)")
        ax2.set_ylabel("Costo")
        ax2.set_title("Infactibilidad vs Calidad")
        ax2.legend()
        ax2.grid(True, alpha=0.3)

        plt.tight_layout()
        plt.savefig(grafi, dpi=120)
        print(f"[Gráfico guardado] -> {grafi}")
        plt.close()

    return mejor, historial


if __name__ == "__main__":
    main()
