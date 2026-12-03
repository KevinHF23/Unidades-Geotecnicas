# Instructivo Técnico de Procesos — Delimitación de Unidades Geotécnicas, Perfil Estratigráfico e Integración en Civil 3D

**Proyecto:** Línea de Conducción Paita (Progresivas `0+109.23` a `9+722.34`)
**Versión de Línea Base:** `v1.0`
**Insumos Base:** `data/inputs/cuadro-maestro-paita.csv` (417 registros, 115 exploraciones) y `data/inputs/CivilReport.XLS` (167 puntos Civil 3D)

---

## 1. Arquitectura General del Flujo de Trabajo

El proceso completo se diseñó como un **pipeline modular y 100% reproducible** en 6 etapas secuenciales. Cada modificación futura en la definición de unidades geotécnicas solo requiere ajustar los criterios en el módulo `01` y re-ejecutar la cadena para regenerar automáticamente tablas, informes PDF, perfiles longitudinales, DXF y AutoLISP.

```text
[1. cuadro-maestro-paita.csv]
        │
        ▼  (01_clasificar_ug_paita.py)
  Limpieza + Parsing Cualitativo + Clustering Gower–Ward + QA
        │
        ├──► Tablas CSV (UG + Subunidades) + 4 Figuras Geotécnicas
        ├──► (02_generar_reporte_pdf.py) ──► Informe_Unidades_Geotecnicas_Paita.pdf
        │
        ▼  + [CivilReport.XLS]  (03_generar_perfil_estratigrafico.py)
  Cruce Progresiva/Offset/Cota + Validación Topográfica + 6 Láminas PNG
        │
        ├──► (04_generar_perfil_pdf.py) ──► Perfil_Estratigrafico_Longitudinal_Paita.pdf
        │
        ▼  (05_generar_cad_civil3d.py)
  Correlación Vectorial DP + Shapely unary_union (0.000 m² error) + linemerge
        │
        ├──► DXFs certificados en Metros ($INSUNITS=6): 1:1, EV10x, EV20x
        ├──► Perfiles nativos Civil 3D (.txt — Create Profile from File)
        │
        ▼  (06_generar_lisp_entmake.py)
  Cargar_UG_en_Perfil_Civil3D.lsp (v3.1 ENTMAKE nativo: PEGAR_UG / PEGAR_UG_GRILLA / COLORES_UG)
```

---

## 2. Descripción Detallada de Cada Proceso

### Fase 1 — Ingesta, Control de Calidad (QA) y Extracción Cualitativa (`src/01_clasificar_ug_paita.py`)

1. **Normalización numérica y categórica:**
   * Estandarización de símbolos SUCS (`SP - SM` → `SP-SM`, `CL - ML` → `CL-ML`, `SC - SM` → `SC-SM`).
   * Conversión explícita de `N.P.` y `-` a valores nulos controlados (`NaN`), manteniendo una variable auxiliar `IP_0 = 0` para suelos no plásticos.
   * Extracción de `Tipo_Exploracion` (`CG` calicata vs. `W` sondaje por lavado) y `Zona` (`LC`, `LI`, `SD`) desde el código `Calicata`.
2. **Extracción estructurada desde la descripción cualitativa:**
   * Expresión regular enfocada en la cláusula posterior a `Compacidad:` / `Consistencia:` (evitando falsos positivos como *"fragmentos duros al tacto"*) para asignar escala ordinal (`Suelto = 1.0`, `Medianamente denso = 2.0`, `Denso/Compacto = 3.0`, `Muy denso/Duro = 4.0`).
   * Extracción de valores `N_SPT` (`N=30` a `N=91` y rechazo `N=R`) en los sondajes `W`.
   * Detección de indicadores geológicos: óxidos de hierro/limonita, depósitos marinos, restos bioclásticos/conchas, costra calcárea/caliche, rellenos y material orgánico.
3. **Auditoría automática de calidad (QA — 29 registros marcados en `Observacion_QA`):**
   * Verificación de cierre granulométrico (`%Grava + %Arena + %Finos ≈ 100%`).
   * Detección de traslapes de profundidad (`CG-LC-AD-14 M3` y `CG-LC-AD-83 M2`).
   * Contrastación de columna `SUCS` vs. clasificación entre paréntesis en `Descripcion` (6 discrepancias resueltas priorizando laboratorio).
   * Verificación física de densidad seca reportada vs. teórica $\gamma_d = \gamma_h / (1 + w/100)$ (10 discrepancias > 0.05 g/cm³ documentadas).

---

