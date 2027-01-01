<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# eRacing-Lab RS ULTIMATE Gen 2 — open-source reference CAD

<p align="center">
  <a href="https://github.com/gumyr/build123d"><img alt="CAD: build123d" src="https://img.shields.io/badge/CAD-build123d-19457D?style=flat-square&labelColor=BCC4CC"></a>
  <a href="https://github.com/FortneyManufacturingLLC/fortney-cad"><img alt="Toolkit: fortney-cad v0.1.4" src="https://img.shields.io/badge/toolkit-fortney--cad%20v0.1.4-19457D?style=flat-square&labelColor=BCC4CC"></a>
  <img alt="Platform: 11 extrusions, 1100 x 1390 x 170 mm" src="https://img.shields.io/badge/platform-1100%20%C3%97%201390%20mm%20%C2%B7%2011%20extrusions-19457D?style=flat-square&labelColor=BCC4CC">
  <img alt="Chassis fit: 684-826 x 1020-1100 mm" src="https://img.shields.io/badge/actuator%20spacing-684--826%20%C3%97%201020--1100%20mm-2F855A?style=flat-square&labelColor=BCC4CC">
  <a href="LICENSE"><img alt="License: CERN-OHL-S-2.0" src="https://img.shields.io/badge/license-CERN--OHL--S--2.0-2F855A?style=flat-square&labelColor=BCC4CC"></a>
</p>

**Live viewer:** <https://fortneymanufacturingllc.github.io/rs-ultimate/>

> **Unofficial community reference.** This repository is an independent,
> open-source parametric reference CAD reconstruction of the **eRacing-Lab
> RS ULTIMATE Gen 2** 6DOF motion platform (full kit). It is not affiliated
> with, sponsored by or endorsed by eRacing-Lab. "eRacing-Lab", "RS ULTIMATE",
> "RS COMPETITION", "Omni Pod" and related marks belong to their respective
> owner and are used only to identify the product this project documents. See
> [`TRADEMARKS.md`](TRADEMARKS.md).

This is a **best-effort reference model**: eRacing-Lab does not publish vendor
CAD, so the actuators and hardware are parametric blockouts while the
aluminium extrusion platform follows the published profile drawings closely.
Everything is an editable build123d model. It was written to answer "what is
the RS ULTIMATE made of, how do its 40-series aluminium extrusions fit
together, and how does it adapt to different cockpits?"

- **Aluminium extrusion platform** (from eRacing-Lab's published RS COMPETITION
  profile drawing): 11 cut 40-series extrusions (A-E) + corner brackets + the
  countersunk upper-layer fixing holes, footprint **1100 x 1390 mm**, frame
  height **130 mm** to the D-beam top / **170 mm** to the E-rail top.
