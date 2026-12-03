# Unidades Geotécnicas y Perfil Estratigráfico — Proyecto Paita (Línea de Conducción)

Flujo reproducible de ingeniería geotécnica y ciencia de datos para la **definición de Unidades Geotécnicas (UG)**, **generación de perfiles estratigráficos longitudinales** e **integración vectorial directa en AutoCAD Civil 3D**, aplicado a **417 estratos** de **115 exploraciones** (`103` calicatas `CG` y `12` sondajes de lavado `W`) a lo largo de **9.61 km** (`0+109.23` a `9+722.34`).

> **Versión actual:** `v2.0` (Modelo consolidado en **6 Unidades Geotécnicas** + 16 subunidades; la línea base inicial de 8 UG permanece preservada en la etiqueta Git [`v1.0`](https://github.com/KevinHF23/Unidades-Geotecnicas/releases/tag/v1.0)).
> Para el detalle paso a paso de toda la metodología y comandos, consultar **[INSTRUCTIVO_PROCESOS_UG_PAITA.md](INSTRUCTIVO_PROCESOS_UG_PAITA.md)** (también disponible en [PDF](outputs/reportes_pdf/INSTRUCTIVO_PROCESOS_UG_PAITA.pdf)).

![Vista previa vectorial del perfil estratigráfico v2.0](outputs/civil3d/07_validacion_contactos_vectoriales_CAD.png)

---

## Resumen de Unidades Geotécnicas (v2.0 — Consolidadas)

| Código | Unidad Geotécnica | Estratos (n / %) | Techo–Base Med. (m) | SUCS / Descripción Clave |
| :--- | :--- | :---: | :---: | :--- |
| **UG-1** | Cobertura Superficial (Orgánico y Relleno) | 81 (19.4%) | 0.00 – 0.25 | Material orgánico, raíces y rellenos |
| **UG-2** | Limo Arenoso de Baja Plasticidad a NP | 136 (32.6%) | 0.70 – 2.80 | `ML` (finos 63.6%, LL 24.6%, IP 2.2%); incluye limos superficiales sueltos (`UG-2a`) |
| **UG-3** | Arenas (Limosa, Limo-Arcillosa y Pobremente Graduada) | 145 (34.8%) | 1.20 – 3.20 | `SM` + `SC-SM` + `SP-SM` + `SP` unificadas (arena 70.1%, 77% NP); incluye arenas sueltas (`UG-3a`) |
| **UG-4** | Arcilla y Arcilla Limosa de Baja Plasticidad | 5 (1.2%) | 1.50 – 3.40 | `CL`/`CL-ML` (finos 86.7%, IP 6.4%), sector bajo `> 9+809` |
| **UG-5** | Costra Calcárea / Caliche y Cementados | 23 (5.5%) | Techo 3.70 | Caliche confirmado (14) + rechazo cementado sondajes `W` (9) |
| **UG-6** | Basamento Rocoso Consolidado | 27 (6.5%) | Techo 4.10 | Arenisca/caliza bioclástica/conglomerado (26) + metamórfica (1) |

---

## Estructura del Repositorio

```text
UG-PAITA-GEOTECNIA/
├── README.md                                        # Resumen ejecutivo del proyecto
├── INSTRUCTIVO_PROCESOS_UG_PAITA.md                 # Manual técnico completo de los 6 procesos
├── requirements.txt                                 # Dependencias Python
├── data/inputs/                                     # Insumos originales (CSV maestro y CivilReport.XLS)
├── src/                                             # Pipeline reproducible en Python (01 a 06)
│   ├── 01_clasificar_ug_paita.py                    # Limpieza, QA, clustering Gower–Ward y figuras
│   ├── 02_generar_reporte_pdf.py                    # Informe técnico PDF (7 págs A4 vertical)
│   ├── 03_generar_perfil_estratigrafico.py          # Cruce Civil 3D + 6 láminas de perfil longitudinal
│   ├── 04_generar_perfil_pdf.py                     # Atlas de perfil longitudinal PDF (6 págs A4 horizontal)
│   ├── 05_generar_cad_civil3d.py                    # Polígonos vectoriales herméticos + DXF + perfiles TXT
│   └── 06_generar_lisp_entmake.py                   # Script AutoLISP v3.1 (entmake nativo sin -INSERT)
└── outputs/
    ├── tablas/                                      # CSVs clasificados y estadísticas resumen
    ├── reportes_pdf/                                # Informe UG, Atlas de Perfil e Instructivo en PDF
    ├── figuras/                                     # Gráficos geotécnicos y láminas PNG (200 DPI)
    └── civil3d/                                     # AutoLISP, DXFs en metros y perfiles TXT nativos
```

---

## Uso Rápido en AutoCAD Civil 3D

1. Abre tu DWG con el **Profile View** de la *Línea de Conducción*.
2. Ejecuta **`APPLOAD`** y carga `outputs/civil3d/Cargar_UG_en_Perfil_Civil3D.lsp`.
3. Ejecuta uno de los comandos:
   * **`PEGAR_UG`**: haz clic en el terreno natural de `CG-LC-AD-01` (`0+109.23`, cota `65.328 m`) e ingresa la Exageración Vertical (ej. `10`).
   * **`PEGAR_UG_GRILLA`**: haz clic en dos cruces conocidos de tu grilla para autocalibrar X e Y automáticamente.
   * **`COLORES_UG`**: actualiza los colores RGB de todas las capas `UG-*` sin redibujar.
4. *(Opcional)* Importa los archivos de `outputs/civil3d/Perfiles_Civil3D_TXT/` mediante **Home → Profile → Create Profile from File** para tener horizontes dinámicos nativos (techo de roca, caliche, base de cobertura).