### Fase 2 — Agrupamiento Híbrido y Definición de Unidades Geotécnicas (`src/01_clasificar_ug_paita.py`)

1. **Pre-segmentación por criterio geológico-geotécnico:**
   * **UG-1 (Cobertura superficial, n=81):** Material orgánico con raíces (`UG-1a`, n=60) y rellenos (`UG-1b`, n=21, incluyendo `CG-LI-AD-64 M1` que poseía ensayo SUCS pero es relleno).
   * **UG-2 (Suelo superficial suelto, n=31):** Estratos naturales en estado `Suelto` con techo `≤ 0.45 m` (más `CG-LI-AD-74 M1` por continuidad superficial en `0–0.6 m`), predominantes en `LI` y `SD`.
   * **UG-7 (Costra calcárea / Caliche y horizontes cementados, n=23):** Solo aplicado a registros sin SUCS de suelo (evitando reclasificar suelos con fragmentos menores de caliche/caliza). Agrupa caliche confirmado (`UG-7a`, n=14) y rechazos definitivos al avance en sondajes `W` (`UG-7b`, n=9).
   * **UG-8 (Basamento rocoso, n=27):** Roca sedimentaria fuertemente consolidada —arenisca bioclástica, caliza, conglomerado— (`UG-8a`, n=26) y afloramiento puntual de roca metamórfica foliada en `CG-LC-AD-58` (`UG-8b`, n=1).
2. **Clustering multivariado (Distancia de Gower + Agrupamiento Jerárquico Ward) en suelos naturales (`n = 285`):**
   * **Variables empleadas:** `% grava` (peso 0.5), `% finos` (1.5), `LL` (1.0), `IP_0` (1.5) y `SUCS` (1.0). Se omitió `% arena` para evitar colinealidad composicional (`G+A+F=100%`) y se excluyó `humedad` para evitar el sesgo del agua de inyección en los sondajes de lavado (`W`: mediana 9.8–14.2% vs. `CG`: 1.9–2.1%).
   * **Validación:** El índice **Silhouette** confirmó una estructura óptima en **`k = 5` (`Sil = 0.729`)**, separando limpiamente `ML` (**UG-3**), `SM` + `SC-SM` (**UG-4**, con `SC-SM` en subunidad `UG-4c`), `SP/SP-SM` (**UG-5**, más 1 estrato sin lab descrito SP-SM en `CG-LI-AD-67`) y `CL/CL-ML` (**UG-6**).
   * **Subunidades por compacidad:** Un segundo experimento Gower–Ward incorporando `Compacidad` y `Densidad seca` confirmó la subdivisión natural de `UG-3` y `UG-4` en *medianamente denso* (`UG-3a`, `UG-4a`) vs. *denso a muy denso* (`UG-3b`, `UG-4b`), resultando en **18 subunidades** para modelamiento mecánico detallado.
3. **Hallazgo zonal clave:** Se identificó una diferencia sistemática de densidad seca entre **`LC` (~1.73 g/cm³)** y **`LI`/`SD` (~1.54–1.55 g/cm³)** presente en todas las unidades y compacidades.

---

### Fase 3 — Reporte Técnico y Gráficos en PDF (`src/02_generar_reporte_pdf.py`)

* Generación de 4 placas de alta resolución (180–200 DPI): validación Silhouette/Dendrograma/PCA, caracterización geotécnica (granulometría, Carta de Casagrande, densidad por zona, contraste humedad `CG`/`W`), secuencia estratigráfica vertical/zonal y columnas representativas.
* Compilación en HTML autocontenido (imágenes embebidas en Base64) y exportación a **`Informe_Unidades_Geotecnicas_Paita.pdf`** (7 páginas A4 vertical) mediante Google Chrome Headless (`--headless=new --no-pdf-header-footer`).

---

### Fase 4 — Integración Topográfica y Perfil Estratigráfico Longitudinal (`src/03_generar_perfil_estratigrafico.py` y `04_generar_perfil_pdf.py`)

