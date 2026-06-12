"""
separar_instancias.py
Extrae cada instancia del archivo XHSTT-ITC2011.xml en archivos XML individuales.

Uso:
    python separar_instancias.py --archivo XHSTT-ITC2011.xml --salida datos/
"""

import argparse
import os
from lxml import etree

def separar(ruta_xml, carpeta_salida):
    os.makedirs(carpeta_salida, exist_ok=True)
    tree = etree.parse(ruta_xml)
    root = tree.getroot()

    instancias = root.findall(".//Instance")
    if not instancias:
        # A veces el nodo raíz ES la instancia
        instancias = [root] if root.tag == "Instance" else []

    if not instancias:
        print("[ERROR] No se encontraron nodos <Instance> en el XML.")
        return

    print(f"Encontradas {len(instancias)} instancias.\n")

    for inst in instancias:
        nombre = inst.get("Id", "sin_nombre")
        # Crear un XML mínimo que envuelva la instancia
        wrapper = etree.Element("HighSchoolTimetableArchive")
        instances_node = etree.SubElement(wrapper, "Instances")
        instances_node.append(inst)

        ruta = os.path.join(carpeta_salida, f"{nombre}.xml")
        etree.ElementTree(wrapper).write(
            ruta, pretty_print=True,
            xml_declaration=True, encoding="UTF-8"
        )
        eventos = len(inst.findall(".//event"))
        timeslots = len(inst.findall(".//time"))
        print(f"  [{nombre}]  eventos={eventos}  timeslots={timeslots}  -> {ruta}")

    print(f"\nListo. {len(instancias)} archivos en '{carpeta_salida}/'")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--archivo", required=True, help="Ruta a XHSTT-ITC2011.xml")
    p.add_argument("--salida",  default="datos", help="Carpeta de salida (default: datos/)")
    args = p.parse_args()
    separar(args.archivo, args.salida)
