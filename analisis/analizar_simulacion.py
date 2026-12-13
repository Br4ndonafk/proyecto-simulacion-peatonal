"""
Análisis estadístico del experimento BehaviorSpace «flujo-peatonal-escenarios».

Uso:
    python analizar_simulacion.py [ruta_al_csv]

Lee el CSV de BehaviorSpace (formato «table») por partes, conserva solo el
último tick de cada corrida y genera:
  - resumen estadístico por escenario y por escenario × demanda,
  - intervalos de confianza al 95 %,
  - pruebas t de Welch y Mann-Whitney con d de Cohen,
  - gráficas PNG y un CSV pequeño con el tick final (apto para GitHub).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

# ==========================================
# 1. CARGA DEL CSV (POR PARTES) Y LIMPIEZA
# ==========================================
BASE_DIR = Path(__file__).resolve().parent
ARCHIVO_CSV = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE_DIR / "flujo-peatonal-escenarios.csv"
ARCHIVO_TICK_FINAL = BASE_DIR / "flujo-peatonal-tick-final.csv"
SALIDA = BASE_DIR / "resultados"
SALIDA.mkdir(exist_ok=True)

def limpiar_columnas(df):
    df.columns = [c.replace("[", "").replace("]", "").strip() for c in df.columns]
    return df

if ARCHIVO_TICK_FINAL.exists() and not ARCHIVO_CSV.exists():
    # El repositorio solo incluye el tick final (el CSV completo pesa varios GB)
    df = pd.read_csv(ARCHIVO_TICK_FINAL)
else:
    partes = []
    # BehaviorSpace incluye 6 líneas de metadatos antes del encabezado
    for bloque in pd.read_csv(ARCHIVO_CSV, skiprows=6, chunksize=500_000):
        bloque = limpiar_columnas(bloque)
        if "step" in bloque.columns:
            # Con «Ejecutar indicadores a cada paso», cada corrida tiene un tick final
            ultimo = bloque.groupby("run number")["step"].transform("max")
            bloque = bloque[bloque["step"] == ultimo]
        partes.append(bloque)
    df = pd.concat(partes, ignore_index=True)
    if "step" in df.columns:
        # Una corrida puede quedar repartida entre dos bloques: nos quedamos con su tick mayor
        df = df.sort_values("step").groupby("run number", as_index=False).tail(1)
        max_step = df["step"].max()
        incompletas = (df["step"] < max_step).sum()
        if incompletas:
            print(f"Aviso: {incompletas} corridas no llegaron al tick {max_step} y se descartan.")
        df = df[df["step"] == max_step].copy()
    df.to_csv(ARCHIVO_TICK_FINAL, index=False)
    print(f"Tick final guardado en {ARCHIVO_TICK_FINAL.name} ({len(df)} corridas).")

# Normalizar booleanos que vienen como texto ("true"/"false")
for col in ["con-obstaculo?", "carriles-ordenados?"]:
    if df[col].dtype == object:
        df[col] = df[col].astype(str).str.lower().map({"true": True, "false": False})

def etiquetar_escenario(row):
    obs, car = bool(row["con-obstaculo?"]), bool(row["carriles-ordenados?"])
    return {
        (False, False): "1. Sistema Limpio",
        (True, False): "2. Con Obstáculo",
        (False, True): "3. Carriles Ordenados",
        (True, True): "4. Obstáculo + Carriles",
    }[(obs, car)]

df["Escenario"] = df.apply(etiquetar_escenario, axis=1)
df["demanda"] = df["tasa-llegada-izq"].astype(str) + "/" + df["tasa-llegada-der"].astype(str)

# El modelo reporta tiempo 0 cuando nadie cruzó: eso no es un tiempo real,
# así que se trata como dato faltante para evitar el sesgo de supervivencia.
df["tiempo-cruce-valido"] = df["tiempo-promedio-cruce"].where(df["total-cruzados"] > 0)

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 1000)

# ==========================================
# 2. RESUMEN ESTADÍSTICO
# ==========================================
metricas = ["total-cruzados", "total-conflictos", "tiempo-promedio-cruce",
            "tiempo-cruce-valido", "velocidad-promedio-actual", "count peatones"]
metricas = [m for m in metricas if m in df.columns]

print("=" * 80)
print("RESUMEN ESTADÍSTICO POR ESCENARIO (tick final)")
print("=" * 80)
resumen = df.groupby("Escenario")[metricas].agg(["mean", "std", "min", "max"]).round(2)
print(resumen)
resumen.to_csv(SALIDA / "resumen_por_escenario.csv")

print("\n" + "=" * 80)
print("CORRIDAS SIN NINGÚN CRUCE (%)")
print("=" * 80)
print((df.assign(sin_cruce=df["total-cruzados"] == 0)
         .groupby("Escenario")["sin_cruce"].mean() * 100).round(1))

print("\n" + "=" * 80)
print("EFECTO DE LA DEMANDA (medias por escenario y tasas izq/der)")
print("=" * 80)
por_demanda = (df.groupby(["Escenario", "demanda"])
                 [["total-cruzados", "total-conflictos", "tiempo-promedio-cruce"]]
                 .mean().round(2))
# Demanda ofrecida por corrida = (tasa izq + tasa der) / 100 × ticks
ticks = df["step"].max() if "step" in df.columns else 1000
ofrecida = df.groupby(["Escenario", "demanda"]).apply(
    lambda g: (g["tasa-llegada-izq"].iloc[0] + g["tasa-llegada-der"].iloc[0]) / 100 * ticks)
por_demanda["% demanda atendida"] = (por_demanda["total-cruzados"] / ofrecida * 100).round(1)
print(por_demanda)
por_demanda.to_csv(SALIDA / "efecto_demanda.csv")

print("\n" + "=" * 80)
print("INTERVALOS DE CONFIANZA AL 95 %")
print("=" * 80)
for variable in ["total-cruzados", "tiempo-promedio-cruce"]:
    print(f"\n{variable}:")
    for esc, grupo in df.groupby("Escenario"):
        datos = grupo[variable].dropna()
        n = len(datos)
        if n > 1:
            media = datos.mean()
            ic_inf, ic_sup = stats.t.interval(0.95, df=n - 1, loc=media, scale=stats.sem(datos))
            print(f"  {esc:<26} | Media: {media:9.2f} | IC 95%: [{ic_inf:9.2f}, {ic_sup:9.2f}] | n = {n}")

# ==========================================
# 3. PRUEBAS DE HIPÓTESIS
# ==========================================
print("\n" + "=" * 80)
print("PRUEBAS DE HIPÓTESIS (t de Welch, Mann-Whitney y d de Cohen)")
print("=" * 80)

filas = []
def comparar(esc_a, esc_b, variable):
    a = df.loc[df["Escenario"] == esc_a, variable].dropna()
    b = df.loc[df["Escenario"] == esc_b, variable].dropna()
    if len(a) < 2 or len(b) < 2:
        return
    t_stat, p_val = stats.ttest_ind(b, a, equal_var=False)   # signo: B − A
    _, p_mw = stats.mannwhitneyu(a, b)
    d = (b.mean() - a.mean()) / np.sqrt((a.var() + b.var()) / 2)
    cambio = (b.mean() - a.mean()) / a.mean() * 100 if a.mean() != 0 else np.nan
    p_txt = "< 1e-300" if p_val == 0 else f"{p_val:.2e}"
    print(f"{esc_a} vs {esc_b} [{variable}]: {a.mean():.2f} -> {b.mean():.2f} ({cambio:+.1f} %) "
          f"| t = {t_stat:.2f}, p = {p_txt}, p(MW) = {p_mw:.2e}, d = {d:.2f} "
          f"-> {'SIGNIFICATIVO' if p_val < 0.05 else 'no significativo'}")
    filas.append(dict(A=esc_a, B=esc_b, variable=variable, media_A=a.mean(), media_B=b.mean(),
                      cambio_pct=cambio, t=t_stat, p=p_val, p_mann_whitney=p_mw, d_cohen=d,
                      n_A=len(a), n_B=len(b)))

for variable in ["total-cruzados", "total-conflictos", "tiempo-promedio-cruce", "tiempo-cruce-valido"]:
    comparar("1. Sistema Limpio", "3. Carriles Ordenados", variable)       # H1
    comparar("2. Con Obstáculo", "4. Obstáculo + Carriles", variable)      # H2
    comparar("4. Obstáculo + Carriles", "3. Carriles Ordenados", variable) # retirar el obstáculo
pd.DataFrame(filas).to_csv(SALIDA / "pruebas_hipotesis.csv", index=False)

# ==========================================
# 4. GRÁFICAS
# ==========================================
plt.style.use("seaborn-v0_8-whitegrid")
escenarios = sorted(df["Escenario"].unique())
colores = ["#257de0", "#f47230", "#00b894", "#f2a600"]

# Figura: panel de 4 indicadores (media ± desviación estándar)
fig, axes = plt.subplots(2, 2, figsize=(13, 9))
fig.suptitle("Comparación de desempeño del flujo peatonal por escenario", fontsize=14, fontweight="bold")
paneles = [
    ("total-cruzados", "Peatones que completaron el cruce", "Peatones (mayor es mejor)"),
    ("total-conflictos", "Total de conflictos / esquives", "Eventos (menor es mejor)"),
    ("tiempo-cruce-valido", "Tiempo de cruce (solo corridas con cruces)", "Ticks"),
    ("velocidad-promedio-actual", "Velocidad media al tick final", "Patches / tick"),
]
for ax, (col, titulo, ylabel) in zip(axes.flat, paneles):
    medias = [df.loc[df["Escenario"] == e, col].mean() for e in escenarios]
    desv = [df.loc[df["Escenario"] == e, col].std() for e in escenarios]
    barras = ax.bar(escenarios, medias, yerr=desv, capsize=5, color=colores[:len(escenarios)],
                    edgecolor="white", linewidth=2)
    ax.set_title(titulo, fontweight="bold")
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", rotation=15)
    for barra, m in zip(barras, medias):
        if pd.notna(m):
            # Etiqueta a la derecha del centro para no tapar la barra de error
            ax.annotate(f"{m:,.2f}", (barra.get_x() + barra.get_width() / 2, m),
                        xytext=(8, 4), textcoords="offset points", ha="left", fontsize=9)
plt.tight_layout(rect=[0, 0, 1, 0.95])
plt.savefig(SALIDA / "grafica_1_comparacion_escenarios.png", dpi=200)
plt.close()

# Figura: boxplots de variabilidad entre réplicas
fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))
fig.suptitle("Distribución y variabilidad entre réplicas", fontsize=14, fontweight="bold")
for ax, (col, titulo) in zip(axes, [("total-cruzados", "Peatones que cruzaron"),
                                    ("total-conflictos", "Conflictos / frenados")]):
    datos = [df.loc[df["Escenario"] == e, col].dropna() for e in escenarios]
    bp = ax.boxplot(datos, tick_labels=escenarios, patch_artist=True)
    for caja, color in zip(bp["boxes"], colores):
        caja.set_facecolor(color)
        caja.set_alpha(0.75)
    ax.set_title(titulo, fontweight="bold")
    ax.tick_params(axis="x", rotation=15)
plt.tight_layout(rect=[0, 0, 1, 0.93])
plt.savefig(SALIDA / "grafica_2_boxplots_variabilidad.png", dpi=200)
plt.close()

# Figura: efecto del ancho y de la demanda sobre el caudal (solo los factores que varían)
factores = [(f, t) for f, t in [("ancho-pasillo", "Caudal según ancho del pasillo (patches)"),
                                ("demanda", "Caudal según demanda (tasa izq/der, %)")]
            if f in df.columns and df[f].nunique() > 1]
if factores:
    fig, axes = plt.subplots(1, len(factores), figsize=(7 * len(factores), 5.5), squeeze=False)
    for ax, (factor, titulo) in zip(axes[0], factores):
        tabla = df.pivot_table(index="Escenario", columns=factor, values="total-cruzados", aggfunc="mean")
        tabla.plot(kind="bar", ax=ax, edgecolor="white")
        ax.set_title(titulo, fontweight="bold")
        ax.set_ylabel("Peatones que cruzaron")
        ax.set_xlabel("")
        ax.tick_params(axis="x", rotation=15)
    plt.tight_layout()
    plt.savefig(SALIDA / "grafica_3_ancho_y_demanda.png", dpi=200)
    plt.close()

print(f"\nResultados y gráficas guardados en la carpeta {SALIDA.name}/")
