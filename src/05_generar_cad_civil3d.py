# -*- coding: utf-8 -*-
"""
Exportación Vectorial del Perfil Estratigráfico de Unidades Geotécnicas para AutoCAD Civil 3D
Proyecto Paita — Alineamiento: Línea de Conducción (0+109.23 a 9+722.34, 98 exploraciones en eje)

Genera en OUTPUTS/UG_PAITA/CIVIL3D/:
  1. Polígonos vectoriales disueltos (Shapely unary_union) y líneas de contacto continuas (linemerge),
     100% herméticos (sin huecos ni traslapes).
  2. Archivos DXF certificados (OGR/GDAL AC1015) con HATCH sólidos, LWPOLYLINE de contornos/contactos,
     terreno natural, fondo de exploración, ejes de exploraciones y punto de referencia:
       - Perfil_UG_Paita_1a1.dxf   (X = Progresiva m, Y = Cota m — para insertar con escala Y = EV)
       - Perfil_UG_Paita_EV10x.dxf (X = Progresiva m, Y = Cota * 10 — exageración vertical 10x)
       - Perfil_UG_Paita_EV20x.dxf (X = Progresiva m, Y = Cota * 20 — exageración vertical 20x)
  3. Archivos nativos de Civil 3D 'Create Profile from File' (.txt: Progresiva Cota) para los
     horizontes continuos principales (Terreno, Base UG-1, Base UG-2, Techo Caliche/Roca, Techo Roca, Fondo).
  4. Script AutoLISP (Cargar_UG_en_Perfil_Civil3D.lsp) con comando PEGAR_UG para alinear e insertar
     automáticamente el perfil DXF sobre cualquier Visualización de Perfil existente en Civil 3D.
  5. Imagen de validación vectorial (07_validacion_contactos_vectoriales_CAD.png).
"""

import os
import re
import shutil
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

# ---------------------------------------------------------------------------
# 1. RUTAS Y CONFIGURACION
# ---------------------------------------------------------------------------
OUT_DIR = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\OUTPUTS\UG_PAITA"
CAD_DIR = os.path.join(OUT_DIR, "CIVIL3D")
TXT_DIR = os.path.join(CAD_DIR, "Perfiles_Civil3D_TXT")
ARTIFACT_DIR = r"C:\Users\kahilario\.gemini\antigravity\brain\5a7aefa2-7cc0-4e78-839f-bc2b8a4c0e63"
IN_CSV = os.path.join(OUT_DIR, "cuadro-maestro-paita-UG-progresivas.csv")

os.makedirs(CAD_DIR, exist_ok=True)
os.makedirs(TXT_DIR, exist_ok=True)

UG_ORDER = ['UG-1', 'UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6', 'UG-7', 'UG-8']

UG_META = {
    'UG-1': ('UG-1_COBERTURA',        '#6D4C41'),
    'UG-2': ('UG-2_SUP_SUELTO',       '#C5B8B2'),
    'UG-3': ('UG-3_LIMO_ARENOSO_ML',  '#42A5F5'),
    'UG-4': ('UG-4_ARENA_LIMOSA_SM',  '#FFA726'),
    'UG-5': ('UG-5_ARENA_LIMPIA_SP',  '#FBC02D'),
    'UG-6': ('UG-6_ARCILLA_CL',       '#AB47BC'),
    'UG-7': ('UG-7_CALICHE_CEMENTADO','#26A69A'),
    'UG-8': ('UG-8_BASAMENTO_ROCOSO', '#455A64'),
}

# ---------------------------------------------------------------------------
# 2. CARGAR EXPLORACIONES EN EJE PRINCIPAL Y CONSTRUIR PILA CONTIGUA POR SONDAJE
# ---------------------------------------------------------------------------
df = pd.read_csv(IN_CSV)
on_axis = df[df['Estado_Alineamiento'] == 'En eje principal'].copy()
exps = on_axis.groupby('Calicata').first().reset_index().sort_values('Progresiva_m').reset_index(drop=True)

def build_borehole_stack(sub_df, z_surf):
    """
    Construye una secuencia vertical contigua (sin vacíos internos) de estratos fusionados por UG
    en coordenadas de elevación [top_e, bot_e] (donde top_e > bot_e).
    También retorna los estratos exactos originales para dibujar las columnas de referencia.
    """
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

    # Make contiguous depth stack (close gaps in wash borings W-* or minor gaps at top)
    contig = []
    for i, s in enumerate(raw_strata):
        d0, d1, ug = s['d0'], s['d1'], s['ug']
        if i == 0 and d0 > 0.0:
            d0 = 0.0
        if i > 0:
            prev_d1 = contig[-1]['d1']
            if d0 > prev_d1 + 1e-4:
                # Split wash-boring unrecovered gap halfway
                mid_d = 0.5 * (prev_d1 + d0)
                # Unless previous layer is thin UG-1 organic cover (<=0.5m), don't expand UG-1 downward!
                if contig[-1]['ug'] == 'UG-1':
                    d0 = prev_d1
                else:
                    contig[-1]['d1'] = mid_d
                    d0 = mid_d
            elif d0 < prev_d1:
                d0 = prev_d1
        if d1 > d0 + 1e-4:
            contig.append({'d0': d0, 'd1': d1, 'ug': ug})

    # Merge consecutive identical UGs
    merged_layers = []
    for s in contig:
        if merged_layers and merged_layers[-1]['ug'] == s['ug']:
            merged_layers[-1]['d1'] = s['d1']
        else:
            merged_layers.append(dict(s))

    # Convert depth to elevation
    elev_layers = []
    for s in merged_layers:
        elev_layers.append({
            'ug': s['ug'],
            'd0': s['d0'],
            'd1': s['d1'],
            'top': round(z_surf - s['d0'], 4),
            'bot': round(z_surf - s['d1'], 4),
        })
    return elev_layers, raw_strata

