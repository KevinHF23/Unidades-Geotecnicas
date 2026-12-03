# -*- coding: utf-8 -*-
"""
Genera Cargar_UG_en_Perfil_Civil3D.lsp 100% autocontenido con (entmake) nativo de AutoCAD/Civil 3D.
Elimina por completo los problemas de -INSERT, INSUNITS (pulgadas/metros), caché de bloques y prompts de idioma.
Dibuja directamente:
  - Capas con color TrueColor RGB exacto
  - 92 HATCH sólidos nativos (UG-1 a UG-8, respetando islas/huecos)
  - 93 LWPOLYLINE cerradas de contorno por UG
  - 197 LWPOLYLINE de contactos geológicos (00_CONTACTOS_UG)
  - Terreno Natural (00_TERRENO_NATURAL) y Fondo de Exploración (00_FONDO_EXPLORACION)
Comandos:
  - PEGAR_UG        (1 clic en CG-LC-AD-01 + Exageración Vertical EV)
  - PEGAR_UG_GRILLA (2 clics en intersecciones de grilla -> autocalibra X e Y exactos)
"""

import os
import sys
import json

# Reuse exact dissolved geometries by importing/running core from generar_cad_civil3d
OUT_DIR = r"C:\Users\kahilario\.gemini\antigravity\scratch\PROYECTOS\OUTPUTS\UG_PAITA"
CAD_DIR = os.path.join(OUT_DIR, "CIVIL3D")
LSP_PATH = os.path.join(CAD_DIR, "Cargar_UG_en_Perfil_Civil3D.lsp")

sys.path.insert(0, OUT_DIR)
import generar_cad_civil3d as mod

def hex_to_rgb_int(h):
    h = h.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (r << 16) + (g << 8) + b

UG_ACI = {
    'UG-1': 36,   # Marrón
    'UG-2': 253,  # Beige gris claro
    'UG-3': 150,  # Azul medio
    'UG-4': 30,   # Naranja
    'UG-5': 50,   # Amarillo
    'UG-6': 210,  # Púrpura
    'UG-7': 130,  # Verde azulado
    'UG-8': 250,  # Gris pizarra oscuro
}

def fmt_ring(coords):
    """Formats a coordinate sequence without duplicating closing point as Lisp list of (x y)."""
    pts = list(coords)
    if len(pts) > 1 and abs(pts[0][0] - pts[-1][0]) < 1e-6 and abs(pts[0][1] - pts[-1][1]) < 1e-6:
        pts = pts[:-1]
    return "(" + " ".join(f"({x:.3f} {y:.3f})" for x, y in pts) + ")"

def fmt_line(coords):
    return "(" + " ".join(f"({x:.3f} {y:.3f})" for x, y in coords) + ")"

# Build Lisp data tables
layer_defs = []
for ug in mod.UG_ORDER:
    lyr_base, hex_col = mod.UG_META[ug]
    rgb = hex_to_rgb_int(hex_col)
    aci = UG_ACI[ug]
    layer_defs.append(f'("{lyr_base}_HATCH" {aci} {rgb})')
    layer_defs.append(f'("{lyr_base}_CONTORNO" {aci} {rgb})')

layer_defs.append(f'("00_CONTACTOS_UG" 7 {hex_to_rgb_int("#1A1A1A")})')
layer_defs.append(f'("00_TERRENO_NATURAL" 94 {hex_to_rgb_int("#1B5E20")})')
layer_defs.append(f'("00_FONDO_EXPLORACION" 8 {hex_to_rgb_int("#666666")})')

# Polygons: list of (lyr_base (outerRing hole1 ...))
poly_entries = []
n_polys = 0
for ug in mod.UG_ORDER:
    lyr_base, _ = mod.UG_META[ug]
    for poly in mod.iter_polygons(mod.dissolved_ug[ug]):
        loops = [fmt_ring(poly.exterior.coords)]
        for hole in poly.interiors:
            loops.append(fmt_ring(hole.coords))
        poly_entries.append(f'  ("{lyr_base}" ({" ".join(loops)}))')
        n_polys += 1

