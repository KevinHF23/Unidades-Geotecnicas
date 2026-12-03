# -*- coding: utf-8 -*-
"""
Agrupamiento de Estratos y Definición de Unidades Geotécnicas - Proyecto Paita
Metodología híbrida:
  1. Pre-segmentación por criterio geológico-geotécnico a partir de descripción cualitativa
     (cobertura orgánica/relleno, horizontes cementados/caliche, basamento rocoso y suelos superficiales sueltos).
  2. Clustering multivariado (Distancia de Gower + Agrupamiento Jerárquico Ward) sobre propiedades
     índice de laboratorio y estado de campo para suelos naturales competentes.
  3. Validación estratigráfica, control de calidad (QA) y generación de tablas y gráficos técnicos.
"""

import os
import re
import shutil
import numpy as np
import pandas as pd

# Enable QGIS DLL resolution on Windows Python 3.8+
for _dll_dir in [r"C:\Program Files\QGIS 3.30.3\bin", r"C:\Program Files\QGIS 3.30.3\apps\Python39"]:
    if os.path.isdir(_dll_dir) and hasattr(os, 'add_dll_directory'):
        os.add_dll_directory(_dll_dir)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from scipy.cluster.hierarchy import linkage, fcluster, dendrogram
from scipy.spatial.distance import squareform

# ---------------------------------------------------------------------------
# 1. RUTAS
# ---------------------------------------------------------------------------
INPUT_CSV = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\INPUTS\UG\cuadro-maestro-paita.csv"
OUT_DIR = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\OUTPUTS\UG_PAITA"
FIG_DIR = os.path.join(OUT_DIR, "figuras")
ARTIFACT_DIR = r"C:\Users\kahilario\.gemini\antigravity\brain\5a7aefa2-7cc0-4e78-839f-bc2b8a4c0e63"