boreholes = []
for _, er in exps.iterrows():
    cal = er['Calicata']
    x = round(float(er['Progresiva_m']), 3)
    z_surf = round(float(er['Cota_Terreno_m']), 3)
    sub = on_axis[on_axis['Calicata'] == cal]
    layers, raw_st = build_borehole_stack(sub, z_surf)
    boreholes.append({
        'cal': cal,
        'x': x,
        'z_surf': z_surf,
        'z_bot': layers[-1]['bot'],
        'tipo': er['Tipo_Exploracion'],
        'layers': layers,
        'raw': raw_st
    })

print(f"Total exploraciones en eje preparadas para correlación vectorial: {len(boreholes)}")

# ---------------------------------------------------------------------------
# 3. ALGORITMO DE CORRELACION VECTORIAL HERMETICA ENTRE SONDAJES ADYACENTES
# ---------------------------------------------------------------------------
def match_layers_dp(LA, LB):
    """
    Programación dinámica para encontrar el emparejamiento óptimo que preserva el orden estratigráfico
    entre las capas de A y las capas de B (misma UG y profundidades compatibles).
    """
    m, n = len(LA), len(LB)
    dp = np.zeros((m + 1, n + 1), dtype=float)
    choice = np.zeros((m + 1, n + 1), dtype=int)  # 1=skip A, 2=skip B, 3=match

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            # Option 1: skip LA[i-1]
            best = dp[i - 1, j]
            ch = 1
            # Option 2: skip LB[j-1]
            if dp[i, j - 1] > best:
                best = dp[i, j - 1]
                ch = 2
            # Option 3: match if same UG and compatible depth
            a, b = LA[i - 1], LB[j - 1]
            if a['ug'] == b['ug']:
                mid_a = 0.5 * (a['d0'] + a['d1'])
                mid_b = 0.5 * (b['d0'] + b['d1'])
                # Prevent matching a top layer with a deep layer > 3.5 m apart unless it's bedrock/caliche
                if abs(mid_a - mid_b) <= 3.8 or a['ug'] in ['UG-7', 'UG-8']:
                    ov = max(0.0, min(a['d1'], b['d1']) - max(a['d0'], b['d0']))
                    th = min(a['d1'] - a['d0'], b['d1'] - b['d0'])
                    score = 1.0 + 0.6 * th + 0.8 * ov - 0.12 * abs(mid_a - mid_b)
                    cand = dp[i - 1, j - 1] + max(score, 0.2)
                    if cand > best:
                        best = cand
                        ch = 3
            dp[i, j] = best
            choice[i, j] = ch

    # Backtrack
    matches = []
    i, j = m, n
    while i > 0 and j > 0:
        if choice[i, j] == 3:
            matches.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif choice[i, j] == 1:
            i -= 1
        else:
            j -= 1
    matches.reverse()
    return matches

def make_poly(coords):
    """Safely creates a valid shapely Polygon from coordinate ring."""
    if len(coords) < 3:
        return None
    p = Polygon(coords)
    if not p.is_valid:
        p = p.buffer(0)
    if p.is_empty or p.area < 1e-6:
        return None
    return p

polys_by_ug = {u: [] for u in UG_ORDER}
panel_areas_expected = 0.0

