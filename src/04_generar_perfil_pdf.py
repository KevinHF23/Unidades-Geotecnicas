# -*- coding: utf-8 -*-
"""
04_generar_perfil_pdf.py — Atlas PDF (A4 Horizontal, 6 láminas) del Perfil Longitudinal v2.0 (6 UG)
"""

import os
import base64
import subprocess

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERF_DIR = os.path.join(REPO_DIR, "outputs", "figuras", "perfil_estratigrafico")
PDF_DIR  = os.path.join(REPO_DIR, "outputs", "reportes_pdf")
os.makedirs(PDF_DIR, exist_ok=True)

HTML_PATH = os.path.join(PDF_DIR, "_tmp_Perfil_v2.html")
PDF_PATH  = os.path.join(PDF_DIR, "Perfil_Estratigrafico_Longitudinal_Paita.pdf")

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
<title>Perfil Estratigráfico Longitudinal v2.0 — Línea de Conducción Paita</title>
<style>
  @page {{
    size: A4 landscape;
    margin: 9mm 10mm 11mm 10mm;
    @bottom-left {{ content: "Proyecto Paita — Perfil Estratigráfico Longitudinal v2.0 (6 UG Consolidadas | 0+109 a 9+722)"; font-family: "Segoe UI", Arial; font-size: 7.5pt; color: #52606D; }}
    @bottom-right {{ content: "Lámina " counter(page) " de " counter(pages); font-family: "Segoe UI", Arial; font-size: 7.5pt; color: #52606D; }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 8.5pt; color: #1F2933; margin: 0; }}
  .banner {{ background: linear-gradient(135deg, #102A43 0%, #1E4E79 100%); color: #FFF; padding: 10px 16px; border-radius: 6px; display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }}
  .banner h1 {{ margin: 0; font-size: 13.5pt; font-weight: 700; }}
  .banner .sub {{ font-size: 8.2pt; color: #D9E2EC; margin-top: 2px; }}
  .banner .meta {{ text-align: right; font-size: 7.8pt; color: #BCCCDC; line-height: 1.35; }}
  .sheet-hdr {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 2px solid #1E4E79; padding-bottom: 3px; margin-bottom: 7px; }}
  .sheet-hdr h2 {{ margin: 0; font-size: 11.2pt; color: #102A43; }}
  .sheet-hdr .tag {{ font-size: 8pt; font-weight: 600; color: #1E4E79; background: #E6EEF5; padding: 2px 8px; border-radius: 3px; }}
  .img-wrap {{ text-align: center; margin: 4px 0 6px 0; }}
  .img-wrap img {{ width: 100%; max-height: 128mm; object-fit: contain; border: 1px solid #D9E2EC; border-radius: 4px; background: #FFF; padding: 2px; }}
  .img-wrap.tall img {{ max-height: 142mm; }}
  .notes-grid {{ display: grid; grid-template-columns: 1.55fr 1fr; gap: 10px; margin-top: 4px; }}
  .box {{ background: #F8FAFC; border: 1px solid #D9E2EC; border-left: 3.5px solid #1E4E79; border-radius: 0 4px 4px 0; padding: 6px 10px; font-size: 7.8pt; line-height: 1.38; }}
  .box.warn {{ border-left-color: #D97706; background: #FFFBEB; }}
  .box strong.ttl {{ display: block; color: #102A43; margin-bottom: 2px; font-size: 8.2pt; }}
  .strip-note {{ background: #F4F7FA; border: 1px solid #D9E2EC; border-left: 3.5px solid #1E4E79; padding: 6px 10px; font-size: 8pt; line-height: 1.38; border-radius: 0 4px 4px 0; margin-top: 4px; }}
  .page-break {{ page-break-before: always; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 7.4pt; margin-top: 4px; }}
  th {{ background: #102A43; color: #FFF; padding: 3.5px 5px; text-align: left; border: 1px solid #102A43; }}
  td {{ padding: 3px 5px; border: 1px solid #D9E2EC; }}
  tr:nth-child(even) td {{ background: #F8FAFC; }}
</style>
</head>
<body>

<div class="banner">
  <div>
    <h1>Perfil Estratigráfico Longitudinal (v2.0) — Alineamiento: Línea de Conducción</h1>
    <div class="sub">Modelo consolidado en 6 Unidades Geotécnicas (UG-1 a UG-6: Arenas unificadas SM/SC-SM/SP-SM/SP y suelos superficiales sueltos integrados por litología)</div>
  </div>
  <div class="meta">
    <strong>Tramo en eje:</strong> 0+109.23 a 9+722.34 (9.61 km)<br>
    <strong>Exploraciones en eje:</strong> 98 (88 CG + 10 W)<br>
    <strong>Rango de cotas:</strong> 64.21 – 68.62 m.s.n.m.
  </div>
</div>

<div class="img-wrap"><img src="data:image/png;base64,{p_pano}" alt="Perfil Panorámico v2.0"></div>

<div class="notes-grid">
  <div class="box">
    <strong class="ttl">Macro-zonificación geotécnica consolidada (v2.0 — 0+109 a 9+722)</strong>
    &bull; <strong>Dominio Limoso UG-2 (0+109 a ~5+800):</strong> Cuerpo continuo y potente de limos arenosos <strong>UG-2 (ML)</strong> intercalado con paquetes de arenas <strong>UG-3 (SM/SP-SM/SP)</strong> y cobertura <strong>UG-1</strong> (0+109–3+900).<br>
    &bull; <strong>Dominio Arenoso UG-3 sobre Basamento Somero (~5+800 a 9+722):</strong> El paquete limoso UG-2 se acuña por completo y toda la segunda mitad del alineamiento queda conformada por una unidad continua de arenas <strong>UG-3</strong> sobre <strong>basamento rocoso UG-6</strong> y <strong>caliche UG-5</strong> (1.0–4.6 m).
  </div>
  <div class="box warn">
    <strong class="ttl">Control geométrico (CivilReport.XLS — 115 exploraciones)</strong>
    &bull; <strong>98 en eje principal</strong> (|Offset| ≤ 35.3 m, cota válida 64.2–68.6 m).<br>
    &bull; <strong>8 fuera de rango (&gt; 9+809)</strong> y <strong>7 laterales SD (|Offset| 110–273 m)</strong>: graficadas en Lámina 6.<br>
    &bull; <strong>2 excluidas por QA:</strong> <code>CG-LC-AD-11</code> (cota <code>0.00 m</code>) y <code>CG-LC-AD-04</code> (ausente en CivilReport).
  </div>
</div>

<div class="page-break"></div>
<div class="sheet-hdr"><h2>Lámina 2 — Perfil Estratigráfico de Detalle (v2.0): Tramo 1 (0+000 a 2+550)</h2><span class="tag">23 Exploraciones en Eje | Sector LC</span></div>
<div class="img-wrap tall"><img src="data:image/png;base64,{p_t1}" alt="Tramo 1 v2.0"></div>
<div class="strip-note">
  <strong>Interpretación Tramo 1 (0+109 – 2+550):</strong> Cobertura <strong>UG-1</strong> continua (0.1–0.7 m). De 0+109 a 1+200 alternan limos <strong>UG-2 (ML)</strong> y arenas unificadas <strong>UG-3 (SM/SP-SM/SP)</strong> sobre rechazo rocoso puntual en <code>AD-01</code> (4.6 m). De 1+343 a 2+550 domina un paquete potente y continuo de <strong>UG-2 (ML)</strong> hasta 4–5 m sobre lentes de arena <strong>UG-3</strong> y caliche <strong>UG-5</strong> en <code>AD-13</code> (5.5 m), <code>W-LC-AD-03</code> (2.6 m) y <code>AD-20</code> (5.5 m).
</div>

<div class="page-break"></div>
<div class="sheet-hdr"><h2>Lámina 3 — Perfil Estratigráfico de Detalle (v2.0): Tramo 2 (2+500 a 5+050)</h2><span class="tag">29 Exploraciones en Eje | Sectores LC y LI / SD</span></div>
<div class="img-wrap tall"><img src="data:image/png;base64,{p_t2}" alt="Tramo 2 v2.0"></div>
<div class="strip-note">
  <strong>Interpretación Tramo 2 (2+500 – 5+050):</strong> Al integrar los limos superficiales sueltos dentro de <strong>UG-2 (ML)</strong>, todo el tramo forma un dominio limoso muy continuo de 3 a 5 m de espesor, interrumpido por un lente de arenas <strong>UG-3</strong> entre 2+698 y 3+019 (sobre roca <strong>UG-6</strong> a 4.7–5.0 m) y lentes profundos de arena <strong>UG-3</strong> en <code>AD-34/35/37/41</code>. Basamento rocoso <strong>UG-6</strong> alcanzado en <code>AD-24/25/34/38/42</code>.
</div>

<div class="page-break"></div>
<div class="sheet-hdr"><h2>Lámina 4 — Perfil Estratigráfico de Detalle (v2.0): Tramo 3 (5+000 a 7+550)</h2><span class="tag">26 Exploraciones en Eje | Transición Geológica UG-2 → UG-3</span></div>
<div class="img-wrap tall"><img src="data:image/png;base64,{p_t3}" alt="Tramo 3 v2.0"></div>
<div class="strip-note">
  <strong>Interpretación Tramo 3 (5+000 – 7+550):</strong> Tramo de <strong>transición litológica definitiva</strong>. Hacia 5+900 desaparece el paquete limoso <strong>UG-2 (ML)</strong> y da paso a una masa continua de arenas <strong>UG-3 (SM/SP-SM/SP)</strong>. Entre 5+900 y 6+700 descansa sobre <strong>basamento rocoso somero UG-6</strong> (2.4–2.5 m en <code>AD-54/56</code> y roca metamórfica a 1.20 m en <code>AD-58</code>) y caliche <strong>UG-5</strong> (2.4 m en <code>AD-55</code>). Entre 6+800 y 7+442 las arenas <strong>UG-3</strong> alcanzan 4–6 m de potencia sobre roca carbonatada <strong>UG-6</strong>.
</div>

<div class="page-break"></div>
<div class="sheet-hdr"><h2>Lámina 5 — Perfil Estratigráfico de Detalle (v2.0): Tramo 4 (7+500 a 9+850)</h2><span class="tag">20 Exploraciones en Eje | Dominio Continuo UG-3 sobre UG-5 / UG-6</span></div>
<div class="img-wrap tall"><img src="data:image/png;base64,{p_t4}" alt="Tramo 4 v2.0"></div>
<div class="strip-note">
  <strong>Interpretación Tramo 4 (7+500 – 9+722):</strong> Al unificar las arenas sueltas, limosas, limo-arcillosas y limpias, todo el tramo final conforma un horizonte homogéneo y continuo de <strong>arenas UG-3</strong> (con cobertura <strong>UG-1</strong> a partir de 8+584), sobreyacente a un contacto ondulado continuo de <strong>basamento rocoso UG-6</strong> y <strong>caliche UG-5</strong> entre 2.7 y 5.5 m (con alto rocoso a solo <strong>1.00 m</strong> en <code>CG-LC-AD-81</code>).
</div>

<div class="page-break"></div>
<div class="sheet-hdr"><h2>Lámina 6 — Anexo (v2.0): Sector Fuera de Rango (&gt; 9+809) y Laterales SD</h2><span class="tag">15 Exploraciones Complementarias + 2 QA</span></div>
<div class="img-wrap" style="margin-bottom:4px;"><img src="data:image/png;base64,{p_anex}" alt="Anexo v2.0" style="max-height:112mm;"></div>

<table>
  <thead>
    <tr><th style="width:22%;">Grupo / Condición</th><th style="width:42%;">Exploraciones Involucradas</th><th>Observación Geotécnica (v2.0)</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>Fuera de rango (&gt; 9+809 m)</strong></td><td><code>CG-LC-AD-88..92</code>, <code>CG-LI-AD-93</code>, <code>W-LC-AD-10/11</code> (n=8)</td><td>Al descender el terreno de 65.32 a 59.89 m.s.n.m., las arenas <strong>UG-3</strong> dan paso a la unidad cohesiva <strong>UG-4 (Arcilla / Arcilla limosa CL/CL-ML)</strong> sobre caliche <strong>UG-5</strong>.</td></tr>
    <tr><td><strong>Laterales SD (|Offset| 110–273 m)</strong></td><td><code>CG-SD-AD-01..05, 09, 10</code> (n=7, frente a km 3+942–4+199)</td><td>Perfil muy uniforme: dominio completo de limos <strong>UG-2 (ML)</strong> (integrando los niveles superficiales sueltos) pasando a arenas <strong>UG-3</strong> en el extremo más alejado (<code>AD-03/04</code>).</td></tr>
    <tr><td><strong>QA Topográfica (excluidas)</strong></td><td><code>CG-LC-AD-11</code> (Cota 0.00 m, Off. 461.7 m); <code>CG-LC-AD-04</code> (ausente en CivilReport)</td><td>Corregir en Civil 3D para reintegrarlas entre <code>AD-10/AD-12</code> y <code>AD-03/AD-05</code> respectivamente.</td></tr>
  </tbody>
</table>

</body>
</html>
"""

with open(HTML_PATH, "w", encoding="utf-8") as f:
    f.write(html)

browser = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
if not os.path.exists(browser):
    browser = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

url = "file:///" + HTML_PATH.replace("\\", "/")
subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-pdf-header-footer", f"--print-to-pdf={PDF_PATH}", url], capture_output=True, text=True, timeout=60)
if os.path.exists(HTML_PATH):
    os.remove(HTML_PATH)
print("[04 OK] Atlas Perfil PDF v2.0 generado:", PDF_PATH, f"({os.path.getsize(PDF_PATH):,} bytes)")
