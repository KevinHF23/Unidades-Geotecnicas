# -*- coding: utf-8 -*-
"""
Genera el Atlas en PDF (A4 Horizontal / Landscape) del Perfil Estratigráfico Longitudinal
del alineamiento 'Línea de Conducción' — Proyecto Paita.
"""

import os
import base64
import subprocess

OUT_DIR = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\OUTPUTS\UG_PAITA"
PERF_DIR = os.path.join(OUT_DIR, "perfil_estratigrafico")
HTML_PATH = os.path.join(OUT_DIR, "Perfil_Estratigrafico_Longitudinal_Paita.html")
PDF_PATH = os.path.join(OUT_DIR, "Perfil_Estratigrafico_Longitudinal_Paita.pdf")

def b64(fname):
    with open(os.path.join(PERF_DIR, fname), "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")

p_pano = b64("01_perfil_panoramico_completo.png")
p_t1   = b64("02_perfil_tramo1_0k_2k5.png")
p_t2   = b64("03_perfil_tramo2_2k5_5k0.png")
p_t3   = b64("04_perfil_tramo3_5k0_7k5.png")
p_t4   = b64("05_perfil_tramo4_7k5_9k8.png")
p_anex = b64("06_anexo_fuera_rango_y_lateral_SD.png")

html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<title>Perfil Estratigráfico Longitudinal — Línea de Conducción Paita</title>
<style>
  @page {{
    size: A4 landscape;
    margin: 9mm 10mm 11mm 10mm;
    @bottom-left {{
      content: "Proyecto Paita — Perfil Estratigráfico Longitudinal (Línea de Conducción | 0+109 a 9+722)";
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      color: #52606D;
    }}
    @bottom-right {{
      content: "Lámina " counter(page) " de " counter(pages);
      font-family: "Segoe UI", Arial, sans-serif;
      font-size: 7.5pt;
      color: #52606D;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 8.5pt;
    color: #1F2933;
    margin: 0;
    padding: 0;
  }}
  .banner {{
    background: linear-gradient(135deg, #102A43 0%, #1E4E79 100%);
    color: #FFFFFF;
    padding: 10px 16px;
    border-radius: 6px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }}
  .banner h1 {{
    margin: 0;
    font-size: 13.5pt;
    font-weight: 700;
  }}
  .banner .sub {{
    font-size: 8.2pt;
    color: #D9E2EC;
    margin-top: 2px;
  }}
  .banner .meta {{
    text-align: right;
    font-size: 7.8pt;
    color: #BCCCDC;
    line-height: 1.35;
  }}
  .sheet-hdr {{
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    border-bottom: 2px solid #1E4E79;
    padding-bottom: 3px;
    margin-bottom: 7px;
  }}
  .sheet-hdr h2 {{
    margin: 0;
    font-size: 11.2pt;
    color: #102A43;
  }}
  .sheet-hdr .tag {{
    font-size: 8pt;
    font-weight: 600;
    color: #1E4E79;
    background: #E6EEF5;
    padding: 2px 8px;
    border-radius: 3px;
  }}
  .img-wrap {{
    text-align: center;
    margin: 4px 0 6px 0;
  }}
  .img-wrap img {{
    width: 100%;
    max-height: 128mm;
    object-fit: contain;
    border: 1px solid #D9E2EC;
    border-radius: 4px;
    background: #FFFFFF;
    padding: 2px;
  }}
  .img-wrap.tall img {{
    max-height: 142mm;
  }}
  .notes-grid {{
    display: grid;
    grid-template-columns: 1.55fr 1fr;
    gap: 10px;
    margin-top: 4px;
  }}
  .box {{
    background: #F8FAFC;
    border: 1px solid #D9E2EC;
    border-left: 3.5px solid #1E4E79;
    border-radius: 0 4px 4px 0;
    padding: 6px 10px;
    font-size: 7.8pt;
    line-height: 1.38;
  }}
  .box.warn {{
    border-left-color: #D97706;
    background: #FFFBEB;
  }}
  .box strong.ttl {{
    display: block;
    color: #102A43;
    margin-bottom: 2px;
    font-size: 8.2pt;
  }}
  .strip-note {{
    background: #F4F7FA;
    border: 1px solid #D9E2EC;
    border-left: 3.5px solid #1E4E79;
    padding: 6px 10px;
    font-size: 8pt;
    line-height: 1.38;
    border-radius: 0 4px 4px 0;
    margin-top: 4px;
  }}
  .page-break {{ page-break-before: always; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 7.4pt;
    margin-top: 4px;
  }}
  th {{
    background: #102A43;
    color: #FFFFFF;
    padding: 3.5px 5px;
    text-align: left;
    border: 1px solid #102A43;
  }}
  td {{
    padding: 3px 5px;
    border: 1px solid #D9E2EC;
  }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
</style>
</head>
<body>

<!-- LAMINA 1: PERFIL PANORAMICO -->
<div class="banner">
  <div>
    <h1>Perfil Estratigráfico Longitudinal — Alineamiento: Línea de Conducción</h1>
    <div class="sub">Integración de Unidades Geotécnicas (UG-1 a UG-8) con Progresivas y Cotas de Terreno (CivilReport.XLS) — Proyecto Paita</div>
  </div>
  <div class="meta">
    <strong>Tramo en eje:</strong> 0+109.23 a 9+722.34 (9.61 km)<br>
    <strong>Exploraciones en eje:</strong> 98 (88 CG + 10 W)<br>
    <strong>Rango de cotas:</strong> 64.21 – 68.62 m.s.n.m.
  </div>
</div>

<div class="img-wrap">
  <img src="data:image/png;base64,{p_pano}" alt="Perfil Panorámico Completo">
</div>

<div class="notes-grid">
  <div class="box">
    <strong class="ttl">Macro-zonificación geotécnica a lo largo del alineamiento (0+109 a 9+722)</strong>
    &bull; <strong>Dominio Limo-Arenoso (0+109 a ~5+800):</strong> Predominio continuo de limos arenosos <strong>UG-3 (ML)</strong> intercalados con arenas limosas <strong>UG-4 (SM)</strong> y lentes profundos de arena limpia <strong>UG-5 (SP/SP-SM)</strong>. Entre 3+929 y 4+900 (LI/SD) aparece la capa superficial suelta <strong>UG-2</strong>.<br>
    &bull; <strong>Dominio Arena Limosa sobre Basamento Somero (~5+800 a 9+722):</strong> El paquete ML se acuña y el perfil pasa a estar dominado por <strong>UG-4 (SM)</strong> y bolsones de <strong>UG-5 (SP/SP-SM)</strong> (6+800–7+400), sobreyacentes a <strong>basamento rocoso UG-8</strong> y <strong>caliche UG-7</strong> a menor profundidad (1.0–4.6 m).
  </div>
  <div class="box warn">
    <strong class="ttl">Control de calidad geométrica (CivilReport.XLS — 115 exploraciones)</strong>
    &bull; <strong>98 en eje principal</strong> (|Offset| ≤ 35.3 m, cota válida 64.2–68.6 m).<br>
    &bull; <strong>8 fuera de rango (&gt; 9+809)</strong> y <strong>7 laterales SD (|Offset| 110–273 m)</strong>: graficadas en la Lámina 6.<br>
    &bull; <strong>2 excluidas por QA:</strong> <code>CG-LC-AD-11</code> (Offset 461.7 m y cota <code>0.00 m</code> errónea) y <code>CG-LC-AD-04</code> (sin registro en CivilReport).
  </div>
</div>

<!-- LAMINA 2: TRAMO 1 -->
<div class="page-break"></div>
<div class="sheet-hdr">
  <h2>Lámina 2 — Perfil Estratigráfico de Detalle: Tramo 1 (0+000 a 2+550)</h2>
  <span class="tag">23 Exploraciones en Eje | Sector LC</span>
</div>
<div class="img-wrap tall">
  <img src="data:image/png;base64,{p_t1}" alt="Tramo 1">
</div>
<div class="strip-note">
  <strong>Interpretación Tramo 1 (0+109 – 2+550):</strong> Cobertura orgánica/relleno <strong>UG-1</strong> casi continua (0.1–0.7 m). De 0+109 a 1+200 alternan <strong>UG-3 (ML)</strong> y <strong>UG-4 (SM)</strong> sobre arenas limpias <strong>UG-5</strong> (0+109–0+801) y rechazo rocoso puntual en <code>AD-01</code> (4.6 m). De 1+343 a 2+550 se desarrolla un cuerpo grueso y continuo de limo arenoso <strong>UG-3 (ML)</strong> hasta 4–5 m, sobre horizontes de arena limosa <strong>UG-4</strong> y costra calcárea/caliche <strong>UG-7</strong> en <code>AD-13</code> (5.5 m), <code>W-LC-AD-03</code> (2.6 m) y <code>AD-20</code> (5.5 m). <em>Nota QA:</em> <code>CG-LC-AD-14 M3</code> ajustado visualmente a 4.2–6.0 m por traslape en planilla original.
</div>

<!-- LAMINA 3: TRAMO 2 -->
<div class="page-break"></div>
<div class="sheet-hdr">
  <h2>Lámina 3 — Perfil Estratigráfico de Detalle: Tramo 2 (2+500 a 5+050)</h2>
  <span class="tag">29 Exploraciones en Eje | Sectores LC y LI / SD</span>
</div>
<div class="img-wrap tall">
  <img src="data:image/png;base64,{p_t2}" alt="Tramo 2">
</div>
<div class="strip-note">
  <strong>Interpretación Tramo 2 (2+500 – 5+050):</strong> Continúa el gran dominio de limos arenosos <strong>UG-3 (ML)</strong> con espesores de 3 a 5 m. Entre 2+698 y 3+019 (<code>AD-24</code> a <code>AD-27</code>) reaparecen arenas limpias <strong>UG-5</strong> y <strong>UG-4</strong> sobre basamento rocoso arenisca <strong>UG-8</strong> a 4.7–5.0 m. A partir de <strong>3+929 (inicio sector LI/SD)</strong> la cobertura orgánica desaparece y es reemplazada por el horizonte superficial suelto <strong>UG-2</strong> (0.3–0.9 m). Se intercepta roca consolidada <strong>UG-8</strong> en <code>AD-34</code> (5.1 m), <code>AD-38</code> (4.6 m) y <code>AD-42</code> (5.0 m), y arena limpia <strong>UG-5</strong> en <code>AD-41</code> (3.0–6.0 m).
</div>

<!-- LAMINA 4: TRAMO 3 -->
<div class="page-break"></div>
<div class="sheet-hdr">
  <h2>Lámina 4 — Perfil Estratigráfico de Detalle: Tramo 3 (5+000 a 7+550)</h2>
  <span class="tag">26 Exploraciones en Eje | Transición Geológica LC → LI</span>
</div>
<div class="img-wrap tall">
  <img src="data:image/png;base64,{p_t3}" alt="Tramo 3">
</div>
<div class="strip-note">
  <strong>Interpretación Tramo 3 (5+000 – 7+550):</strong> Tramo de <strong>cambio litológico principal</strong>. Entre 5+100 y 5+897 los limos <strong>UG-3</strong> se adelgazan y desaparecen definitivamente hacia 5+900. Entre <strong>5+900 y 6+700</strong> el perfil muestra <strong>UG-4 (SM)</strong> directo sobre <strong>basamento rocoso somero UG-8</strong> (2.4–2.5 m en <code>AD-54/56</code> y afloramiento puntual de <strong>roca metamórfica foliada</strong> a 1.20 m en <code>CG-LC-AD-58</code>) y caliche <strong>UG-7</strong> (2.4 m en <code>AD-55</code>). Entre <strong>6+800 y 7+442</strong> se forma un importante depósito de arena limpia <strong>UG-5 (SP/SP-SM)</strong> (con capa suelta <strong>UG-2</strong> de hasta 2.8 m en <code>AD-62/63</code>) sobre roca carbonatada <strong>UG-8</strong> en <code>AD-65/67</code>.
</div>

<!-- LAMINA 5: TRAMO 4 -->
<div class="page-break"></div>
<div class="sheet-hdr">
  <h2>Lámina 5 — Perfil Estratigráfico de Detalle: Tramo 4 (7+500 a 9+850)</h2>
  <span class="tag">20 Exploraciones en Eje | Sectores LI y LC Final</span>
</div>
<div class="img-wrap tall">
  <img src="data:image/png;base64,{p_t4}" alt="Tramo 4">
</div>
<div class="strip-note">
  <strong>Interpretación Tramo 4 (7+500 – 9+722):</strong> Dominio casi exclusivo de <strong>arena limosa UG-4 (SM)</strong> —incluyendo <code>SC-SM</code> somera en <code>AD-81/82/83/86</code>— cubierta por suelo suelto <strong>UG-2</strong> en el sector LI (7+636–8+503) y por relleno/orgánico <strong>UG-1</strong> en el sector LC final (8+584–9+722). El <strong>basamento rocoso arenisca/carbonatado UG-8</strong> y el <strong>caliche UG-7</strong> forman un contacto ondulado continuo entre 2.7 y 5.5 m de profundidad, con un alto rocoso notable a solo <strong>1.00 m</strong> en <code>CG-LC-AD-81</code> (9+002). Hacia el final (9+300–9+722) reaparece un lente profundo de arena <strong>UG-5 (SP-SM)</strong>.
</div>

<!-- LAMINA 6: ANEXO -->
<div class="page-break"></div>
<div class="sheet-hdr">
  <h2>Lámina 6 — Anexo: Sector Fuera de Rango (&gt; 9+809) y Exploraciones Laterales SD</h2>
  <span class="tag">15 Exploraciones Complementarias + 2 Observaciones QA</span>
</div>
<div class="img-wrap" style="margin-bottom:4px;">
  <img src="data:image/png;base64,{p_anex}" alt="Anexo fuera de rango y lateral SD" style="max-height:112mm;">
</div>

<table>
  <thead>
    <tr>
      <th style="width:22%;">Grupo / Condición</th>
      <th style="width:42%;">Exploraciones Involucradas</th>
      <th>Observación Geotécnica y Tratamiento</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Fuera de rango (&gt; 9+809 m)</strong></td>
      <td><code>CG-LC-AD-88, 89, 90, 91, 92</code>, <code>CG-LI-AD-93</code>, <code>W-LC-AD-10</code>, <code>W-LC-AD-11</code> (n=8)</td>
      <td>El terreno desciende progresivamente de 65.32 a 59.89 m.s.n.m. En las cotas bajas (&lt; 62 m) emerge de forma continua la unidad cohesiva <strong>UG-6 (Arcilla / Arcilla limosa CL/CL-ML)</strong> sobre costra calcárea <strong>UG-7</strong>.</td>
    </tr>
    <tr>
      <td><strong>Laterales SD (|Offset| 110–273 m)</strong></td>
      <td><code>CG-SD-AD-01, 02, 03, 04, 05, 09, 10</code> (n=7, frente a km 3+942–4+199)</td>
      <td>Corresponden a una implantación lateral al eje principal. Perfil muy homogéneo: horizonte suelto <strong>UG-2</strong> (0.2–1.6 m) sobre <strong>UG-3 (ML)</strong> (y <strong>UG-4 SM</strong> en el extremo más alejado <code>AD-03/04</code> a 235–273 m).</td>
    </tr>
    <tr>
      <td><strong>QA Topográfica (excluidas del perfil)</strong></td>
      <td><code>CG-LC-AD-11</code> (Prog. 1+700, Off. 461.7 m, Cota 0.00 m); <code>CG-LC-AD-04</code> (no figura en CivilReport)</td>
      <td>Revisar coordenadas/elevación en Civil 3D para reintegrarlas en su ubicación real (entre <code>AD-10/AD-12</code> y <code>AD-03/AD-05</code> respectivamente).</td>
    </tr>
  </tbody>
</table>

</body>
</html>
"""

with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(html)

browsers = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]
browser_exe = next((b for b in browsers if os.path.exists(b)), None)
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
res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
print("Return code:", res.returncode)
if os.path.exists(PDF_PATH):
    print("PDF del Perfil generado:", PDF_PATH, f"({os.path.getsize(PDF_PATH):,} bytes)")
else:
    raise RuntimeError(f"Error generando PDF: {res.stderr}")