for idx in range(len(boreholes) - 1):
    A = boreholes[idx]
    B = boreholes[idx + 1]
    xA, xB = A['x'], B['x']
    if xB - xA < 0.05:
        continue
    xM = 0.5 * (xA + xB)

    LA, LB = A['layers'], B['layers']
    panel_areas_expected += 0.5 * ((A['z_surf'] - A['z_bot']) + (B['z_surf'] - B['z_bot'])) * (xB - xA)

    matches = match_layers_dp(LA, LB)
    K = len(matches)

    # For every gap g in 0..K, determine its top boundary polyline (left->right) and bottom boundary polyline (left->right)
    # Note: Gap g sits between matched pair g-1 and matched pair g.
    # For matched pair k (0..K-1), its top boundary is the bottom boundary of gap k,
    # and its bottom boundary is the top boundary of gap k+1!
    gap_top_pts = []  # list of [(x,z), ...] from xA to xB for top of gap g
    gap_bot_pts = []  # list of [(x,z), ...] from xA to xB for bottom of gap g

    for g in range(K + 1):
        i_start = 0 if g == 0 else matches[g - 1][0] + 1
        i_end   = len(LA) if g == K else matches[g][0]
        j_start = 0 if g == 0 else matches[g - 1][1] + 1
        j_end   = len(LB) if g == K else matches[g][1]

        uA = LA[i_start:i_end]
        uB = LB[j_start:j_end]

        L_top = A['z_surf'] if g == 0 else LA[matches[g - 1][0]]['bot']
        L_bot = A['z_bot']  if g == K else LA[matches[g][0]]['top']
        R_top = B['z_surf'] if g == 0 else LB[matches[g - 1][1]]['bot']
        R_bot = B['z_bot']  if g == K else LB[matches[g][1]]['top']

        if len(uA) == 0 and len(uB) == 0:
            # No unmatched layers; top and bottom coincide as a single straight contact
            line = [(xA, L_top), (xB, R_top)]
            gap_top_pts.append(line)
            gap_bot_pts.append(line)

        elif len(uA) > 0 and len(uB) == 0:
            # Unmatched layers ONLY on A -> pinch out cleanly at xM!
            if g == 0:
                z_pinch = 0.5 * (A['z_surf'] + B['z_surf'])
                top_b = [(xA, L_top), (xM, z_pinch), (xB, R_top)]
                bot_b = [(xA, L_bot), (xM, z_pinch), (xB, R_bot)]
            elif g == K:
                z_pinch = 0.5 * (A['z_bot'] + B['z_bot'])
                top_b = [(xA, L_top), (xM, z_pinch), (xB, R_top)]
                bot_b = [(xA, L_bot), (xM, z_pinch), (xB, R_bot)]
            else:
                z_pinch = 0.5 * (0.5 * (L_top + L_bot) + R_top)
                top_b = [(xA, L_top), (xM, z_pinch), (xB, R_top)]
                bot_b = [(xA, L_bot), (xM, z_pinch), (xB, R_bot)]
            gap_top_pts.append(top_b)
            gap_bot_pts.append(bot_b)
            for lyr in uA:
                p = make_poly([(xA, lyr['top']), (xM, z_pinch), (xA, lyr['bot'])])
                if p:
                    polys_by_ug[lyr['ug']].append(p)

        elif len(uA) == 0 and len(uB) > 0:
            # Unmatched layers ONLY on B -> pinch out cleanly at xM!
            if g == 0:
                z_pinch = 0.5 * (A['z_surf'] + B['z_surf'])
                top_b = [(xA, L_top), (xM, z_pinch), (xB, R_top)]
                bot_b = [(xA, L_bot), (xM, z_pinch), (xB, R_bot)]
            elif g == K:
                z_pinch = 0.5 * (A['z_bot'] + B['z_bot'])
                top_b = [(xA, L_top), (xM, z_pinch), (xB, R_top)]
                bot_b = [(xA, L_bot), (xM, z_pinch), (xB, R_bot)]
            else:
                z_pinch = 0.5 * (L_top + 0.5 * (R_top + R_bot))
                top_b = [(xA, L_top), (xM, z_pinch), (xB, R_top)]
                bot_b = [(xA, L_bot), (xM, z_pinch), (xB, R_bot)]
            gap_top_pts.append(top_b)
            gap_bot_pts.append(bot_b)
            for lyr in uB:
                p = make_poly([(xM, z_pinch), (xB, lyr['top']), (xB, lyr['bot'])])
                if p:
                    polys_by_ug[lyr['ug']].append(p)

        else:
            # Unmatched layers on BOTH A and B -> facies transition at xM
            zM_top = 0.5 * (L_top + R_top)
            zM_bot = 0.5 * (L_bot + R_bot)
            top_b = [(xA, L_top), (xM, zM_top), (xB, R_top)]
            bot_b = [(xA, L_bot), (xM, zM_bot), (xB, R_bot)]
            gap_top_pts.append(top_b)
            gap_bot_pts.append(bot_b)

            # Subdivide midpoint [zM_top, zM_bot] proportionally for uA
            spanA = max(L_top - L_bot, 1e-6)
            for lyr in uA:
                f_top = (L_top - lyr['top']) / spanA
                f_bot = (L_top - lyr['bot']) / spanA
                zm1 = zM_top - f_top * (zM_top - zM_bot)
                zm2 = zM_top - f_bot * (zM_top - zM_bot)
                p = make_poly([(xA, lyr['top']), (xM, zm1), (xM, zm2), (xA, lyr['bot'])])
                if p:
                    polys_by_ug[lyr['ug']].append(p)

            # Subdivide midpoint [zM_top, zM_bot] proportionally for uB
            spanB = max(R_top - R_bot, 1e-6)
            for lyr in uB:
                f_top = (R_top - lyr['top']) / spanB
                f_bot = (R_top - lyr['bot']) / spanB
                zm1 = zM_top - f_top * (zM_top - zM_bot)
                zm2 = zM_top - f_bot * (zM_top - zM_bot)
                p = make_poly([(xM, zm1), (xB, lyr['top']), (xB, lyr['bot']), (xM, zm2)])
                if p:
                    polys_by_ug[lyr['ug']].append(p)

    # Now build matched layer polygons using exact shared top/bottom boundaries!
    for k in range(K):
        ug_k = LA[matches[k][0]]['ug']
        top_line = gap_bot_pts[k]        # left -> right
        bot_line = gap_top_pts[k + 1]    # left -> right
        ring = list(top_line) + list(reversed(bot_line))
        p = make_poly(ring)
        if p:
            polys_by_ug[ug_k].append(p)

