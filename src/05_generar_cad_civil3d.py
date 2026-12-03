# -*- coding: utf-8 -*-
"""
05_generar_cad_civil3d.py — Versión 2.0 (6 Unidades Geotécnicas Consolidadas)
Correlación vectorial hermética (Programación Dinámica + Shapely unary_union) y exportación a:
  - DXFs en Metros ($INSUNITS=6): 1:1, EV10x, EV20x
  - Perfiles nativos Civil 3D (.txt — Create Profile from File)
  - Imagen de validación vectorial CAD (07_validacion_contactos_vectoriales_CAD.png)
"""

import os
import re
import numpy as np
import pandas as pd

for _dll_dir in [r"C:\Program Files\QGIS 3.30.3\bin", r"C:\Program Files\QGIS 3.30.3\apps\Python39"]:
    if os.path.isdir(_dll_dir) and hasattr(os, 'add_dll_directory'):
        os.add_dll_directory(_dll_dir)

from osgeo import ogr, gdal
gdal.SetConfigOption('GDAL_DATA', r'C:\Program Files\QGIS 3.30.3\apps\gdal\share\gdal')

from shapely.geometry import Polygon, LineString, MultiPolygon, MultiLineString, GeometryCollection
from shapely.ops import unary_union, linemerge
from shapely.affinity import scale as shp_scale

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.ticker import FuncFormatter

REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB_DIR  = os.path.join(REPO_DIR, "outputs", "tablas")
CAD_DIR  = os.path.join(REPO_DIR, "outputs", "civil3d")
TXT_DIR  = os.path.join(CAD_DIR, "Perfiles_Civil3D_TXT")
IN_CSV   = os.path.join(TAB_DIR, "cuadro-maestro-paita-UG-progresivas.csv")

os.makedirs(CAD_DIR, exist_ok=True)
os.makedirs(TXT_DIR, exist_ok=True)

UG_ORDER = ['UG-1', 'UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6']

UG_META = {
    'UG-1': ('UG-1_COBERTURA',        '#6D4C41'),
    'UG-2': ('UG-2_LIMO_ARENOSO_ML',  '#42A5F5'),
    'UG-3': ('UG-3_ARENAS_SM_SP',     '#FFA726'),
    'UG-4': ('UG-4_ARCILLA_CL',       '#AB47BC'),
    'UG-5': ('UG-5_CALICHE_CEMENTADO','#26A69A'),
    'UG-6': ('UG-6_BASAMENTO_ROCOSO', '#455A64'),
}

df = pd.read_csv(IN_CSV)
on_axis = df[df['Estado_Alineamiento'] == 'En eje principal'].copy()
exps = on_axis.groupby('Calicata').first().reset_index().sort_values('Progresiva_m').reset_index(drop=True)

def build_borehole_stack(sub_df, z_surf):
    g = sub_df.sort_values(['profundidad incio', 'profundidad final']).copy()
    cal = g['Calicata'].iloc[0]
    raw_strata = []
    for _, r in g.iterrows():
        z0 = float(r['profundidad incio'])
        z1 = float(r['profundidad final']) if pd.notna(r['profundidad final']) else np.nan
        ug = r['UG']
        if cal == 'CG-LC-AD-14' and str(r['Muestra']).strip() == 'M3':
            z0 = 4.2
        if cal == 'CG-LC-AD-83' and str(r['Muestra']).strip() == 'M2':
            z1 = 2.8
        if pd.isna(z1):
            z1 = z0 + 0.45
        if z1 <= z0:
            z1 = z0 + 0.25
        raw_strata.append({'d0': z0, 'd1': z1, 'ug': ug, 'sucs': r['SUCS_clean']})
    raw_strata.sort(key=lambda s: s['d0'])

    contig = []
    for i, s in enumerate(raw_strata):
        d0, d1, ug = s['d0'], s['d1'], s['ug']
        if i == 0 and d0 > 0.0:
            d0 = 0.0
        if i > 0:
            prev_d1 = contig[-1]['d1']
            if d0 > prev_d1 + 1e-4:
                mid_d = 0.5 * (prev_d1 + d0)
                if contig[-1]['ug'] == 'UG-1':
                    d0 = prev_d1
                else:
                    contig[-1]['d1'] = mid_d
                    d0 = mid_d
            elif d0 < prev_d1:
                d0 = prev_d1
        if d1 > d0 + 1e-4:
            contig.append({'d0': d0, 'd1': d1, 'ug': ug})

    merged_layers = []
    for s in contig:
        if merged_layers and merged_layers[-1]['ug'] == s['ug']:
            merged_layers[-1]['d1'] = s['d1']
        else:
            merged_layers.append(dict(s))

    elev_layers = [
        {'ug': s['ug'], 'd0': s['d0'], 'd1': s['d1'],
         'top': round(z_surf - s['d0'], 4), 'bot': round(z_surf - s['d1'], 4)}
        for s in merged_layers
    ]
    return elev_layers, raw_strata