- **Complete mechanical kit**: platform + 4 sliding plates, 4 slick-tyre rings,
  4 suspension pucks, Omni Pod pivot, pivot bridge, **7 identical RS actuators**
  (80 x 80 x 580 mm each: 4 vertical + 2 Traction-Loss + 1 Surge) and their
  mounts: **53 solids, 1100 x 1390 x 780 mm**.  All 7 actuators are the same RS
  unit (as on eRacing-Lab's own renders) and are modelled as two solids &mdash; a
  cylinder assembly (body, motor mount, 80 mm servo) and a piston rod with a
  conical rubber foot.  The vertical actuators stand the foot in the red
  suspension puck sockets; the horizontal ones have the same foot captured in
  wide clevis forks.
- **Electronics blockouts**: Thanos AMC controller, 7 servo drivers and power
  unit (display layout behind the platform; 62 solids in total).
- **Chassis adaptation**: adjustable vertical-actuator spacing (CAD
  `with_spacing` / `actuator_spacing_*`, and live spacing sliders in the
  viewer), cockpit presets, fit reports and a chassis reference overlay.
- **Interactive 3D viewer**: [`docs/index.html`](docs/index.html) (GitHub Pages
  artifact) with 20 toggleable layers, two finishes, ten presets, 6-DOF pose +
  actuator-spacing sliders and explode.

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and Python 3.11+.

```powershell
uv sync
uv run pytest -q
uv run python -m rs_ultimate.export
```

```python
from rs_ultimate import (
    RS, build_assembly, build_platform_assembly, build_unique_parts, bom,
)

platform = build_platform_assembly()          # 19 solids: 11 extrusions + 8 brackets
kit = build_assembly()                        # 53 solids, 1100 x 1390 x 780 mm
kit_e = build_assembly(include_electronics=True)   # 62 solids (+ controller, 7 drivers, PSU)
parts = build_unique_parts()                  # 20 unique part designs, local frames
rows = bom()                                  # full BOM

# Adapt to a cockpit: move the vertical actuators (and the pucks/rings under them)
custom = RS.with_spacing(800.0, 1080.0)       # L-R 800 mm, F-R 1080 mm (validated)
kit_custom = build_assembly(custom)
```

Assembly frame: **+X** across the platform (right), **+Y** toward the rear of
the cockpit (front = -Y), **+Z** up; origin at the centre of the bottom layer's
underside on the ground.

## The aluminium extrusion platform

From the official **RS COMPETITION "Aluminum Profile requirement"** drawing
(also linked from the RS ULTIMATE product page):

| Mark | Profile | Length | Qty | Layer | Role |
|---|---|---|---:|---|---|
| A | `40120` (40 x 120) | 1100 mm | 4 | bottom | Front and rear sleds: two beams, 40 mm gap (280 mm deep sleds) |
| B | `40160` (40 x 160) | 500 mm | 1 | bottom | Centre crossmember between the C rails |
| C | `4080` (80 x 40) | 830 mm | 2 | bottom | Longitudinal rails, 500 mm clear gap |
| D | `40160` (40 x 160) | 930 mm | 2 | upper | Cross beams, 900 mm clear gap |
| E | `4080` (80 x 40) | 1220 mm | 2 | upper | Longitudinal rails, 420 mm clear gap; 16 countersunk fixing holes |
| - | corner brackets | - | 8 modelled (12 supplied) | bottom | 8 positions drawn in the official top view |

- Bottom layer: `280 + 830 + 280 = 1390 mm` long, `1100 mm` wide, 40 mm thick.
- Upper layer: `160 + 900 + 160 = 1220 mm` long (E rails flush with the D-beam
  ends), `930 mm` wide, 80 mm thick.  E rails sit on the D beams; at each of
  the four crossings the E rail has four counterbored holes (2 x 2) for direct
  bolting — the drawing's "pre-drilled countersunk hole for upper layer ...
  without corner brackets".
- The 16 upper-layer corner brackets supplied in the pack are not located by
  any public drawing; they are carried in the BOM only.

Vertical stack (Z, mm): bottom layer 0-40, corner brackets 40-48, sliding
plates 40-45, slick rings 45-90, D beams 90-130, pivot bridge 122-130, E rails
130-170, suspension pucks 130-200, vertical actuator rods 200-415 (foot at the
puck top, upper rod hidden in the body at rest), vertical cylinder assemblies
318-780 (front cap 318, motor top 780; trunnion at 650).

### Reusable profiles

`rs_ultimate.profiles` gives four 40-series T-slot profiles with any cut length
(`extrude_profile(name, length_mm)`; cross-section in XY, length along +Z):

| Profile | Section (mm) | Slots | Section area (mm²) | Used in |
|---|---|---|---:|---|
| `4040` | 40 x 40 | 4 | 666.033071 | generic 40-series chassis overlays |
| `4080` | 80 x 40 | 6 | 1,262.264889 | platform C rails + E rails |
| `40120` | 120 x 40 | 8 | 1,858.385596 | platform A sleds; TK Racing Pro chassis overlay |
| `40160` | 160 x 40 | 10 | 2,454.819744 | platform B crossmember + D beams; P1X Pro / TR160 overlays |

All four are members of the same 40-series family (40 mm modules, 2° drop-lock
faces).  The `40160` section is synthesised from the 4040 module by
`profile_sections._family_section(4)`; the 2-module call reproduces the 4080
within 0.03 mm².

## Chassis adaptation

The RS ULTIMATE has no cockpit of its own: the four vertical RS actuators are
clamped to the cockpit's 40-series base frame and the platform sits under it.
eRacing-Lab's published requirement for that interface:

- vertical actuators **left-right: 660-830 mm**, **front-rear: 1020-1100 mm**;
- a cockpit with a **40-series aluminium base frame** (Sim-Lab P1-X Pro /
  P1-X Ultimate / GT1 / GT2 / TR1; Trak Racer TR160S / TR120S / TR80S; ASR
  Pro / 4 / 3 / K; DIY frames).

`rs_ultimate.chassis` turns this into parameters and checks:

```python
from rs_ultimate.chassis import (
    CHASSIS_PRESETS, ChassisSpec, check_chassis, build_chassis_overlay,
    build_with_chassis,
)

report = check_chassis(CHASSIS_PRESETS["tk-racing-pro"])
report.ok                      # True if there are no errors
for check in report.checks:    # [ok] / [note] / [warning] / [error]
    print(check.status, check.name, check.message)

overlay = build_chassis_overlay(CHASSIS_PRESETS["sim-lab-p1x-pro"])
rs_on_tk = build_with_chassis(CHASSIS_PRESETS["tk-racing-pro"])  # kit + chassis overlay
```

**Adjustable parameters** (`RSParams` / `ChassisSpec`):

| Parameter | Default | Meaning |
|---|---:|---|
| `actuator_spacing_x_mm` | 752 | Left-right vertical actuator spacing. Moves the 4 pucks, slick rings and vertical actuators with it. |
| `actuator_spacing_y_mm` | 1020 | Front-rear vertical actuator spacing. |
| `spacer_mm` (`ChassisSpec`) | 0 | Fitted 40 mm universal actuator spacers (0, 40, 80, 120 or 160 mm). |
| `side_profile`, `cross_profile` | `4040` | 40-series profile of the cockpit base rails / crossmembers. |
| `rail_centre_x_mm`, `length_mm`, `rail_centre_y_mm` | 280, 1400, 0 | Side-rail centrelines and length in the platform frame. |
| `crossmember_centres_y_mm` | `()` | Y positions of chassis crossmembers (drawn in the overlay / checked). |

The sliding plates stay bolted to the bottom-layer A sleds; the slick rings
travel across them.  The model's realisable ranges (keeping the Ø104 puck and
slick ring on the D beam, clear of the E rails and on the sliding plate) are:

| Axis | eRacing-Lab spec | This model's geometry | Effective range |
|---|---|---|---|
| L-R (`x`) | 660-830 mm | 684-826 mm | **684-826 mm** |
| F-R (`y`) | 1020-1100 mm | 1004-1116 mm | **1020-1100 mm** |

eRacing-Lab's 660-830 mm L-R range is wider than this reference geometry can
realise at the 660 mm extreme: there the Ø104 suspension puck would overlap
the E-rail outer face (X = 290 mm).  `RS.with_spacing(660, 1040)` raises a
`ValueError` explaining this; `check_chassis()` reports it as an error with
the realisable range.  If you need 660-690 mm, plan to move the slick
hardware or trim the platform geometry — the parameters are there.

**Presets** (`CHASSIS_PRESETS`):

| Key | Cockpit | Side rail | Rail centres (X) | Length | Crossmembers | Source |
|---|---|---|---:|---:|---|---|
| `generic-40-series` | Template DIY frame | 4040 | ±280 mm (600 wide) | 1400 mm | 3 (4040) | template values, edit to suit |
| `tk-racing-pro` | TK Racing Pro / Elite / Fortney `sim-rig` | 40120 | ±270 mm (580 wide) | 1450 mm | 3 (40120) at Y -705 / -255 / +705 | Fortney `tk-racing-pro` reference CAD |
| `sim-lab-p1x-pro` | Sim-Lab P1X Pro | 40160 | ±270 mm (580 wide) | 1350 mm | not published | Sim-Lab published dimensions (1350 x 580 mm, 160 x 40 base) |
| `trak-racer-tr160` | Trak Racer TR160 / TR160S | 40160 | ±270 mm (580 wide) | 1400 mm | not published | Trak Racer 160 x 40 base, 580 x 1400 mm |

**Fit checks** (`check_chassis(spec)` / `check_all_presets()`):

1. actuator spacing against eRacing-Lab's published range and the platform's
   realisable range;
2. clearance between the 80 mm actuator body (and 84 mm mount block) and the
   outer face of each side rail, plus how many 40 mm universal spacers the
   gap suggests (e.g. the TK Racing Pro leaves 46 mm → one 40 mm spacer);
3. whether the side rails run past all four actuator corners;
4. whether the chassis side rails sit over the platform's E rails
   (X 210-290 mm) so the cockpit is supported;