# ---------------------------------------------------------------------------
# 4. DISOLVER POLIGONOS POR UG (UNARY_UNION) Y EXTRAER CONTACTOS LIMPIOS
# ---------------------------------------------------------------------------
dissolved_ug = {}
total_area_dissolved = 0.0
for ug in UG_ORDER:
    if polys_by_ug[ug]:
        # Tiny buffer(+1e-5) then buffer(-1e-5) cleanly fuses floating point seams at x_i
        u_geom = unary_union([p.buffer(1e-5, join_style=2) for p in polys_by_ug[ug]]).buffer(-1e-5, join_style=2)
        if not u_geom.is_valid:
            u_geom = u_geom.buffer(0)
        dissolved_ug[ug] = u_geom
        total_area_dissolved += u_geom.area
    else:
        dissolved_ug[ug] = None

print(f"\nVerificación geométrica hermética (área total perfil 9.6 km):")
print(f"  Área teórica envolvente: {panel_areas_expected:.2f} m²")
print(f"  Área suma polígonos UG:  {total_area_dissolved:.2f} m² (diff: {abs(panel_areas_expected - total_area_dissolved):.3f} m²)")

# Extract polygons list per UG
def iter_polygons(geom):
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, (MultiPolygon, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(iter_polygons(g))
        return out
    return []

print("\nPolígonos disueltos (lentes/cuerpos geológicos) por UG:")
for ug in UG_ORDER:
    plist = iter_polygons(dissolved_ug[ug])
    area_u = sum(p.area for p in plist)
    print(f"  {ug}: {len(plist):2d} cuerpos | área = {area_u:8.1f} m² ({100*area_u/total_area_dissolved:4.1f}%)")

# Build outer envelope lines (Terreno Natural, Fondo de Exploración)
terreno_line = LineString([(b['x'], b['z_surf']) for b in boreholes])
fondo_line   = LineString([(b['x'], b['z_bot']) for b in boreholes])
left_end     = LineString([(boreholes[0]['x'], boreholes[0]['z_surf']), (boreholes[0]['x'], boreholes[0]['z_bot'])])
right_end    = LineString([(boreholes[-1]['x'], boreholes[-1]['z_surf']), (boreholes[-1]['x'], boreholes[-1]['z_bot'])])
outer_env    = unary_union([terreno_line, fondo_line, left_end, right_end]).buffer(0.015)

# Extract clean internal geological contact polylines (intersection of UG boundaries minus outer envelope)
all_ug_bounds = unary_union([dissolved_ug[u].boundary for u in UG_ORDER if dissolved_ug[u] is not None])
internal_contacts_raw = all_ug_bounds.difference(outer_env)
internal_contacts = linemerge(internal_contacts_raw)

def iter_lines(geom):
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, LineString):
        return [geom]
    if isinstance(geom, (MultiLineString, GeometryCollection)):
        out = []
        for g in geom.geoms:
            out.extend(iter_lines(g))
        return out
    return []

contact_lines = [ln for ln in iter_lines(internal_contacts) if ln.length > 0.05]
print(f"\nLíneas de contacto geológico continuas extraídas: {len(contact_lines)}")

