# -*- coding: utf-8 -*-
"""
02_generar_reporte_pdf.py — Informe Técnico PDF (Versión 2.0: 6 Unidades Geotécnicas Consolidadas)
"""

import os
import base64
import subprocess
import pandas as pd

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB_DIR = os.path.join(REPO_DIR, "outputs", "tablas")
FIG_DIR = os.path.join(REPO_DIR, "outputs", "figuras")
PDF_DIR = os.path.join(REPO_DIR, "outputs", "reportes_pdf")
os.makedirs(PDF_DIR, exist_ok=True)

HTML_PATH = os.path.join(PDF_DIR, "_tmp_Informe_UG_v2.html")
PDF_PATH = os.path.join(PDF_DIR, "Informe_Unidades_Geotecnicas_Paita.pdf")

df_all = pd.read_csv(os.path.join(TAB_DIR, "cuadro-maestro-paita-con-UG.csv"))
res_ug = pd.read_csv(os.path.join(TAB_DIR, "resumen-unidades-geotecnicas.csv"))
res_sub = pd.read_csv(os.path.join(TAB_DIR, "resumen-subunidades-geotecnicas.csv"))

UG_ORDER = ['UG-1', 'UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6']
UG_COLORS = {
    'UG-1': ('#6D4C41', '#FFFFFF'),
    'UG-2': ('#42A5F5', '#FFFFFF'),
    'UG-3': ('#FFA726', '#1A1A1A'),
    'UG-4': ('#AB47BC', '#FFFFFF'),
    'UG-5': ('#26A69A', '#FFFFFF'),
    'UG-6': ('#455A64', '#FFFFFF'),
}

def img_to_b64(fname):
    with open(os.path.join(FIG_DIR, fname), "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")

fig1 = img_to_b64("01_clustering_validacion_pca.png")
fig2 = img_to_b64("02_caracterizacion_suelos_ug.png")
fig3 = img_to_b64("03_perfil_profundidad_estratigrafia.png")
fig4 = img_to_b64("04_columnas_estratigraficas_ejemplo.png")

def badge(ug):
    bg, fg = UG_COLORS.get(ug, ('#888888', '#FFFFFF'))
    return f'<span class="ug-badge" style="background:{bg};color:{fg};">{ug}</span>'

def fmt(val, dec=1):
    if pd.isna(val) or str(val).strip() in ['', 'nan', '-']:
        return '—'
    try:
        return f"{float(val):.{dec}f}"
    except Exception:
        return str(val)

ug_rows_html = []
for _, r in res_ug.iterrows():
    ug = r['UG']
    z_str = f"{fmt(r['Z_Ini_Med_m'], 2)} – {fmt(r['Z_Fin_Med_m'], 2)}" if pd.notna(r['Z_Fin_Med_m']) else f"Techo: {fmt(r['Z_Ini_Med_m'], 2)}"
    if ug in ['UG-1', 'UG-5', 'UG-6']:
        gran_str = '—*' if ug == 'UG-1' else '—'
        plast_str = '—'
        w_str = '—'
        gd_str = '—'
    else:
        gran_str = f"{fmt(r['Arena_Media_%'], 1)} / {fmt(r['Finos_Media_%'], 1)}"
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

sub_rows_html = []
for _, r in res_sub.iterrows():
    sub_name = r['Subunidad']
    ug_code = sub_name.split()[0][:4]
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

ct_z = pd.crosstab(df_all['UG'], df_all['Zona'], margins=True)
zone_rows_html = []
for ug_idx in UG_ORDER + ['All']:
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

qa_count = int((df_all['Observacion_QA'].notna() & (df_all['Observacion_QA'].astype(str).str.strip() != '')).sum())