# Contact lines
contact_entries = [f'  {fmt_line(ln.coords)}' for ln in mod.contact_lines]
terreno_pts = fmt_line(mod.terreno_line.coords)
fondo_pts = fmt_line(mod.fondo_line.coords)

b0 = mod.boreholes[0]  # CG-LC-AD-01

lsp_lines = f""";; ============================================================================
;; Cargar_UG_en_Perfil_Civil3D.lsp — Proyecto Paita (Línea de Conducción)
;; Versión 3 (ENTMAKE NATIVO — 100% autocontenido, SIN -INSERT ni DXF externo)
;;
;; Ventajas:
;;   - Cero problemas de INSUNITS (pulgadas/metros) ni caché de bloques.
;;   - Cero errores de idioma o "Second point" en comandos de AutoCAD/Civil 3D.
;;   - Dibuja nativamente {n_polys} polígonos UG (LWPOLYLINE + HATCH SOLID con color RGB),
;;     {len(contact_entries)} líneas de contacto, Terreno Natural y Fondo de Exploración.
;;
;; Comandos disponibles tras APPLOAD:
;;   1) PEGAR_UG        -> 1 clic en terreno natural de CG-LC-AD-01 + Exageración Vertical (EV).
;;   2) PEGAR_UG_GRILLA -> 2 clics en dos cruces de la grilla del Profile View (autocalibra X e Y).
;; ============================================================================

(defun _ug_make_layer (name aci rgb / lyrEnt ed)
  (if (not (tblsearch "LAYER" name))
    (entmake
      (list
        '(0 . "LAYER")
        '(100 . "AcDbSymbolTableRecord")
        '(100 . "AcDbLayerTableRecord")
        (cons 2 name)
        '(70 . 0)
        (cons 62 aci)
        (cons 420 rgb)
        '(6 . "Continuous")
      )
    )
    (progn
      (setq lyrEnt (tblobjname "LAYER" name))
      (setq ed (entget lyrEnt))
      (if (assoc 62 ed)
        (setq ed (subst (cons 62 aci) (assoc 62 ed) ed))
        (setq ed (append ed (list (cons 62 aci))))
      )
      (if (assoc 420 ed)
        (setq ed (subst (cons 420 rgb) (assoc 420 ed) ed))
        (setq ed (append ed (list (cons 420 rgb))))
      )
      (entmod ed)
    )
  )
)

(defun _ug_apply_all_colors (/ lyrDef)
  (foreach lyrDef '({" ".join(layer_defs)})
    (_ug_make_layer (car lyrDef) (cadr lyrDef) (caddr lyrDef))
  )
)

;; COMANDO RAPIDO: COLORES_UG (actualiza colores de todas las capas UG ya existentes sin redibujar)
(defun c:COLORES_UG ()
  (_ug_apply_all_colors)
  (command "_.REGEN")
  (princ "\\n[OK] Colores RGB aplicados a todas las capas UG-1 a UG-8 (HATCH y CONTORNO).")
  (princ)
)

(defun _ug_xform_pts (pts x0 y0 sx sy)
  (mapcar
    (function (lambda (p) (list (+ x0 (* (car p) sx)) (+ y0 (* (cadr p) sy)))))
    pts
  )
)

(defun _ug_draw_pline (lyr pts closedFlag)
  (entmake
    (append
      (list
        '(0 . "LWPOLYLINE")
        '(100 . "AcDbEntity")
        (cons 8 lyr)
        '(62 . 256)
        '(100 . "AcDbPolyline")
        (cons 90 (length pts))
        (cons 70 closedFlag)
      )
      (mapcar (function (lambda (p) (list 10 (car p) (cadr p)))) pts)
    )
  )
)

(defun _ug_draw_hatch (lyr loopsPts / loopData)
  (setq loopData '())
  (foreach lp loopsPts
    (setq loopData
      (append loopData
        (list '(92 . 2) '(72 . 0) '(73 . 1) (cons 93 (length lp)))
        (mapcar (function (lambda (p) (list 10 (car p) (cadr p)))) lp)
        (list '(97 . 0))
      )
    )
  )
  (entmake
    (append
      (list
        '(0 . "HATCH")
        '(100 . "AcDbEntity")
        (cons 8 lyr)
        '(62 . 256)
        '(100 . "AcDbHatch")
        '(10 0.0 0.0 0.0)
        '(210 0.0 0.0 1.0)
        '(2 . "SOLID")
        '(70 . 1)
        '(71 . 0)
        (cons 91 (length loopsPts))
      )
      loopData
      (list '(75 . 0) '(76 . 1) '(98 . 0))
    )
  )
)

(defun _ug_draw_all (x0 y0 sx sy / polyRec lyrBase loopsX cPts)
  ;; 1. Crear o actualizar capas con colores RGB exactos
  (_ug_apply_all_colors)

  ;; 2. Dibujar Polígonos UG (HATCH + CONTORNO cerrado)
  (foreach polyRec (_ug_data_polys)
    (setq lyrBase (car polyRec))
    (setq loopsX
      (mapcar
        (function (lambda (lp) (_ug_xform_pts lp x0 y0 sx sy)))
        (cadr polyRec)
      )
    )
    (_ug_draw_hatch (strcat lyrBase "_HATCH") loopsX)
    (foreach lp loopsX
      (_ug_draw_pline (strcat lyrBase "_CONTORNO") lp 1)
    )
  )

  ;; 3. Dibujar Contactos Geológicos (polilíneas abiertas)
  (foreach cPts (_ug_data_contacts)
    (_ug_draw_pline "00_CONTACTOS_UG" (_ug_xform_pts cPts x0 y0 sx sy) 0)
  )

  ;; 4. Dibujar Terreno Natural y Fondo de Exploración
  (_ug_draw_pline "00_TERRENO_NATURAL" (_ug_xform_pts (_ug_data_terreno) x0 y0 sx sy) 0)
  (_ug_draw_pline "00_FONDO_EXPLORACION" (_ug_xform_pts (_ug_data_fondo) x0 y0 sx sy) 0)
  (command "_.REGEN")
)

;; ----------------------------------------------------------------------------
;; COMANDO 1: PEGAR_UG (1 clic en CG-LC-AD-01 + Exageración Vertical EV)
;; ----------------------------------------------------------------------------
(defun c:PEGAR_UG (/ ptRef ev sx sy x0 y0)
  (princ "\\n=== PEGAR_UG (Nativo ENTMAKE — Proyecto Paita) ===")
  (setq ptRef (getpoint "\\n1) Haz clic en TERRENO NATURAL de CG-LC-AD-01 (Prog 0+109.23, Cota 65.328): "))
  (if (not ptRef) (progn (princ "\\nCancelado.") (exit)))

  (initget 6)
  (setq ev (getreal "\\n2) Exageración Vertical de tu Profile View (ej. 10 para H 1:1000 / V 1:100) <10.0>: "))
  (if (not ev) (setq ev 10.0))

  (setq sx 1.0)
  (setq sy ev)
  (setq x0 (- (car ptRef) (* {b0['x']:.3f} sx)))
  (setq y0 (- (cadr ptRef) (* {b0['z_surf']:.3f} sy)))

  (princ "\\nDibujando Unidades Geotécnicas y contactos...")
  (_ug_draw_all x0 y0 sx sy)
  (princ (strcat "\\n[OK] Listo! Se dibujaron {n_polys} cuerpos UG (HATCH + CONTORNO) y {len(contact_entries)} contactos con sx=1.0, sy=" (rtos sy 2 2) "."))
  (princ "\\nTip: Si tu escala horizontal no es 1 unidad = 1 metro, presiona U (Deshacer) y usa PEGAR_UG_GRILLA.")
  (princ)
)

;; ----------------------------------------------------------------------------
;; COMANDO 2: PEGAR_UG_GRILLA (2 clics en grilla -> autocalibra X e Y exactos)
;; ----------------------------------------------------------------------------
(defun c:PEGAR_UG_GRILLA (/ s1 z1 p1 s2 z2 p2 sx sy x0 y0)
  (princ "\\n=== PEGAR_UG_GRILLA (Autocalibración exacta 2 puntos — Proyecto Paita) ===")
  (setq s1 (getreal "\\nProgresiva (en metros) del Punto 1 de grilla (ej. 500 para 0+500) <500.0>: "))
  (if (not s1) (setq s1 500.0))
  (setq z1 (getreal "\\nCota (m.s.n.m.) del Punto 1 de grilla (ej. 60) <60.0>: "))
  (if (not z1) (setq z1 60.0))
  (setq p1 (getpoint (strcat "\\nHaz clic en el cruce de grilla (Prog " (rtos s1 2 1) " m, Cota " (rtos z1 2 2) "): ")))
  (if (not p1) (progn (princ "\\nCancelado.") (exit)))

  (setq s2 (getreal "\\nProgresiva (en metros) del Punto 2 de grilla (ej. 9500 para 9+500) <9500.0>: "))
  (if (not s2) (setq s2 9500.0))
  (setq z2 (getreal "\\nCota (m.s.n.m.) del Punto 2 de grilla (ej. 65) <65.0>: "))
  (if (not z2) (setq z2 65.0))
  (setq p2 (getpoint (strcat "\\nHaz clic en el cruce de grilla (Prog " (rtos s2 2 1) " m, Cota " (rtos z2 2 2) "): ")))
  (if (not p2) (progn (princ "\\nCancelado.") (exit)))

  (setq sx (/ (- (car p2) (car p1)) (- s2 s1)))
  (setq sy (/ (- (cadr p2) (cadr p1)) (- z2 z1)))
  (setq x0 (- (car p1) (* s1 sx)))
  (setq y0 (- (cadr p1) (* z1 sy)))

  (princ "\\nDibujando Unidades Geotécnicas y contactos autocalibrados...")
  (_ug_draw_all x0 y0 sx sy)
  (princ (strcat "\\n[OK] Listo! Autocalibrado con Escala X=" (rtos sx 2 4) ", Escala Y=" (rtos sy 2 4) " (EV=" (rtos (/ sy sx) 2 2) "x)."))
  (princ)
)

;; ============================================================================
;; DATOS GEOMETRICOS VECTORIALES EMBEBIDOS (Progresiva m, Cota m.s.n.m.)
;; ============================================================================
(defun _ug_data_polys ()
  '(
{chr(10).join(poly_entries)}
  )
)

(defun _ug_data_contacts ()
  '(
{chr(10).join(contact_entries)}
  )
)

(defun _ug_data_terreno ()
  '{terreno_pts}
)

(defun _ug_data_fondo ()
  '{fondo_pts}
)

(princ "\\n[OK] Cargado (v3.1 ENTMAKE). Comandos: PEGAR_UG, PEGAR_UG_GRILLA y COLORES_UG.")
(princ)
"""

with open(LSP_PATH, "w", encoding="cp1252", errors="replace") as f:
    f.write(lsp_lines)

# Verify balanced parentheses in generated Lisp!
bal = 0
min_bal = 0
in_str = False
in_cmt = False
for ch in lsp_lines:
    if ch == '\n':
        in_cmt = False
    elif in_cmt:
        continue
    elif ch == '"' and not in_cmt:
        in_str = not in_str
    elif not in_str:
        if ch == ';':
            in_cmt = True
        elif ch == '(':
            bal += 1
        elif ch == ')':
            bal -= 1
            min_bal = min(min_bal, bal)

print(f"LISP v3 generado: {LSP_PATH} ({os.path.getsize(LSP_PATH):,} bytes)")
print(f"Verificación paréntesis: balance final = {bal}, mínimo = {min_bal} (ambos deben ser 0)")
assert bal == 0 and min_bal == 0, "Error de paréntesis en LISP!"