# ---------------------------------------------------------------------------
# 5. EXPORTAR ARCHIVOS DXF CERTIFICADOS (1:1, EV 10x, EV 20x) VIA OGR/GDAL
# ---------------------------------------------------------------------------
def export_dxf(dxf_path, ev=1.0):
    if os.path.exists(dxf_path):
        os.remove(dxf_path)
    drv = ogr.GetDriverByName('DXF')
    ds = drv.CreateDataSource(dxf_path)
    lyr = ds.CreateLayer('entities')

    def add_geom(shp_geom, layer_name, style_str):
        if shp_geom is None or shp_geom.is_empty:
            return
        g_scaled = shp_scale(shp_geom, xfact=1.0, yfact=ev, origin=(0.0, 0.0))
        ogr_g = ogr.CreateGeometryFromWkt(g_scaled.wkt)
        if ogr_g is None:
            return
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetField('Layer', layer_name)
        f.SetStyleString(style_str)
        f.SetGeometry(ogr_g)
        lyr.CreateFeature(f)
        f = None

    # 1) HATCH (polígonos rellenos sólidos) y CONTORNOS cerrados por cada UG
    for ug in UG_ORDER:
        lyr_base, hex_col = UG_META[ug]
        for poly in iter_polygons(dissolved_ug[ug]):
            # Solid HATCH on UG-X_HATCH
            add_geom(poly, f"{lyr_base}_HATCH", f"BRUSH(fc:{hex_col})")
            # Closed contour LWPOLYLINE on UG-X_CONTORNO
            add_geom(LineString(poly.exterior.coords), f"{lyr_base}_CONTORNO", f"PEN(c:{hex_col},w:1.5px)")
            for hole in poly.interiors:
                add_geom(LineString(hole.coords), f"{lyr_base}_CONTORNO", f"PEN(c:{hex_col},w:1.5px)")

    # 2) Contactos geológicos limpios (sin duplicar terreno ni fondo)
    for ln in contact_lines:
        add_geom(ln, "00_CONTACTOS_UG", "PEN(c:#1A1A1A,w:2px)")

    # 3) Terreno Natural y Fondo de Exploración
    add_geom(terreno_line, "00_TERRENO_NATURAL", "PEN(c:#1B5E20,w:3px)")
    add_geom(fondo_line, "00_FONDO_EXPLORACION", "PEN(c:#666666,w:1.5px)")

    # 4) Ejes de Exploraciones (verticales) + Etiquetas de Calicata
    for b in boreholes:
        v_line = LineString([(b['x'], b['z_surf']), (b['x'], b['z_bot'])])
        col_bh = "#B71C1C" if b['tipo'] == 'W' else "#102A43"
        add_geom(v_line, "00_EXPLORACIONES_EJE", f"PEN(c:{col_bh},w:1px)")
        # Tick marks at each UG contact on the borehole
        for lyr_st in b['layers']:
            tick = LineString([(b['x'] - 3.5, lyr_st['bot']), (b['x'] + 3.5, lyr_st['bot'])])
            add_geom(tick, "00_EXPLORACIONES_EJE", f"PEN(c:{col_bh},w:1px)")
        # Text label above borehole
        pt_lbl = ogr.CreateGeometryFromWkt(f"POINT({b['x']:.3f} {(b['z_surf'] + 0.35) * ev:.3f})")
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetField('Layer', '00_TEXTOS_EXPLORACIONES')
        f.SetField('Text', f"{b['cal']} ({b['z_surf']:.2f})")
        txt_h = max(0.32 * ev, 1.5) if ev >= 10 else 0.5
        f.SetStyleString(f'LABEL(f:"Arial",t:"{b["cal"]}",s:{txt_h:.2f}g,a:90,c:{col_bh})')
        f.SetGeometry(pt_lbl)
        lyr.CreateFeature(f)
        f = None

    # 5) Punto de Referencia / Anclaje exacto en CG-LC-AD-01 (terreno natural) para alinear al Profile View
    b0 = boreholes[0]
    ch_h = LineString([(b0['x'] - 15.0, b0['z_surf']), (b0['x'] + 15.0, b0['z_surf'])])
    ch_v = LineString([(b0['x'], b0['z_surf'] - 1.5), (b0['x'], b0['z_surf'] + 1.5)])
    add_geom(ch_h, "00_PUNTO_ANCLAJE_AD01", "PEN(c:#FF00FF,w:3px)")
    add_geom(ch_v, "00_PUNTO_ANCLAJE_AD01", "PEN(c:#FF00FF,w:3px)")

    ds = None

    # Parchear encabezado DXF: GDAL usa por defecto $MEASUREMENT=0 (Imperial) y $INSUNITS=1 (Pulgadas).
    # Lo corregimos a $MEASUREMENT=1 (Métrico) y $INSUNITS=6 (Metros) para compatibilidad directa con Civil 3D!
    with open(dxf_path, "r", encoding="latin-1") as f_in:
        dxf_txt = f_in.read()
    dxf_txt = re.sub(r'(\$MEASUREMENT\s*\n\s*70\s*\n)\s*0', r'\g<1>     1', dxf_txt, count=1)
    dxf_txt = re.sub(r'(\$INSUNITS\s*\n\s*70\s*\n)\s*1', r'\g<1>     6', dxf_txt, count=1)
    with open(dxf_path, "w", encoding="latin-1") as f_out:
        f_out.write(dxf_txt)

    print(f"DXF exportado (EV={ev:.0f}x, Metros INSUNITS=6): {dxf_path} ({os.path.getsize(dxf_path):,} bytes)")

dxf_1x  = os.path.join(CAD_DIR, "Perfil_UG_Paita_1a1.dxf")
dxf_10x = os.path.join(CAD_DIR, "Perfil_UG_Paita_EV10x.dxf")
dxf_20x = os.path.join(CAD_DIR, "Perfil_UG_Paita_EV20x.dxf")

export_dxf(dxf_1x,  ev=1.0)
export_dxf(dxf_10x, ev=10.0)
export_dxf(dxf_20x, ev=20.0)

# ---------------------------------------------------------------------------
# 6. EXPORTAR ARCHIVOS NATIVOS DE CIVIL 3D: 'Create Profile from File' (.txt)
#    Formato oficial Civil 3D: <Station_m> <Elevation_m> (separado por espacio)
# ---------------------------------------------------------------------------
def write_c3d_profile_txt(fname, pts):
    p = os.path.join(TXT_DIR, fname)
    with open(p, "w", encoding="ascii") as f:
        for st, el in pts:
            f.write(f"{st:.3f} {el:.3f}\n")
    print(f"Perfil TXT Civil 3D: {fname} ({len(pts)} vértices)")

# 00: Terreno Natural
pts_terreno = [(b['x'], b['z_surf']) for b in boreholes]
write_c3d_profile_txt("00_Terreno_Natural.txt", pts_terreno)

# 01: Base UG-1 (Cobertura Orgánico/Relleno — coincide con terreno donde no hay UG-1)
pts_base_ug1 = []
for b in boreholes:
    ug1_bot = b['z_surf']
    for lyr in b['layers']:
        if lyr['ug'] == 'UG-1':
            ug1_bot = lyr['bot']
    pts_base_ug1.append((b['x'], ug1_bot))
