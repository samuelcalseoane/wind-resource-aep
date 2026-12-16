# wind-resource-aep

[English](README.md) · **Español**

Recurso eólico y producción anual (AEP) a partir de datos abiertos de reanálisis. La herramienta descarga 10 años de viento horario de ERA5, lo extrapola a la altura de buje, corrige la densidad real del aire, aplica una curva de potencia validada frente al fabricante y calcula la producción bruta y neta y, si se quiere, la rentabilidad del proyecto.

La hice para completar mi TFM de 2022, el proyecto de ejecución de un parque eólico de 20 MW, con el paso que quedaba fuera de su alcance: **un estudio de recurso eólico con datos reales.** La herramienta también criba Galicia y ordena las zonas por factor de capacidad.

## Caso de estudio: completar mi TFM con un estudio de recurso

Mi TFM del Máster en Eficiencia Energética y Energías Renovables es el proyecto de ejecución de **«Vientos del Páramo»**: un parque de 20 MW en Hontoria de la Cantera y Cogollos (Burgos), con 10 Vestas V110-2.0 MW a 95 m de buje y cotas de 971 a 983 m. Abarca la implantación, la obra civil, la infraestructura eléctrica, la subestación, la tramitación, la protección de la avifauna y la economía. El enunciado no aportaba datos de viento, así que la producción era una hipótesis de partida y no el resultado de un estudio de recurso, y los distintos capítulos trabajan con cifras algo diferentes (entre 3.396 y 3.867 horas equivalentes). Esta herramienta aporta ese estudio.

`python -m windaep tfm` recalcula el parque con ERA5 2015–2024:

| | Horas equivalentes | GWh/año del parque | Viento medio a 95 m necesario* |
|---|---|---|---|
| TFM · tabla de recurso eólico (bruta) | 3.867 | 77,3 | 6,68 m/s |
| TFM · capítulo de contaminación evitada (neta) | 3.665 | 73,3 | 6,44 m/s |
| TFM · estudio económico | 3.396 | 67,9 | 6,15 m/s |
| ERA5 · bruta, densidad estándar | 3.243 | 64,9 | ERA5: **5,98 m/s** |
| ERA5 · bruta, densidad real (1,098 kg/m³) | 3.006 | 60,1 | |
| **ERA5 · neta** (pérdidas de parque del 11,9 %) | **2.647** | **52,9** | |

\* Viento medio que daría esas horas brutas en las condiciones estándar del fabricante (distribución de Rayleigh, 1,225 kg/m³).

- **El viento explica la mayor parte de la diferencia.** La cifra bruta del TFM necesita 6,68 m/s a la altura de buje; ERA5 da 5,98 m/s.
- **La densidad del aire resta otro 7,3 %.** A 976 m el aire es un 10 % menos denso que los 1,225 kg/m³ que suponen las curvas de potencia, una corrección que la cifra de partida del TFM no incluía.
- **El estudio económico usaba un 27 % más de energía que la estimación neta con ERA5** (66.969 frente a 52.937 MWh/año).

### Qué le pasa a la rentabilidad

`windaep/economics.py` reproduce el modelo financiero del TFM: margen de explotación antes de impuestos, precios y costes indexados a un IPC del 4 %, 20 años y una TIR mínima del 8 %. Antes de usarlo, los tests comprueban que reproduce al centésimo la TIR del 11,86 % y las ocho TIR de la tabla de sensibilidad del TFM.

| PPA a 51 €/MWh | Energía/año | TIR (antes de impuestos) | VAN al 8 % | Payback descontado | Precio mínimo (TIR = 8 %) |
|---|---|---|---|---|---|
| Hipótesis del TFM | 66.969 MWh | 11,86 % | 6,61 M€ | 13,1 años | 43,5 €/MWh |
| Producción neta ERA5 | 52.937 MWh | **8,84 %** | 1,35 M€ | 18,0 años | **49,1 €/MWh** |