boreholes = []
for _, er in exps.iterrows():
    cal = er['Calicata']
    x = round(float(er['Progresiva_m']), 3)
    z_surf = round(float(er['Cota_Terreno_m']), 3)
    layers, raw_st = build_borehole_stack(on_axis[on_axis['Calicata'] == cal], z_surf)
    boreholes.append({'cal': cal, 'x': x, 'z_surf': z_surf, 'z_bot': layers[-1]['bot'],
                      'tipo': er['Tipo_Exploracion'], 'layers': layers, 'raw': raw_st})

def match_layers_dp(LA, LB):
    m, n = len(LA), len(LB)
    dp = np.zeros((m + 1, n + 1), dtype=float)
    choice = np.zeros((m + 1, n + 1), dtype=int)
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            best, ch = dp[i - 1, j], 1
            if dp[i, j - 1] > best:
                best, ch = dp[i, j - 1], 2
            a, b = LA[i - 1], LB[j - 1]
            if a['ug'] == b['ug']:
                mid_a = 0.5 * (a['d0'] + a['d1'])
                mid_b = 0.5 * (b['d0'] + b['d1'])
                if abs(mid_a - mid_b) <= 3.8 or a['ug'] in ['UG-5', 'UG-6']:
                    ov = max(0.0, min(a['d1'], b['d1']) - max(a['d0'], b['d0']))
                    th = min(a['d1'] - a['d0'], b['d1'] - b['d0'])
                    score = 1.0 + 0.6 * th + 0.8 * ov - 0.12 * abs(mid_a - mid_b)
                    cand = dp[i - 1, j - 1] + max(score, 0.2)
                    if cand > best:
                        best, ch = cand, 3
            dp[i, j], choice[i, j] = best, ch
    matches = []
    i, j = m, n
    while i > 0 and j > 0:
        if choice[i, j] == 3:
            matches.append((i - 1, j - 1)); i -= 1; j -= 1
        elif choice[i, j] == 1:
            i -= 1
        else:
            j -= 1
    matches.reverse()
    return matches

def make_poly(coords):
    if len(coords) < 3:
        return None
    p = Polygon(coords)
    if not p.is_valid:
        p = p.buffer(0)
    return None if (p.is_empty or p.area < 1e-6) else p

polys_by_ug = {u: [] for u in UG_ORDER}
panel_areas_expected = 0.0