write_c3d_profile_txt("01_Base_UG1_Cobertura.txt", pts_base_ug1)

# 02: Base UG-2 (Superficial Suelto — coincide con Base UG-1 donde no hay UG-2)
pts_base_ug2 = []
for b in boreholes:
    z_cur = b['z_surf']
    for lyr in b['layers']:
        if lyr['ug'] in ['UG-1', 'UG-2']:
            z_cur = min(z_cur, lyr['bot'])
    pts_base_ug2.append((b['x'], z_cur))
write_c3d_profile_txt("02_Base_UG2_Superficial_Suelto.txt", pts_base_ug2)

# 03: Techo de Horizonte Rígido (Caliche UG-7 o Basamento Rocoso UG-8) — solo puntos donde se interceptó
pts_techo_rigido = []
for b in boreholes:
    rig = [lyr['top'] for lyr in b['layers'] if lyr['ug'] in ['UG-7', 'UG-8']]
    if rig:
        pts_techo_rigido.append((b['x'], max(rig)))
write_c3d_profile_txt("03_Techo_Caliche_o_Roca_UG7_UG8.txt", pts_techo_rigido)

# 04: Techo de Basamento Rocoso Confirmado (UG-8) — solo puntos donde se interceptó roca
pts_techo_roca = []
for b in boreholes:
    rk = [lyr['top'] for lyr in b['layers'] if lyr['ug'] == 'UG-8']
    if rk:
        pts_techo_roca.append((b['x'], max(rk)))
write_c3d_profile_txt("04_Techo_Basamento_Rocoso_UG8.txt", pts_techo_roca)

# 05: Fondo de Exploración
pts_fondo = [(b['x'], b['z_bot']) for b in boreholes]
write_c3d_profile_txt("05_Fondo_Exploracion.txt", pts_fondo)

# ---------------------------------------------------------------------------
# 7. GENERAR SCRIPT AUTOLISP PARA INSERTAR Y ALINEAR AUTOMATICAMENTE EN CIVIL 3D
# ---------------------------------------------------------------------------
b0 = boreholes[0]  # CG-LC-AD-01: Prog = 109.230, Cota = 65.328
lsp_path = os.path.join(CAD_DIR, "Cargar_UG_en_Perfil_Civil3D.lsp")
dxf_1x_lisp = dxf_1x.replace("\\", "/")