5. chassis length vs the 1390 mm platform;
6. crossmember placement inside the rails;
7. warnings for invalid spacer stacks (not a multiple of 40 mm, or thicker
   than the available gap).

Committed results live in `exports/chassis/` (`<preset>-fit.json`,
`<preset>-overlay.step`, `tk-racing-pro-on-platform.step`,
`chassis-fits.json`).  All four presets pass at their default spacing.

## 6-DOF motion + actuator-spacing sliders in the viewer

The interactive viewer has a **6-DOF motion & actuator spacing** panel: six
normally-centred pose sliders that move the rig through the real actuator
strokes, plus two setup sliders that place the four vertical actuators (with
their pucks and slick rings) anywhere in the chassis-fit range so you can check
clearance for your own cockpit.

| Slider | Range (pure axis) | Driven by |
|---|---|---|
| Heave (up/down) | ±75 mm | 4 vertical actuators, 150 mm stroke |
| Pitch (lean back / nose down) | ±8.4° at 1020 mm, shrinking to ±7.8° at 1100 mm | front vs rear vertical actuator pair (±spanY/2) |
| Roll (right down / left down) | ±11.4° at 752 mm; ±12.55° at 684 mm, ±10.4° at 826 mm | left vs right vertical actuator pair (±spanX/2) |
| Surge (fore/aft) | ±50 mm | Surge actuator, 100 mm working stroke |
| Sway (left/right) | ±50 mm | 2 Traction-Loss actuators at Y = ±255 mm |
| Yaw (traction loss) | ±10° (20° total) | 2 Traction-Loss actuators in opposite directions |
| Actuator spacing, left-right | 684–826 mm (default 752) | moves the 4 vertical actuators + pucks + slick rings on the D beams |
| Actuator spacing, front-rear | 1020–1100 mm (default 1020) | same, along the D beams |

- **Coupled limits:** every pose is checked against all 7 actuator strokes.
  The four vertical actuators are limited by
  `|heave ∓ pitchW ∓ rollW| ≤ 75 mm` at the pucks (`pitchW = (spanY/2)·pitch`,
  `rollW = (spanX/2)·roll`, radians).  The 2 TL and 1 Surge actuators use the
  exact geometric extension: the rod end follows the upper layer while the
  cylinder pivots about its fixed trunnion 450 mm behind the neutral rod end,
  and `||rod end′ − trunnion| − 450| ≤ 50 mm`.  Drag one slider and the others
  stay put until a stroke is reached; continuing the drag then pulls the
  conflicting sliders back toward centre.  Example: full lean back (8.4°), then
  drag Heave up — pitch returns linearly to 0° by +75 mm heave.