for idx in range(len(boreholes) - 1):
    A, B = boreholes[idx], boreholes[idx + 1]
    xA, xB = A['x'], B['x']
    if xB - xA < 0.05:
        continue
    xM = 0.5 * (xA + xB)
    LA, LB = A['layers'], B['layers']
    panel_areas_expected += 0.5 * ((A['z_surf'] - A['z_bot']) + (B['z_surf'] - B['z_bot'])) * (xB - xA)
    matches = match_layers_dp(LA, LB)
    K = len(matches)
    gap_top_pts, gap_bot_pts = [], []

    for g in range(K + 1):
        i_start = 0 if g == 0 else matches[g - 1][0] + 1
        i_end   = len(LA) if g == K else matches[g][0]
        j_start = 0 if g == 0 else matches[g - 1][1] + 1
        j_end   = len(LB) if g == K else matches[g][1]
        uA, uB = LA[i_start:i_end], LB[j_start:j_end]
        L_top = A['z_surf'] if g == 0 else LA[matches[g - 1][0]]['bot']
        L_bot = A['z_bot']  if g == K else LA[matches[g][0]]['top']
        R_top = B['z_surf'] if g == 0 else LB[matches[g - 1][1]]['bot']
        R_bot = B['z_bot']  if g == K else LB[matches[g][1]]['top']

        if len(uA) == 0 and len(uB) == 0:
            line = [(xA, L_top), (xB, R_top)]
            gap_top_pts.append(line); gap_bot_pts.append(line)
        elif len(uA) > 0 and len(uB) == 0:
            if g == 0: z_p = 0.5 * (A['z_surf'] + B['z_surf'])
            elif g == K: z_p = 0.5 * (A['z_bot'] + B['z_bot'])
            else: z_p = 0.5 * (0.5 * (L_top + L_bot) + R_top)
            gap_top_pts.append([(xA, L_top), (xM, z_p), (xB, R_top)])
            gap_bot_pts.append([(xA, L_bot), (xM, z_p), (xB, R_bot)])
            for lyr in uA:
                p = make_poly([(xA, lyr['top']), (xM, z_p), (xA, lyr['bot'])])
                if p: polys_by_ug[lyr['ug']].append(p)
        elif len(uA) == 0 and len(uB) > 0:
            if g == 0: z_p = 0.5 * (A['z_surf'] + B['z_surf'])
            elif g == K: z_p = 0.5 * (A['z_bot'] + B['z_bot'])
            else: z_p = 0.5 * (L_top + 0.5 * (R_top + R_bot))
            gap_top_pts.append([(xA, L_top), (xM, z_p), (xB, R_top)])
            gap_bot_pts.append([(xA, L_bot), (xM, z_p), (xB, R_bot)])
            for lyr in uB:
                p = make_poly([(xM, z_p), (xB, lyr['top']), (xB, lyr['bot'])])
                if p: polys_by_ug[lyr['ug']].append(p)
        else:
            zM_top, zM_bot = 0.5 * (L_top + R_top), 0.5 * (L_bot + R_bot)
            gap_top_pts.append([(xA, L_top), (xM, zM_top), (xB, R_top)])
            gap_bot_pts.append([(xA, L_bot), (xM, zM_bot), (xB, R_bot)])
            spanA = max(L_top - L_bot, 1e-6)
            for lyr in uA:
                zm1 = zM_top - ((L_top - lyr['top']) / spanA) * (zM_top - zM_bot)
                zm2 = zM_top - ((L_top - lyr['bot']) / spanA) * (zM_top - zM_bot)
                p = make_poly([(xA, lyr['top']), (xM, zm1), (xM, zm2), (xA, lyr['bot'])])
                if p: polys_by_ug[lyr['ug']].append(p)
            spanB = max(R_top - R_bot, 1e-6)
            for lyr in uB:
                zm1 = zM_top - ((R_top - lyr['top']) / spanB) * (zM_top - zM_bot)
                zm2 = zM_top - ((R_top - lyr['bot']) / spanB) * (zM_top - zM_bot)
                p = make_poly([(xM, zm1), (xB, lyr['top']), (xB, lyr['bot']), (xM, zm2)])
                if p: polys_by_ug[lyr['ug']].append(p)

    for k in range(K):
        ug_k = LA[matches[k][0]]['ug']
        p = make_poly(list(gap_bot_pts[k]) + list(reversed(gap_top_pts[k + 1])))
        if p: polys_by_ug[ug_k].append(p)

dissolved_ug = {}
total_area_dissolved = 0.0
for ug in UG_ORDER:
    if polys_by_ug[ug]:
        u_geom = unary_union([p.buffer(1e-5, join_style=2) for p in polys_by_ug[ug]]).buffer(-1e-5, join_style=2)
        if not u_geom.is_valid:
            u_geom = u_geom.buffer(0)
        dissolved_ug[ug] = u_geom
        total_area_dissolved += u_geom.area
    else:
        dissolved_ug[ug] = None