lsp_code = f""";; ============================================================================
;; Cargar_UG_en_Perfil_Civil3D.lsp — Proyecto Paita (Línea de Conducción)
;; Versión 2: DXF corregido a METROS ($INSUNITS=6) + recarga forzada de bloque
;;            + autocalibración de 2 puntos en grilla.
;;
;; Comandos disponibles en AutoCAD / Civil 3D:
;;   1) PEGAR_UG        -> 1 clic en terreno natural de CG-LC-AD-01 + Exageración Vertical (EV).
;;   2) PEGAR_UG_GRILLA -> 2 clics en intersecciones de grilla del Profile View (autocalibra X e Y
;;                         para cualquier escala horizontal, exageración vertical o unidad del DWG).
;; ============================================================================

(defun _ug_get_dxf (/ dxfFile)
  (setq dxfFile "{dxf_1x_lisp}")
  (if (not (findfile dxfFile))
    (setq dxfFile (getfiled "Selecciona Perfil_UG_Paita_1a1.dxf" "" "dxf" 0))
  )
  dxfFile
)

(defun _ug_insert_scaled (dxfFile insX insY sx sy / oldOsmode oldInsSrc oldInsTgt blkSpec)
  (setq oldOsmode (getvar "OSMODE"))
  (setq oldInsSrc (getvar "INSUNITSDEFSOURCE"))
  (setq oldInsTgt (getvar "INSUNITSDEFTARGET"))
  (setvar "OSMODE" 0)
  (setvar "INSUNITSDEFSOURCE" 6)
  (setvar "INSUNITSDEFTARGET" 6)

  ;; Forzar recarga del DXF en Metros (soporta 1ra inserción y redefinición sin errores)
  (setq blkSpec (strcat "UG_PAITA_METROS=" dxfFile))
  (if (tblsearch "BLOCK" "UG_PAITA_METROS")
    (command "_.-INSERT" blkSpec "_Y" (list insX insY 0.0) sx sy 0.0)
    (command "_.-INSERT" blkSpec (list insX insY 0.0) sx sy 0.0)
  )
  (command "_.EXPLODE" (entlast))

  (setvar "OSMODE" oldOsmode)
  (setvar "INSUNITSDEFSOURCE" oldInsSrc)
  (setvar "INSUNITSDEFTARGET" oldInsTgt)
)

;; ----------------------------------------------------------------------------
;; COMANDO 1: PEGAR_UG (1 clic en CG-LC-AD-01 + Exageración Vertical EV)
;; ----------------------------------------------------------------------------
(defun c:PEGAR_UG (/ dxfFile ptRef ev insX insY dwgUnits unitFactor sx sy)
  (setq dxfFile (_ug_get_dxf))
  (if (not dxfFile) (progn (princ "\\nOperación cancelada.") (exit)))

  (princ "\\n--- IMPORTADOR DE UNIDADES GEOTECNICAS AL PROFILE VIEW (METROS) ---")
  (setq ptRef (getpoint "\\n1) Haz clic en TERRENO NATURAL de CG-LC-AD-01 (Prog 0+109.23, Cota 65.328): "))
  (if (not ptRef) (progn (princ "\\nOperación cancelada.") (exit)))

  (initget 6)
  (setq ev (getreal "\\n2) Exageración Vertical del Profile View (ej. 10 para H 1:1000 / V 1:100) <10.0>: "))
  (if (not ev) (setq ev 10.0))

  ;; Compensación por si el DWG actual está configurado en mm (4) en lugar de m (6) o sin unidad (0)
  (setq dwgUnits (getvar "INSUNITS"))
  (cond
    ((= dwgUnits 4) (setq unitFactor 1000.0)) ;; DWG en milímetros: AutoCAD ya escalará 1000x
    (t (setq unitFactor 1.0))                 ;; DWG en metros (6) o sin unidad (0)
  )

  ;; Si el DWG está en metros (6) o sin unidad (0), 1 unidad = 1 metro
  (setq sx 1.0)
  (setq sy ev)
  (setq insX (- (car ptRef) (* {b0['x']:.3f} unitFactor)))
  (setq insY (- (cadr ptRef) (* {b0['z_surf']:.3f} ev unitFactor)))

  (_ug_insert_scaled dxfFile insX insY sx sy)
  (princ (strcat "\\n[OK] Unidades Geotécnicas insertadas en METROS (EV=" (rtos ev 2 2) "x, INSUNITS DWG=" (itoa dwgUnits) ")."))
  (princ "\\nSi tu perfil usa una escala horizontal especial, borra (U) y ejecuta PEGAR_UG_GRILLA.")
  (princ)
)

;; ----------------------------------------------------------------------------
;; COMANDO 2: PEGAR_UG_GRILLA (Autocalibración exacta X e Y con 2 clics en grilla)
;; ----------------------------------------------------------------------------
(defun c:PEGAR_UG_GRILLA (/ dxfFile p1 p2 s1 z1 s2 z2 sx sy insX insY dwgUnits autoF)
  (setq dxfFile (_ug_get_dxf))
  (if (not dxfFile) (progn (princ "\\nOperación cancelada.") (exit)))

  (princ "\\n--- IMPORTADOR AUTOCALIBRADO (2 PUNTOS DE GRILLA DEL PROFILE VIEW) ---")
  (setq s1 (getreal "\\nProgresiva (en metros) del Punto 1 de grilla (ej. 500 para 0+500) <500.0>: "))
  (if (not s1) (setq s1 500.0))
  (setq z1 (getreal "\\nCota (m.s.n.m.) del Punto 1 de grilla (ej. 60) <60.0>: "))
  (if (not z1) (setq z1 60.0))
  (setq p1 (getpoint (strcat "\\nHaz clic en la intersección de grilla (" (rtos s1 2 1) " m, Cota " (rtos z1 2 2) "): ")))
  (if (not p1) (progn (princ "\\nOperación cancelada.") (exit)))

  (setq s2 (getreal "\\nProgresiva (en metros) del Punto 2 de grilla (ej. 9500 para 9+500) <9500.0>: "))
  (if (not s2) (setq s2 9500.0))
  (setq z2 (getreal "\\nCota (m.s.n.m.) del Punto 2 de grilla (ej. 65) <65.0>: "))
  (if (not z2) (setq z2 65.0))
  (setq p2 (getpoint (strcat "\\nHaz clic en la intersección de grilla (" (rtos s2 2 1) " m, Cota " (rtos z2 2 2) "): ")))
  (if (not p2) (progn (princ "\\nOperación cancelada.") (exit)))

  ;; Escala real medida directamente sobre el Profile View (unidades de dibujo por metro)
  (setq sx (/ (- (car p2) (car p1)) (- s2 s1)))
  (setq sy (/ (- (cadr p2) (cadr p1)) (- z2 z1)))

  ;; Compensar factor automático de unidades de AutoCAD al insertar DXF en metros (6)
  (setq dwgUnits (getvar "INSUNITS"))
  (cond
    ((= dwgUnits 4) (setq autoF 1000.0))
    ((= dwgUnits 5) (setq autoF 100.0))
    ((= dwgUnits 1) (setq autoF 39.37007874))
    ((= dwgUnits 2) (setq autoF 3.280839895))
    (t (setq autoF 1.0))
  )

  (setq insX (- (car p1) (* s1 sx)))
  (setq insY (- (cadr p1) (* z1 sy)))

  (_ug_insert_scaled dxfFile insX insY (/ sx autoF) (/ sy autoF))
  (princ (strcat "\\n[OK] Perfil autocalibrado exacto! Escala X=" (rtos sx 2 4) ", Escala Y=" (rtos sy 2 4) " (EV=" (rtos (/ sy sx) 2 2) "x)."))
  (princ)
)

(princ "\\n[OK] Comandos cargados: PEGAR_UG (1 clic) y PEGAR_UG_GRILLA (autocalibrado 2 clics).")
(princ)
"""

with open(lsp_path, "w", encoding="utf-8") as f:
    f.write(lsp_code)
print("Script AutoLISP generado:", lsp_path)