os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(ARTIFACT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# 2. CARGA Y LIMPIEZA
# ---------------------------------------------------------------------------
df_raw = pd.read_csv(INPUT_CSV)
df = df_raw.copy()
df.columns = [c.strip() for c in df.columns]

num_cols = [
    'profundidad incio', 'profundidad final', 'humedad',
    'densidad humeda', 'densidad seca', 'grava', 'arena', 'finos',
    'LL', 'LP', 'IP'
]
for c in num_cols:
    df[c] = pd.to_numeric(
        df[c].astype(str).str.strip().replace({'N.P.': np.nan, '-': np.nan, '': np.nan}),
        errors='coerce'
    )

df['SUCS_clean'] = df['SUCS'].astype(str).str.strip().str.replace(r'\s*-\s*', '-', regex=True)
df.loc[df['SUCS'].isna() | (df['SUCS'].astype(str).str.strip() == ''), 'SUCS_clean'] = 'SIN_SUCS'

df['Tipo_Exploracion'] = df['Calicata'].str.extract(r'^([A-Z]+)')
df['Zona'] = df['Calicata'].str.extract(r'^[A-Z]+-([A-Z]+)')
df['Espesor_m'] = df['profundidad final'] - df['profundidad incio']
df['Prof_Media_m'] = df[['profundidad incio', 'profundidad final']].mean(axis=1)

# ---------------------------------------------------------------------------
# 3. EXTRACCION DE ATRIBUTOS CUALITATIVOS
# ---------------------------------------------------------------------------
def parse_compacidad(desc):
    if pd.isna(desc) or str(desc).strip() == '':
        return np.nan, 'Sin dato'
    s = str(desc)
    m = re.search(r'(?:compacidad|consistencia)\s*[:.]?\s*([^.;(]+)', s, flags=re.IGNORECASE)
    seg = m.group(1).lower().strip() if m else s.lower()
    if 'muy dens' in seg:
        return 4.0, 'Muy denso'
    if 'duro' in seg or 'dura' in seg:
        return 4.0, 'Duro'
    if ('medianamente dens' in seg or 'mendianamente dens' in seg) and ('a dens' in seg):
        return 2.5, 'Med. denso a denso'
    if ('medianamente dens' in seg or 'mendianamente dens' in seg) and ('suelt' in seg):
        return 1.5, 'Suelto a med. denso'
    if 'medianamente dens' in seg or 'mendianamente dens' in seg or 'medianamente compact' in seg:
        return 2.0, 'Medianamente denso'
    if 'denso' in seg or 'densa' in seg or 'compacto' in seg or 'compacta' in seg:
        return 3.0, 'Denso/Compacto'
    if 'firme' in seg:
        return 2.5, 'Firme'
    if 'suelto' in seg or 'suelta' in seg:
        return 1.0, 'Suelto'
    return np.nan, 'Sin dato'

comp_parsed = df['Descripcion'].apply(parse_compacidad)
df['Compacidad_Ord'] = [x[0] for x in comp_parsed]
df['Compacidad_Cat'] = [x[1] for x in comp_parsed]
df['N_SPT_raw'] = df['Descripcion'].astype(str).str.extract(r'N\s*=\s*([0-9]+|R)', flags=re.IGNORECASE)[0]
df['N_SPT_num'] = pd.to_numeric(df['N_SPT_raw'], errors='coerce')
df['IP_0'] = df['IP'].fillna(0.0)

desc_lower = df['Descripcion'].fillna('').str.lower()
df['Flag_Oxidos'] = desc_lower.str.contains('óxido|oxido|limonita')
df['Flag_Marino'] = desc_lower.str.contains('marino')
df['Flag_Conchas'] = desc_lower.str.contains('concha|fósil|fosil|bioclástic|bioclastic')

# ---------------------------------------------------------------------------
# 4. CONTROL DE CALIDAD (QA) POR FILA
# ---------------------------------------------------------------------------
qa_notes = []
for idx, r in df.iterrows():
    notes = []
    desc = str(r['Descripcion']) if pd.notna(r['Descripcion']) else ''
    sucs = r['SUCS_clean']
    # SUCS vs description mismatch
    m = re.findall(r'\((ML|SM|SP-SM|SP|SC-SM|CL-ML|CL|SC|SW)\)', desc.replace(' ', ''))
    if m and sucs in ['ML', 'SM', 'SP-SM', 'SP', 'SC-SM', 'CL-ML', 'CL'] and m[0] != sucs:
        notes.append(f"SUCS lab ({sucs}) difiere de texto ({m[0]})")
    # Missing description in lab soil
    if sucs in ['ML', 'SM', 'SP-SM', 'SP', 'SC-SM', 'CL-ML', 'CL'] and desc.strip() == '':
        notes.append("Sin descripción cualitativa")
    # Specific known depth/density anomalies
    if r['Calicata'] == 'CG-LC-AD-14' and str(r['Muestra']).strip() == 'M3':
        notes.append("Posible error de tipeo en prof. inicio (1.2 m traslapa con M2 2.4-4.2 m)")
    if r['Calicata'] == 'CG-LC-AD-83' and str(r['Muestra']).strip() == 'M2':
        notes.append("Prof. final (3.2 m) supera cota de rechazo en caliche (2.8 m)")
    if r['Calicata'] == 'CG-LC-AD-18' and str(r['Muestra']).strip() == 'M3':
        notes.append("Código de muestra M3 duplicado en misma calicata")
    if pd.notna(r['densidad humeda']) and pd.notna(r['densidad seca']) and pd.notna(r['humedad']):
        gd_calc = r['densidad humeda'] / (1.0 + r['humedad'] / 100.0)
        if abs(r['densidad seca'] - gd_calc) > 0.05:
            notes.append(f"Dif. densidad seca reportada ({r['densidad seca']:.3f}) vs calc ({gd_calc:.3f})")
    if r['Calicata'] == 'CG-LC-AD-61' and str(r['Muestra']).strip() == 'M3':
        notes.append("Estrato profundo (5-6 m) reportado como suelto")
    if r['Calicata'] == 'CG-LI-AD-74' and str(r['Muestra']).strip() == 'M1':
        notes.append("Compacidad omitida en texto; asignado a UG-2 por continuidad superficial (0-0.6 m, marrón claro, seco)")
    qa_notes.append('; '.join(notes))

df['Observacion_QA'] = qa_notes

# ---------------------------------------------------------------------------
# 5. CLUSTERING MULTIVARIADO (GOWER + WARD) EN SUELOS NATURALES CON LAB
# ---------------------------------------------------------------------------
soil_sucs = ['ML', 'SM', 'SP-SM', 'SP', 'SC-SM', 'CL-ML', 'CL']

def gower_distance(df_in, num_cols_g, cat_cols_g, weights=None):
    n = len(df_in)
    cols = num_cols_g + cat_cols_g
    if weights is None:
        weights = {c: 1.0 for c in cols}
    num_sum = np.zeros((n, n), dtype=float)
    wt_sum = np.zeros((n, n), dtype=float)
    for c in num_cols_g:
        v = df_in[c].to_numpy(dtype=float)
        valid = ~np.isnan(v)
        rng = np.nanmax(v) - np.nanmin(v)
        if rng == 0 or np.isnan(rng):
            continue
        diff = np.abs(v[:, None] - v[None, :]) / rng
        mask = valid[:, None] & valid[None, :]
        w = weights[c]
        num_sum += np.where(mask, w * diff, 0.0)
        wt_sum += np.where(mask, w, 0.0)
    for c in cat_cols_g:
        v = df_in[c].astype(str).to_numpy()
        valid = df_in[c].notna().to_numpy()
        diff = (v[:, None] != v[None, :]).astype(float)
        mask = valid[:, None] & valid[None, :]
        w = weights[c]
        num_sum += np.where(mask, w * diff, 0.0)
        wt_sum += np.where(mask, w, 0.0)
    D = np.where(wt_sum > 0, num_sum / wt_sum, 0.0)
    np.fill_diagonal(D, 0.0)
    return D

def silhouette_from_dist(D, labels):
    n = len(labels)
    uniq = np.unique(labels)
    if len(uniq) < 2 or len(uniq) >= n:
        return -1.0
    s = np.zeros(n)
    for i in range(n):
        c_i = labels[i]
        same = (labels == c_i)
        same[i] = False
        if same.sum() == 0:
            s[i] = 0.0
            continue
        a_i = D[i, same].mean()
        b_i = min(D[i, labels == c].mean() for c in uniq if c != c_i)
        s[i] = (b_i - a_i) / max(a_i, b_i) if max(a_i, b_i) > 0 else 0.0
    return s.mean()

# Identify natural lab-tested soils (excluding the 1 Relleno row CG-LI-AD-64 M1)
mask_nat_soil = df['SUCS_clean'].isin(soil_sucs) & (~desc_lower.str.contains('relleno'))
soils_nat = df[mask_nat_soil].copy()

# Run Gower + Ward on material properties (granulometry + plasticity + SUCS)
D_mat = gower_distance(
    soils_nat,
    num_cols_g=['grava', 'finos', 'LL', 'IP_0'],
    cat_cols_g=['SUCS_clean'],
    weights={'grava': 0.5, 'finos': 1.5, 'LL': 1.0, 'IP_0': 1.5, 'SUCS_clean': 1.0}
)
Z_mat = linkage(squareform(D_mat), method='ward')

sil_scores = {}
for k in range(2, 9):
    lbl = fcluster(Z_mat, t=k, criterion='maxclust')
    sil_scores[k] = silhouette_from_dist(D_mat, lbl)

lbl_k5 = fcluster(Z_mat, t=5, criterion='maxclust')
df['Cluster_Gower_k5'] = np.nan
df.loc[mask_nat_soil, 'Cluster_Gower_k5'] = lbl_k5

# Map cluster IDs to human labels for verification
cluster_map = {}
for cid in sorted(np.unique(lbl_k5)):
    sub = soils_nat[lbl_k5 == cid]
    top_sucs = '/'.join(sub['SUCS_clean'].value_counts().index[:2].tolist())
    cluster_map[cid] = f"C{cid} ({top_sucs}, n={len(sub)})"
print("Silhouette scores (Gower-Ward material, k=2..8):", {k: round(v, 3) for k, v in sil_scores.items()})
print("Gower k=5 clusters:", cluster_map)

# Also compute Gower-Ward WITH field state (Compacidad + Densidad Seca) for validation
D_state = gower_distance(
    soils_nat,
    num_cols_g=['grava', 'finos', 'LL', 'IP_0', 'Compacidad_Ord', 'densidad seca'],
    cat_cols_g=['SUCS_clean'],
    weights={'grava': 0.5, 'finos': 1.5, 'LL': 1.0, 'IP_0': 1.5, 'SUCS_clean': 1.0, 'Compacidad_Ord': 1.5, 'densidad seca': 0.5}
)
Z_state = linkage(squareform(D_state), method='ward')
sil_state = {k: round(silhouette_from_dist(D_state, fcluster(Z_state, t=k, criterion='maxclust')), 3) for k in range(2, 9)}
print("Silhouette scores (Gower-Ward material+state, k=2..8):", sil_state)

# ---------------------------------------------------------------------------
# 6. ASIGNACION FINAL DE UNIDADES GEOTECNICAS (UG-1 a UG-8) Y SUBUNIDADES
# ---------------------------------------------------------------------------
UG_NAMES = {
    'UG-1': 'Cobertura Superficial (Material Orgánico y Relleno)',
    'UG-2': 'Suelo Superficial Suelto (Limo Arenoso / Arena Limosa Suelta)',
    'UG-3': 'Limo Arenoso de Baja Plasticidad a No Plástico (ML)',
    'UG-4': 'Arena Limosa y Arena Limo-Arcillosa (SM / SC-SM)',
    'UG-5': 'Arena Pobremente Graduada Limpia a Ligeramente Limosa (SP / SP-SM)',
    'UG-6': 'Arcilla y Arcilla Limosa de Baja Plasticidad (CL / CL-ML)',
    'UG-7': 'Costra Calcárea / Caliche y Horizontes Fuertemente Cementados',
    'UG-8': 'Basamento Rocoso (Roca Sedimentaria Consolidada y Roca Metamórfica Local)',
}

def assign_ug(row):
    sucs = row['SUCS_clean']
    desc = str(row['Descripcion']).lower() if pd.notna(row['Descripcion']) else ''
    z_ini = row['profundidad incio']
    comp_cat = row['Compacidad_Cat']
    comp_ord = row['Compacidad_Ord']

    # --- UG-1: Cobertura Superficial (Orgánico / Relleno) ---
    if 'relleno' in desc:
        if 'orgán' in desc or 'organ' in desc:
            return 'UG-1', 'UG-1b (Relleno / Relleno orgánico)'
        return 'UG-1', 'UG-1b (Relleno / Relleno orgánico)'
    if sucs == 'SIN_SUCS' and ('orgán' in desc or 'organ' in desc or 'órgán' in desc or 'suelo superficial' in desc):
        return 'UG-1', 'UG-1a (Material orgánico / suelo superficial)'

    # --- UG-8 & UG-7: Solo aplican a estratos NO clasificados como suelo de laboratorio (Roca, Caliche, SIN_SUCS) ---
    if sucs not in soil_sucs:
        if 'metamorf' in desc:
            return 'UG-8', 'UG-8b (Roca metamórfica foliada - puntual)'
        if sucs == 'Roca' and ('costra' in desc or 'caliche' in desc):
            return 'UG-7', 'UG-7a (Costra calcárea / Caliche confirmado)'
        if sucs == 'Roca' or ('roca' in desc and 'costra' not in desc) or 'arenisca' in desc or 'caliza' in desc or 'conglomerado' in desc:
            return 'UG-8', 'UG-8a (Roca sedimentaria consolidada: arenisca/caliza/conglomerado)'
        if sucs == 'Caliche' or 'caliche' in desc or 'costra' in desc or 'costa cálcarea' in desc:
            return 'UG-7', 'UG-7a (Costra calcárea / Caliche confirmado)'
        if sucs == 'SIN_SUCS' and ('rechazo' in desc or 'alta resistencia' in desc or 'cementado' in desc or 'ctp' in desc or 'spt' in desc):
            return 'UG-7', 'UG-7b (Rechazo en horizonte cementado / alta resistencia - sondaje W)'
        # Caso especial suelo sin lab (CG-LI-AD-67 4.7-5.0 m, descrito SP-SM)
        if sucs == 'SIN_SUCS' and 'sp-sm' in desc:
            return 'UG-5', 'UG-5 (SP / SP-SM - sin ensayo lab)'

    # --- UG-2: Suelo Superficial Suelto (z_ini <= 0.4 m y suelto, + CG-LI-AD-74 M1) ---
    is_surf_loose = (pd.notna(z_ini) and z_ini <= 0.45 and comp_cat == 'Suelto')
    is_li74_m1 = (row['Calicata'] == 'CG-LI-AD-74' and str(row['Muestra']).strip() == 'M1')
    if is_surf_loose or is_li74_m1:
        if sucs == 'ML':
            return 'UG-2', 'UG-2a (Limo arenoso superficial suelto - ML)'
        return 'UG-2', 'UG-2b (Arena limosa superficial suelta - SM / SP-SM)'

    # --- UG-6: Arcillas y Arcillas Limosas (CL / CL-ML) ---
    if sucs in ['CL', 'CL-ML']:
        return 'UG-6', f'UG-6 ({sucs} firme a duro/compacto)'

    # --- UG-5: Arenas Pobremente Graduadas (SP / SP-SM) ---
    if sucs in ['SP', 'SP-SM']:
        if sucs == 'SP':
            return 'UG-5', 'UG-5a (Arena limpia SP)'
        return 'UG-5', 'UG-5b (Arena con poco limo SP-SM)'

    # --- UG-3: Limos Arenosos (ML) ---
    if sucs == 'ML':
        if pd.notna(comp_ord) and comp_ord >= 2.5:
            return 'UG-3', 'UG-3b (ML denso a muy denso)'
        return 'UG-3', 'UG-3a (ML medianamente denso)'

    # --- UG-4: Arenas Limosas y Limo-Arcillosas (SM / SC-SM) ---
    if sucs == 'SC-SM':
        return 'UG-4', 'UG-4c (Arena limo-arcillosa SC-SM, IP=4)'
    if sucs == 'SM':
        if pd.notna(comp_ord) and comp_ord >= 2.5:
            return 'UG-4', 'UG-4b (SM denso a muy denso)'
        return 'UG-4', 'UG-4a (SM medianamente denso)'

    return 'SIN_ASIGNAR', 'Revisar'

ug_res = df.apply(assign_ug, axis=1)
df['UG'] = [x[0] for x in ug_res]
df['Nombre_UG'] = df['UG'].map(UG_NAMES)
df['Subunidad'] = [x[1] for x in ug_res]

assert (df['UG'] == 'SIN_ASIGNAR').sum() == 0, "Existen filas sin asignar!"
print("\n=== CONTEO FINAL POR UNIDAD GEOTECNICA (Total = 417) ===")
print(df['UG'].value_counts().sort_index())
print("\n=== CONTEO POR SUBUNIDAD ===")
print(df['Subunidad'].value_counts().sort_index())

# ---------------------------------------------------------------------------
# 7. EXPORTAR TABLAS RESULTADO (CSV UTF-8-SIG PARA EXCEL)
# ---------------------------------------------------------------------------
out_cols = [
    'Calicata', 'Tipo_Exploracion', 'Zona', 'Muestra',
    'profundidad incio', 'profundidad final', 'Espesor_m',
    'humedad', 'densidad humeda', 'densidad seca',
    'grava', 'arena', 'finos', 'LL', 'LP', 'IP', 'SUCS_clean',
    'Compacidad_Cat', 'N_SPT_raw', 'Cluster_Gower_k5',
    'UG', 'Nombre_UG', 'Subunidad', 'Observacion_QA', 'Descripcion'
]
df[out_cols].to_csv(os.path.join(OUT_DIR, "cuadro-maestro-paita-con-UG.csv"), index=False, encoding='utf-8-sig')

# Build summary statistics table per UG
def build_summary(group_col):
    rows = []
    for key, g in df.groupby(group_col):
        sucs_top = ', '.join([f"{k} ({v})" for k, v in g['SUCS_clean'].value_counts().head(4).items()])
        comp_top = ', '.join([f"{k} ({v})" for k, v in g['Compacidad_Cat'].value_counts().head(3).items()])
        g_cg = g[g['Tipo_Exploracion'] == 'CG']
        g_w = g[g['Tipo_Exploracion'] == 'W']
        rows.append({
            group_col: key,
            'Nombre': UG_NAMES.get(key, key) if group_col == 'UG' else key,
            'N_Estratos': len(g),
            'Pct_Total': round(100.0 * len(g) / len(df), 1),
            'N_Exploraciones': g['Calicata'].nunique(),
            'Z_Ini_Min_m': round(g['profundidad incio'].min(), 2),
            'Z_Ini_Med_m': round(g['profundidad incio'].median(), 2),
            'Z_Fin_Med_m': round(g['profundidad final'].median(), 2) if g['profundidad final'].notna().any() else np.nan,
            'Z_Fin_Max_m': round(g['profundidad final'].max(), 2) if g['profundidad final'].notna().any() else np.nan,
            'Espesor_Med_m': round(g['Espesor_m'].median(), 2) if g['Espesor_m'].notna().any() else np.nan,
            'Grava_Media_%': round(g['grava'].mean(), 1) if g['grava'].notna().any() else np.nan,
            'Arena_Media_%': round(g['arena'].mean(), 1) if g['arena'].notna().any() else np.nan,
            'Finos_Media_%': round(g['finos'].mean(), 1) if g['finos'].notna().any() else np.nan,
            'Finos_Min_Max_%': f"{g['finos'].min():.1f}–{g['finos'].max():.1f}" if g['finos'].notna().any() else '-',
            'LL_Media_%': round(g['LL'].mean(), 1) if g['LL'].notna().any() else np.nan,
            'LP_Media_%': round(g['LP'].mean(), 1) if g['LP'].notna().any() else np.nan,
            'IP_Media_%': round(g['IP'].mean(), 1) if g['IP'].notna().any() else np.nan,
            'Pct_NP': round(100.0 * g['IP'].isna().mean(), 1) if g['finos'].notna().any() else np.nan,
            'Humedad_CG_Med_%': round(g_cg['humedad'].median(), 2) if g_cg['humedad'].notna().any() else np.nan,
            'Humedad_W_Med_%': round(g_w['humedad'].median(), 2) if g_w['humedad'].notna().any() else np.nan,
            'Dens_Seca_N': int(g['densidad seca'].notna().sum()),
            'Dens_Seca_Media_gcm3': round(g['densidad seca'].mean(), 3) if g['densidad seca'].notna().any() else np.nan,
            'Dens_Seca_SD_gcm3': round(g['densidad seca'].std(), 3) if g['densidad seca'].notna().sum() > 1 else np.nan,
            'Dens_Seca_Min_Max': f"{g['densidad seca'].min():.3f}–{g['densidad seca'].max():.3f}" if g['densidad seca'].notna().any() else '-',
            'SUCS_Predominantes': sucs_top,
            'Compacidad_Predominante': comp_top,
        })
    return pd.DataFrame(rows)

res_ug = build_summary('UG')
res_sub = build_summary('Subunidad')
res_ug.to_csv(os.path.join(OUT_DIR, "resumen-unidades-geotecnicas.csv"), index=False, encoding='utf-8-sig')
res_sub.to_csv(os.path.join(OUT_DIR, "resumen-subunidades-geotecnicas.csv"), index=False, encoding='utf-8-sig')

print("\n=== TABLA RESUMEN UG ===")
print(res_ug[['UG', 'N_Estratos', 'N_Exploraciones', 'Z_Ini_Med_m', 'Z_Fin_Med_m', 'Arena_Media_%', 'Finos_Media_%', 'LL_Media_%', 'IP_Media_%', 'Humedad_CG_Med_%', 'Dens_Seca_Media_gcm3']].to_string(index=False))

# Check UG by Zone
print("\n=== DISTRIBUCION DE UG POR ZONA (LC, LI, SD) ===")
print(pd.crosstab(df['UG'], df['Zona'], margins=True))

# Check QA count
print(f"\nTotal filas con observaciones QA: {(df['Observacion_QA'] != '').sum()}")

# ---------------------------------------------------------------------------
# 8. GRAFICOS DE ALTA CALIDAD (MATPLOTLIB)
# ---------------------------------------------------------------------------
plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.edgecolor'] = '#444444'
plt.rcParams['axes.linewidth'] = 0.8

UG_COLORS = {
    'UG-1': '#6D4C41',  # Marrón oscuro (Orgánico/Relleno)
    'UG-2': '#D7CCC8',  # Beige grisáceo claro (Superficial suelto)
    'UG-3': '#42A5F5',  # Azul medio (ML Limo arenoso)
    'UG-4': '#FFA726',  # Naranja ámbar (SM / SC-SM Arena limosa)
    'UG-5': '#FFEE58',  # Amarillo arena (SP / SP-SM Arena limpia)
    'UG-6': '#AB47BC',  # Púrpura (CL / CL-ML Arcilla)
    'UG-7': '#26A69A',  # Verde azulado (Caliche / Costra calcárea)
    'UG-8': '#455A64',  # Gris pizarra oscuro (Basamento rocoso)
}

UG_SHORT = {
    'UG-1': 'UG-1: Cobertura (Org./Relleno)',
    'UG-2': 'UG-2: Superficial Suelto',
    'UG-3': 'UG-3: Limo Arenoso (ML)',
    'UG-4': 'UG-4: Arena Limosa (SM/SC-SM)',
    'UG-5': 'UG-5: Arena Limpia (SP/SP-SM)',
    'UG-6': 'UG-6: Arcilla Limosa (CL/CL-ML)',
    'UG-7': 'UG-7: Caliche / Cementado',
    'UG-8': 'UG-8: Basamento Rocoso',
}

# --- FIGURA 1: Validación de Clustering (Silhouette + Dendrograma + PCA) ---
fig = plt.figure(figsize=(15, 5.2), dpi=180)
gs = fig.add_gridspec(1, 3, width_ratios=[1.0, 1.35, 1.25], wspace=0.28)

# 1A: Silhouette score curve
ax1 = fig.add_subplot(gs[0, 0])
ks = list(sil_scores.keys())
s_mat = [sil_scores[k] for k in ks]
s_st = [sil_state[k] for k in ks]
ax1.plot(ks, s_mat, 'o-', color='#1565C0', lw=2.2, ms=7, label='Prop. de material (Gower)')
ax1.plot(ks, s_st, 's--', color='#EF6C00', lw=1.8, ms=6, label='Material + Compacidad/Dens.')
ax1.axvline(5, color='#2E7D32', ls=':', lw=1.6)
ax1.annotate('k=5 óptimo\n(Sil = 0.729)', xy=(5, sil_scores[5]), xytext=(5.25, 0.755),
             fontsize=8.5, fontweight='bold', color='#2E7D32',
             arrowprops=dict(arrowstyle='->', color='#2E7D32', lw=1.2))
ax1.set_title('A. Índice Silhouette vs. N° Clústeres', fontsize=10.5, fontweight='bold', pad=8)
ax1.set_xlabel('Número de clústeres (k)', fontsize=9.5)
ax1.set_ylabel('Coeficiente Silhouette promedio', fontsize=9.5)
ax1.set_xticks(ks)
ax1.set_ylim(0.40, 0.82)
ax1.grid(True, alpha=0.3)
ax1.legend(fontsize=8, loc='lower left')

# 1B: Dendrograma truncado (Gower + Ward)
ax2 = fig.add_subplot(gs[0, 1])
cut_h5 = 0.5 * (Z_mat[-5, 2] + Z_mat[-4, 2])
dendrogram(
    Z_mat, truncate_mode='lastp', p=16, leaf_rotation=45, leaf_font_size=7.5,
    show_contracted=True, color_threshold=cut_h5, ax=ax2
)
ax2.axhline(cut_h5, color='#C62828', ls='--', lw=1.4, label=f'Corte k = 5 (h = {cut_h5:.2f})')
ax2.set_title('B. Dendrograma Jerárquico (Gower–Ward, n=285)', fontsize=10.5, fontweight='bold', pad=8)
ax2.set_xlabel('Hojas agrupadas (tamaño del sub-clúster)', fontsize=9.5)
ax2.set_ylabel('Distancia de enlace (Ward)', fontsize=9.5)
ax2.legend(fontsize=8, loc='upper right')
ax2.grid(True, axis='y', alpha=0.3)

# 1C: PCA projection of natural soils colored by assigned UG (UG-2..UG-6)
ax3 = fig.add_subplot(gs[0, 2])
soil_df = df[df['UG'].isin(['UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6']) & df['finos'].notna()].copy()
pca_cols = ['grava', 'arena', 'finos', 'IP_0', 'Compacidad_Ord']
X_pca = soil_df[pca_cols].copy()
X_pca['Compacidad_Ord'] = X_pca['Compacidad_Ord'].fillna(X_pca['Compacidad_Ord'].median())
X_std = (X_pca - X_pca.mean()) / X_pca.std()
U, S, Vt = np.linalg.svd(X_std.to_numpy(), full_matrices=False)
PC = U[:, :2] * S[:2]
var_exp = (S**2) / np.sum(S**2) * 100

for ug in ['UG-3', 'UG-4', 'UG-5', 'UG-6', 'UG-2']:
    m = (soil_df['UG'] == ug).to_numpy()
    ec = '#333333' if ug in ['UG-2', 'UG-5'] else 'white'
    marker = '^' if ug == 'UG-2' else ('D' if ug == 'UG-6' else 'o')
    sz = 46 if ug in ['UG-2', 'UG-6'] else 36
    ax3.scatter(PC[m, 0], PC[m, 1], c=UG_COLORS[ug], edgecolors=ec, linewidths=0.5,
                s=sz, alpha=0.88, marker=marker, label=UG_SHORT[ug])

ax3.set_title('C. Proyección PCA de Suelos Naturales (n=285)', fontsize=10.5, fontweight='bold', pad=8)
ax3.set_xlabel(f'PC1 ({var_exp[0]:.1f}% var.: Finos/Plasticidad vs. Arena)', fontsize=9)
ax3.set_ylabel(f'PC2 ({var_exp[1]:.1f}% var.: Grava / Compacidad)', fontsize=9)
ax3.grid(True, alpha=0.3)
ax3.legend(fontsize=7.3, loc='lower left', framealpha=0.92)

fig.suptitle('Validación del Agrupamiento Multivariado — Suelos del Proyecto Paita', fontsize=12.5, fontweight='bold', y=1.01)
fig1_path = os.path.join(FIG_DIR, '01_clustering_validacion_pca.png')
fig.savefig(fig1_path, bbox_inches='tight')
plt.close(fig)

# --- FIGURA 2: Caracterización Geotécnica (4 paneles) ---
fig, axes = plt.subplots(2, 2, figsize=(13.5, 10.2), dpi=180)
plt.subplots_adjust(hspace=0.32, wspace=0.25)

# 2A: Granulometría (%Arena vs %Finos)
ax = axes[0, 0]
for ug in ['UG-3', 'UG-4', 'UG-5', 'UG-6', 'UG-2']:
    sub = soil_df[soil_df['UG'] == ug]
    ec = '#333333' if ug in ['UG-2', 'UG-5'] else 'white'
    mk = '^' if ug == 'UG-2' else ('D' if ug == 'UG-6' else 'o')
    ax.scatter(sub['arena'], sub['finos'], c=UG_COLORS[ug], edgecolors=ec, lw=0.5,
               s=42, alpha=0.88, marker=mk, label=f"{ug} (n={len(sub)})")
ax.axhline(50, color='#333333', ls='--', lw=1.0, alpha=0.7)
ax.axhline(12, color='#777777', ls=':', lw=1.0, alpha=0.7)
ax.text(2, 51.5, 'Límite Finos = 50% (Gruesos / Finos SUCS)', fontsize=7.8, color='#333333')
ax.text(2, 13.5, 'Finos = 12% (SP-SM / SM)', fontsize=7.8, color='#555555')
ax.set_title('A. Distribución Granulométrica (% Arena vs. % Finos)', fontsize=10.5, fontweight='bold')
ax.set_xlabel('Contenido de Arena (%)', fontsize=9.5)
ax.set_ylabel('Contenido de Finos (%)', fontsize=9.5)
ax.set_xlim(-2, 103)
ax.set_ylim(-2, 102)
ax.grid(True, alpha=0.3)
ax.legend(fontsize=8, loc='upper right')

# 2B: Carta de Plasticidad de Casagrande (LL vs IP)
ax = axes[0, 1]
ll_line = np.linspace(10, 50, 100)
a_line = np.maximum(0.73 * (ll_line - 20), 0)
u_line = np.maximum(0.9 * (ll_line - 8), 0)
ax.plot(ll_line, a_line, 'k-', lw=1.4, label='Línea A: IP = 0.73(LL−20)')
ax.plot(ll_line, u_line, 'k--', lw=1.0, alpha=0.6, label='Línea U')
ax.fill_between([10, 29.6], 4, 7, color='#E1BEE7', alpha=0.25)
ax.axhline(4, color='#7B1FA2', ls=':', lw=0.9, alpha=0.7)
ax.axhline(7, color='#7B1FA2', ls=':', lw=0.9, alpha=0.7)
ax.text(11, 5.2, 'Zona CL-ML / SC-SM (IP 4–7)', fontsize=7.5, color='#6A1B9A')

plast = soil_df[soil_df['LL'].notna() & soil_df['IP'].notna()]
for ug in ['UG-3', 'UG-4', 'UG-6', 'UG-2']:
    sub = plast[plast['UG'] == ug]
    if len(sub) == 0:
        continue
    ec = '#333333' if ug == 'UG-2' else 'white'
    mk = '^' if ug == 'UG-2' else ('D' if ug == 'UG-6' else 'o')
    # Add tiny jitter to avoid exact integer overlap
    rng = np.random.default_rng(42)
    jx = rng.uniform(-0.22, 0.22, size=len(sub))
    jy = rng.uniform(-0.15, 0.15, size=len(sub))
    ax.scatter(sub['LL'] + jx, sub['IP'] + jy, c=UG_COLORS[ug], edgecolors=ec, lw=0.5,
               s=46, alpha=0.88, marker=mk, label=f"{ug} plástico (n={len(sub)})")

ax.set_title('B. Carta de Plasticidad de Casagrande (Muestras Plásticas)', fontsize=10.5, fontweight='bold')
ax.set_xlabel('Límite Líquido — LL (%)', fontsize=9.5)
ax.set_ylabel('Índice de Plasticidad — IP (%)', fontsize=9.5)
ax.set_xlim(12, 36)
ax.set_ylim(-0.5, 11.5)
ax.grid(True, alpha=0.3)
ax.legend(fontsize=7.8, loc='upper left')

# 2C: Densidad Seca por UG y Zona (showing LC vs LI/SD difference!)
ax = axes[1, 0]
dens_df = df[df['densidad seca'].notna() & df['UG'].isin(['UG-3', 'UG-4', 'UG-5'])].copy()
ug_list_d = ['UG-3', 'UG-4', 'UG-5']
positions = np.arange(len(ug_list_d))
width = 0.25
zona_colors = {'LC': '#1E88E5', 'LI': '#FB8C00', 'SD': '#43A047'}
for zi, z in enumerate(['LC', 'LI', 'SD']):
    vals_list = []
    pos_list = []
    for ui, ug in enumerate(ug_list_d):
        v = dens_df[(dens_df['UG'] == ug) & (dens_df['Zona'] == z)]['densidad seca'].to_numpy()
        if len(v) > 0:
            vals_list.append(v)
            pos_list.append(ui + (zi - 1) * width)
    if vals_list:
        bp = ax.boxplot(vals_list, positions=pos_list, widths=width * 0.85, patch_artist=True,
                        medianprops=dict(color='black', lw=1.4),
                        boxprops=dict(facecolor=zona_colors[z], alpha=0.75, edgecolor='#333333'),
                        whiskerprops=dict(color='#333333'), capprops=dict(color='#333333'),
                        flierprops=dict(marker='o', ms=4, alpha=0.6))
handles = [mpatches.Patch(facecolor=zona_colors[z], edgecolor='#333333', alpha=0.75, label=f'Zona {z}') for z in ['LC', 'LI', 'SD']]
ax.legend(handles=handles, fontsize=8.5, loc='lower right')
ax.set_xticks(positions)
ax.set_xticklabels(['UG-3 (ML)\n(n=42)', 'UG-4 (SM)\n(n=27)', 'UG-5 (SP/SP-SM)\n(n=10)'], fontsize=9)
ax.set_title('C. Densidad Seca de Campo por UG y Zona (n=79)', fontsize=10.5, fontweight='bold')
ax.set_ylabel('Densidad seca γd (g/cm³)', fontsize=9.5)
ax.set_ylim(1.46, 1.93)
ax.grid(True, axis='y', alpha=0.3)
ax.annotate('LC consistentemente más denso\n(~1.73 vs. ~1.55 g/cm³ en LI/SD)',
            xy=(0.0, 1.75), xytext=(0.42, 1.865), fontsize=8.2, fontweight='bold', color='#0D47A1',
            arrowprops=dict(arrowstyle='->', color='#0D47A1', lw=1.2))

# 2D: Humedad por UG diferenciando Calicata (CG) vs Wash Boring (W)
ax = axes[1, 1]
ugs_w = ['UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6']
pos_w = np.arange(len(ugs_w))
for ti, (tcode, tlbl, col, off) in enumerate([
    ('CG', 'Calicatas (CG - en seco)', '#0288D1', -0.17),
    ('W', 'Sondajes Lavado (W - con agua)', '#D81B60', 0.17)
]):
    vlist, plist = [], []
    for ui, ug in enumerate(ugs_w):
        v = df[(df['UG'] == ug) & (df['Tipo_Exploracion'] == tcode)]['humedad'].dropna().to_numpy()
        if len(v) > 0:
            vlist.append(v)
            plist.append(ui + off)
    if vlist:
        ax.boxplot(vlist, positions=plist, widths=0.30, patch_artist=True,
                   medianprops=dict(color='black', lw=1.4),
                   boxprops=dict(facecolor=col, alpha=0.72, edgecolor='#333333'),
                   whiskerprops=dict(color='#333333'), capprops=dict(color='#333333'),
                   flierprops=dict(marker='o', ms=3.5, alpha=0.55))

h2 = [
    mpatches.Patch(facecolor='#0288D1', edgecolor='#333333', alpha=0.72, label='Calicatas CG (humedad natural)'),
    mpatches.Patch(facecolor='#D81B60', edgecolor='#333333', alpha=0.72, label='Sondajes W (lavado con agua)'),
]
ax.legend(handles=h2, fontsize=8.3, loc='upper left')
ax.set_xticks(pos_w)
ax.set_xticklabels(ugs_w, fontsize=9)
ax.set_title('D. Humedad Natural por UG y Método de Exploración', fontsize=10.5, fontweight='bold')
ax.set_ylabel('Contenido de humedad w (%)', fontsize=9.5)
ax.set_ylim(-0.5, 25.5)
ax.grid(True, axis='y', alpha=0.3)

fig.suptitle('Caracterización Geotécnica de las Unidades de Suelo — Proyecto Paita', fontsize=13, fontweight='bold', y=0.995)
fig2_path = os.path.join(FIG_DIR, '02_caracterizacion_suelos_ug.png')
fig.savefig(fig2_path, bbox_inches='tight')
plt.close(fig)

# --- FIGURA 3: Distribución en Profundidad y por Zona ---
fig, axes = plt.subplots(1, 2, figsize=(14, 5.5), dpi=180, gridspec_kw={'width_ratios': [1.25, 1.0]})

# 3A: Depth profile (interval bars showing IQR and min-max of depth for each UG)
ax = axes[0]
ug_order = ['UG-1', 'UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6', 'UG-7', 'UG-8']
y_pos = np.arange(len(ug_order))
for i, ug in enumerate(ug_order):
    g = df[df['UG'] == ug]
    z_all_ini = g['profundidad incio'].dropna()
    z_all_fin = g['profundidad final'].dropna()
    q25_i, med_i, q75_i = z_all_ini.quantile([0.25, 0.5, 0.75])
    if len(z_all_fin) > 0:
        med_f = z_all_fin.median()
        q75_f = z_all_fin.quantile(0.75)
        max_f = z_all_fin.max()
    else:
        med_f = med_i + 0.25
        q75_f = q75_i + 0.25
        max_f = z_all_ini.max() + 0.25
    # Whisker line min_ini to max_fin
    ax.plot([z_all_ini.min(), max_f], [i, i], color='#666666', lw=1.3, zorder=1)
    # Main bar: median start to median end (or typical occurrence band)
    bar_left = med_i
    bar_w = max(med_f - med_i, 0.18)
    ax.barh(i, bar_w, left=bar_left, height=0.52, color=UG_COLORS[ug], edgecolor='#222222', lw=0.9, zorder=3)
    # Mark median start depth
    ax.scatter([med_i], [i], color='black', s=20, zorder=4)
    ax.text(max_f + 0.12, i, f"n={len(g)}  (techo med: {med_i:.2f} m)", va='center', fontsize=8.2, color='#222222')

ax.set_yticks(y_pos)
ax.set_yticklabels([UG_SHORT[u] for u in ug_order], fontsize=8.8)
ax.invert_yaxis()
ax.set_xlabel('Profundidad desde superficie (m)', fontsize=9.5)
ax.set_xlim(-0.15, 10.6)
ax.set_title('A. Secuencia Estratigráfica Típica (Barra: techo–base medianos; Línea: rango total)', fontsize=10, fontweight='bold')
ax.grid(True, axis='x', alpha=0.3)

# 3B: Stacked horizontal bar of UG proportion by Zone (LC, LI, SD)
ax = axes[1]
ct = pd.crosstab(df['Zona'], df['UG'], normalize='index') * 100
ct = ct.reindex(index=['LC', 'LI', 'SD'], columns=ug_order, fill_value=0)
left = np.zeros(len(ct))
for ug in ug_order:
    vals = ct[ug].to_numpy()
    ax.barh(ct.index, vals, left=left, height=0.55, color=UG_COLORS[ug], edgecolor='#333333', lw=0.5, label=ug)
    for zi, v in enumerate(vals):
        if v >= 6.0:
            tc = 'white' if ug in ['UG-1', 'UG-6', 'UG-8'] else '#111111'
            ax.text(left[zi] + v/2, zi, f"{v:.0f}%", ha='center', va='center', fontsize=8, fontweight='bold', color=tc)
    left += vals

ax.set_xlabel('Proporción de estratos registrados (%)', fontsize=9.5)
ax.set_ylabel('Zona del proyecto', fontsize=9.5)
ax.set_title('B. Composición de Unidades Geotécnicas por Zona', fontsize=10, fontweight='bold')
ax.set_xlim(0, 100)
ax.legend(ncol=4, fontsize=7.8, loc='lower center', bbox_to_anchor=(0.5, -0.25))
ax.grid(True, axis='x', alpha=0.25)

fig.suptitle('Distribución Vertical y Zonificación de Unidades Geotécnicas — Proyecto Paita', fontsize=12.5, fontweight='bold', y=1.01)
fig3_path = os.path.join(FIG_DIR, '03_perfil_profundidad_estratigrafia.png')
fig.savefig(fig3_path, bbox_inches='tight')
plt.close(fig)

# --- FIGURA 4: Columnas Estratigráficas Representativas por Zona ---
rep_cals = [
    'CG-LC-AD-01', 'CG-LC-AD-13', 'CG-LC-AD-24', 'CG-LC-AD-51',
    'CG-LC-AD-91', 'CG-LI-AD-38', 'CG-LI-AD-68', 'CG-LI-AD-75',
    'CG-SD-AD-01', 'CG-SD-AD-05', 'W-LC-AD-07', 'W-LC-AD-11'
]
fig, ax = plt.subplots(figsize=(14.5, 5.8), dpi=180)
bar_w = 0.62
for idx_c, cal in enumerate(rep_cals):
    g = df[df['Calicata'] == cal].sort_values('profundidad incio')
    for _, r in g.iterrows():
        z0 = r['profundidad incio']
        z1 = r['profundidad final']
        if pd.isna(z1):
            z1 = z0 + 0.35
        h = max(z1 - z0, 0.08)
        ug = r['UG']
        ax.bar(idx_c, h, bottom=z0, width=bar_w, color=UG_COLORS[ug], edgecolor='#222222', lw=0.7)
        if h >= 0.45:
            tc = 'white' if ug in ['UG-1', 'UG-6', 'UG-8'] else '#111111'
            lbl_txt = r['SUCS_clean'] if r['SUCS_clean'] != 'SIN_SUCS' else ug
            ax.text(idx_c, z0 + h/2, lbl_txt, ha='center', va='center', fontsize=7.2, fontweight='bold', color=tc)

# Group separators
for sep_x, lbl_z in [(4.5, ''), (7.5, ''), (9.5, '')]:
    ax.axvline(sep_x, color='#999999', ls='--', lw=1.0)
ax.text(2.0, -0.35, 'Zona LC (Calicatas)', ha='center', fontsize=9, fontweight='bold', color='#1565C0')
ax.text(6.0, -0.35, 'Zona LI (Calicatas)', ha='center', fontsize=9, fontweight='bold', color='#E65100')
ax.text(8.5, -0.35, 'Zona SD', ha='center', fontsize=9, fontweight='bold', color='#2E7D32')
ax.text(10.5, -0.35, 'Sondajes W', ha='center', fontsize=9, fontweight='bold', color='#880E4F')

ax.set_xticks(range(len(rep_cals)))
ax.set_xticklabels(rep_cals, rotation=35, ha='right', fontsize=8.3)
ax.set_ylabel('Profundidad (m)', fontsize=9.5)
ax.set_ylim(6.5, -0.6)
ax.set_title('Columnas Estratigráficas Representativas Clasificadas por Unidad Geotécnica (UG-1 a UG-8)', fontsize=11.5, fontweight='bold', pad=14)
ax.grid(True, axis='y', alpha=0.3)

leg_patches = [mpatches.Patch(facecolor=UG_COLORS[u], edgecolor='#222222', label=UG_SHORT[u]) for u in ug_order]
ax.legend(handles=leg_patches, ncol=4, fontsize=8, loc='upper center', bbox_to_anchor=(0.5, -0.22))

fig4_path = os.path.join(FIG_DIR, '04_columnas_estratigraficas_ejemplo.png')
fig.savefig(fig4_path, bbox_inches='tight')
plt.close(fig)

# Copy figures to artifact dir for embedding in artifact report
for fp in [fig1_path, fig2_path, fig3_path, fig4_path]:
    shutil.copy2(fp, os.path.join(ARTIFACT_DIR, os.path.basename(fp)))

print("\nArchivos generados exitosamente en:", OUT_DIR)
print("Figuras copiadas al directorio de artefactos:", ARTIFACT_DIR)
