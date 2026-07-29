# MFGEN — roadmap (16 klassen, paso a paso)

## Inspiración vs copia

[MFCAD++](https://gitlab.com/qub_femg/machine-learning/mfcad2-dataset) (QUB, MIT License) ya hace lo esencial:
**generar piezas paramétricas y etiquetar caras en el momento de creación** (labels en el STEP).

Eso **no se puede “patentar”**: es el método estándar de datasets sintéticos CAD.
Lo que sí debe ser tuyo es la **implementación concreta**, el **formato de salida** y las **decisiones de diseño**.

### Qué hace MFCAD++ (referencia, no plantilla)

| Aspecto | MFCAD++ | MFGEN |
|---------|---------|-------------------|
| Kernel booleano | `BRepFeat_MakePrism` + sketch en cara | `BRepAlgoAPI_Cut` / `Fuse` + sólido herramienta |
| Tracking labels | `map_from_shape_and_name` + `Modified` | `LabeledShape` + `_relabel_after_op` |
| Profundidad ciega | ray–triangle con **numba** | sampling directo sobre stock (por ahora) |
| Parámetros | módulo global `parameters.py` | `StockDims` + constantes por feature |
| Salida | STEP con índice en cara | STEP **+** `*_detailed.json` (schema GNN) |
| Clases | 24 (+ `through_hole`, `round`, `Oring`…) | **16 klassen MFCAD** (+ futuras propias) |
| Passages hex | `6sides_passage` / `6sides_pocket` | `hexagonal_*` (geometría distinta) |

### Reglas para no copiar código

1. **Usar MFCAD++ solo como especificación geométrica** (“un rectangular_pocket es un hueco ciego rectangular en una cara”).
2. **No copiar archivos** (`machining_features.py`, `shape_factory.py`, etc.) ni renombrarlos.
3. **Reimplementar cada feature** con la API de MFGEN (`make_tool` + `MachiningFeature`).
4. **Parámetros y rangos propios** (clearances, tamaños mínimos, distribuciones).
5. **README con atribución MIT** si consultamos su repo como referencia.
6. **Tests visuales + JSON** por feature antes de pasar al siguiente.

> Nota legal: MFCAD++ es MIT → fork con copyright es legal.
> Tu objetivo es **originalidad académica**, no solo cumplir la licencia.

---

## Las 16 klassen (orden de implementación)

Objetivo: paridad con `GNN/checkpoints/label_encoder.json`.

| Fase | Feature | Tipo | Dificultad | Estado |
|------|---------|------|------------|--------|
| 0 | Infraestructura (`LabeledShape`, JSON, STEP, batch) | — | — | ✅ hecho |
| 1 | `stock` | base | trivial | ✅ hecho |
| 1 | `rectangular_pocket` | blind / cut | baja | ✅ hecho |
| 2 | `rectangular_passage` | through / cut | media | ✅ |
| 2 | `triangular_passage` | through / cut | media | ✅ |
| 2 | `hexagonal_passage` | through / cut | media-alta | ✅ |
| 3 | `rectangular_through_slot` | through / cut | media | ✅ |
| 3 | `triangular_through_slot` | through / cut | media | ✅ |
| 3 | `rectangular_blind_slot` | blind / cut | media | ✅ |
| 4 | `rectangular_through_step` | through / cut | media | ✅ |
| 4 | `slanted_through_step` | through / cut | alta | ✅ |
| 4 | `two_sided_through_step` | through / cut | alta | ✅ |
| 4 | `rectangular_blind_step` | blind / cut | media | ✅ |
| 4 | `triangular_blind_step` | blind / cut | media-alta | ✅ |
| 5 | `triangular_pocket` | blind / cut | media | ✅ hecho |
| 5 | `hexagonal_pocket` | blind / cut | media-alta | ✅ hecho |
| 6 | `chamfer` | edge / fillet | alta (OCC frágil) | ✅ hecho |

**Criterio de “hecho” por feature:** `make_one.py --feature X` → JSON válido → al menos 1 cara con label `X` → carga en `graph_dataset.py`.

---

## Fases del proyecto

### Fase A — Fundamentos (✅ completada)
- [x] Ground-truth vía boolean ops (sin regelbasiert)
- [x] Export STEP + `*_detailed.json`
- [x] Demo + batch multiprocessing
- [x] Validación con GNN `graph_dataset.py`

### Fase B — Through features (passages + slots) ✅
- [x] `rectangular_passage`
- [x] `triangular_passage`
- [x] `hexagonal_passage`
- [x] `rectangular_through_slot`
- [x] `triangular_through_slot`
- [x] `rectangular_blind_slot`

### Fase C — Steps ✅
- [x] `rectangular_through_step`
- [x] `two_sided_through_step`
- [x] `slanted_through_step`
- [x] `rectangular_blind_step`
- [x] `triangular_blind_step`

### Fase D — Pockets restantes + chamfer ✅
- [x] `triangular_pocket`, `hexagonal_pocket`, `chamfer`

### Fase F — Paridad MFCAD++ completa (24 klassen) ✅
- [x] `through_hole`, `blind_hole`
- [x] `circular_through_slot`, `circular_end_pocket`
- [x] `circular_blind_step`
- [x] `v_circular_end_blind_slot`, `h_circular_end_blind_slot`
- [x] `Oring`, `round`

### Fase G — Features MFGEN (más allá de MFCAD++)
- [x] `pentagonal_passage`, `pentagonal_pocket`
- [x] `freeform_passage`, `freeform_pocket` (polígonos irregulares 5–8 lados)
- [x] `pocket_with_chamfer` (pocket + chaflán interior)
- [x] `slanted_through_hole`
- [ ] `passfeder` (keyway — pendiente)
- [ ] Colocación en cualquier cara (no solo +Z)
- [ ] NURBS / superficies libres (siguiente iteración)
- [ ] Puente opcional Siemens NX

### Fase H — Holes compuestos ISO 14649 ✅
- [x] `counterbore_hole`, `countersink_hole`, `counterdrilled_hole`, `taper_hole`

### Fase I — Pockets/bosses/slots CAM ✅
- [x] `passfeder_form_a/b/c` (DIN 6885 keyseat), `boss` (fuse), `pocket_with_island` (+ label `island`: cylinder/box/polygon/star/organic; showcase → `make_island_showcase.py`)
- [x] `t_slot`, `rib` — `open_slot` removed (duplicate of `rectangular_blind_slot`, now +X/+Y)
- [x] `inner_chamfer`, `inner_fillet`

### Fase J — Torneado (stock cilíndrico) ✅
- [x] `StockDims.shape = "cylinder"` + `--stock cylinder` en `make_one.py`
- [x] `outer_round` — reducción OD en un tramo Z
- [x] `groove` — ranura estrecha en OD
- [x] `face_turn` — refrentado del extremo +Z
- [x] `thread` — rosca externa (surcos helicoidales aproximados)

### Fase E — Dataset a escala
- [ ] Combos random de 1–N features (orden de aplicación como MFCAD++ pero lógica propia)
- [ ] Validador de integridad (n caras, labels presentes, no colisiones imposibles)
- [ ] Generar N=10k / 100k → apuntar a `MFGEN/output/`
- [ ] Entrenar GCN y comparar con `labelsRB_detailed_3`

### Fase F — Extras (post-16, opcional) → ver Fase G arriba

---

## Cómo implementar cada feature (patrón MFGEN)

```python
@register
class RectangularPassage(MachiningFeature):
    name = "rectangular_passage"
    operation = "cut"

    def make_tool(self, dims, rng):
        # 1. Elegir orientación (X/Y/Z through)
        # 2. Construir prisma que atraviese todo el stock + margen
        # 3. Posición random con clearance
        return tool_solid
```

No hace falta `_bound_inner`, numba ni `BRepFeat_MakePrism`: el **mismo resultado geométrico** con otro camino.

---

## Estándares DIN/ISO (dimensiones CAM-realistas)

Modo `--dim-mode standards` (default) | `random` (MFCAD-like) | `mixed` (75/25).

| Fase | Features | Tabla | Estado |
|------|----------|-------|--------|
| 1 | `through_hole`, `blind_hole`, `slanted_through_hole`, `passfeder`, `circular_end_pocket`, `circular_blind_step` | ISO 273, DIN 6885, R10, fresas | ✅ |
| 2 | `counterbore_hole`, `countersink_hole`, `counterdrilled_hole`, `Oring` | ISO 4762/10642, ISO 3601 | ✅ |
| 3 | `thread`, pockets/slots rectangulares | ISO 261, R10 + fresas | ✅ |
| 4 | turning (`groove`, `outer_round`, …) | DIN 509, ISO R20, R10 | ✅ |

Código: `generator/standards/`.

---

## Próximo paso concreto

**Fase E:** validador, batch 10k+, extender `label_encoder` del GNN para las 24+ klassen.
**Estándares:** fases 1–4 completadas (`--dim-mode standards` cubre todo el catálogo).