**La conclusión del TFM se mantiene: el parque es viable al precio pactado.** Lo que cambia es el margen. El precio mínimo sube de unos 44 a unos 49 €/MWh, así que el colchón sobre el PPA de 51 €/MWh baja de alrededor del 15 % a alrededor del 4 %. Con esta estimación de producción, en un proyecto real el siguiente paso sería asegurar un precio mayor u optimizar la implantación antes de invertir.

Al reproducir el modelo apareció además un detalle de hoja de cálculo: los VAN del TFM estaban descontados un año de más (la inversión inicial quedó dentro de la función VNA), lo que los reduce por un factor de 1,08. La TIR y las conclusiones no cambian; un test lo documenta.

![Emplazamiento del TFM: distribución del viento ERA5, rosa de energía y producción mensual](figures/tfm_vientos_del_paramo.png)

## Cribado de Galicia

`python -m windaep cribado` evalúa las 99 celdas de ERA5 que cubren Galicia (2024) y ordena las 71 que están en tierra por factor de capacidad bruto, con el mismo aerogenerador.

![Cribado ERA5 de Galicia](figures/cribado_galicia.png)

La primera ejecución puso las mejores celdas **en la costa, a nivel del mar**. Era un artefacto: una celda de ERA5 mide unos 25 km, así que las costeras mezclan tierra y mar, y sobre el mar el viento es más intenso porque la superficie frena menos. Ahora una celda de tierra con una de mar al lado se marca como costera (22 de 71) y queda fuera del ranking principal.

Mejores celdas interiores:

| Lat. | Lon. | Cota | Viento a 95 m | Factor de capacidad bruto |
|---|---|---|---|---|
| 43,25 | -8,00 | 657 m | 6,43 m/s | 40,5 % |
| 43,25 | -7,75 | 434 m | 6,00 m/s | 36,5 % |
| 43,00 | -8,25 | 386 m | 5,97 m/s | 35,7 % |
| 43,00 | -8,00 | 720 m | 6,01 m/s | 35,6 % |
| 43,25 | -7,50 | 408 m | 5,77 m/s | 34,2 % |

Están en el interior de A Coruña y Lugo, las dos provincias que concentran la producción eólica gallega (REE, 2024: Lugo 4.284 GWh, A Coruña 3.121 GWh, Pontevedra 991 GWh, Ourense 464 GWh). La mayor parte del interior sur, en torno a Ourense, queda por debajo del 15 % (mediana del 11 %).

## Cómo funciona

| Paso | Método |
|---|---|
| Datos de viento | Reanálisis horario ERA5 (ECMWF / Copernicus) a través de la API histórica de Open-Meteo: viento a 10 y 100 m, dirección, temperatura y presión en superficie. El viento se pide explícitamente en m/s; la API usa km/h por defecto, y un test lo vigila. Las descargas se guardan en caché. |
| Altura de buje | Ley potencial de cizalladura `v(h) = v₁₀₀·(h/100)^α`, con α estimado como mediana horaria del perfil de 10 a 100 m (0,197 en el emplazamiento del TFM). |
| Densidad del aire | `ρ = p / (R·T)` con la presión y la temperatura de ERA5, llevada a la altura de buje. Corrección de la curva según IEC 61400-12-1 para máquinas con control de paso: la curva de referencia se evalúa en `v·(ρ/ρ₀)^(1/3)`. |
| Curva de potencia | La curva oficial de la V110-2.0 MW no está publicada en abierto. La curva paramétrica, `P = min(½·ρ₀·A·Cp·v³, 2 MW)` con arranque a 3 m/s y parada a 20 m/s, tiene **un solo parámetro ajustado** (Cp = 0,445), calibrado para que la AEP coincida con el gráfico que Vestas sí publica. Lo reproduce con un error de ±1,1 % entre 6,0 y 7,5 m/s. Se puede cargar una curva oficial desde un CSV. |
| Producción | Serie horaria: potencia media × horas del año. Comprobación cruzada: Weibull ajustada por máxima verosimilitud e integrada con la curva. Los dos métodos coinciden con una diferencia del 0,3 % en el emplazamiento del TFM. |
| Pérdidas | Estelas 7 %, disponibilidad 1,4 % (el 98,6 % del TFM), eléctricas 2 % y otras 2 %: un 11,9 % en total. Son hipótesis habituales, no un modelo de estelas. |
| Economía | Modelo del TFM, reproducido y con tests; precio mínimo por búsqueda de raíces. |

