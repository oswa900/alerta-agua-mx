"""CLI: python -m alerta_agua {descargar,procesar,todo}"""

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import config, descarga, geo, kpis, pronostico, sequia, sitio


def descargar(cache: Path) -> None:
    meta = descarga.descargar_monitor(cache / "MunicipiosSequia.xlsx")
    print(f"Monitor de Sequía: {meta['bytes']:,} bytes, sha256 {meta['sha256'][:12]}…")
    nuevas = descarga.descargar_inegi(cache / "inegi")
    print(f"INEGI: {nuevas} entidades descargadas (el resto ya estaba en caché)")


def procesar(cache: Path, salida: Path) -> None:
    xlsx = cache / "MunicipiosSequia.xlsx"
    monitor = sequia.leer_monitor(xlsx)
    r = monitor.resumen
    atraso = (date.today() - monitor.fechas[-1].date()).days
    if atraso > config.DIAS_ATRASO_AVISO:
        print(f"AVISO: el último reporte del SMN tiene {atraso} días; la página lo indicará")
    print(f"Validación: {r['municipios_validos']} municipios, {r['fechas']} reportes "
          f"({r['primera_fecha']} a {r['ultima_fecha']}), {r['celdas_rechazadas']} celdas rechazadas, "
          f"{r['filas_rechazadas']} filas rechazadas")

    inegi, features = geo.cargar_inegi(cache / "inegi")
    cruce = geo.cruzar(monitor.municipios["cvegeo"], inegi["cvegeo"])
    sin_poblacion = inegi.loc[inegi["poblacion"].isna(), "cvegeo"].tolist()
    print(f"Cruce SMN-INEGI: {len(cruce['solo_smn'])} solo en SMN, {len(cruce['solo_inegi'])} solo en INEGI, "
          f"{len(sin_poblacion)} municipios sin población propia en el Censo 2020")

    indicadores = kpis.calcular(kpis.tabla_larga(monitor, inegi))
    print("KPIs: DuckDB y pandas coinciden")

    resultado = pronostico.ejecutar(monitor)
    for h in resultado["horizontes"]:
        e = h["evaluacion"]
        if not e.get("suficiente"):
            print(f"Pronóstico {h['etiqueta']}: {e['motivo']}")
            continue
        habilidad = ", ".join(f"{k} {v:+.1%}" for k, v in e["habilidad_rps"].items())
        estado = "PUBLICADO" if h["publicado"] else "no publicado"
        print(f"Pronóstico {h['etiqueta']}: {estado}; modelo elegido en validación: {e['elegido']}; "
              f"habilidad RPS en prueba vs {habilidad}")

    meta_ruta = xlsx.with_suffix(".json")
    meta_fuente = json.loads(meta_ruta.read_text(encoding="utf-8")) if meta_ruta.exists() else {}
    validacion = {**monitor.resumen, **cruce, "sin_poblacion_censo_2020": sin_poblacion,
                  "reglas": "docs/DISENO.md#validacion"}
    sitio.construir(
        salida / "sitio", monitor, inegi, geo.simplificar(features), indicadores,
        kpis.cambios(monitor), kpis.rachas(monitor), resultado, validacion, meta_fuente,
    )
    print(f"Sitio listo en {salida / 'sitio'}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="alerta_agua", description=__doc__)
    parser.add_argument("comando", choices=["descargar", "procesar", "todo"])
    parser.add_argument("--cache", type=Path, default=config.CACHE)
    parser.add_argument("--salida", type=Path, default=config.SALIDA)
    args = parser.parse_args(argv)
    if args.comando in ("descargar", "todo"):
        descargar(args.cache)
    if args.comando in ("procesar", "todo"):
        procesar(args.cache, args.salida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