html_content = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Informe Técnico v2.0 — Unidades Geotécnicas Proyecto Paita</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 15mm 13mm 16mm 13mm;
    @bottom-left {{
      content: "Proyecto Paita — Caracterización de Unidades Geotécnicas (v2.0 — 6 UG Consolidadas)";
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
  @page :first {{ margin-top: 10mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 9.1pt; line-height: 1.42; color: #222222; margin: 0; }}
  .header-banner {{ background: linear-gradient(135deg, #102A43 0%, #1E4E79 100%); color: #FFFFFF; padding: 17px 22px; border-radius: 7px; margin-bottom: 13px; }}
  .header-banner .tag {{ font-size: 7.8pt; text-transform: uppercase; letter-spacing: 1.2px; color: #9FB3C8; font-weight: 600; }}
  .header-banner h1 {{ margin: 4px 0 6px 0; font-size: 16pt; font-weight: 700; }}
  .header-banner .subtitle {{ font-size: 9pt; color: #D9E2EC; margin: 0; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 13px; }}
  .kpi-card {{ background: #F4F7FA; border: 1px solid #D9E2EC; border-top: 3px solid #1E4E79; border-radius: 5px; padding: 8px 10px; text-align: center; }}
  .kpi-card .val {{ font-size: 14pt; font-weight: 700; color: #102A43; }}
  .kpi-card .lbl {{ font-size: 7.5pt; color: #52606D; margin-top: 2px; }}
  h2 {{ font-size: 11.6pt; color: #102A43; border-bottom: 2px solid #1E4E79; padding-bottom: 3px; margin: 13px 0 7px 0; page-break-after: avoid; }}
  h3 {{ font-size: 9.8pt; color: #1E4E79; margin: 10px 0 4px 0; page-break-after: avoid; }}
  p {{ margin: 0 0 6px 0; text-align: justify; }}
  ul, ol {{ margin: 4px 0 8px 0; padding-left: 18px; }}
  li {{ margin-bottom: 3px; }}
  table {{ width: 100%; border-collapse: collapse; margin: 7px 0 10px 0; font-size: 7.8pt; }}
  th {{ background: #102A43; color: #FFFFFF; font-weight: 600; padding: 5px; text-align: center; border: 1px solid #102A43; }}
  th.l {{ text-align: left; }}
  td {{ padding: 4.5px 5px; border: 1px solid #D9E2EC; vertical-align: middle; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
  tr.total-row td {{ background: #E6EEF5 !important; border-top: 1.5px solid #102A43; }}
  td.c {{ text-align: center; }}
  .muted {{ color: #627D98; font-size: 7.2pt; }}
  .ug-badge {{ display: inline-block; padding: 1.5px 6px; border-radius: 3px; font-weight: 700; font-size: 7.5pt; border: 0.6px solid rgba(0,0,0,0.25); white-space: nowrap; }}
  .callout {{ border-left: 4px solid #1E4E79; background: #F0F4F8; padding: 8px 11px; margin: 8px 0; border-radius: 0 4px 4px 0; font-size: 8.5pt; break-inside: avoid; }}
  .callout.warn {{ border-left-color: #D97706; background: #FFFBEB; }}
  .callout.info {{ border-left-color: #0284C7; background: #F0F9FF; }}
  .callout-title {{ font-weight: 700; color: #102A43; margin-bottom: 3px; }}
  .fig-box {{ margin: 8px 0 10px 0; text-align: center; break-inside: avoid; }}
  .fig-box img {{ width: 100%; height: auto; border: 1px solid #D9E2EC; border-radius: 4px; padding: 3px; background: #FFFFFF; }}
  .fig-cap {{ font-size: 7.8pt; color: #486581; margin-top: 3px; font-style: italic; }}
  .ug-cards {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 8px 0 10px 0; }}
  .ug-card {{ border: 1px solid #D9E2EC; border-radius: 5px; padding: 8px 10px; background: #FFFFFF; font-size: 8.2pt; break-inside: avoid; }}
  .ug-card-hdr {{ margin-bottom: 4px; font-weight: 700; color: #102A43; font-size: 8.5pt; }}
  .page-break {{ page-break-before: always; }}
  .two-col {{ display: grid; grid-template-columns: 1.35fr 0.65fr; gap: 12px; align-items: start; }}
  .footnote {{ font-size: 7.4pt; color: #627D98; margin-top: -5px; margin-bottom: 8px; }}
</style>
</head>
<body>

<div class="header-banner">
  <div class="tag">Estudio Geotécnico — Versión 2.0 (Delimitación Consolidada)</div>
  <h1>Definición y Caracterización de Unidades Geotécnicas — Proyecto Paita</h1>
  <p class="subtitle">Modelo consolidado en 6 Unidades Geotécnicas (UG-1 a UG-6) sobre 417 estratos de 115 exploraciones en la Línea de Conducción (zonas LC, LI y SD).</p>
</div>

<div class="kpi-grid">
  <div class="kpi-card"><div class="val">417</div><div class="lbl">Estratos clasificados (100%)</div></div>
  <div class="kpi-card"><div class="val">115</div><div class="lbl">Exploraciones (103 CG + 12 W)</div></div>
  <div class="kpi-card"><div class="val">6 UG</div><div class="lbl">Unidades Geotécnicas (+14 subunid.)</div></div>
  <div class="kpi-card"><div class="val">0.691</div><div class="lbl">Silhouette Gower–Ward (k=3 suelos)</div></div>
</div>

<h2>1. Criterio de Consolidación (v1.0 → v2.0) y Metodología</h2>
<p>
  Sobre la línea base <code>v1.0</code> validada estadísticamente mediante clustering jerárquico Gower–Ward, se aplicó una consolidación litológica-ingenieril en <strong>6 Unidades Geotécnicas principales</strong> para simplificar la zonificación constructiva y el modelamiento en Civil 3D, preservando el detalle de compacidad y granulometría fina en las subunidades:
</p>
<ul>
  <li><strong>Unificación de Arenas (nueva UG-3):</strong> Se integraron las arenas limpias / con pocos finos (<code>SP</code> y <code>SP-SM</code>, antes UG-5) con las arenas limosas y limo-arcillosas (<code>SM</code> y <code>SC-SM</code>, antes UG-4) en una sola unidad granular arenosa (<code>n = 145</code>).</li>
  <li><strong>Reasignación del horizonte superficial suelto (antes UG-2):</strong> Sus 31 estratos sueltos se incorporaron a su familia litológica correspondiente —los 13 limos sueltos (<code>ML</code>) pasaron a <strong>UG-2</strong> (subunidad <code>UG-2a</code>) y las 18 arenas sueltas (<code>SM/SP-SM</code>) pasaron a <strong>UG-3</strong> (subunidad <code>UG-3a</code>).</li>
  <li><strong>Renumeración secuencial limpia:</strong> <strong>UG-1</strong> (Cobertura), <strong>UG-2</strong> (Limos ML), <strong>UG-3</strong> (Arenas SM/SC-SM/SP-SM/SP), <strong>UG-4</strong> (Arcillas CL/CL-ML), <strong>UG-5</strong> (Caliche/Cementado) y <strong>UG-6</strong> (Basamento Rocoso).</li>
</ul>

<div class="fig-box">
  <img src="data:image/png;base64,{fig1}" alt="Validación de clustering y PCA v2.0">
  <div class="fig-cap">Figura 1. Validación estadística del modelo consolidado v2.0: (A) Curva Silhouette Gower–Ward, (B) Dendrograma cortado en k = 3 familias naturales de suelo (Limos ML, Arenas SM/SP y Arcillas CL/CL-ML), y (C) Proyección PCA (n = 285).</div>
</div>

<div class="page-break"></div>

<h2>2. Unidades Geotécnicas Consolidadas (UG-1 a UG-6)</h2>
<p>
  La Tabla 1 resume las propiedades índice, de estado y profundidades características de las <strong>6 Unidades Geotécnicas</strong> (v2.0):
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
<div class="footnote">*Nota UG-1: Incluye 1 muestra de relleno ensayada (CG-LI-AD-64 M1: SP-SM, 90% arena / 10% finos, w = 0.9%). Los valores (W) en humedad corresponden a sondajes de lavado con agua.</div>

<div class="ug-cards">
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-1')} Cobertura Superficial (Orgánico y Relleno)</div>
    Espesor típico 0.05–0.70 m (med. 0.25 m). Material orgánico con raíces (n=60) y rellenos con basura/desmonte (n=21). Predomina en LC (75 registros). <strong>Diseño:</strong> Material inadecuado; escarificar y retirar.
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-2')} Limo Arenoso de Baja Plasticidad a NP (ML)</div>
    32.6% del total (n=136). Finos 50.1–89.8% (media 63.6%), 81% baja plasticidad (LL 24.6%, IP 2.2%) y 19% NP. Agrupa limos superficiales sueltos (<code>UG-2a</code>, n=13), med. densos (<code>UG-2b</code>, n=86) y densos/muy densos (<code>UG-2c</code>, n=37; N<sub>SPT</sub>=45–83, R).
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-3')} Arenas (SM / SC-SM / SP-SM / SP)</div>
    Unidad más abundante en v2.0 (34.8%, n=145). Arena media 70.1% (rango 36–99%), finos 0.9–49.9% (77% NP). Consolida arenas superficiales sueltas (<code>UG-3a</code>, n=18), SM med. densa (<code>UG-3b</code>, n=65), SM densa/muy densa (<code>UG-3c</code>, n=31), SC-SM (<code>UG-3d</code>, n=6) y arenas limpias SP/SP-SM (<code>UG-3e</code>, n=25).
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-4')} Arcilla y Arcilla Limosa (CL / CL-ML)</div>
    Unidad cohesiva localizada exclusivamente en el sector bajo (&gt; 9+809: AD-91/92/93 y W-LC-AD-11, n=5). Finos 71.7–95.6%, LL 27–30%, IP 6–8%, mayor humedad natural (6.2–15.2% en CG), consistencia firme (N=30) a dura/compacta (N=R).
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-5')} Costra Calcárea / Caliche y Cementados</div>
    Horizontes cementados por carbonato de calcio que generan rechazo (techo 0.40–5.50 m, med. 3.70 m): 14 registros de caliche confirmado (<code>UG-5a</code>) y 9 rechazos en sondajes W (<code>UG-5b</code>). En CG-LI-AD-70 ocurre como lente de 0.20 m sobre SM.
  </div>
  <div class="ug-card">
    <div class="ug-card-hdr">{badge('UG-6')} Basamento Rocoso Consolidado</div>
    Alcanzado entre 1.00 m y 5.50 m (med. 4.10 m) en 27 exploraciones de LC y LI. Roca sedimentaria fuertemente consolidada (arenisca bioclástica con conchas, caliza y conglomerado, n=26) más 1 registro puntual de roca metamórfica foliada (CG-LC-AD-58 a 1.20 m).
  </div>
</div>

<div class="page-break"></div>

<div class="fig-box">
  <img src="data:image/png;base64,{fig2}" alt="Caracterización Geotécnica v2.0" style="width:94%;">
  <div class="fig-cap">Figura 2. Caracterización de los suelos naturales v2.0: (A) Granulometría Arena vs. Finos, (B) Carta de Casagrande, (C) Densidad seca por UG y zona, y (D) Contraste de humedad entre calicatas (CG) y sondajes de lavado (W).</div>
</div>

<h2>3. Zonificación Espacial y Hallazgos Geotécnicos Relevantes</h2>

<div class="callout info">
  <div class="callout-title">Hallazgo 1 — Contraste sistemático de densidad seca entre zonas (LC vs. LI y SD)</div>
  En los 79 ensayos de densidad in situ, <strong>LC</strong> registra γ<sub>d</sub> media de <strong>1.731 g/cm³</strong> (n=47), frente a <strong>1.551 g/cm³</strong> en <strong>LI</strong> (n=22) y <strong>1.542 g/cm³</strong> en <strong>SD</strong> (n=10). La diferencia (~0.18 g/cm³) se mantiene constante tanto en <strong>UG-2 (ML)</strong> como en <strong>UG-3 (Arenas)</strong>.
</div>

<div class="callout warn">
  <div class="callout-title">Hallazgo 2 — Sesgo de humedad por método de exploración (CG vs. W)</div>
  En calicatas secas (<code>CG</code>), la humedad natural mediana de UG-2 y UG-3 es de <strong>1.9%</strong>; en sondajes por lavado (<code>W</code>) sube a <strong>9.8% – 14.2%</strong> por inyección de agua. Usar exclusivamente <code>CG</code> para parámetros en estado natural.
</div>

<div class="page-break"></div>

<div class="fig-box">
  <img src="data:image/png;base64,{fig3}" alt="Distribución vertical y zonificación v2.0">
  <div class="fig-cap">Figura 3. (A) Secuencia estratigráfica vertical de las 6 Unidades Geotécnicas v2.0 y (B) proporción relativa de unidades por zona (LC, LI, SD).</div>
</div>

<div class="two-col">
  <div>
    <h3>Interpretación estratigráfica consolidada por sector</h3>
    <ul>
      <li><strong>Zona LC (77 expl., 306 estratos):</strong> Cobertura UG-1 (25%) sobre alternancia balanceada de limos UG-2 (30%) y arenas UG-3 (31%), descansando sobre caliche UG-5 (7%) y basamento rocoso UG-6 (6%).</li>
      <li><strong>Zona LI (27 expl., 78 estratos):</strong> Fuertemente dominada por arenas UG-3 (56%, incluyendo capas superficiales sueltas y arenas limpias), limos UG-2 (24%) y roca sedimentaria UG-6 (12%).</li>
      <li><strong>Zona SD (11 expl., 33 estratos):</strong> Dominada en un <strong>76% por limos UG-2 (ML)</strong> y un 21% por arenas UG-3, sin interceptar caliche ni basamento rocoso en los primeros 3–4.8 m.</li>
    </ul>
  </div>
  <div>
    <h3>Distribución de estratos por zona</h3>
    <table>
      <thead><tr><th>UG</th><th>LC</th><th>LI</th><th>SD</th><th>Total</th></tr></thead>
      <tbody>{''.join(zone_rows_html)}</tbody>
    </table>
  </div>
</div>

<div class="fig-box">
  <img src="data:image/png;base64,{fig4}" alt="Columnas representativas v2.0">
  <div class="fig-cap">Figura 4. Columnas estratigráficas representativas clasificadas según el modelo consolidado v2.0 (UG-1 a UG-6).</div>
</div>

<div class="page-break"></div>

<h2>4. Desagregación por Subunidades Geotécnicas (v2.0)</h2>
<p>
  La Tabla 2 conserva el detalle de <strong>compacidad</strong> (suelto, medianamente denso, denso/muy denso) y <strong>subtipo arenoso</strong> (`SC-SM`, `SP/SP-SM`) dentro de las 6 Unidades Geotécnicas principales para la asignación diferenciada de parámetros de resistencia y deformabilidad:
</p>

<table style="font-size:7.6pt;">
  <thead>
    <tr>
      <th class="l">Subunidad Geotécnica (v2.0)</th>
      <th>Estratos</th>
      <th>Expl.</th>
      <th>Techo–Base Med. (m)</th>
      <th>Arena / Finos (%)</th>
      <th>LL / IP (%)</th>
      <th>γ<sub>d</sub> Media (g/cm³)</th>
    </tr>
  </thead>
  <tbody>{''.join(sub_rows_html)}</tbody>
</table>

<div style="break-inside: avoid;">
<h2>5. Auditoría de Calidad de Datos (QA)</h2>
<p>Se mantienen documentados <strong>{qa_count} registros</strong> con observaciones QA en <code>cuadro-maestro-paita-con-UG.csv</code>:</p>
<table style="font-size:7.5pt;">
  <thead>
    <tr>
      <th class="l" style="width:24%;">Tipo de Observación QA</th>
      <th class="l" style="width:32%;">Registros Afectados</th>
      <th class="l">Criterio Aplicado</th>
    </tr>
  </thead>
  <tbody>
    <tr><td><strong>Traslape de profundidades</strong></td><td><code>CG-LC-AD-14</code> (M3 traslapa M2); <code>CG-LC-AD-83</code> (M2 supera cota de caliche)</td><td>Ajustado visualmente en perfiles longitudinales y DXF; revisar planilla original.</td></tr>
    <tr><td><strong>SUCS vs. texto descriptivo</strong></td><td>6 muestras (<code>AD-49 M2</code>, <code>AD-88 M3/M4</code>, <code>AD-94 M1</code>, <code>AD-64 M2</code>, <code>AD-65 M2</code>)</td><td>Priorizado el SUCS validado por granulometría de laboratorio.</td></tr>
    <tr><td><strong>Densidad seca reportada vs. teórica</strong></td><td>10 muestras con |γ<sub>d,rep</sub> − γ<sub>h</sub>/(1+w)| &gt; 0.05 g/cm³</td><td>Revisar correspondencia entre ensayo de humedad y densidad de campo.</td></tr>
    <tr><td><strong>Descripciones faltantes / duplicado</strong></td><td>6 suelos sin descripción + <code>AD-74 M1</code> sin compacidad + <code>AD-18</code> M3 duplicado</td><td>Clasificados mediante ensayos de laboratorio y continuidad superficial.</td></tr>
  </tbody>
</table>
</div>

</body>
</html>
"""

with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(html_content)

browser = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
if not os.path.exists(browser):
    browser = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

url = "file:///" + HTML_PATH.replace("\\", "/")
res = subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer", f"--print-to-pdf={PDF_PATH}", url], capture_output=True, text=True, timeout=60)
if os.path.exists(HTML_PATH):
    os.remove(HTML_PATH)
print("[02 OK] Informe PDF v2.0 generado:", PDF_PATH, f"({os.path.getsize(PDF_PATH):,} bytes)")