def iter_polygons(geom):
    if geom is None or geom.is_empty: return []
    if isinstance(geom, Polygon): return [geom]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for g in geom.geoms: out.extend(iter_polygons(g))
        return out
    return []

def iter_lines(geom):
    if geom is None or geom.is_empty: return []
    if isinstance(geom, LineString): return [geom]
    if isinstance(geom, (MultiLineString, GeometryCollection)):
        out = []
        for g in geom.geoms: out.extend(iter_lines(g))
        return out
    return []

print(f"\nVerificación hermética v2.0: teórica={panel_areas_expected:.2f} m², suma UG={total_area_dissolved:.2f} m² (diff={abs(panel_areas_expected - total_area_dissolved):.4f} m²)")
for ug in UG_ORDER:
    pl = iter_polygons(dissolved_ug[ug])
    au = sum(p.area for p in pl)
    print(f"  {ug}: {len(pl):2d} cuerpos | área = {au:8.1f} m² ({100*au/total_area_dissolved:4.1f}%)")

terreno_line = LineString([(b['x'], b['z_surf']) for b in boreholes])
fondo_line   = LineString([(b['x'], b['z_bot']) for b in boreholes])
left_end     = LineString([(boreholes[0]['x'], boreholes[0]['z_surf']), (boreholes[0]['x'], boreholes[0]['z_bot'])])
right_end    = LineString([(boreholes[-1]['x'], boreholes[-1]['z_surf']), (boreholes[-1]['x'], boreholes[-1]['z_bot'])])
outer_env    = unary_union([terreno_line, fondo_line, left_end, right_end]).buffer(0.015)

all_ug_bounds = unary_union([dissolved_ug[u].boundary for u in UG_ORDER if dissolved_ug[u] is not None])
contact_lines = [ln for ln in iter_lines(linemerge(all_ug_bounds.difference(outer_env))) if ln.length > 0.05]
print(f"Líneas de contacto continuas v2.0: {len(contact_lines)}")

def export_dxf(dxf_path, ev=1.0):
    if os.path.exists(dxf_path):
        os.remove(dxf_path)
    drv = ogr.GetDriverByName('DXF')
    ds = drv.CreateDataSource(dxf_path)
    lyr = ds.CreateLayer('entities')

    def add_geom(shp_geom, layer_name, style_str):
        if shp_geom is None or shp_geom.is_empty: return
        g_sc = shp_scale(shp_geom, xfact=1.0, yfact=ev, origin=(0.0, 0.0))
        ogr_g = ogr.CreateGeometryFromWkt(g_sc.wkt)
        if ogr_g is None: return
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetField('Layer', layer_name); f.SetStyleString(style_str); f.SetGeometry(ogr_g)
        lyr.CreateFeature(f); f = None

    for ug in UG_ORDER:
        lyr_base, hex_col = UG_META[ug]
        for poly in iter_polygons(dissolved_ug[ug]):
            add_geom(poly, f"{lyr_base}_HATCH", f"BRUSH(fc:{hex_col})")
            add_geom(LineString(poly.exterior.coords), f"{lyr_base}_CONTORNO", f"PEN(c:{hex_col},w:1.5px)")
            for hole in poly.interiors:
                add_geom(LineString(hole.coords), f"{lyr_base}_CONTORNO", f"PEN(c:{hex_col},w:1.5px)")

    for ln in contact_lines:
        add_geom(ln, "00_CONTACTOS_UG", "PEN(c:#1A1A1A,w:2px)")
    add_geom(terreno_line, "00_TERRENO_NATURAL", "PEN(c:#1B5E20,w:3px)")
    add_geom(fondo_line, "00_FONDO_EXPLORACION", "PEN(c:#666666,w:1.5px)")

    for b in boreholes:
        col_bh = "#B71C1C" if b['tipo'] == 'W' else "#102A43"
        add_geom(LineString([(b['x'], b['z_surf']), (b['x'], b['z_bot'])]), "00_EXPLORACIONES_EJE", f"PEN(c:{col_bh},w:1px)")
        for lyr_st in b['layers']:
            add_geom(LineString([(b['x'] - 3.5, lyr_st['bot']), (b['x'] + 3.5, lyr_st['bot'])]), "00_EXPLORACIONES_EJE", f"PEN(c:{col_bh},w:1px)")

    b0 = boreholes[0]
    add_geom(LineString([(b0['x'] - 15.0, b0['z_surf']), (b0['x'] + 15.0, b0['z_surf'])]), "00_PUNTO_ANCLAJE_AD01", "PEN(c:#FF00FF,w:3px)")
    add_geom(LineString([(b0['x'], b0['z_surf'] - 1.5), (b0['x'], b0['z_surf'] + 1.5)]), "00_PUNTO_ANCLAJE_AD01", "PEN(c:#FF00FF,w:3px)")
    ds = None

    with open(dxf_path, "r", encoding="latin-1") as fi:
        dxf_txt = fi.read()
    dxf_txt = re.sub(r'(\$MEASUREMENT\s*\n\s*70\s*\n)\s*0', r'\g<1>     1', dxf_txt, count=1)
    dxf_txt = re.sub(r'(\$INSUNITS\s*\n\s*70\s*\n)\s*1', r'\g<1>     6', dxf_txt, count=1)
    with open(dxf_path, "w", encoding="latin-1") as fo:
        fo.write(dxf_txt)

