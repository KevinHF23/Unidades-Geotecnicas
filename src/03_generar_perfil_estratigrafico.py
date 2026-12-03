# -*- coding: utf-8 -*-
"""
Generación del Perfil Estratigráfico Longitudinal — Línea de Conducción (Proyecto Paita)
Cruza cuadro-maestro-paita-con-UG.csv con CivilReport.XLS (progresivas, offsets y cotas) y genera:
  1. Tabla maestra integrada con progresivas y cotas de techo/base de cada estrato (CSV).
  2. Perfil estratigráfico panorámico único (0+000 a 9+800).
  3. 4 Láminas de detalle por tramos de ~2.5 km con etiquetas de cada exploración, SUCS y N_SPT.
  4. Lámina anexa de sectores fuera de rango (> 9+809) y estructura lateral SD (|Offset| > 50 m).
"""

import os
import re
import shutil
import xlrd
import numpy as np
import pandas as pd

for _dll_dir in [r"C:\Program Files\QGIS 3.30.3\bin", r"C:\Program Files\QGIS 3.30.3\apps\Python39"]:
    if os.path.isdir(_dll_dir) and hasattr(os, 'add_dll_directory'):
        os.add_dll_directory(_dll_dir)

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.ticker import FuncFormatter

# ---------------------------------------------------------------------------
# 1. RUTAS
# ---------------------------------------------------------------------------
XLS_PATH = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\INPUTS\UG\CivilReport.XLS"
OUT_DIR = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\OUTPUTS\UG_PAITA"
FIG_DIR = os.path.join(OUT_DIR, "figuras")
PERF_DIR = os.path.join(OUT_DIR, "perfil_estratigrafico")
ARTIFACT_DIR = r"C:\Users\kahilario\.gemini\antigravity\brain\5a7aefa2-7cc0-4e78-839f-bc2b8a4c0e63"
UG_CSV = os.path.join(OUT_DIR, "cuadro-maestro-paita-con-UG.csv")