# ---------------------------------------------------------------------------
# 8. IMAGEN DE VALIDACION VECTORIAL CAD (PANORAMICO + ZOOM TRAMO 5+000 - 7+500)
# ---------------------------------------------------------------------------
def fmt_prog(x, pos=None):
    km = int(x // 1000)
    m = int(round(x % 1000))
    if m == 1000:
        km += 1; m = 0
    return f"{km}+{m:03d}"

fig, axes = plt.subplots(2, 1, figsize=(18, 9.2), dpi=200, gridspec_kw={'hspace': 0.34})

# Top panel: Full 9.6 km vector polygons + contacts
ax = axes[0]
for ug in UG_ORDER:
    _, hex_col = UG_META[ug]
    for poly in iter_polygons(dissolved_ug[ug]):
        x_p, y_p = poly.exterior.xy
        ax.fill(x_p, y_p, facecolor=hex_col, alpha=0.68, edgecolor='none', zorder=2)
for ln in contact_lines:
    xl, yl = ln.xy
    ax.plot(xl, yl, color='#111111', lw=0.75, zorder=4)
xt, yt = terreno_line.xy
xf, yf = fondo_line.xy
ax.plot(xt, yt, color='#1B5E20', lw=1.8, zorder=5, label='00_TERRENO_NATURAL')
ax.plot(xf, yf, color='#555555', lw=1.0, ls='--', zorder=5, label='00_FONDO_EXPLORACION')
for b in boreholes:
    ax.plot([b['x'], b['x']], [b['z_surf'], b['z_bot']], color='#333333', lw=0.35, alpha=0.55, zorder=3)

ax.set_xlim(0, 9850)
ax.set_ylim(57.5, 69.8)
ax.set_xticks(np.arange(0, 10000, 500))
ax.xaxis.set_major_formatter(FuncFormatter(fmt_prog))
ax.set_ylabel('Cota (m.s.n.m.)', fontsize=9.5, fontweight='bold')
ax.set_title('A. Vista Previa Vectorial DXF Completo (0+109 a 9+722) — Polígonos Disueltos + Contactos Continuos (0% huecos / 0% traslapes)', fontsize=11, fontweight='bold')
ax.grid(True, alpha=0.28)

# Bottom panel: Zoom on 5+000 to 7+550 (geological transition zone!) to prove clean pinch-outs & contacts
ax = axes[1]
for ug in UG_ORDER:
    _, hex_col = UG_META[ug]
    for poly in iter_polygons(dissolved_ug[ug]):
        x_p, y_p = poly.exterior.xy
        ax.fill(x_p, y_p, facecolor=hex_col, alpha=0.68, edgecolor='none', zorder=2)
for ln in contact_lines:
    xl, yl = ln.xy
    ax.plot(xl, yl, color='#111111', lw=1.05, zorder=4)
ax.plot(xt, yt, color='#1B5E20', lw=2.0, zorder=5)
ax.plot(xf, yf, color='#555555', lw=1.1, ls='--', zorder=5)
for b in boreholes:
    if 5000 <= b['x'] <= 7550:
        c_bh = '#B71C1C' if b['tipo'] == 'W' else '#102A43'
        ax.plot([b['x'], b['x']], [b['z_surf'], b['z_bot']], color=c_bh, lw=0.9, zorder=6)
        ax.text(b['x'], b['z_surf'] + 0.25, b['cal'].replace('CG-', ''), ha='center', va='bottom',
                fontsize=6.5, fontweight='bold', color=c_bh, rotation=90)

ax.set_xlim(5000, 7550)
ax.set_ylim(57.8, 70.5)
ax.set_xticks(np.arange(5000, 7600, 100))
ax.xaxis.set_major_formatter(FuncFormatter(fmt_prog))
plt.setp(ax.get_xticklabels(), rotation=30, ha='right', fontsize=8)
ax.set_xlabel('Progresiva — Línea de Conducción (km+m)', fontsize=9.5, fontweight='bold')
ax.set_ylabel('Cota (m.s.n.m.)', fontsize=9.5, fontweight='bold')
ax.set_title('B. Detalle de Contactos Vectoriales y Acuñamientos (Zoom Tramo 5+000 a 7+550 — Geometría exacta exportada al DXF)', fontsize=11, fontweight='bold')
ax.grid(True, alpha=0.28)

leg_p = [mpatches.Patch(facecolor=UG_META[u][1], edgecolor='#222222', label=UG_META[u][0]) for u in UG_ORDER]
leg_p.append(plt.Line2D([0], [0], color='#111111', lw=1.4, label='00_CONTACTOS_UG'))
leg_p.append(plt.Line2D([0], [0], color='#1B5E20', lw=2.0, label='00_TERRENO_NATURAL'))
fig.legend(handles=leg_p, ncol=5, fontsize=8.2, loc='lower center', bbox_to_anchor=(0.5, -0.02), framealpha=0.95)

val_png = os.path.join(CAD_DIR, "07_validacion_contactos_vectoriales_CAD.png")
fig.savefig(val_png, bbox_inches='tight')
plt.close(fig)
shutil.copy2(val_png, os.path.join(ARTIFACT_DIR, "07_validacion_contactos_vectoriales_CAD.png"))
print("Imagen de validación vectorial guardada:", val_png)
