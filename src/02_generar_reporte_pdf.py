# -*- coding: utf-8 -*-
"""
Generador de Informe Técnico en PDF — Unidades Geotécnicas Proyecto Paita
Compila tablas resumen, métricas QA y gráficos en un HTML autocontenido y exporta a PDF vía Chrome/Edge headless.
"""

import os
import base64
import subprocess
import pandas as pd
import numpy as np

OUT_DIR = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\OUTPUTS\UG_PAITA"
FIG_DIR = os.path.join(OUT_DIR, "figuras")
HTML_PATH = os.path.join(OUT_DIR, "Informe_Unidades_Geotecnicas_Paita.html")
PDF_PATH = os.path.join(OUT_DIR, "Informe_Unidades_Geotecnicas_Paita.pdf")

df_all = pd.read_csv(os.path.join(OUT_DIR, "cuadro-maestro-paita-con-UG.csv"))
res_ug = pd.read_csv(os.path.join(OUT_DIR, "resumen-unidades-geotecnicas.csv"))
res_sub = pd.read_csv(os.path.join(OUT_DIR, "resumen-subunidades-geotecnicas.csv"))

UG_COLORS = {
    'UG-1': ('#6D4C41', '#FFFFFF'),
    'UG-2': ('#D7CCC8', '#222222'),
    'UG-3': ('#42A5F5', '#FFFFFF'),
    'UG-4': ('#FFA726', '#1A1A1A'),
    'UG-5': ('#FFEE58', '#1A1A1A'),
    'UG-6': ('#AB47BC', '#FFFFFF'),
    'UG-7': ('#26A69A', '#FFFFFF'),
    'UG-8': ('#455A64', '#FFFFFF'),
}