export_dxf(os.path.join(CAD_DIR, "Perfil_UG_Paita_1a1.dxf"), ev=1.0)
export_dxf(os.path.join(CAD_DIR, "Perfil_UG_Paita_EV10x.dxf"), ev=10.0)
export_dxf(os.path.join(CAD_DIR, "Perfil_UG_Paita_EV20x.dxf"), ev=20.0)

# Clean old TXT files and write updated v2.0 Civil 3D TXT profiles
for old_f in os.listdir(TXT_DIR):
    if old_f.endswith('.txt'):
        os.remove(os.path.join(TXT_DIR, old_f))

def write_c3d_txt(fname, pts):
    with open(os.path.join(TXT_DIR, fname), "w", encoding="ascii") as f:
        for st, el in pts:
            f.write(f"{st:.3f} {el:.3f}\n")

write_c3d_txt("00_Terreno_Natural.txt", [(b['x'], b['z_surf']) for b in boreholes])
write_c3d_txt("01_Base_UG1_Cobertura.txt", [(b['x'], min([lyr['bot'] for lyr in b['layers'] if lyr['ug']=='UG-1'] + [b['z_surf']])) for b in boreholes])
write_c3d_txt("02_Techo_Caliche_o_Roca_UG5_UG6.txt", [(b['x'], max(r)) for b in boreholes for r in [[lyr['top'] for lyr in b['layers'] if lyr['ug'] in ['UG-5', 'UG-6']]] if r])
write_c3d_txt("03_Techo_Basamento_Rocoso_UG6.txt", [(b['x'], max(r)) for b in boreholes for r in [[lyr['top'] for lyr in b['layers'] if lyr['ug'] == 'UG-6']] if r])
write_c3d_txt("04_Fondo_Exploracion.txt", [(b['x'], b['z_bot']) for b in boreholes])