- **Spacing-aware kinematics:** the spacing sliders move the four vertical
  actuators, suspension pucks and slick rings over the D beams.  The solver,
  the pivot plane transforms and the per-corner rod anchors all use the current
  spacing: pure pitch/roll travel shrinks or grows with it (the slider ranges
  update live from `tools/motion.js`'s `limits(values)` hook), and changing the
  spacing pulls an already-leaning pose back inside the new 150 mm stroke
  limits.  The allowed range (684–826 × 1020–1100 mm) is the reference
  geometry's realisable range inside eRacing-Lab's 660–830 × 1020–1100 mm
  chassis requirement (pucks stay on the D beams and clear of the E rails).
  Pose presets keep the current spacing; *Reset pose + default spacing*
  returns both to neutral.
- **What moves (all 7 actuators are the same two-piece RS unit):**
  - **Vertical actuators:** the 4 cylinder assemblies rise, pitch and roll with
    the rig (`rig_corner_*` groups, including the spacing offset); their 4
    piston rods + conical feet stay anchored on the red suspension pucks but
    take the rig rotation (`rod_*` groups), so the rods telescope **and stay
    collinear with the tilted cylinder** (no kink at the front cap).
  - **TL and Surge actuators:** each cylinder assembly pivots about its fixed
    motor-end trunnion while its piston rod + conical foot follows the
    upper-layer clevis and stays collinear with the body, so the rod both
    swings and telescopes.
  - **Upper layer** (`upper` / `upper_corner_*`): D/E rails, **black slick
    rings**, pucks, upper clevises and vertical actuator rods follow
    surge/sway/yaw; the per-corner nodes add the spacing offset.
  - **Centre** (`centre`): the Slick Pod (Omni Pod) and pivot bridge follow
    lateral sway and yaw, but stay on the B crossmember in surge — the upper
    layer slides fore-aft over the pivot bridge.  This also keeps the central
    pod/bridge clear of the fixed surge motor-end riser.
  - **Rig** (`rig` / `rig_corner_*`): the vertical actuator bodies and the
    `chassis_overlay` base frame additionally follow heave/pitch/roll about the
    actuator-foot plane (Z = 200 mm).
  - **Static:** bottom layer, corner brackets, sliding plates, lower mounts
    (TL saddles, surge riser), electronics.
- **Collision allowances (why the centre and mounts clear):** the horizontal
  actuators swing in plan as the upper layer moves (TL up to ~11°, surge up to
  ~13°), so their mount blocks sweep ~48 mm around the trunnion: the TL saddle
  cheeks sit at ±50 mm, the surge riser cheeks at ±52 mm, and the TL/surge
  clevis forks have a 72 mm gap for the Ø53 conical foot.  The surge actuator
  axis is at Z 174 mm (body 4 mm and mount block 2 mm above the D beams /
  pivot bridge top at 130 mm).  The suspension puck has a wide conical seat
  (Ø24 → Ø44 at the top) so the vertical rod's conical foot can tilt with its
  cylinder without cutting into the puck.  Checked with boolean intersections
  over extreme and random poses (only the intentional rod-inside-cylinder
  overlap remains).
- **Simplifications:** the Omni Pod and pivot bridge follow sway + yaw only
  (the real Slick Pod slides on its rods; the upper layer is assumed to slide
  fore-aft over the bridge pad in surge); the vertical foot ball-joint is
  modelled as a pure rotation about the puck point (the rigid-rig rotation
  shifts the body foot a few millimetres sideways at full tilt, absorbed by the
  suspension in reality); the actuators are linear (no motor spin).  Fine for
  envelope/clearance checks.
- **Chassis overlay:** the TK Racing Pro base frame is mounted at **RS Z 300**
  (its underside 130 mm above the E-rail tops, clamped along the vertical
  actuator bodies — matching `rs_ultimate.attach`).  It clears the pucks
  (top RS Z 200) and E rails through the whole heave/pitch/roll envelope and
  every spacing: at heave −75 its underside is still at 225 mm, and the tilted
  40120 frame keeps at least ~25 mm to the pucks / E rails at the worst
  combined lean/roll.  The previous 50 mm-above-E-rails position (RS Z 220)
  collided by ~55 mm at full lean + heave; the viewer now shows the frame
  staying clear at every pose.
- **Presets:** *Pose: full lean back (8.4°)*, *Pose: heave up (+75 mm)*,
  *Pose: yaw right (10°)*, *Spacing: 826 × 1100 mm (max)* and
  *Spacing: 684 × 1020 mm (min)* jump to poses/spacings; *Reset pose + default
  spacing* (or double-clicking a slider) re-centres.  Non-default slider values
  are stored in the URL (`m_heave=…`, `m_pitch=…`, `m_spanX=…`, `m_spanY=…`)
  and restored on reload.

Implementation: the sliders are a generic `motion` feature of
[`hardware-viewer`](https://github.com/FortneyManufacturingLLC/hardware-viewer)
(range inputs + per-layer motion groups + an embedded driver script, with
optional `limits(values)` dynamic slider ranges, `keep`-on-preset and grouped
setup sliders).  The RS-specific kinematics live in
[`tools/motion.js`](tools/motion.js): constants (matching `RSParams`), the
cyclic-projection `constrain` solver, the rigid `matrix(group, values)`
transforms (including the spacing offsets and per-corner rod anchors) and the
stroke/spacing `status` read-out.  `tests/test_motion_js.py` checks the
constants against `RSParams` and runs the solver in Node (including the lean-back
→ heave example, spacing extremes and 1000 random drags with spacing changes).

## Mounting under the TK Racing Pro rig

`rs_ultimate.attach` places the kit in the **TK Racing Pro** assembly frame
(`../tk-racing-pro`, used by the `tk-racing-pro` viewer) and splits the
mechanical kit into the two viewer layers:

| Viewer node | Contents | In the rig frame |
|---|---|---|
| `rs_vertical_actuators` | 8 solids: 4 vertical cylinder assemblies + 4 piston rods | bodies Z 18..480, rods Z -100..115, centred at XY (-86, 215), (666, 215), (-86, 1235), (666, 1235) |
| `rs_bottom_assembly` | 45 solids: extrusion platform + brackets, sliding plates, slick tyres, pucks, Omni Pod, pivot bridge, 2 TL + 1 Surge actuators (each body + rod) and mounts | Z -300..-84, X -260..840, Y 30..1420 |

```python
from rs_ultimate.attach import rs_nodes_in_tk_frame, TK_RACING_PRO_OFFSET_MM

TK_RACING_PRO_OFFSET_MM          # (290, 725, -300): RS origin in the rig frame
nodes = rs_nodes_in_tk_frame()   # {"rs_vertical_actuators": [8 Parts], "rs_bottom_assembly": [45 Parts]}
```

The rig's 40-series base frame (580 x 1450 x 120 mm, 40120 rails) is carried
by the four vertical RS actuator bodies, whose piston rods stand on the
suspension pucks at the platform corners: the 80 mm actuator bodies run
alongside the rig's base side rails with a 46 mm gap (one 40 mm eRacing-Lab
universal spacer).  The rig base frame underside sits at **RS Z 300** (130 mm
above the platform's E-rail tops, `RSParams.z_mounted_base_mm`), so the frame
(RS Z 300..420) overlaps the vertical actuator front cap/body (RS Z 318..780)
for clamping, and clears the highest bottom-layer item (surge mount block top
at RS Z 216) as well as the whole motion envelope: heave −75 brings the
underside to 225 mm (25 mm above the pucks, top RS Z 200), and a sweep of the
tilted 40120 frame (which overhangs the actuator rows to Y ±725) over every
heave/pitch/roll/spacing combination keeps at least ~25 mm to the pucks and
E rails.  The older 50 mm-above-E-rails position (RS Z 220) was ~55 mm short
at full lean + heave; the "resting on the E rails" height (offset Z = −170)
would even cut the surge actuator with the middle crossmember.  In X/Y the rig
base side rails sit directly above the E rails' outer bands (RS X ±250..290),
matching the `tk-racing-pro` chassis overlay preset.  Boolean intersection
against every TK Racing Pro rig node reports no overlaps (in fact no bounding
boxes overlap).  `check_chassis(CHASSIS_PRESETS["tk-racing-pro"])` describes
the clamp/clearance geometry (46 mm gap, one 40 mm spacer).

**Adding a cockpit**: copy a preset's `ChassisSpec` in `src/rs_ultimate/chassis.py`
with your rail profile, centreline, length, crossmembers and actuator spacing,
then run `check_chassis()` and (optionally) `uv run python -m rs_ultimate.export`.

## What the kit contains

| Part key | Qty modelled | Basis |
|---|---:|---|
| `extrusion-40120-1100`, `extrusion-40160-500`, `extrusion-4080-830`, `extrusion-40160-930`, `extrusion-4080-1220` | 4, 1, 2, 2, 2 | official profile drawing (A-E) |
| `corner-bracket` | 8 (12 supplied) | drawn positions; flat triangular gusset, approximate shape |
| `sliding-plate` | 4 | approx. 530 x 259 x 5 mm, R55/R25 corners, 8 holes |
| `slick-tire` | 4 | approx. Ø104 flange / Ø90 body / Ø40 bore, 45 mm tall |
| `suspension-puck` | 4 | approx. Ø104 x 70 mm damper body, rod socket, 4 bolts |
| `omni-pod` | 1 | approx. end blocks, 2 carbon rods, carriage, pivot post |
| `pivot-bridge` | 1 | approx. 460 x 120 x 8 mm plate, Ø40 pivot bore |
| `rs-actuator-body` | 7 | the same clean-room RS cylinder assembly on all 7 actuators: front cap, grooved 80 x 80 body, mount block, 80 mm flange motor, rear cap (local Z 118..580 mm) |
| `rs-actuator-rod` | 7 | the same RS piston rod + conical rubber foot on all 7 actuators, local foot tip at 0, foot Ø53 x 30 mm, Ø16 rod to 215 mm (hides in the body through the stroke) |
| `tl-clevis`, `tl-saddle` | 2, 2 | TL clevis forks (72 mm gap for the Ø53 foot) on the E rails; motor-end cradles on the C rails (cheeks at ±50 mm so the block can swing) |
| `surge-clevis`, `surge-riser` | 1, 1 | foot-capture clevis fork (72 mm gap) on the front D beam; motor-end riser on B (trunnion at Z 174, cheeks at ±52 mm) |
| `amc-controller`, `servo-driver`, `power-unit` | 1, 7, 1 | electronics blockouts (display layout) |

Published actuator data used: 80 x 80 x 580 mm, 7.3 kg, 150 mm stroke, 250 mm/s,
80 mm flange 750 W servo, 180 kg vertical / 80 kg horizontal push-pull,
haptics 0-300 Hz, 110-220 V.  Suspension puck centres default to the published
**752 x 1020 mm** (rear / side views of the RS COMPETITION dimension drawing).

## Fidelity and caveats

**From eRacing-Lab's drawings / product data:** extrusion schedule A-E and
lengths, 1100 x 1390 mm footprint, 130 mm height (D top) / 170 mm (E top),
752 x 1020 mm default puck centres, E-to-D countersunk hole placement
(approximate 2 x 2 pattern), actuator envelope, chassis compatibility ranges.

**Approximate — visualisation only, not for fabrication:**

- RS actuators are clean-room parametric blockouts (no vendor STEP exists
  publicly; no openly licensed SFX-100/150 full-actuator CAD could be vendored
  — GrabCAD's SFX-100 model is SolidWorks-only and login-gated, SimFeedback
  publishes STL prints only, and eRacing-Lab's RS actuators are their own
  80 x 80 x 580 mm design rather than literal SFX-150s).
- Slick hardware, Omni Pod, pivot bridge, corner brackets and mounts are
  simplified shapes measured from renders.
- Horizontal actuator placement is reconstructed from renders: TL actuators
  along X at Y = ±255 mm between the bottom layer and E rails; surge actuator
  along Y on the centreline at Z = 174 mm passing over the D beams and pivot
  bridge (2 mm clearance at the mount block, 4 mm at the body), with modelled
  clevis and riser.
- Electronics are box-level blockouts in a display layout; cables, bolts and
  T-nuts (139 M8 fasteners per kit) are not modelled.
- The vertical actuators are shown with their piston-rod feet seated in the
  suspension pucks at the platform corners; in a real installation their
  cylinder bodies are clamped to the cockpit frame (the chassis overlay shows
  where that frame sits).
- Horizontal actuator placement is assumed: the surge actuator axis sits at
  Z 174 mm (2 mm above the pivot bridge / D-beam top for the mount block,
  4 mm for the body) so it clears the centre hardware through the full stroke.
- All 7 actuators are the same RS unit (same cylinder assembly and same piston
  rod with conical rubber foot), as shown on eRacing-Lab's RS ULTIMATE / RS
  SOLO renders; the horizontal ones are captured in wide clevis forks rather
  than the puck sockets.  The two-piece split (foot tip at Z 0, front cap at
  118 mm, motor-mount block centred at 450 mm, rod top at 215 mm) is an
  estimate: published data only gives the 80 x 80 x 580 mm envelope, 150 mm
  stroke (100 mm used on the horizontal actuators) and the conical foot.  In
  the static CAD the two pieces are separate solids at mid-stroke, with 88 mm
  (foot top 30 → front cap 118) of Ø16 rod exposed.
- In the viewer the vertical rods rotate with their cylinder about the puck
  contact point; the rigid rig rotation moves the cylinder's foot plane a few
  millimetres sideways at full pitch/roll (e.g. ~7 mm at 11.4° roll), which a
  real suspension puck / ball joint absorbs and the model ignores.
- The horizontal actuator kinematics assume the motor-mount block (trunnion)
  is fixed to the lower layer and the foot pivots in the upper clevis at the
  neutral rod-end position; in the real kit the actuator bodies are clamped to
  the cockpit/chassis, so this is a best-effort visualisation of the same
  extension/compression geometry.
- Chassis presets for P1X Pro / TR160 use published overall base dimensions
  only; crossmember positions are not published and are left empty.
- "Red on Black" and "All Black" share geometry; only viewer colours differ.

One small intended overlap remains: the Ø10 trunnion pin of the surge riser
passes through the surge motor-mount block (hidden inside it).

## Exports

| File | What it is |
|---|---|
| `exports/rs-ultimate-platform.step` | Aluminium extrusion platform only: 19 solids (11 extrusions + 8 brackets) |
| `exports/rs-ultimate.step` | Complete mechanical kit: 53 solids, 1100 x 1390 x 780 mm |
| `exports/rs-ultimate-with-electronics.step` | Mechanical kit + controller, 7 drivers, power unit: 62 solids |
| `exports/parts/<part-key>.step` | One STEP per unique part design (20 files) |
| `exports/chassis/<preset>-overlay.step` | Cockpit base-frame reference overlay(s) on the upper layer |
| `exports/chassis/<preset>-fit.json` | Per-preset fit report |
| `exports/chassis/tk-racing-pro-on-platform.step` | RS platform + TK Racing Pro chassis overlay (58 solids) |
| `exports/chassis/chassis-fits.json` | All preset fit reports |
| `exports/metrics.json`, `exports/bom.json` | Volumes, envelopes, spacing limits, BOM |
| `exports/rs-ultimate-viewer.html`, `docs/index.html` | Self-contained interactive viewer (same page) |
| `models/rs-ultimate-red-black.glb`, `models/rs-ultimate-all-black.glb` | Viewer colourway GLBs (32 nodes: 4 vertical stations split per corner) |
| `viewer.json` | Viewer manifest (2 finishes, 64 layer entries / 20 sidebar layers, 10 presets, 8 motion sliders) |

Regenerate exports and the viewer:

```powershell
uv run python -m rs_ultimate.export
uv run python tools/generate_viewer.py
python ../hardware-viewer/tools/build_viewer.py viewer.json
```

`exports/` is committed; the `CAD` workflow reruns `python -m rs_ultimate.export`
and fails if the committed STEP or JSON files are stale.

## Repository layout

| Path | What it is |
|---|---|
| `src/rs_ultimate/params.py` | Dimensions, published profile schedule, actuator-spacing validation |
| `src/rs_ultimate/profiles.py`, `profile_sections.py` | 4040 / 4080 / 40120 / 40160 builders and 2-D sections |
| `src/rs_ultimate/parts.py` | Non-extrusion part builders (brackets, plates, rings, pucks, Omni Pod, actuators, mounts, electronics) |
| `src/rs_ultimate/model.py` | Platform and full-kit placement, assemblies, unique parts, BOM |
| `src/rs_ultimate/chassis.py` | `ChassisSpec`, cockpit presets, fit checks, chassis overlay |
| `src/rs_ultimate/export.py` | Regenerates `exports/` |
| `tools/generate_viewer.py` | Builds the GLB colourways and `viewer.json` |
| `tests/` | Profile, assembly, chassis-fit, viewer and export checks |
| `docs/RS_ULTIMATE_RESEARCH.md` | Product research, published dimensions, sources, assumptions |
| `docs/index.html` | Built self-contained viewer page (GitHub Pages artifact) |
| `exports/`, `models/`, `viewer.json` | Generated deliverables |

## Licensing

Mixed-license repository following Fortney Manufacturing LLC policy:

- Original CAD reconstruction and outputs (`exports/`, `models/`, geometry
  source `src/rs_ultimate/` except `export.py`): **CERN-OHL-S-2.0** (`LICENSE`,
  `LICENSES/CERN-OHL-S-2.0.txt`).  The underlying eRacing-Lab design is not
  owned by Fortney Manufacturing LLC; see [`NOTICE`](NOTICE),
  [`TRADEMARKS.md`](TRADEMARKS.md) and
  [`COMMERCIAL_LICENSING.md`](COMMERCIAL_LICENSING.md).
- Python software (`export.py`, `tools/`, tests, workflows): **GPL-3.0-only**
  (`LICENSES/GPL-3.0-only.txt`).
- Documentation (`README.md`, policy documents, `docs/RS_ULTIMATE_RESEARCH.md`):
  **CC-BY-SA-4.0** (`LICENSES/CC-BY-SA-4.0.txt`).

See [`GOVERNANCE.md`](GOVERNANCE.md), [`CONTRIBUTING.md`](CONTRIBUTING.md),
[`SECURITY.md`](SECURITY.md) and [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).
