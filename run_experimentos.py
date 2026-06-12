"""
run_experimentos.py
Script principal de experimentación: corre los 4 algoritmos sobre instancias
seleccionadas, con N réplicas, y genera la tabla comparativa lista para el informe.

Uso:
    python run_experimentos.py --instancias datos/ --tiempo 120 --replicas 3
"""

import argparse
import os
import json
import glob
import time
import statistics
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from lector_xhstt  import leer_instancia
from evaluador      import evaluar
from vns_algorithm  import bvns, rvns, svnd, svns

ALGORITMOS = {"BVNS": bvns, "RVNS": rvns, "SVND": svnd, "SVNS": svns}

# Instancias recomendadas del paper (en orden de dificultad)
INSTANCIAS_RECOMENDADAS = [
    "BrazilInstance2",
    "BrazilInstance3",
    "BrazilInstance4",
    "BrazilInstance6",
    "FinlandElementarySchool",
    "FinlandSecondarySchool2",
    "WesternGreeceUniversity3",
    "WesternGreeceUniversity4",
    "WesternGreeceUniversity5",
]

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--instancias", default="datos/", help="Carpeta con XMLs")
    p.add_argument("--tiempo",     type=float, default=120.0)
    p.add_argument("--replicas",   type=int,   default=3)
    p.add_argument("--solo",       nargs="*",  help="Correr solo estas instancias (nombres sin .xml)")
    p.add_argument("--algoritmos", nargs="*",  default=list(ALGORITMOS.keys()),
                   help="Subset de algoritmos a correr")
    return p.parse_args()


def correr_replica(instancia, nombre_alg, func, semilla, tiempo):
    kwargs = dict(tiempo_max=tiempo, semilla=semilla, verbose=False)
    if nombre_alg == "SVNS":
        kwargs["alpha"] = 1.0
    mejor, hist = func(instancia, **kwargs)
    inf, qual = evaluar(instancia, mejor)
    return inf, qual, hist


def main():
    args = parse_args()

    # Elegir qué instancias correr
    xmls_disponibles = {
        os.path.splitext(os.path.basename(f))[0]: f
        for f in glob.glob(os.path.join(args.instancias, "*.xml"))
    }

    if args.solo:
        nombres = args.solo
    else:
        nombres = [n for n in INSTANCIAS_RECOMENDADAS if n in xmls_disponibles]
        if not nombres:
            nombres = list(xmls_disponibles.keys())[:6]  # fallback: primeras 6

    print(f"\n{'='*65}")
    print(f"  Experimento HSTP — {len(nombres)} instancias × "
          f"{args.replicas} réplicas × {len(args.algoritmos)} algoritmos")
    print(f"  Tiempo por ejecución: {args.tiempo}s")
    print(f"{'='*65}\n")

    resultados = {}   # instancia -> algoritmo -> {infs, quals, hists}
    t_global   = time.time()

    for nombre in nombres:
        if nombre not in xmls_disponibles:
            print(f"  [SKIP] {nombre} no encontrado en {args.instancias}")
            continue

        ruta = xmls_disponibles[nombre]
        print(f"\n--- {nombre} ---")
        try:
            instancia = leer_instancia(ruta)
        except Exception as e:
            print(f"  Error al cargar: {e}")
            continue

        resultados[nombre] = {}

        for alg_nombre in args.algoritmos:
            func = ALGORITMOS[alg_nombre]
            infs, quals, hists = [], [], []

            for rep in range(1, args.replicas + 1):
                t0 = time.time()
                inf, qual, hist = correr_replica(instancia, alg_nombre, func, rep, args.tiempo)
                elapsed = time.time() - t0
                infs.append(inf)
                quals.append(qual)
                hists.append(hist)
                print(f"  {alg_nombre} rep{rep}: inf={inf:.0f}  qual={qual:.1f}  ({elapsed:.0f}s)")

            resultados[nombre][alg_nombre] = {
                "infs":  infs,
                "quals": quals,
                "hists": hists,
            }

        _grafico_instancia(nombre, resultados[nombre], args.algoritmos)

    # Guardar JSON
    os.makedirs("logs", exist_ok=True)
    json_path = os.path.join("logs", "resultados_completos.json")
    # Serializar sin los historiales (demasiado pesado)
    res_serial = {
        inst: {
            alg: {
                "infs":  r["infs"],
                "quals": r["quals"],
            }
            for alg, r in algs.items()
        }
        for inst, algs in resultados.items()
    }
    with open(json_path, "w") as f:
        json.dump(res_serial, f, indent=2)
    print(f"\n[JSON] -> {json_path}")

    # Tabla
    _tabla_markdown(resultados, args.algoritmos, args.replicas)
    _tabla_latex(resultados, args.algoritmos, args.replicas)

    print(f"\nTiempo total: {(time.time()-t_global)/60:.1f} min")