os.makedirs(PERF_DIR, exist_ok=True)
os.makedirs(FIG_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# 2. CARGA Y CRUCE DE DATOS
# ---------------------------------------------------------------------------
wb = xlrd.open_workbook(XLS_PATH)
sh = wb.sheet_by_name('CivilReport')

civ_rows = []
for r in range(14, sh.nrows):
    pt = sh.cell_value(r, 0)
    if not isinstance(pt, (int, float)):
        continue
    sta_raw = str(sh.cell_value(r, 1)).strip()
    off_raw = str(sh.cell_value(r, 2)).strip()
    elv_raw = str(sh.cell_value(r, 3)).strip()
    desc_raw = str(sh.cell_value(r, 4)).strip()

    m_id = re.search(r'\(([^)]+)\)', desc_raw)
    cal_id = m_id.group(1).strip() if m_id else desc_raw

    m_sta = re.match(r'^(\d+)\+(\d+(?:\.\d+)?)$', sta_raw)
    sta_m = float(m_sta.group(1)) * 1000.0 + float(m_sta.group(2)) if m_sta else np.nan

    m_off = re.match(r'^(-?\d+(?:\.\d+)?)', off_raw)
    off_m = float(m_off.group(1)) if m_off else np.nan

    m_elv = re.match(r'^(-?\d+(?:\.\d+)?)', elv_raw)
    elv_m = float(m_elv.group(1)) if m_elv else np.nan

    civ_rows.append({
        'Calicata': cal_id,
        'Station_Civil': sta_raw,
        'Progresiva_m': sta_m,
        'Offset_m': off_m,
        'Cota_Terreno_m': elv_m,
    })

civ = pd.DataFrame(civ_rows)
df = pd.read_csv(UG_CSV)

# Merge left onto UG table
merged = df.merge(civ, on='Calicata', how='left')

# Compute stratum roof & base elevations (where Cota_Terreno_m > 0)
valid_cota = merged['Cota_Terreno_m'].notna() & (merged['Cota_Terreno_m'] > 10.0)
merged['Cota_Techo_m'] = np.where(valid_cota, merged['Cota_Terreno_m'] - merged['profundidad incio'], np.nan)
merged['Cota_Base_m'] = np.where(valid_cota & merged['profundidad final'].notna(),
                                 merged['Cota_Terreno_m'] - merged['profundidad final'], np.nan)

# Classify status on main alignment
def estado_eje(r):
    if pd.isna(r['Station_Civil']):
        return 'Sin registro en CivilReport'
    if r['Station_Civil'] == 'Out of range':
        return 'Fuera de rango (> 9+809)'
    if pd.isna(r['Cota_Terreno_m']) or r['Cota_Terreno_m'] <= 10.0:
        return 'Cota anómala (0.00 m)'
    if abs(r['Offset_m']) > 50.0:
        return 'Lateral fuera de eje (|Offset| > 50 m)'
    return 'En eje principal'

merged['Estado_Alineamiento'] = merged.apply(estado_eje, axis=1)

# Save enriched CSV
out_csv = os.path.join(OUT_DIR, "cuadro-maestro-paita-UG-progresivas.csv")
merged.to_csv(out_csv, index=False, encoding='utf-8-sig')
print("CSV enriquecido guardado:", out_csv)

# Summary of alignment statuses (per exploration)
exp_meta = merged.groupby('Calicata').first().reset_index()
print("\n=== RESUMEN DE EXPLORACIONES (n=115) RESPECTO AL ALINEAMIENTO ===")
print(exp_meta['Estado_Alineamiento'].value_counts())

# Filter main alignment explorations
on_axis = merged[merged['Estado_Alineamiento'] == 'En eje principal'].copy()
on_axis_exps = on_axis.groupby('Calicata').first().reset_index().sort_values('Progresiva_m').reset_index(drop=True)
print(f"\nExploraciones en eje principal: {len(on_axis_exps)}")
print(f"Rango progresiva: {on_axis_exps['Progresiva_m'].min():.2f} m a {on_axis_exps['Progresiva_m'].max():.2f} m")
print(f"Rango cota terreno: {on_axis_exps['Cota_Terreno_m'].min():.2f} m a {on_axis_exps['Cota_Terreno_m'].max():.2f} m")

# ---------------------------------------------------------------------------
# 3. PALETA Y ESTILOS GEOTECNICOS
# ---------------------------------------------------------------------------
plt.rcParams['font.family'] = 'DejaVu Sans'
plt.rcParams['axes.edgecolor'] = '#333333'
plt.rcParams['axes.linewidth'] = 0.8

UG_ORDER = ['UG-1', 'UG-2', 'UG-3', 'UG-4', 'UG-5', 'UG-6', 'UG-7', 'UG-8']
UG_IDX = {u: i + 1 for i, u in enumerate(UG_ORDER)}  # 1..8

UG_COLORS = {
    'UG-1': '#6D4C41',  # Cobertura (Orgánico / Relleno)
    'UG-2': '#D7CCC8',  # Suelo superficial suelto
    'UG-3': '#42A5F5',  # Limo arenoso ML
    'UG-4': '#FFA726',  # Arena limosa SM / SC-SM
    'UG-5': '#FFEE58',  # Arena limpia SP / SP-SM
    'UG-6': '#AB47BC',  # Arcilla limosa CL / CL-ML
    'UG-7': '#26A69A',  # Costra calcárea / Caliche / Rechazo cementado
    'UG-8': '#455A64',  # Basamento rocoso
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

def fmt_prog(x, pos=None):
    km = int(x // 1000)
    m = int(round(x % 1000))
    if m == 1000:
        km += 1
        m = 0
    return f"{km}+{m:03d}"

# ---------------------------------------------------------------------------
# 4. PREPARAR INTERVALOS LIMPIOS POR EXPLORACION Y CAMPO DE CORRELACION
# ---------------------------------------------------------------------------
def get_clean_strata(sub_df):
    """Returns clean non-overlapping list of dicts (z0, z1, ug, sucs, nspt, is_point_refusal) for a borehole."""
    g = sub_df.sort_values(['profundidad incio', 'profundidad final']).copy()
    cal = g['Calicata'].iloc[0]
    strata = []
    for _, r in g.iterrows():
        z0 = float(r['profundidad incio'])
        z1 = float(r['profundidad final']) if pd.notna(r['profundidad final']) else np.nan
        ug = r['UG']
        sucs = r['SUCS_clean']
        nspt = str(r['N_SPT_raw']) if pd.notna(r['N_SPT_raw']) else ''
        # Handle known QA depth overlap in CG-LC-AD-14 (M3 1.2-6.0 overlaps M2 2.4-4.2)
        if cal == 'CG-LC-AD-14' and str(r['Muestra']).strip() == 'M3':
            z0 = 4.2
        # Handle CG-LC-AD-83 M2 ending 3.2 when Caliche refusal at 2.8
        if cal == 'CG-LC-AD-83' and str(r['Muestra']).strip() == 'M2':
            z1 = 2.8
        is_refusal = pd.isna(z1)
        if is_refusal:
            z1 = z0 + 0.45  # Visual thickness for refusal/rock top
        if z1 <= z0:
            z1 = z0 + 0.25
        strata.append({
            'z0': z0, 'z1': z1, 'ug': ug, 'ug_id': UG_IDX[ug],
            'sucs': sucs, 'nspt': nspt, 'is_refusal': is_refusal
        })
    strata.sort(key=lambda s: s['z0'])
    return strata

# Build borehole dictionary for on-axis points
bh_list = []
for _, er in on_axis_exps.iterrows():
    cal = er['Calicata']
    sub = on_axis[on_axis['Calicata'] == cal]
    st = get_clean_strata(sub)
    max_d = max(s['z1'] for s in st)
    bh_list.append({
        'cal': cal,
        'x': float(er['Progresiva_m']),
        'z_surf': float(er['Cota_Terreno_m']),
        'off': float(er['Offset_m']),
        'tipo': er['Tipo_Exploracion'],
        'zona': er['Zona'],
        'max_d': max_d,
        'strata': st
    })

# Build 2D interpreted geological grid in (Progresiva, Elevación) using depth-following interpolation
# Note: Only use continuous borehole profiles (fill internal wash gaps in W-* from nearest sample in same boring)
xs_bh = np.array([b['x'] for b in bh_list])
zs_bh = np.array([b['z_surf'] for b in bh_list])
md_bh = np.array([b['max_d'] for b in bh_list])

# Depth lookup per borehole
d_grid_1d = np.linspace(0.0, 7.5, 301)  # every 2.5 cm
bh_ug_depth = np.zeros((len(bh_list), len(d_grid_1d)), dtype=int)
for bi, b in enumerate(bh_list):
    # First assign exact intervals
    arr = np.zeros(len(d_grid_1d), dtype=int)
    for s in b['strata']:
        mask = (d_grid_1d >= s['z0'] - 1e-6) & (d_grid_1d <= s['z1'] + 1e-6)
        arr[mask] = s['ug_id']
    # For W-* borings with unrecovered wash intervals between 0.2 and max_d, fill gaps from nearest sampled depth inside boring
    valid_idx = np.where((arr > 0) & (d_grid_1d <= b['max_d']))[0]
    if len(valid_idx) > 0:
        for di in range(len(d_grid_1d)):
            if d_grid_1d[di] <= b['max_d'] and arr[di] == 0:
                nearest = valid_idx[np.argmin(np.abs(valid_idx - di))]
                arr[di] = arr[nearest]
    bh_ug_depth[bi] = arr

# Compute smooth elevation/depth correlation grid for plotting a window [x_min, x_max]
def build_interp_grid(x_min, x_max, nx=900, z_min=57.0, z_max=70.0, nz=320):
    gx = np.linspace(x_min, x_max, nx)
    gz = np.linspace(z_min, z_max, nz)
    # Surface elevation & max explored depth linearly interpolated along alignment
    z_surf_g = np.interp(gx, xs_bh, zs_bh)
    max_d_g = np.interp(gx, xs_bh, md_bh)
    # Clip outside explored span
    out_span = (gx < xs_bh[0]) | (gx > xs_bh[-1])

    grid = np.full((nz, nx), np.nan)
    for xi in range(nx):
        if out_span[xi]:
            continue
        x_val = gx[xi]
        # Find nearest borehole (and check distance; don't correlate across huge gap > 450 m)
        idx_right = np.searchsorted(xs_bh, x_val)
        if idx_right == 0:
            bi = 0
            dist_min = abs(x_val - xs_bh[0])
        elif idx_right >= len(xs_bh):
            bi = len(xs_bh) - 1
            dist_min = abs(x_val - xs_bh[-1])
        else:
            dl = x_val - xs_bh[idx_right - 1]
            dr = xs_bh[idx_right] - x_val
            if max(dl, dr) > 450.0 and min(dl, dr) > 150.0:
                continue
            bi = (idx_right - 1) if dl <= dr else idx_right
            dist_min = min(dl, dr)

        # Depth below local surface
        d_col = z_surf_g[xi] - gz
        in_env = (d_col >= 0.0) & (d_col <= max_d_g[xi])
        # Map depth relative to borehole max_d if needed (preserve exact depths near top, extend bottom unit to interpolated envelope)
        d_idx = np.clip(np.round(d_col / 0.025).astype(int), 0, len(d_grid_1d) - 1)
        ug_col = bh_ug_depth[bi, d_idx].astype(float)
        # If interpolated envelope is slightly deeper than nearest borehole, extend bottom unit of that borehole
        bh_bot_idx = min(int(round(bh_list[bi]['max_d'] / 0.025)), len(d_grid_1d) - 1)
        bot_ug = bh_ug_depth[bi, max(bh_bot_idx - 1, 0)]
        ug_col = np.where((ug_col == 0) & in_env, bot_ug, ug_col)
        ug_col = np.where(in_env & (ug_col > 0), ug_col, np.nan)
        grid[:, xi] = ug_col

    return gx, gz, z_surf_g, max_d_g, grid

cmap_ug = ListedColormap([UG_COLORS[u] for u in UG_ORDER])
norm_ug = BoundaryNorm(np.arange(0.5, 9.5, 1.0), cmap_ug.N)

# ---------------------------------------------------------------------------
# 5. FIGURA A: PERFIL PANORAMICO COMPLETO (0+000 a 9+800)
# ---------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(20, 5.8), dpi=200)

gx, gz, z_surf_g, max_d_g, grid = build_interp_grid(0, 9820, nx=1400, z_min=57.2, z_max=70.2, nz=340)
ax.pcolormesh(gx, gz, grid, cmap=cmap_ug, norm=norm_ug, alpha=0.45, shading='auto', zorder=1)

# Ground surface & explored envelope lines
in_s = (gx >= xs_bh[0]) & (gx <= xs_bh[-1])
ax.plot(gx[in_s], z_surf_g[in_s], color='#1B5E20', lw=1.8, label='Terreno Natural (Cota Civil 3D)', zorder=5)
ax.plot(gx[in_s], z_surf_g[in_s] - max_d_g[in_s], color='#555555', lw=0.8, ls='--', alpha=0.75, zorder=4)

# Draw actual borehole columns on top (solid color)
col_w = 42.0  # meters wide for crisp visibility at 10 km scale
for b in bh_list:
    for s in b['strata']:
        top_e = b['z_surf'] - s['z0']
        bot_e = b['z_surf'] - s['z1']
        rect = mpatches.Rectangle(
            (b['x'] - col_w/2, bot_e), col_w, top_e - bot_e,
            facecolor=UG_COLORS[s['ug']], edgecolor='#111111', lw=0.45, zorder=6
        )
        ax.add_patch(rect)
    # Mark Wash borings with top triangle marker
    if b['tipo'] == 'W':
        ax.scatter([b['x']], [b['z_surf'] + 0.35], marker='v', s=28, color='#B71C1C', zorder=8)

# Zone bands at top (LC / LI / SD)
ax.axvspan(3920, 4920, color='#FF9800', alpha=0.06, zorder=0)
ax.axvspan(6980, 8530, color='#FF9800', alpha=0.06, zorder=0)
ax.text(2000, 69.55, 'Sector LC (0+109 – 3+898)', ha='center', fontsize=8.5, fontweight='bold', color='#1565C0',
        bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#1565C0', alpha=0.85))
ax.text(4420, 69.55, 'Sector LI / SD (3+929 – 4+900)', ha='center', fontsize=8.5, fontweight='bold', color='#E65100',
        bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#E65100', alpha=0.85))
ax.text(6000, 69.55, 'Sector LC (5+100 – 6+876)', ha='center', fontsize=8.5, fontweight='bold', color='#1565C0',
        bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#1565C0', alpha=0.85))
ax.text(7750, 69.55, 'Sector LI (6+994 – 8+503)', ha='center', fontsize=8.5, fontweight='bold', color='#E65100',
        bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#E65100', alpha=0.85))
ax.text(9150, 69.55, 'Sector LC (8+584 – 9+722)', ha='center', fontsize=8.5, fontweight='bold', color='#1565C0',
        bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='#1565C0', alpha=0.85))

ax.set_xlim(0, 9850)
ax.set_ylim(57.2, 70.3)
ax.set_xticks(np.arange(0, 10000, 500))
ax.xaxis.set_major_formatter(FuncFormatter(fmt_prog))
ax.set_xlabel('Progresiva — Alineamiento: Línea de Conducción (km+m)', fontsize=10, fontweight='bold')
ax.set_ylabel('Cota / Elevación (m.s.n.m.)', fontsize=10, fontweight='bold')
ax.set_title('PERFIL ESTRATIGRÁFICO LONGITUDINAL PANORÁMICO — LÍNEA DE CONDUCCIÓN PAITA (0+109 a 9+722 | 98 Exploraciones en Eje | Exageración Vertical ≈ 280×)',
             fontsize=11.5, fontweight='bold', pad=10)
ax.grid(True, which='major', alpha=0.3, lw=0.6)

leg_handles = [mpatches.Patch(facecolor=UG_COLORS[u], edgecolor='#222222', label=UG_SHORT[u]) for u in UG_ORDER]
leg_handles.append(plt.Line2D([0], [0], color='#1B5E20', lw=2, label='Terreno Natural'))
leg_handles.append(plt.Line2D([0], [0], marker='v', color='w', markerfacecolor='#B71C1C', ms=7, label='Sondaje de Lavado (W)'))
ax.legend(handles=leg_handles, ncol=5, fontsize=8.2, loc='upper center', bbox_to_anchor=(0.5, -0.15), framealpha=0.95)

pano_path = os.path.join(PERF_DIR, '01_perfil_panoramico_completo.png')
fig.savefig(pano_path, bbox_inches='tight')
plt.close(fig)
shutil.copy2(pano_path, os.path.join(ARTIFACT_DIR, 'perfil_01_panoramico.png'))

# ---------------------------------------------------------------------------
# 6. FIGURAS B1–B4: 4 LAMINAS DE DETALLE POR TRAMOS (~2.5 km cada una)
# ---------------------------------------------------------------------------
tramos = [
    (0, 2550, 'Tramo 1: 0+000 a 2+550', '02_perfil_tramo1_0k_2k5.png'),
    (2500, 5050, 'Tramo 2: 2+500 a 5+050', '03_perfil_tramo2_2k5_5k0.png'),
    (5000, 7550, 'Tramo 3: 5+000 a 7+550', '04_perfil_tramo3_5k0_7k5.png'),
    (7500, 9850, 'Tramo 4: 7+500 a 9+850', '05_perfil_tramo4_7k5_9k8.png'),
]

for t_idx, (x0, x1, titulo_tramo, fname) in enumerate(tramos):
    fig, ax = plt.subplots(figsize=(18, 6.2), dpi=200)
    gx, gz, z_surf_g, max_d_g, grid = build_interp_grid(x0, x1, nx=900, z_min=57.2, z_max=71.2, nz=340)
    ax.pcolormesh(gx, gz, grid, cmap=cmap_ug, norm=norm_ug, alpha=0.40, shading='auto', zorder=1)

    in_s = (gx >= max(x0, xs_bh[0])) & (gx <= min(x1, xs_bh[-1]))
    ax.plot(gx[in_s], z_surf_g[in_s], color='#1B5E20', lw=2.0, zorder=5)
    ax.plot(gx[in_s], z_surf_g[in_s] - max_d_g[in_s], color='#444444', lw=0.9, ls='--', alpha=0.75, zorder=4)

    sub_bhs = [b for b in bh_list if x0 <= b['x'] <= x1]
    col_w = 24.0  # crisp wide stick at 2.5 km scale

    # Stagger top labels cleanly if explorations are close (< 65 m)
    placed_labels = []
    for b in sub_bhs:
        for s in b['strata']:
            top_e = b['z_surf'] - s['z0']
            bot_e = b['z_surf'] - s['z1']
            h = top_e - bot_e
            ec = '#B71C1C' if b['tipo'] == 'W' else '#111111'
            lw = 0.9 if b['tipo'] == 'W' else 0.6
            rect = mpatches.Rectangle(
                (b['x'] - col_w/2, bot_e), col_w, h,
                facecolor=UG_COLORS[s['ug']], edgecolor=ec, lw=lw, zorder=6
            )
            ax.add_patch(rect)
            # Label SUCS / N_SPT inside stratum if tall enough
            if h >= 0.55:
                tc = 'white' if s['ug'] in ['UG-1', 'UG-6', 'UG-8'] else '#111111'
                if s['ug'] == 'UG-7':
                    lbl = 'Cal.'
                elif s['ug'] == 'UG-8':
                    lbl = 'Roca'
                elif s['ug'] == 'UG-1':
                    lbl = 'UG-1'
                else:
                    lbl = s['sucs'] if s['sucs'] != 'SIN_SUCS' else s['ug']
                if s['nspt'] and h >= 0.9:
                    lbl = f"{lbl}\nN={s['nspt']}"
                ax.text(b['x'], bot_e + h/2, lbl, ha='center', va='center', fontsize=5.8, fontweight='bold', color=tc, zorder=7)
            elif s['ug'] in ['UG-7', 'UG-8'] and h >= 0.30:
                ax.text(b['x'], bot_e + h/2, 'R' if s['ug']=='UG-8' else 'C', ha='center', va='center', fontsize=5.5, fontweight='bold', color='white', zorder=7)

        # Smart non-overlapping horizontal/vertical label placement
        x_lbl = b['x']
        level = 0
        for px, plv in placed_labels[-4:]:
            if abs(x_lbl - px) < 42 and plv == level:
                level += 1
        if any(abs(x_lbl - px) < 22 for px, _ in placed_labels[-3:]):
            x_lbl += 18 if (len(placed_labels) % 2 == 1) else -18
        placed_labels.append((x_lbl, level))

        y_lbl = b['z_surf'] + 0.30 + (level % 3) * 1.35
        ax.plot([b['x'], x_lbl], [b['z_surf'], y_lbl - 0.08], color='#555555', lw=0.6, ls=':', zorder=5)
        lbl_col = '#B71C1C' if b['tipo'] == 'W' else '#102A43'
        short_id = b['cal'].replace('CG-', '').replace('W-', 'W:')
        ax.text(x_lbl, y_lbl, f"{short_id}\n({b['z_surf']:.1f})", ha='center', va='bottom',
                fontsize=6.1, fontweight='bold', color=lbl_col, rotation=90, zorder=8)

    ax.set_xlim(x0, x1)
    ax.set_ylim(57.5, 71.8)
    ax.set_xticks(np.arange(x0, x1 + 1, 100))
    ax.xaxis.set_major_formatter(FuncFormatter(fmt_prog))
    plt.setp(ax.get_xticklabels(), rotation=35, ha='right', fontsize=7.8)
    ax.set_xlabel('Progresiva — Línea de Conducción (km+m)', fontsize=9.5, fontweight='bold')
    ax.set_ylabel('Cota / Elevación (m.s.n.m.)', fontsize=9.5, fontweight='bold')
    ax.set_title(f'PERFIL ESTRATIGRÁFICO DE DETALLE — {titulo_tramo} ({len(sub_bhs)} exploraciones en eje)',
                 fontsize=11.5, fontweight='bold', pad=10)
    ax.grid(True, which='major', alpha=0.3, lw=0.6)

    ax.legend(handles=leg_handles, ncol=5, fontsize=8.0, loc='upper center', bbox_to_anchor=(0.5, -0.17), framealpha=0.95)

    p_out = os.path.join(PERF_DIR, fname)
    fig.savefig(p_out, bbox_inches='tight')
    plt.close(fig)
    shutil.copy2(p_out, os.path.join(ARTIFACT_DIR, f'perfil_0{t_idx+2}_tramo{t_idx+1}.png'))

# ---------------------------------------------------------------------------
# 7. FIGURA C: ANEXO FUERA DE RANGO (> 9+809) Y SECTOR LATERAL SD
# ---------------------------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(16, 5.5), dpi=200, gridspec_kw={'width_ratios': [1.05, 1.0], 'wspace': 0.16})

# Left: Out of range (8 explorations ordered by descending elevation / ID, showing UG-6!)
oor_order = ['CG-LC-AD-88', 'CG-LC-AD-89', 'W-LC-AD-10', 'CG-LC-AD-90', 'CG-LC-AD-91', 'W-LC-AD-11', 'CG-LC-AD-92', 'CG-LI-AD-93']
ax = axes[0]
for i, cal in enumerate(oor_order):
    sub = merged[merged['Calicata'] == cal]
    z_s = float(sub['Cota_Terreno_m'].iloc[0])
    st = get_clean_strata(sub)
    for s in st:
        top_e = z_s - s['z0']
        bot_e = z_s - s['z1']
        h = top_e - bot_e
        rect = mpatches.Rectangle((i - 0.30, bot_e), 0.60, h, facecolor=UG_COLORS[s['ug']], edgecolor='#111111', lw=0.7, zorder=5)
        ax.add_patch(rect)
        if h >= 0.45:
            tc = 'white' if s['ug'] in ['UG-1', 'UG-6', 'UG-8'] else '#111111'
            if s['ug'] == 'UG-1':
                lbl = 'UG-1'
            elif s['ug'] == 'UG-7':
                lbl = 'Caliche'
            elif s['ug'] == 'UG-8':
                lbl = 'Roca'
            else:
                lbl = s['sucs'] if s['sucs'] != 'SIN_SUCS' else s['ug']
            ax.text(i, bot_e + h/2, lbl, ha='center', va='center', fontsize=7.0, fontweight='bold', color=tc, zorder=6)
    ax.text(i, z_s + 0.20, f"{z_s:.2f} m", ha='center', va='bottom', fontsize=7.2, fontweight='bold', color='#102A43')

# Connect surface line
z_oor = [float(merged[merged['Calicata'] == c]['Cota_Terreno_m'].iloc[0]) for c in oor_order]
ax.plot(range(len(oor_order)), z_oor, color='#1B5E20', lw=1.6, marker='o', ms=4, zorder=7)
ax.set_xticks(range(len(oor_order)))
ax.set_xticklabels(oor_order, rotation=32, ha='right', fontsize=8)
ax.set_ylim(54.5, 67.2)
ax.set_ylabel('Cota / Elevación (m.s.n.m.)', fontsize=9.5, fontweight='bold')
ax.set_title('A. Sector Fuera de Rango (> 9+809 m | Descenso Topográfico y Zona UG-6)', fontsize=10, fontweight='bold')
ax.grid(True, axis='y', alpha=0.3)

# Right: Lateral SD explorations (|Offset| = 110 - 273 m around km 3+940 - 4+200)
sd_lat = merged[merged['Estado_Alineamiento'] == 'Lateral fuera de eje (|Offset| > 50 m)'].groupby('Calicata').first().reset_index().sort_values('Offset_m')
ax = axes[1]
for i, (_, er) in enumerate(sd_lat.iterrows()):
    cal = er['Calicata']
    z_s = float(er['Cota_Terreno_m'])
    off = float(er['Offset_m'])
    sub = merged[merged['Calicata'] == cal]
    st = get_clean_strata(sub)
    for s in st:
        top_e = z_s - s['z0']
        bot_e = z_s - s['z1']
        h = top_e - bot_e
        rect = mpatches.Rectangle((i - 0.30, bot_e), 0.60, h, facecolor=UG_COLORS[s['ug']], edgecolor='#111111', lw=0.7, zorder=5)
        ax.add_patch(rect)
        if h >= 0.35:
            tc = 'white' if s['ug'] in ['UG-1', 'UG-6', 'UG-8'] else '#111111'
            lbl = s['sucs'] if s['sucs'] != 'SIN_SUCS' else s['ug']
            ax.text(i, bot_e + h/2, lbl, ha='center', va='center', fontsize=7.0, fontweight='bold', color=tc, zorder=6)
    ax.text(i, z_s + 0.15, f"{z_s:.2f} m\n(Off {off:.0f}m)", ha='center', va='bottom', fontsize=6.8, fontweight='bold', color='#102A43')

z_sd = sd_lat['Cota_Terreno_m'].to_numpy()
ax.plot(range(len(sd_lat)), z_sd, color='#1B5E20', lw=1.6, marker='o', ms=4, zorder=7)
ax.set_xticks(range(len(sd_lat)))
ax.set_xticklabels([f"{r['Calicata']}\n({r['Station_Civil']})" for _, r in sd_lat.iterrows()], rotation=32, ha='right', fontsize=7.5)
ax.set_ylim(61.5, 70.6)
ax.set_ylabel('Cota / Elevación (m.s.n.m.)', fontsize=9.5, fontweight='bold')
ax.set_title('B. Exploraciones Laterales Zona SD (|Offset| 110–273 m, km 3+942 – 4+199)', fontsize=10, fontweight='bold')
ax.grid(True, axis='y', alpha=0.3)

fig.legend(handles=leg_handles[:8], ncol=4, fontsize=8.0, loc='upper center', bbox_to_anchor=(0.5, -0.05), framealpha=0.95)
fig.suptitle('Anexo Estratigráfico — Exploraciones Fuera del Rango Principal y Estructuras Laterales', fontsize=11.8, fontweight='bold', y=1.01)

anexo_path = os.path.join(PERF_DIR, '06_anexo_fuera_rango_y_lateral_SD.png')
fig.savefig(anexo_path, bbox_inches='tight')
plt.close(fig)
shutil.copy2(anexo_path, os.path.join(ARTIFACT_DIR, 'perfil_06_anexo.png'))

print("\nPerfiles estratigráficos generados exitosamente en:", PERF_DIR)