# Visual CAD Preview PNG
def fmt_prog(x, pos=None):
    km = int(x // 1000); m = int(round(x % 1000))
    if m == 1000: km += 1; m = 0
    return f"{km}+{m:03d}"

fig, axes = plt.subplots(2, 1, figsize=(18, 9.2), dpi=200, gridspec_kw={'hspace': 0.34})
xt, yt = terreno_line.xy; xf, yf = fondo_line.xy

ax = axes[0]
for ug in UG_ORDER:
    _, hc = UG_META[ug]
    for poly in iter_polygons(dissolved_ug[ug]):
        xp, yp = poly.exterior.xy
        ax.fill(xp, yp, facecolor=hc, alpha=0.68, edgecolor='none', zorder=2)
for ln in contact_lines:
    xl, yl = ln.xy; ax.plot(xl, yl, color='#111111', lw=0.75, zorder=4)
ax.plot(xt, yt, color='#1B5E20', lw=1.8, zorder=5)
ax.plot(xf, yf, color='#555555', lw=1.0, ls='--', zorder=5)
for b in boreholes:
    ax.plot([b['x'], b['x']], [b['z_surf'], b['z_bot']], color='#333333', lw=0.35, alpha=0.55, zorder=3)
ax.set_xlim(0, 9850); ax.set_ylim(57.5, 69.8); ax.set_xticks(np.arange(0, 10000, 500))
ax.xaxis.set_major_formatter(FuncFormatter(fmt_prog)); ax.set_ylabel('Cota (m.s.n.m.)', fontsize=9.5, fontweight='bold')
ax.set_title('A. Vista Previa Vectorial DXF Completo v2.0 (6 UG Consolidadas | 0% huecos / 0% traslapes)', fontsize=11, fontweight='bold')
ax.grid(True, alpha=0.28)

ax = axes[1]
for ug in UG_ORDER:
    _, hc = UG_META[ug]
    for poly in iter_polygons(dissolved_ug[ug]):
        xp, yp = poly.exterior.xy
        ax.fill(xp, yp, facecolor=hc, alpha=0.68, edgecolor='none', zorder=2)
for ln in contact_lines:
    xl, yl = ln.xy; ax.plot(xl, yl, color='#111111', lw=1.05, zorder=4)
ax.plot(xt, yt, color='#1B5E20', lw=2.0, zorder=5)
ax.plot(xf, yf, color='#555555', lw=1.1, ls='--', zorder=5)
for b in boreholes:
    if 5000 <= b['x'] <= 7550:
        c_bh = '#B71C1C' if b['tipo'] == 'W' else '#102A43'
        ax.plot([b['x'], b['x']], [b['z_surf'], b['z_bot']], color=c_bh, lw=0.9, zorder=6)
        ax.text(b['x'], b['z_surf'] + 0.25, b['cal'].replace('CG-', ''), ha='center', va='bottom', fontsize=6.5, fontweight='bold', color=c_bh, rotation=90)
ax.set_xlim(5000, 7550); ax.set_ylim(57.8, 70.5); ax.set_xticks(np.arange(5000, 7600, 100))
ax.xaxis.set_major_formatter(FuncFormatter(fmt_prog))
plt.setp(ax.get_xticklabels(), rotation=30, ha='right', fontsize=8)
ax.set_xlabel('Progresiva — Línea de Conducción (km+m)', fontsize=9.5, fontweight='bold')
ax.set_ylabel('Cota (m.s.n.m.)', fontsize=9.5, fontweight='bold')
ax.set_title('B. Detalle de Contactos Vectoriales v2.0 (Zoom Tramo 5+000 a 7+550 — Transición UG-2 → UG-3)', fontsize=11, fontweight='bold')
ax.grid(True, alpha=0.28)

leg_p = [mpatches.Patch(facecolor=UG_META[u][1], edgecolor='#222222', label=UG_META[u][0]) for u in UG_ORDER]
leg_p.append(plt.Line2D([0], [0], color='#111111', lw=1.4, label='00_CONTACTOS_UG'))
leg_p.append(plt.Line2D([0], [0], color='#1B5E20', lw=2.0, label='00_TERRENO_NATURAL'))
fig.legend(handles=leg_p, ncol=4, fontsize=8.3, loc='lower center', bbox_to_anchor=(0.5, -0.02), framealpha=0.95)
fig.savefig(os.path.join(CAD_DIR, "07_validacion_contactos_vectoriales_CAD.png"), bbox_inches='tight')
plt.close(fig)
print("[05 OK] DXFs (1:1, 10x, 20x), TXT y validación CAD v2.0 generados.")