def img_to_b64(fname):
    p = os.path.join(FIG_DIR, fname)
    with open(p, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")

fig1 = img_to_b64("01_clustering_validacion_pca.png")
fig2 = img_to_b64("02_caracterizacion_suelos_ug.png")
fig3 = img_to_b64("03_perfil_profundidad_estratigrafia.png")
fig4 = img_to_b64("04_columnas_estratigraficas_ejemplo.png")

def badge(ug):
    bg, fg = UG_COLORS.get(ug, ('#888888', '#FFFFFF'))
    return f'<span class="ug-badge" style="background:{bg};color:{fg};">{ug}</span>'

def fmt(val, dec=1, suffix=""):
    if pd.isna(val) or str(val).strip() in ['', 'nan', '-']:
        return '—'
    try:
        return f"{float(val):.{dec}f}{suffix}"
    except Exception:
        return str(val)

# Build UG summary table rows
ug_rows_html = []
for _, r in res_ug.iterrows():
    ug = r['UG']
    z_str = f"{fmt(r['Z_Ini_Med_m'], 2)} – {fmt(r['Z_Fin_Med_m'], 2)}" if pd.notna(r['Z_Fin_Med_m']) else f"Techo: {fmt(r['Z_Ini_Med_m'], 2)}"
    if ug in ['UG-1', 'UG-7', 'UG-8']:
        gran_str = '—' if ug != 'UG-1' else '—*'
        plast_str = '—'
        w_str = '—'
        gd_str = '—'
    else:
        gran_str = f"{fmt(r['Arena_Media_%'], 1)} / {fmt(r['Finos_Media_%'], 1)}"
        if pd.isna(r['LL_Media_%']):
            plast_str = '100% NP'
        else:
            plast_str = f"{fmt(r['LL_Media_%'], 1)} / {fmt(r['IP_Media_%'], 1)} ({fmt(r['Pct_NP'], 0)}% NP)"
        w_cg = fmt(r['Humedad_CG_Med_%'], 1)
        w_w = fmt(r['Humedad_W_Med_%'], 1)
        w_str = f"{w_cg} (W: {w_w})" if w_w != '—' else w_cg
        gd_str = f"{fmt(r['Dens_Seca_Media_gcm3'], 3)} (n={int(r['Dens_Seca_N'])})" if r['Dens_Seca_N'] > 0 else '—'

    ug_rows_html.append(f"""
    <tr>
      <td class="c">{badge(ug)}</td>
      <td><strong>{r['Nombre']}</strong></td>
      <td class="c">{int(r['N_Estratos'])}<br><span class="muted">({fmt(r['Pct_Total'], 1)}%)</span></td>
      <td class="c">{int(r['N_Exploraciones'])}</td>
      <td class="c">{z_str}</td>
      <td class="c">{gran_str}</td>
      <td class="c">{plast_str}</td>
      <td class="c">{w_str}</td>
      <td class="c">{gd_str}</td>
    </tr>
    """)

# Build Subunidades summary table rows
sub_rows_html = []
for _, r in res_sub.iterrows():
    sub_name = r['Subunidad']
    ug_code = sub_name.split()[0][:4]
    if not ug_code.startswith('UG-'):
        ug_code = 'UG-5'
    z_str = f"{fmt(r['Z_Ini_Med_m'], 2)} – {fmt(r['Z_Fin_Med_m'], 2)}" if pd.notna(r['Z_Fin_Med_m']) else f"Techo: {fmt(r['Z_Ini_Med_m'], 2)}"
    af_str = f"{fmt(r['Arena_Media_%'], 1)} / {fmt(r['Finos_Media_%'], 1)}" if pd.notna(r['Finos_Media_%']) else '—'
    ip_str = f"{fmt(r['LL_Media_%'], 1)} / {fmt(r['IP_Media_%'], 1)}" if pd.notna(r['IP_Media_%']) else ('NP' if pd.notna(r['Finos_Media_%']) else '—')
    gd_str = f"{fmt(r['Dens_Seca_Media_gcm3'], 3)} (n={int(r['Dens_Seca_N'])})" if r['Dens_Seca_N'] > 0 else '—'
    sub_rows_html.append(f"""
    <tr>
      <td>{badge(ug_code)} {sub_name}</td>
      <td class="c">{int(r['N_Estratos'])}</td>
      <td class="c">{int(r['N_Exploraciones'])}</td>
      <td class="c">{z_str}</td>
      <td class="c">{af_str}</td>
      <td class="c">{ip_str}</td>
      <td class="c">{gd_str}</td>
    </tr>
    """)

# Build Zone x UG cross-table
ct_z = pd.crosstab(df_all['UG'], df_all['Zona'], margins=True)
zone_rows_html = []
for ug_idx in ['UG-1', 'UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6', 'UG-7', 'UG-8', 'All']:
    row = ct_z.loc[ug_idx]
    lbl = '<strong>TOTAL</strong>' if ug_idx == 'All' else badge(ug_idx)
    cls = ' class="total-row"' if ug_idx == 'All' else ''
    zone_rows_html.append(f"""
    <tr{cls}>
      <td class="c">{lbl}</td>
      <td class="c">{int(row['LC'])}</td>
      <td class="c">{int(row['LI'])}</td>
      <td class="c">{int(row['SD'])}</td>
      <td class="c"><strong>{int(row['All'])}</strong></td>
    </tr>
    """)

# Build QA detail list
qa_df = df_all[df_all['Observacion_QA'].notna() & (df_all['Observacion_QA'].astype(str).str.strip() != '')]
qa_count = len(qa_df)

html_content = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Informe Técnico — Unidades Geotécnicas Proyecto Paita</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 15mm 13mm 16mm 13mm;
    @bottom-left {{
      content: "Proyecto Paita — Caracterización de Unidades Geotécnicas";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      color: #666666;
    }}
    @bottom-right {{
      content: "Página " counter(page) " de " counter(pages);
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      color: #666666;
    }}
  }}
  @page :first {{
    margin-top: 10mm;
  }}
  * {{
    box-sizing: border-box;
  }}
  body {{
    font-family: "Segoe UI", -apple-system, Arial, sans-serif;
    font-size: 9.2pt;
    line-height: 1.42;
    color: #222222;
    margin: 0;
    padding: 0;
  }}
  .header-banner {{
    background: linear-gradient(135deg, #102A43 0%, #1E4E79 100%);
    color: #FFFFFF;
    padding: 18px 22px;
    border-radius: 7px;
    margin-bottom: 14px;
  }}
  .header-banner .tag {{
    font-size: 7.8pt;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    color: #9FB3C8;
    font-weight: 600;
  }}
  .header-banner h1 {{
    margin: 4px 0 6px 0;
    font-size: 16.5pt;
    font-weight: 700;
    letter-spacing: -0.2px;
  }}
  .header-banner .subtitle {{
    font-size: 9.2pt;
    color: #D9E2EC;
    margin: 0;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-bottom: 14px;
  }}
  .kpi-card {{
    background: #F4F7FA;
    border: 1px solid #D9E2EC;
    border-top: 3px solid #1E4E79;
    border-radius: 5px;
    padding: 9px 11px;
    text-align: center;
  }}
  .kpi-card .val {{
    font-size: 14.5pt;
    font-weight: 700;
    color: #102A43;
    line-height: 1.15;
  }}
  .kpi-card .lbl {{
    font-size: 7.6pt;
    color: #52606D;
    margin-top: 2px;
  }}
  h2 {{
    font-size: 11.8pt;
    color: #102A43;
    border-bottom: 2px solid #1E4E79;
    padding-bottom: 3px;
    margin: 14px 0 8px 0;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 10pt;
    color: #1E4E79;
    margin: 11px 0 5px 0;
    page-break-after: avoid;
  }}
  p {{
    margin: 0 0 7px 0;
    text-align: justify;
  }}
  ul, ol {{
    margin: 4px 0 8px 0;
    padding-left: 18px;
  }}
  li {{
    margin-bottom: 3.5px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 11px 0;
    font-size: 7.8pt;
  }}
  th {{
    background: #102A43;
    color: #FFFFFF;
    font-weight: 600;
    padding: 5.5px 5px;
    text-align: center;
    border: 1px solid #102A43;
  }}
  th.l {{ text-align: left; }}
  td {{
    padding: 4.5px 5px;
    border: 1px solid #D9E2EC;
    vertical-align: middle;
  }}
  tr:nth-child(even) td {{
    background: #F8FAFC;
  }}
  tr.total-row td {{
    background: #E6EEF5 !important;
    border-top: 1.5px solid #102A43;
  }}
  td.c {{ text-align: center; }}
  .muted {{ color: #627D98; font-size: 7.2pt; }}
  .ug-badge {{
    display: inline-block;
    padding: 1.5px 6px;
    border-radius: 3px;
    font-weight: 700;
    font-size: 7.5pt;
    border: 0.6px solid rgba(0,0,0,0.25);
    white-space: nowrap;
  }}
  .callout {{
    border-left: 4px solid #1E4E79;
    background: #F0F4F8;
    padding: 8px 11px;
    margin: 9px 0;
    border-radius: 0 4px 4px 0;
    font-size: 8.6pt;
    break-inside: avoid;
  }}
  .callout.warn {{
    border-left-color: #D97706;
    background: #FFFBEB;
  }}
  .callout.info {{
    border-left-color: #0284C7;
    background: #F0F9FF;
  }}
  .callout-title {{
    font-weight: 700;
    color: #102A43;
    margin-bottom: 3px;
  }}
  .fig-box {{
    margin: 9px 0 11px 0;
    text-align: center;
    break-inside: avoid;
  }}
  .fig-box img {{
    width: 100%;
    height: auto;
    border: 1px solid #D9E2EC;
    border-radius: 4px;
    padding: 3px;
    background: #FFFFFF;
  }}
  .fig-cap {{
    font-size: 7.8pt;
    color: #486581;
    margin-top: 4px;
    font-style: italic;
  }}
  .ug-cards {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
    margin: 8px 0 10px 0;
  }}
  .ug-card {{
    border: 1px solid #D9E2EC;
    border-radius: 5px;
    padding: 7px 9px;
    background: #FFFFFF;
    font-size: 8.2pt;
    break-inside: avoid;
  }}
  .ug-card-hdr {{
    margin-bottom: 4px;
    font-weight: 700;
    color: #102A43;
    font-size: 8.5pt;
  }}
  .page-break {{
    page-break-before: always;
  }}
  .two-col {{
    display: grid;
    grid-template-columns: 1.35fr 0.65fr;
    gap: 12px;
    align-items: start;
  }}
  .footnote {{
    font-size: 7.4pt;
    color: #627D98;
    margin-top: -5px;
    margin-bottom: 8px;
  }}
</style>
</head>
<body>

<div class="header-banner">
  <div class="tag">Estudio Geotécnico — Análisis Multivariado de Exploraciones</div>
  <h1>Definición y Caracterización de Unidades Geotécnicas — Proyecto Paita</h1>
  <p class="subtitle">Agrupamiento híbrido (criterio geológico-cualitativo + clustering Gower–Ward) sobre 417 estratos de 115 exploraciones en zonas LC, LI y SD.</p>
</div>

<div class="kpi-grid">
  <div class="kpi-card">
    <div class="val">417</div>
    <div class="lbl">Estratos clasificados (100%)</div>
  </div>
  <div class="kpi-card">
    <div class="val">115</div>
    <div class="lbl">Exploraciones (103 CG + 12 W)</div>
  </div>
  <div class="kpi-card">
    <div class="val">8 UG</div>
    <div class="lbl">Unidades Geotécnicas (+18 subunid.)</div>
  </div>
  <div class="kpi-card">
    <div class="val">0.729</div>
    <div class="lbl">Índice Silhouette (Gower–Ward, k=5)</div>
  </div>
</div>

<h2>1. Metodología de Agrupamiento</h2>
<p>
  Con base en los ensayos de campo y laboratorio (granulometría, límites de Atterberg, clasificación SUCS, densidad de campo, humedad y valores N<sub>SPT</sub>) integrados con la descripción cualitativa de cada estrato, se aplicó una metodología híbrida en tres etapas para garantizar tanto <strong>coherencia estadística</strong> como <strong>aplicabilidad en diseño geotécnico</strong>:
</p>
<ol>
  <li><strong>Pre-segmentación geológico-cualitativa:</strong> Se separaron materiales que no deben mezclarse con suelos naturales competentes por su comportamiento mecánico o génesis: cobertura orgánica y rellenos (<strong>UG-1</strong>), horizonte superficial natural en estado suelto (<strong>UG-2</strong>), costras calcáreas/caliche y rechazos en horizontes cementados (<strong>UG-7</strong>) y basamento rocoso consolidado (<strong>UG-8</strong>).</li>
  <li><strong>Clustering multivariado en suelos naturales ensayados (n = 285):</strong> Se empleó la <em>distancia de Gower</em> (apta para variables mixtas y suelos <code>N.P.</code>) con <em>Agrupamiento Jerárquico Ward</em> sobre granulometría (% grava, % finos), plasticidad (LL, IP) y SUCS, evitando colinealidad composicional y excluyendo la humedad para evitar el sesgo del método de perforación por lavado (<code>W</code>). El índice Silhouette confirma una separación óptima en <strong>k = 5 familias naturales (Sil = 0.729)</strong>: limos arenosos (<code>ML</code>), arenas limosas (<code>SM</code>), arenas limpias (<code>SP/SP-SM</code>), arenas limo-arcillosas (<code>SC-SM</code>) y arcillas/arcillas limosas (<code>CL/CL-ML</code>).</li>
  <li><strong>Subdivisión por estado de compacidad y validación QA:</strong> Al incorporar compacidad cualitativa y densidad seca, <code>ML</code> y <code>SM</code> se subdividen de forma natural en <em>medianamente denso</em> vs. <em>denso a muy denso</em> (registrado en la columna <code>Subunidad</code>). Finalmente se validó la secuencia vertical y se auditaron inconsistencias en los datos de entrada.</li>
</ol>

<div class="fig-box">
  <img src="data:image/png;base64,{fig1}" alt="Validación de clustering y PCA">
  <div class="fig-cap">Figura 1. Validación estadística del agrupamiento multivariado: (A) Curva Silhouette para k = 2..8, (B) Dendrograma Gower–Ward cortado en k = 5 grupos naturales (h = 1.03), y (C) Proyección PCA de los suelos naturales clasificados.</div>
</div>

<div class="page-break"></div>

<h2>2. Unidades Geotécnicas Definidas (UG-1 a UG-8)</h2>
<p>
  La Tabla 1 sintetiza las propiedades índice, de estado y rangos de profundidad característicos de cada una de las <strong>8 Unidades Geotécnicas</strong> propuestas, ordenadas en secuencia estratigráfica típica desde superficie hasta el basamento rocoso.
</p>

<table>
  <thead>
    <tr>
      <th>UG</th>
      <th class="l">Nombre de la Unidad Geotécnica</th>
      <th>Estratos<br>(n / %)</th>
      <th>Expl.</th>
      <th>Techo–Base<br>Med. (m)</th>
      <th>Arena / Finos<br>Media (%)</th>
      <th>LL / IP Media (%)<br>(% NP)</th>
      <th>Humedad CG<br>Med. (%)</th>
      <th>γ<sub>d</sub> Media<br>(g/cm³)</th>
    </tr>
  </thead>
  <tbody>
    {''.join(ug_rows_html)}
  </tbody>
</table>
<div class="footnote">*Nota UG-1: Incluye 1 muestra de relleno ensayada (CG-LI-AD-64 M1: SP-SM, 90% arena / 10% finos, w = 0.9%). En humedad, los valores entre paréntesis (W) corresponden a sondajes por lavado con agua.</div>

<div class="ug-cards">
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-1')} Cobertura Superficial (Orgánico y Relleno)</div>
    Espesor típico 0.05–0.70 m (med. 0.25 m). Compuesta por material orgánico con raíces/ramas secas (n=60) y rellenos con basura/desmonte (n=21). Predomina en zona LC (75 registros). <strong>Uso en diseño:</strong> Material inadecuado; escarificar y retirar.
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-2')} Suelo Superficial Suelto (ML / SM / SP-SM)</div>
    Horizonte natural suelto desde 0.00 m hasta 0.40–1.10 m (alcanza 2.80 m en CG-LC-AD-62 y CG-LI-AD-63). Color marrón claro/beige, seco a lig. húmedo. Domina la superficie de zonas LI y SD. <strong>Uso en diseño:</strong> Desplantar por debajo o compactar.
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-3')} Limo Arenoso (ML) Med. Denso a Muy Denso</div>
    Unidad más abundante (29.5%). Finos 50.1–89.8% (media 63.5%), 79% baja plasticidad (LL 24.5%, IP 2.1%) y 21% NP. Plomo blanquecino a pardo amarillento con óxidos de hierro. Compacidad med. densa (n=86) a densa/muy densa (n=37; N<sub>SPT</sub> = 45–83 y R).
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-4')} Arena Limosa y Limo-Arcillosa (SM / SC-SM)</div>
    Segunda unidad principal (24.5%). Arena media 65.5%, finos 12.2–49.9% (74% NP; gravas hasta 22.7% en sondajes W). Incluye 6 estratos someros SC-SM (IP = 4, subunidad UG-4c). Med. densa (n=65) a densa/muy densa (n=31; N<sub>SPT</sub> = 54–91 y R).
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-5')} Arena Pobremente Graduada (SP / SP-SM)</div>
    Horizonte granular limpio profundo (techo med. 3.10 m, hasta 7.0 m). Arena 80.6–99.1% (media 93.2%), finos &lt;12%, 100% NP. Compacidad med. densa a densa (1 registro aislado reportado suelto en CG-LC-AD-61 M3 a 5–6 m). Ausente en SD.
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-6')} Arcilla y Arcilla Limosa (CL / CL-ML)</div>
    Unidad cohesiva localizada exclusivamente en el sector AD-91/92/93 y W-LC-AD-11 (n=5). Finos 71.7–95.6%, LL 27–30%, IP 6–8%, mayor humedad natural (6.2–15.2% en CG), consistencia firme (N=30) a dura/compacta (N=R).
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-7')} Costra Calcárea / Caliche y Cementados</div>
    Estratos cementados por carbonato de calcio que provocan rechazo (techo 0.40–5.50 m, med. 3.70 m): 14 registros de caliche/costra calcárea y 9 rechazos en sondajes W. <em>Precaución:</em> En CG-LI-AD-70 aparece como lente de 0.20 m sobre SM.
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-8')} Basamento Rocoso Consolidado</div>
    Alcanzado entre 1.00 m y 5.50 m (med. 4.10 m) en 27 exploraciones (LC y LI). Roca sedimentaria fuertemente consolidada (arenisca bioclástica con conchas, caliza y conglomerado, n=26) más 1 registro puntual de roca metamórfica foliada (CG-LC-AD-58 a 1.20 m).
  </div>
</div>

<div class="fig-box">
  <img src="data:image/png;base64,{fig2}" alt="Caracterización Geotécnica de las Unidades de Suelo" style="width:94%;">
  <div class="fig-cap">Figura 2. Caracterización de los suelos naturales: (A) Distribución granulométrica Arena vs. Finos, (B) Carta de Plasticidad de Casagrande, (C) Densidad seca de campo por UG y zona, y (D) Contraste de humedad entre calicatas (CG) y sondajes de lavado (W).</div>
</div>

<h2>3. Zonificación Espacial y Hallazgos Geotécnicos Relevantes</h2>

<div class="callout info">
  <div class="callout-title">Hallazgo 1 — Contraste sistemático de densidad seca entre zonas (LC vs. LI y SD)</div>
  En los 79 ensayos de densidad de campo, la zona <strong>LC</strong> registra una densidad seca media de <strong>1.731 g/cm³</strong> (rango 1.562–1.872, n=47), mientras que <strong>LI</strong> presenta <strong>1.551 g/cm³</strong> (n=22) y <strong>SD</strong> <strong>1.542 g/cm³</strong> (n=10). Esta diferencia (~0.18 g/cm³) se mantiene en <em>todas</em> las unidades de suelo (UG-3, UG-4 y UG-5) y en ambos niveles de compacidad. Para cálculos de esfuerzos efectivos y capacidad portante, se recomienda adoptar pesos unitarios diferenciados por zona (previa verificación de calibración de ensayos entre campañas).
</div>

<div class="callout warn">
  <div class="callout-title">Hallazgo 2 — Sesgo de humedad por método de exploración (Calicatas CG vs. Sondajes W)</div>
  En las calicatas a cielo abierto (<code>CG</code>), la humedad natural mediana de UG-3 y UG-4 es de <strong>1.9% – 2.1%</strong> (condición árida típica de Paita). En los sondajes por lavado (<code>W</code>), la mediana asciende a <strong>9.8% – 14.2%</strong> (hasta 23.2%) por efecto del fluido de perforación. No deben mezclarse ambas muestras al definir el contenido de humedad natural representativo de diseño.
</div>

<div class="page-break"></div>

<div class="fig-box">
  <img src="data:image/png;base64,{fig3}" alt="Distribución vertical y zonificación">
  <div class="fig-cap">Figura 3. (A) Secuencia estratigráfica vertical de las 8 Unidades Geotécnicas (barra: techo–base medianos; línea: rango total observado) y (B) proporción relativa de unidades registradas por zona del proyecto (LC, LI, SD).</div>
</div>

<div class="two-col">
  <div>
    <h3>Interpretación estratigráfica por sector</h3>
    <ul>
      <li><strong>Zona LC (77 exploraciones, 306 estratos):</strong> Presenta cobertura orgánica/relleno (UG-1, 25%) en casi todos los puntos, seguida de una alternancia de limos arenosos UG-3 (29%) y arenas limosas UG-4 (25%), con arenas limpias UG-5 en profundidad sobre caliche (UG-7) o basamento sedimentario (UG-8) entre 2.5 y 5.5 m.</li>
      <li><strong>Zona LI (27 exploraciones, 78 estratos):</strong> Inicia frecuentemente con el horizonte superficial suelto UG-2 (21%), mayor predominancia de arenas limosas UG-4 (28%) y presencia consistente de arenisca carbonatada bioclástica UG-8 (12%) entre 2.4 y 5.5 m.</li>
      <li><strong>Zona SD (11 exploraciones, 33 estratos):</strong> Explorada mayormente hasta 3.0–4.8 m; fuertemente dominada por suelo superficial suelto UG-2 (33%) y limos arenosos UG-3 (52%), sin interceptar UG-5, UG-7 ni basamento rocoso dentro del rango excavado.</li>
    </ul>
  </div>
  <div>
    <h3>Distribución de estratos por zona</h3>
    <table>
      <thead>
        <tr><th>UG</th><th>LC</th><th>LI</th><th>SD</th><th>Total</th></tr>
      </thead>
      <tbody>
        {''.join(zone_rows_html)}
      </tbody>
    </table>
  </div>
</div>

<div class="fig-box">
  <img src="data:image/png;base64,{fig4}" alt="Columnas estratigráficas representativas">
  <div class="fig-cap">Figura 4. Columnas estratigráficas representativas clasificadas por Unidad Geotécnica en zonas LC, LI, SD y sondajes de lavado W.</div>
</div>

<div class="page-break"></div>

<h2>4. Desagregación por Subunidades Geotécnicas</h2>
<p>
  Para el modelamiento geotécnico detallado (asignación de ángulo de fricción φ, cohesión c y módulo elástico E<sub>s</sub> según estado de compacidad), la Tabla 2 resume las <strong>18 subunidades</strong> generadas en el archivo maestro clasificado:
</p>

<table style="font-size:7.4pt;">
  <thead>
    <tr>
      <th class="l">Subunidad Geotécnica</th>
      <th>Estratos</th>
      <th>Expl.</th>
      <th>Techo–Base Med. (m)</th>
      <th>Arena / Finos (%)</th>
      <th>LL / IP (%)</th>
      <th>γ<sub>d</sub> Media (g/cm³)</th>
    </tr>
  </thead>
  <tbody>
    {''.join(sub_rows_html)}
  </tbody>
</table>

<div style="break-inside: avoid;">
<h2>5. Auditoría de Calidad de Datos (QA)</h2>
<p>
  Durante el procesamiento se identificaron <strong>{qa_count} registros</strong> con observaciones de control de calidad (documentados individualmente en la columna <code>Observacion_QA</code> del CSV de salida) que se recomienda revisar en el cuadro maestro original:
</p>

<table style="font-size:7.4pt;">
  <thead>
    <tr>
      <th class="l" style="width:24%;">Tipo de Observación QA</th>
      <th class="l" style="width:32%;">Registros Afectados</th>
      <th class="l">Criterio Aplicado y Recomendación</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Traslape / incoherencia de profundidades</strong></td>
      <td><code>CG-LC-AD-14</code> (M3: 1.2–6.0 traslapa M2: 2.4–4.2); <code>CG-LC-AD-83</code> (M2 llega a 3.2 m con rechazo en caliche a 2.8 m)</td>
      <td>Posible error de tipeo en planilla (en AD-14 M3 probablemente corresponde 4.2–6.0 m). Verificar contra registro de campo original antes de trazar perfiles longitudinales.</td>
    </tr>
    <tr>
      <td><strong>Inconsistencia columna SUCS vs. texto descriptivo</strong></td>
      <td>6 muestras: <code>CG-LC-AD-49 M2</code>, <code>AD-88 M3/M4</code>, <code>AD-94 M1</code>, <code>CG-LI-AD-64 M2</code>, <code>AD-65 M2</code></td>
      <td>Se priorizó la clasificación SUCS respaldada por la granulometría de laboratorio (en AD-88 M3 y M4 las descripciones fueron intercambiadas).</td>
    </tr>
    <tr>
      <td><strong>Discrepancia densidad seca reportada vs. teórica</strong></td>
      <td>10 muestras con |γ<sub>d,rep</sub> − γ<sub>h</sub>/(1+w)| &gt; 0.05 g/cm³ (máx. en <code>CG-LC-AD-51 M3</code>: 1.691 vs. 1.456 con w=16.8%)</td>
      <td>Probable correspondencia cruzada entre la muestra de humedad y el punto de ensayo de densidad in situ. Revisar hojas de cálculo de laboratorio.</td>
    </tr>
    <tr>
      <td><strong>Descripciones faltantes o código duplicado</strong></td>
      <td>6 suelos sin descripción (<code>CG-LC-AD-77 M1/M2</code>, <code>CG-LI-AD-57/59/60/93 M1</code>); <code>CG-LI-AD-74 M1</code> sin compacidad; <code>CG-LC-AD-18</code> (M3 duplicado)</td>
      <td>Clasificados consistentemente con base en sus ensayos índice de laboratorio (y continuidad superficial en AD-74 M1). Completar texto descriptivo desde libretas de campo.</td>
    </tr>
    <tr>
      <td><strong>Anomalía local de compacidad profunda</strong></td>
      <td><code>CG-LC-AD-61 M3</code> (5.0–6.0 m, SP-SM reportado como "Suelto")</td>
      <td>Asignado a UG-5 por litología y profundidad; revisar si responde a condición local real o transcripción.</td>
    </tr>
  </tbody>
</table>

<div class="callout">
  <div class="callout-title">Próximo paso — Integración con Progresivas y Cotas</div>
  La estructura de salidas generadas (<code>cuadro-maestro-paita-con-UG.csv</code>) está lista para cruzarse directamente por código <code>Calicata</code> con la tabla de <strong>progresivas y cotas de terreno</strong>, lo que permitirá generar automáticamente los perfiles estratigráficos longitudinales interpretados por Unidad Geotécnica.
</div>
</div>

</body>
</html>
"""

with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(html_content)
print("HTML generado:", HTML_PATH)

# Export to PDF using Chrome headless (fallback to Edge)
browsers = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
browser_exe = next((b for b in browsers if os.path.exists(b)), None)
if not browser_exe:
    raise RuntimeError("No se encontró Chrome ni Edge para exportar a PDF.")

file_url = "file:///" + HTML_PATH.replace("\\", "/")
cmd = [
    browser_exe,
    "--headless=new",
    "--disable-gpu",
    "--no-sandbox",
    "--no-pdf-header-footer",
    f"--print-to-pdf={PDF_PATH}",
    file_url
]
print("Ejecutando:", browser_exe)
res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
print("Return code:", res.returncode)
if res.stderr:
    print("STDERR:", res.stderr[:500])
if os.path.exists(PDF_PATH):
    print("PDF generado exitosamente:", PDF_PATH, f"({os.path.getsize(PDF_PATH):,} bytes)")
else:
    # Retry with legacy --headless
    cmd[1] = "--headless"
    res2 = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    print("Retry return code:", res2.returncode)
    if os.path.exists(PDF_PATH):
        print("PDF generado exitosamente (legacy headless):", PDF_PATH, f"({os.path.getsize(PDF_PATH):,} bytes)")
    else:
        raise RuntimeError(f"Error generando PDF: {res2.stderr}")