def _stats(vals):
    if not vals:
        return 0, 0, 0, 0
    m  = statistics.mean(vals)
    b  = min(vals)
    p  = max(vals)
    sd = statistics.stdev(vals) if len(vals) > 1 else 0.0
    return m, b, p, sd


def _grafico_instancia(nombre, res_algs, algoritmos):
    os.makedirs("graficos", exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    fig.suptitle(nombre, fontsize=11)

    colores = {"BVNS": "#7F77DD", "RVNS": "#1D9E75", "SVND": "#BA7517", "SVNS": "#D85A30"}

    for alg in algoritmos:
        data = res_algs.get(alg, {})
        color = colores.get(alg, "gray")

        # Convergencia (mejor réplica)
        hists = data.get("hists", [])
        if hists:
            mejor_rep = min(range(len(hists)),
                            key=lambda i: min((h[1]*1e6+h[2] for h in hists[i]), default=1e12))
            hist = hists[mejor_rep]
            if hist:
                ts   = [h[0] for h in hist]
                cost = [h[1]*1e6 + h[2] for h in hist]
                axes[0].plot(ts, cost, label=alg, color=color, linewidth=1.5, marker="o", markersize=3)

        # Boxplot de calidad
        quals = data.get("quals", [])
        if quals:
            axes[1].bar(alg, statistics.mean(quals), color=color, alpha=0.75,
                        yerr=statistics.stdev(quals) if len(quals)>1 else 0,
                        capsize=4)

    axes[0].set_xlabel("Tiempo (s)")
    axes[0].set_ylabel("Costo total")
    axes[0].set_title("Convergencia (mejor réplica)")
    axes[0].legend(fontsize=8)
    axes[0].grid(True, alpha=0.3)

    axes[1].set_ylabel("Costo calidad (promedio)")
    axes[1].set_title("Calidad final por algoritmo")
    axes[1].grid(True, alpha=0.3, axis="y")

    plt.tight_layout()
    ruta = os.path.join("graficos", f"{nombre}_comparacion.png")
    plt.savefig(ruta, dpi=120)
    plt.close()
    print(f"  [Gráfico] -> {ruta}")


def _tabla_markdown(resultados, algoritmos, replicas):
    header = f"{'Instancia':<28} " + " ".join(f"{'inf/qual ' + a:<20}" for a in algoritmos)
    print(f"\n{'='*80}")
    print("  TABLA COMPARATIVA (promedio de réplicas)")
    print(f"{'='*80}")
    print(header)
    print("-" * 80)

    for inst, algs in resultados.items():
        fila = f"{inst:<28} "
        for alg in algoritmos:
            data = algs.get(alg, {})
            mi, _, _, _ = _stats(data.get("infs",  [0]))
            mq, bq, _, sq = _stats(data.get("quals", [0]))
            fila += f"{mi:.0f}/{mq:.0f}±{sq:.0f}".ljust(20)
        print(fila)
    print("-" * 80)
    print(f"  Réplicas: {replicas}  |  Formato: inf/qual±std\n")


def _tabla_latex(resultados, algoritmos, replicas):
    os.makedirs("logs", exist_ok=True)
    ruta = os.path.join("logs", "tabla_comparativa.tex")

    cols = "l" + "r" * (len(algoritmos) * 2)
    header_algs = " & ".join(
        f"\\multicolumn{{2}}{{c}}{{{a}}}" for a in algoritmos
    )
    sub_header = " & ".join(["Inf & Qual"] * len(algoritmos))

    lineas = [
        r"\begin{table}[ht]",
        r"\centering",
        r"\caption{Comparación de algoritmos VNS en instancias ITC-2011 ("
        + str(replicas) + r" réplicas)}",
        r"\label{tab:resultados}",
        r"\small",
        r"\begin{tabular}{" + cols + r"}",
        r"\hline",
        r"Instancia & " + header_algs + r" \\",
        r" & " + sub_header + r" \\",
        r"\hline",
    ]

    for inst, algs in resultados.items():
        celdas = []
        for alg in algoritmos:
            data = algs.get(alg, {})
            mi, _, _, _ = _stats(data.get("infs",  [0]))
            mq, bq, _, sq = _stats(data.get("quals", [0]))
            # Negrita si inf=0
            if mi == 0:
                celdas.append(r"\textbf{0}")
            else:
                celdas.append(f"{mi:.0f}")
            celdas.append(f"{mq:.0f}")

        lineas.append(f"{inst} & " + " & ".join(celdas) + r" \\")

    lineas += [r"\hline", r"\end{tabular}", r"\end{table}"]

    with open(ruta, "w") as f:
        f.write("\n".join(lineas))
    print(f"[LaTeX] -> {ruta}")


if __name__ == "__main__":
    main()