![Curva de potencia y validación frente al fabricante](figures/validacion_curva.png)

## Límites

- **ERA5 es un reanálisis de unos 25 km, no una medición.** A 100 m puede desviarse del orden de un ±10 % respecto a una torre meteorológica, y suaviza crestas y collados. La celda de ERA5 más cercana al parque del TFM está a 12 km. Un proyecto real necesita mediciones en el emplazamiento; esta herramienta sirve para cribar y contrastar cifras.
- **La curva de potencia es paramétrica.** Reproduce la AEP publicada por el fabricante, pero alcanza la potencia nominal hacia los 9,2 m/s, mientras que la curva real se acerca a ella de forma gradual hasta los 11,5 m/s. Está validada para vientos medios de 6,0 a 7,5 m/s; el emplazamiento del TFM, con 5,98 m/s, está en el borde de ese rango.
- **Las pérdidas son porcentajes fijos**, no un modelo de estelas sobre la disposición del parque.
- **El cribado usa un solo año (2024)** y ordena celdas de unos 25 km, no posiciones de aerogeneradores.
- **La rentabilidad se calcula antes de impuestos**, porque así calculaba el TFM su TIR, y mantiene sus hipótesis de costes y precios.

## Puesta en marcha

Requisitos: Python 3.10+ y conexión a internet (Open-Meteo es gratuito y no pide clave).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python -m windaep curva                          # valida la curva de potencia frente a Vestas
python -m windaep tfm                            # caso del TFM + rentabilidad
python -m windaep sitio --lat 43.25 --lon -8.0   # cualquier emplazamiento, ERA5 2015-2024
python -m windaep cribado                        # cribado de Galicia (99 celdas, unos minutos)
pytest                                           # 30 tests, sin necesidad de red
```

## Tests

Los tests comprueban la física con resultados conocidos, no solo que el código se ejecute:

- La curva de potencia reproduce el gráfico de AEP del fabricante.
- El ajuste de Weibull recupera los parámetros de una muestra conocida.
- La atmósfera estándar da 1,225 kg/m³.
- Un viento constante da potencia × horas.
- Los métodos de serie temporal y de Weibull coinciden en 10 años sintéticos.
- El módulo económico reproduce el margen, la TIR y la tabla de sensibilidad completa del TFM, y documenta su error en el VAN.
- La descarga pide m/s y usa la caché.
- El cribado descarta el mar y marca las celdas costeras.

GitHub Actions los ejecuta en cada push.

## Estructura

```text
windaep/
  turbine.py     curvas de potencia y corrección por densidad
  resource.py    Weibull, cizalladura y densidad del aire
  energy.py      AEP por serie horaria y por Weibull; pérdidas
  era5.py        cliente de Open-Meteo / ERA5 con caché
  site.py        evaluación completa de un emplazamiento
  economics.py   modelo financiero del TFM (TIR, VAN, payback, precio mínimo)
  tfm.py         caso del TFM: coordenadas, aerogeneradores y sus cifras
  screening.py   cribado regional por malla y marca de celdas costeras
  plots.py       figuras
results/         salidas JSON y CSV de las ejecuciones mostradas
figures/         figuras mostradas arriba
```

## Datos y licencia

Código bajo licencia MIT. Datos de viento: ERA5, Copernicus Climate Change Service (C3S), servidos por [Open-Meteo](https://open-meteo.com) (CC BY 4.0). Generación eólica por provincias: [Red Eléctrica, *El sistema eléctrico en Galicia 2024*](https://www.ree.es/sites/default/files/publication/2025/07/downloadable/Galicia.pdf).