1. **Lectura de `CivilReport.XLS` (`xlrd`):** Extracción de `Station` (`0+000.00` a `9+808.83`), `Offset` y `Elevation` de 167 puntos y cruce por código `Calicata` con las 115 exploraciones del cuadro maestro.
2. **Clasificación geométrica respecto al eje `Línea de Conducción`:**
   * **98 exploraciones en eje principal** (`0+109.23` a `9+722.34`, `|Offset| ≤ 35.3 m`, cotas `64.21–68.62 m.s.n.m.`).
   * **8 exploraciones fuera de rango (`> 9+809 m`):** Descenso topográfico hasta `59.89 m.s.n.m.`, donde aflora de forma continua la unidad cohesiva **UG-6 (`CL/CL-ML`)**.
   * **7 exploraciones laterales `SD` (`|Offset| = 110–273 m`):** Estructura lateral frente a km `3+942–4+199`.
   * **2 observaciones de QA topográfica:** `CG-LC-AD-11` (`Offset = 461.67 m`, `Cota = 0.000 m`) y `CG-LC-AD-04` (ausente en `CivilReport.XLS`).
3. **Generación del Atlas Longitudinal (`Perfil_Estratigrafico_Longitudinal_Paita.pdf`, 6 láminas A4 horizontal):**
   * Lámina 1: Perfil panorámico completo (`0+109` a `9+722`), revelando la transición geológica principal en `~5+800–5+900` (de dominio limoso `UG-3` a dominio arenoso `UG-4`/`UG-5` sobre roca/caliche somero).
   * Láminas 2 a 5: Detalle cada ~2.5 km con etiquetas anti-solape, SUCS y valores `N_SPT`.
   * Lámina 6: Anexo fuera de rango (`> 9+809`) y sector lateral `SD`.

---

### Fase 5 — Correlación Vectorial Hermética y Exportación CAD/Civil 3D (`src/05_generar_cad_civil3d.py`)

1. **Preparación vertical por sondaje:** Fusión de estratos consecutivos de igual UG dentro de cada exploración y cierre proporcional de intervalos no recuperados en sondajes de lavado (`W-*`), respetando espesores reales de cobertura `UG-1`.
2. **Emparejamiento estratigráfico óptimo (Programación Dinámica):** Entre cada par de exploraciones adyacentes `(A, B)`, se calcula la subsecuencia común más larga ponderada por espesor y traslape vertical, preservando el orden geológico real:
   * Capas coincidentes forman polígonos continuos de techo a techo y base a base.
   * Capas presentes en un solo extremo forman **acuñamientos geológicos (*pinch-outs*)** limpios en el punto medio `x_mid`.
   * Cambios laterales de facies en una misma franja vertical se resuelven con transición hermética en `x_mid`.
3. **Disolución topológica y extracción de contactos (`Shapely 2.0`):**
   * `unary_union` por UG disuelve los paneles individuales en **92 cuerpos/lentes geológicos continuos**, verificados con **error de área = `0.000 m²`** sobre `45,971.82 m²` totales (0% huecos, 0% traslapes).
   * Sustracción de la envolvente externa y `linemerge` generan **197 polilíneas continuas de contacto (`00_CONTACTOS_UG`)**.
4. **Exportación DXF (OGR/GDAL) y corrección de unidades:**
   * Exportación de 3 DXF certificados (`1:1`, `EV 10×`, `EV 20×`) con capas separadas `*_HATCH`, `*_CONTORNO`, `00_CONTACTOS_UG`, `00_TERRENO_NATURAL`, `00_FONDO_EXPLORACION`, `00_EXPLORACIONES_EJE` y `00_PUNTO_ANCLAJE_AD01`.
   * **Corrección crítica de encabezado:** Parcheo automático de `$MEASUREMENT = 1` (Métrico) y `$INSUNITS = 6` (Metros), corrigiendo el valor por defecto en pulgadas (`$INSUNITS = 1`) de GDAL.
5. **Perfiles nativos Civil 3D (`.txt`):** Generación de 6 archivos `Station Elevation` en `outputs/civil3d/Perfiles_Civil3D_TXT/` listos para **Home → Profile → Create Profile from File** (`00_Terreno_Natural.txt` hasta `05_Fondo_Exploracion.txt`).

---

### Fase 6 — Script AutoLISP Nativo v3.1 (`src/06_generar_lisp_entmake.py`)

Para eliminar cualquier dependencia de archivos externos, caché de bloques o incompatibilidades de idioma/prompts en `-INSERT`, se generó **`outputs/civil3d/Cargar_UG_en_Perfil_Civil3D.lsp`** 100% autocontenido usando **`(entmake)` nativo**:

* **`PEGAR_UG`:** 1 clic en el terreno natural de `CG-LC-AD-01` (`0+109.23`, cota `65.328 m`) + Exageración Vertical (`EV`) → dibuja todos los `HATCH SOLID`, `LWPOLYLINE` cerradas, contactos, terreno y fondo directamente sobre el Profile View existente.
* **`PEGAR_UG_GRILLA`:** 2 clics en intersecciones de grilla del Profile View (ej. `0+500 / Cota 60` y `9+500 / Cota 65`) → mide y autocalibra exactamente `Escala X` y `Escala Y`.
* **`COLORES_UG`:** Actualiza mediante `(entmod)` el color TrueColor RGB (`código 420`) y ACI (`código 62`) de todas las capas `UG-*` (incluso si ya existían previamente en blanco dentro del DWG) y ejecuta `REGEN`.

---

## 3. Cómo Reproducir o Modificar el Pipeline (Guía para Próximas Versiones)

### Requisitos del entorno
* Python 3.9+ (en este equipo se emplea el Python de QGIS 3.30.3 con `pandas`, `numpy`, `scipy`, `matplotlib`, `xlrd`, `shapely` y `osgeo.ogr/gdal`).
* Google Chrome o Microsoft Edge (para exportación de informes a PDF).

### Orden de ejecución al modificar criterios de Unidades Geotécnicas
1. Ajustar las reglas de clasificación o subunidades en `src/01_clasificar_ug_paita.py` (o en una rama nueva de Git, por ejemplo `git checkout -b v2-ajuste-ug`).
2. Ejecutar en orden (configurando `PYTHONHOME` y `GDAL_DATA` si se usa QGIS Python):
   ```powershell
   $env:PYTHONHOME = "C:\Program Files\QGIS 3.30.3\apps\Python39"
   $env:GDAL_DATA  = "C:\Program Files\QGIS 3.30.3\apps\gdal\share\gdal"
   $py = "C:\Program Files\QGIS 3.30.3\apps\Python39\python.exe"

   & $py src\01_clasificar_ug_paita.py
   & $py src\02_generar_reporte_pdf.py
   & $py src\03_generar_perfil_estratigrafico.py
   & $py src\04_generar_perfil_pdf.py
   & $py src\05_generar_cad_civil3d.py
   & $py src\06_generar_lisp_entmake.py
   ```
3. Cargar el nuevo `Cargar_UG_en_Perfil_Civil3D.lsp` en Civil 3D y ejecutar `PEGAR_UG` / `COLORES_UG`.
4. Confirmar los cambios con `git commit` y etiquetar la nueva versión (`v2.0`).

---

## 4. Evolución de Versiones (v1.0 → v2.0) y Paleta Estándar (PDF y Civil 3D)

### Resumen de cambios en `v2.0` (Consolidación a 6 Unidades Geotécnicas)
1. **Unificación de arenas (`UG-3`):** Las arenas limpias / con pocos finos (`SP`, `SP-SM`, antes `UG-5`) se fusionaron con las arenas limosas y limo-arcillosas (`SM`, `SC-SM`, antes `UG-4`) en una sola unidad arenosa (**`UG-3`**, `n = 145`, `46.5%` del área del perfil longitudinal).
2. **Integración del suelo superficial suelto (antes `UG-2`):** Sus 31 estratos se reasignaron por litología —los 13 limos sueltos (`ML`) pasaron a **`UG-2`** (subunidad `UG-2a`) y las 18 arenas sueltas (`SM/SP-SM`) pasaron a **`UG-3`** (subunidad `UG-3a`).
3. **Impacto en el perfil vectorial Civil 3D:** Los cuerpos geológicos disueltos se simplificaron de `92` a **`69` cuerpos** y las líneas de contacto continuas de `197` a **`121` contactos**, manteniendo verificación hermética de **`0.0000 m²`** sobre `45,971.82 m²` (AutoLISP actualizado a **v4.0**).

| Unidad (v2.0) | Equivalencia v1.0 | Capa Base en Civil 3D | Color Hex | ACI | RGB Decimal (DXF 420) |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **UG-1** | UG-1 | `UG-1_COBERTURA` | `#6D4C41` | 36 | `7162945` |
| **UG-2** | UG-3 + ML de UG-2 | `UG-2_LIMO_ARENOSO_ML` | `#42A5F5` | 150 | `4367861` |
| **UG-3** | UG-4 + UG-5 + Arenas de UG-2 | `UG-3_ARENAS_SM_SP` | `#FFA726` | 30 | `16754470` |
| **UG-4** | UG-6 | `UG-4_ARCILLA_CL` | `#AB47BC` | 210 | `11225020` |
| **UG-5** | UG-7 | `UG-5_CALICHE_CEMENTADO` | `#26A69A` | 130 | `2533018` |
| **UG-6** | UG-8 | `UG-6_BASAMENTO_ROCOSO` | `#455A64` | 250 | `4545124` |
