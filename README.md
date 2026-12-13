# Simulación del flujo peatonal bidireccional en un pasillo

Proyecto final de **Modelado, Dinámica de Sistemas y Simulación (SIS-216)** — Ingeniería de Sistemas.

**Integrantes:** Sergio Fernández Davila · Brandon Silva
**Docente:** Bryan Carlos Camargo Pacheco

Modelo basado en agentes, hecho en NetLogo 7.0.4, de peatones que cruzan un pasillo en dos sentidos. Compara el flujo libre con una política de carriles ordenados («conserve su derecha»), con y sin un obstáculo central, para dos anchos de pasillo y dos niveles de demanda.

## Resultado principal

Con carriles ordenados, los peatones que cruzan el pasillo en 200 s pasan de 3,45 a 269,10 por corrida (78 veces más) y los conflictos bajan 85,3 % (t de Welch = 159,4 y −258,1; p < 0,001; 6400 corridas por escenario). Sin carriles, el pasillo se bloquea en unos 20 s. El modelo reproduce el tiempo teórico de flujo libre con un error de 3,0 %.

## Contenido

```
.
├── README.md
├── modelo/
│   └── proyecto-final.nlogox          # Modelo NetLogo con el experimento de BehaviorSpace
├── analisis/
│   └── analizar_simulacion.py         # Estadística, pruebas de hipótesis y gráficas
├── datos/
│   └── flujo-peatonal-tick-final.csv  # Tick 1000 de las 25 600 corridas
├── resultados/                        # Tablas y gráficas que genera el script
├── informe/
│   └── informe_final.pdf
└── presentacion/
    └── enlace_video.md                # Enlace al video y a la presentación en Canva
```

## Cómo ejecutar el modelo

1. Instala [NetLogo 7.0.4](https://ccl.northwestern.edu/netlogo/).
2. Abre `modelo/proyecto-final.nlogox`.
3. Ajusta los deslizadores y los interruptores, pulsa **iniciar** y luego **correr**.

La pestaña **Info** del modelo explica las reglas, los controles y qué observar.

## Cómo reproducir el experimento

1. En NetLogo abre **Herramientas → BehaviorSpace** y ejecuta `flujo-peatonal-escenarios` con salida en formato **table**.
2. Guarda el CSV como `analisis/flujo-peatonal-escenarios.csv`. **No lo abras ni lo guardes con Excel**: Excel corta el archivo en 1 048 576 filas.
3. Instala las dependencias y ejecuta el análisis:

```bash
pip install pandas numpy scipy matplotlib
python analisis/analizar_simulacion.py analisis/flujo-peatonal-escenarios.csv
```

El script lee el CSV por partes, conserva el tick final de cada corrida y guarda en `resultados/`:

- `resumen_por_escenario.csv`: media, desviación estándar, mínimo y máximo.
- `efecto_demanda.csv`: medias por escenario y nivel de demanda, con el porcentaje de demanda atendida.
- `pruebas_hipotesis.csv`: t de Welch, Mann-Whitney y d de Cohen.
- Tres gráficas en PNG.

Además crea `flujo-peatonal-tick-final.csv`, que es el archivo incluido en `datos/`.

### Sobre los datos

Con métricas en cada tick, el CSV completo de BehaviorSpace ocupa unos 25,6 millones de filas, demasiado para GitHub (límite de 100 MB por archivo). Por eso el repositorio incluye solo el tick final de cada corrida. Si copias `datos/flujo-peatonal-tick-final.csv` en la carpeta `analisis/`, el script lo usa directamente sin necesitar el CSV completo.

## Escala del modelo

| Elemento | Valor |
| --- | --- |
| 1 patch | 0,5 m |
| 1 tick | 0,2 s |
| Largo del pasillo | 33 patches (16,5 m) |
| Ancho | 5 o 9 patches (2,5 o 4,5 m) |
| Velocidad deseada | 0,35 a 0,65 patches/tick (0,88 a 1,63 m/s) |
| Duración de cada corrida | 1000 ticks (200 s) |

## Referencias

- Weidmann, U. (1993). *Transporttechnik der Fussgänger*. ETH Zürich.
- Fruin, J. J. (1971). *Pedestrian Planning and Design*.
- Helbing, D. y Molnár, P. (1995). Social force model for pedestrian dynamics. *Physical Review E*, 51(5), 4282–4286.
- Grimm, V. et al. (2020). The ODD protocol for describing agent-based and other simulation models: a second update. *JASSS*, 23(2), 7.
