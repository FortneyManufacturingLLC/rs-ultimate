<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# eRacing-Lab RS ULTIMATE Gen 2 — research notes and model basis

Best-effort parametric reference model of the **eRacing-Lab RS ULTIMATE Gen 2**
6DOF motion platform (full kit, "Red on Black" variant), built with build123d
in this standalone repository.  It includes the 40-series profile family
(4040 / 4080 / 40120 / 40160) and a chassis-adaptation layer
(`rs_ultimate.chassis`) for different cockpits.

> **Unofficial community reference.** Not affiliated with, sponsored by or
> endorsed by eRacing-Lab.  Vendor images are linked below, not redistributed.
> Product names and marks belong to their owner.  This is a visualisation /
> measurement baseline, **not a fabrication drawing**.

## 1. Product facts (as published, accessed 2026-12-31)

| Item | Value |
|---|---|
| Product page | <https://eracing-lab.com/collections/rs-series/products/rs-ultimate> (Shopify product `9110173286648`, published 2025-09-16) |
| Variant modelled | **Full kit / Red on Black**, variant id `46541164708088`, US$4,380 |
| Other variants | Full kit / All Black (`47404155076856`); RS ULT Gen 1 upgrade kits (`46559372280056`, `46559372345592`, `46856383103224`, `46856383168760`) |
| Aluminium profiles | Sold separately as the **Aluminium Profile Pack**, US$800: <https://eracing-lab.com/products/aluminium-profile-pack> |

**System includes (full kit)**

- Main system: official Thanos AMC controller (7 channels), 4 x vertical RS
  actuators (150 mm stroke, full aluminium body), shielded motor cables, power
  unit and cables.
- RS COMPETITION kit: 3 x RS actuators (150 mm, operated over 100 mm) — 2 for
  Traction Loss / sway and 1 for Surge; 2 x "Slick Mount" for the TL actuators;
  1 x Surge mounting kit; 1 x "Omni Pod" (a.k.a. Slick Pod) centre pivot /
  lateral slide (billet aluminium + carbon fibre); 4 x Suspension with
  hard/soft damper; 4 x "Slick Tire with sliding plates"; 4 x universal 40 mm
  spacer (80 x 160 mm, per the RS COMPETITION page).
- All mounting bolts and T-nuts: 139 M8 bolts and T-nuts.
- Profiles are **not** included (the Aluminium Profile Pack supplies all cut
  profiles, red-anodised corner brackets, pre-drilled countersunk holes on the
  upper layer and all bolts/T-nuts).

**Actuator specification (published)**

| Parameter | Value |
|---|---|
| Stroke | 150 mm push and pull (RS COMPETITION's three auxiliary actuators run 100 mm) |
| Speed | 250 mm/s maximum |
| Haptic frequency response | 0-300 Hz |
| Servo motor | 80 mm flange, 750 W |
| Max load | 180 kg per actuator (vertical); horizontal push/pull 80 kg |
| Voltage | 110-220 V |
| Dimensions / weight | **80 x 80 x 580 mm** per actuator, **7.3 kg** |
| Warranty | 3 years on the actuators |

**Cockpit requirements (published)**

- Existing 4-actuator motion system (RS MEGA+ / MEGA4U or SFX100-type) for the
  RS COMPETITION kit; 3 spare controller channels when upgrading from RS MEGA+.
- Vertical actuator spacing: left-right **660-830 mm**, front-rear
  **1020-1100 mm**.
- Platform built from 40-series aluminium profiles (see section 2).
- Compatible cockpits listed: Sim-Lab P1-X Pro / P1-X Ultimate / GT1 / GT2 /
  TR1, Trak Racer TR160/S, TR120/S, TR80/S, ASR Pro / 4 / 3 / K, and DIY
  40-series base frames.

**RS COMPETITION platform facts (published)**

- Overall footprint **1100 mm wide x 1390 mm long**; body 660 mm wide; platform
  height **130 mm** (side view dimension); raises the vertical actuators by
  just 13 cm.
- Yaw: 20 degrees in 0.4 s.  Surge and sway: up to 250 mm/s.
- Top view dimensions on the dimension drawing: rear puck centres **752 mm**
  apart; front-to-rear puck centres **1020 mm** apart (side view); actuator
  pivot centres 660 mm apart (the TL actuators' clevis mounting points).
- Rear view overall width 1100 mm; side view overall length 1390 mm.

## 2. Official aluminium profile schedule

From the RS COMPETITION "Aluminum Profile requirement" drawing (also embedded
in the RS COMPETITION and RS ULTIMATE product pages):

| Mark | Profile | Length | Qty | Layer | Role |
|---|---|---|---:|---|---|
| A | 40120 (40 x 120) | 1100 mm | 4 | bottom | Four sled beams: front pair + rear pair, 40 mm apart |
| B | 40160 (40 x 160) | 500 mm | 1 | bottom | Centre crossmember between the two C rails |
| C | 4080 (80 x 40) | 830 mm | 2 | bottom | Longitudinal rails, 500 mm clear gap between them |
| D | 40160 (40 x 160) | 930 mm | 2 | upper | Cross beams, 900 mm clear gap between them |
| E | 4080 (80 x 40) | 1220 mm | 2 | upper | Longitudinal rails, 420 mm clear gap between them |
| - | corner bracket | - | 12 + 16 | bottom / upper | 12 listed for the bottom layer, 16 for the upper layer |

**Bottom layer** — 1100 x 1390 mm:

- Each sled is two 40120 beams (120 mm each) with a 40 mm gap: 280 mm deep.
  `280 + 830 + 280 = 1390 mm`.
- C rails butt into the inner A beams and are 830 mm long; their clear gap is
  500 mm (80 + 500 + 80 = 660 mm across the outside, matching the "660 mm
  body" description).
- B spans the 500 mm gap between the C rails at Y = 0 and is 160 mm wide.
- The official top view shows 8 corner brackets: 4 at the C-rail-to-inner-A
  joints and 4 at the B-to-C joints.  12 are supplied, so the model places the
  8 drawn brackets and lists the remaining 4 as supplied spares (they are
  probably under-slung/hidden).

**Upper layer** — 930 x 1220 mm:

- D beams (160 mm wide) at 900 mm clear gap; E rails (80 mm wide) at 420 mm
  clear gap and 1220 mm long, so they finish flush with the D beams' outer
  edges: `160 + 900 + 160 = 1220 mm`.
- E rails lie on top of the D beams.  At each of the four crossings the E rail
  has four countersunk/counterbored holes (2 x 2 pattern) for direct bolting
  into the D beam — the "pre-drilled countersunk hole for upper layer ...
  without corner brackets" feature.  These 16 holes are modelled on the E
  rails.

The 16 upper-layer corner brackets supplied in the pack are not located by any
public drawing (the upper layer is bolted with the countersunk screws instead);
they are carried in the BOM only.

**New profile `40160`**: eRacing-Lab's 40 x 160 is the 4-module member of the
same 40-series family as the repository's 4040 / 4080 / 40120.  It is
synthesised from the measured 4040 module by `_family_section(4)` in
`profile_sections.py`: 10 open T-slots, 4 corner cavities, 4 centre bores and 3
internal lattice voids, 160 x 40 mm, section area **2454.819744 mm2**.  The
2-module call reproduces the 4080 within 0.03 mm2.

## 3. What the CAD model contains

Assembly frame: **+X** across the platform, **+Y** toward the rear of the
cockpit (front = -Y), **+Z** up, origin at the centre of the bottom layer's
underside on the floor.

Vertical stack (Z, mm):

| Z range | Item |
|---|---|
| 0 - 40 | Bottom-layer extrusions A, B, C |
| 40 - 48 | Corner brackets (flat triangles on top of the bottom layer) and the four sliding plates (40 - 45) |
| 45 - 90 | Slick Tire polymer rings (pucks) on the sliding plates |
| 90 - 130 | Upper-layer D beams, resting on the slick rings |
| 122 - 130 | Pivot bridge plate, pinched under the E rails at the centre |
| 130 - 170 | Upper-layer E rails (countersunk holes at D crossings) |
| 130 - 200 | Red suspension pucks on the D-beam ends at X = +/-376, Y = +/-510 (752 x 1020 mm centres) |
| 200 - 780 | Four vertical RS actuators (80 x 80 x 580 mm), two-piece: piston rod + conical foot seated in each suspension puck (rod Z 200 - 415), cylinder assembly above (Z 318 - 780: front cap 318, trunnion 650, motor top 780) |

| Part key | Qty (modelled) | Basis |
|---|---:|---|
| `extrusion-40120-1100` | 4 | official drawing A |
| `extrusion-40160-500` | 1 | official drawing B |
| `extrusion-4080-830` | 2 | official drawing C |
| `extrusion-40160-930` | 2 | official drawing D |
| `extrusion-4080-1220` | 2 | official drawing E (with 16 modelled fixing holes) |
| `corner-bracket` | 8 (12 supplied) | official top-view positions; triangular gusset approx. |
| `sliding-plate` | 4 | approx.: 530 x 259 x 5 mm, R55 outer / R25 inner corners, 8 holes |
| `slick-tire` | 4 | approx.: Ø104 flange, Ø90 body, Ø40 bore, 45 mm tall, 2 relief grooves |
| `suspension-puck` | 4 | approx.: Ø104 x 70 mm revolved damper body, socket with wide conical seat (Ø24 to Ø44 at the top, lets the tilted rod foot rock) + 4 bolts |
| `omni-pod` | 1 | approx.: two end blocks, two Ø14 carbon rods, carriage, Ø30 pivot post |
| `pivot-bridge` | 1 | approx.: 460 x 120 x 8 mm plate with Ø40 pivot bore + 8 holes |
| `rs-actuator-body` | 7 | the same clean-room RS cylinder assembly on all 7 actuators (front cap, grooved 80 x 80 body, motor-mount block, 80 mm flange servo motor, rear cap), local Z 118 - 580 mm; 4 vertical + 2 TL + 1 surge |
| `rs-actuator-rod` | 7 | the same clean-room RS piston rod + conical foot (Ø53 x 30 mm) on all 7 actuators, local Z 0 - 215 mm (the vendor renders show every actuator with this foot; the horizontal ones capture it in their clevises) |
| `tl-clevis` | 2 | wide clevis forks (72 mm gap for the swinging Ø53 foot) capturing the conical foot, E-rail inner faces |
| `tl-saddle` | 2 | motor-mount cradles on the C-rail tops (cheek faces ±50 mm so the 84 mm block can swing ~11 deg in plan) |
| `surge-clevis` | 1 | wide clevis fork (72 mm gap) capturing the conical foot, front D beam |
| `surge-riser` | 1 | motor-mount cradle on the B crossmember (trunnion at world Z 174, cheek faces ±52 mm for the ~13 deg plan swing) |
| `amc-controller` | 1 | blockout: Thanos AMC, 240 x 150 x 62 mm, 7 D-sub connectors, LCD, knob, keys |
| `servo-driver` | 7 | blockout: AASD-15A class, 110 x 62 x 160 mm + heatsink fins |
| `power-unit` | 1 | blockout: 215 x 115 x 50 mm with fan recess + terminals |

**Mechanical envelope**: 1100 x 1390 x **780 mm** (53 solids; all 7 actuators
are the same two-piece RS unit, each cylinder assembly + piston rod with
conical foot; 20 unique part designs).  The electronics are not
part of the mechanical envelope; `build_rs_assembly(include_electronics=True)`
places the controller, 7 drivers and power unit in a display layout behind the
platform (Y up to ~1098 mm, 62 solids) and they are exported separately as
`rs-ultimate-with-electronics.step`.

### Internal actuator placement (assumed)

The public drawings do not dimension the three horizontal RS actuators.  The
model places them where the official renders show them, while keeping every
part clear of the extrusions (checked with boolean intersections):

- **Traction-loss actuators (2)**: along X at Y = +/-255 mm, Z = 82 mm, in the
  90 mm gap between the bottom layer (top 40) and the E rails (underside 130).
  The rear actuator's motor end is at +X (conical rod foot captured in the clevis at the left E rail,
  X = -168), the front one is mirrored.  Their motor-mount blocks sit over the
  C rails (X = +/-268) on the modelled saddle brackets; their rod ends pivot in
  clevises on the E-rail inner faces at X = +/-210.
- **Surge actuator (1)**: along Y on the centreline between the E rails
  (420 mm clear gap), axis Z = 174 mm so the 80 mm body passes 4 mm and the
  84 mm motor-mount block 2 mm above the D beams / pivot bridge (top at 130 mm).
  Rod end at Y = -520 mm (conical foot captured in the clevis on the front D beam);
  the piston rod runs through the front D beam, the 80 x 80 cylinder assembly
  starts at Y = -402 (front cap, inside the front D beam), its motor-mount
  block (trunnion) is centred at Y = -70 on the riser on the B crossmember and
  the motor ends at Y = +60.  The block is above the Omni Pod with 2 mm
  clearance.

Only one tiny overlap remains by design: the Ø10 trunnion pin of the surge
riser passes through the surge motor-mount block (hidden inside it).

## 3a. Chassis adaptation (actuator spacing, presets, fit checks)

eRacing-Lab's published cockpit requirement for the RS COMPETITION platform is
the starting point for adapting the model to different cockpits:

- distance between left and right vertical actuators **660-830 mm**;
- distance between front and rear vertical actuators **1020-1100 mm**;
- cockpit with a 40-series aluminium base frame (Sim-Lab P1-X Pro / P1-X
  Ultimate / GT1 / GT2 / TR1; Trak Racer TR160S / TR120S / TR80S; ASR Pro / 4 /
  3 / K; DIY 40-series frames).

The optional 40 mm universal actuator spacers (eRacing-Lab offers 80 x 160 mm
spacers in stacks of up to four) take up the lateral gap between an actuator
body and the cockpit's side rail.

**What is parameterised**

| Layer | Parameter | Where |
|---|---|---|
| Platform geometry | profile schedule A-E, plate / ring / puck sizes, Z stack, internal actuator positions | `RSParams` (`params.py`) |
| Vertical actuators | `actuator_spacing_x_mm` (default 752), `actuator_spacing_y_mm` (default 1020) | `RSParams`; `RSParams.with_spacing(x, y)` returns a validated copy |
| Chassis | side/cross profiles, rail centreline and length, crossmember Y positions | `ChassisSpec` (`chassis.py`) |
| Installation | fitted `spacer_mm` (0-160 in 40 mm steps) | `ChassisSpec` |

Changing the actuator spacing moves the four suspension pucks, the four slick
rings and the four vertical actuators together (all at
`(±spacing_x/2, ±spacing_y/2)`).  The sliding plates stay bolted to the
bottom-layer A sleds, so the rings slide along them.  The rest of the platform
(Omni Pod, pivot bridge, TL/Surge actuators, electronics) does not depend on
the spacing.

**Realisable ranges in this geometry**

The puck and slick-ring flange is Ø104 (radius 52 mm).  Keeping it on the
930 mm D beam, clear of the E-rail outer face (X = 290 mm), and on the
530 x 259 mm sliding plates gives:

| Axis | Model geometry | eRacing-Lab spec | Effective (intersection) |
|---|---|---|---|
| Left-right | 684-826 mm (2 x (290 + 52) .. 930 - 2 x 52) | 660-830 mm | **684-826 mm** |
| Front-rear | 1004-1116 mm (2 x (450 + 52) .. 2 x (610 - 52)) | 1020-1100 mm | **1020-1100 mm** |

At 660 mm the real platform would need the puck centre at X = 330 mm, which
puts its Ø104 flange 12 mm into the E rail's X band (X 210-290 mm, Z 130-170)
while the puck sits at Z 130-200.  `RSParams.validate()` therefore rejects
spacings outside 684-826 x 1020-1100 with a clear message, and
`check_chassis()` reports the same as an error.  The model does not hide this:
eRacing-Lab's 660 mm lower limit is wider than what this reference geometry
can realise without changing the platform parts.

**Cockpit presets** (`CHASSIS_PRESETS` in `chassis.py`)

| Key | Cockpit | Side rail | Centrelines | Length | Crossmembers | Source / confidence |
|---|---|---|---:|---:|---|---|
| `generic-40-series` | Generic DIY template | 4040 | ±280 (600 wide) | 1400 | 3 at Y -600 / 0 / +600 | template, edit |
| `tk-racing-pro` | TK Racing Pro / Elite / Fortney `sim-rig` | 40120 (40 x 120) | ±270 (580 wide) | 1450 | 3 at Y -705 / -255 / +705 | Fortney `tk-racing-pro` reference CAD; exact |
| `sim-lab-p1x-pro` | Sim-Lab P1X Pro | 40160 (40 x 160) | ±270 (580 wide) | 1350 | not published | Sim-Lab published dims: 1350 x 580 mm (680 widest), base 160 x 40; approximate |
| `trak-racer-tr160` | Trak Racer TR160 / TR160S | 40160 (40 x 160) | ±270 (580 wide) | 1400 | not published | Trak Racer 160 x 40 base, 580 x 1400 mm (TR160 V5 figures; TR160S shares the base family); approximate |

The overlay draws the chassis side rails at Z = 170 mm (on top of the E rails)
and hangs crossmembers flush with the rail tops, matching how the TK Racing
Pro base frame is built.  For P1X Pro and TR160 only the side rails are drawn
because crossmember positions are not published.

**Fit checks** (`check_chassis(spec, base_params=RS)` returns a `FitReport`)

- `actuator spacing (left-right)` / `(front-rear)`: inside eRacing-Lab's
  published range and inside the platform's realisable range (error otherwise).
- `actuator-to-rail clearance`: gap between the 80 mm actuator body (and the
  84 mm mount block) and the outer face of the side rail.  Negative gap =
  error (bodies would collide with the cockpit rails).  Otherwise the report
  suggests how many 40 mm spacers fill the gap (e.g. TK Racing Pro: 46 mm ->
  one 40 mm spacer, 6 mm left for the brackets) and warns when a gap needs
  more than four spacers or when the fitted `spacer_mm` exceeds it.
- `E-rail support`: whether the chassis side rails overlap the E rails
  (X 210-290 mm), i.e. whether the cockpit actually sits on the platform.
- `side-rail reach`: whether the side rails extend past all four actuator
  corners (Y = ±spacing_y/2).
- `chassis length`: informational overhang / inset against the 1390 mm
  platform.
- `crossmembers`: inside the side-rail length.
- `actuator spacers` / spacer-stack warnings for invalid `spacer_mm` values.

All four presets pass at their defaults: TK Racing Pro gives 46 mm clearance
(one 40 mm spacer) and 40 mm per-side E-rail support; P1X Pro and TR160 give
46 mm clearance and 40 mm support; the generic 4040 template gives 36 mm
clearance (no spacer) and 30 mm support.

## 3b. 6-DOF motion + actuator-spacing model in the viewer

The viewer's **6-DOF motion & actuator spacing** sliders (`motion` manifest
section + `tools/motion.js` driver in hardware-viewer) move the rig one axis at
a time inside the actuator strokes and let you reposition the four vertical
actuators over the D beams across the chassis-fit range:

| Slider | Pure-axis travel | Actuator basis |
|---|---|---|
| heave | ±75 mm | 4 vertical actuators, 150 mm stroke at (±spanX/2, ±spanY/2) mm |
| pitch | ±8.4° at 1020 mm, ±7.8° at 1100 mm | linearised corner travel `-pitch·y`, `y = ±spanY/2` |
| roll | ±11.4° at 752 mm; ±12.55° at 684 mm, ±10.4° at 826 mm | linearised corner travel `-roll·x`, `x = ±spanX/2` |
| surge | ±50 mm | Surge actuator (100 mm working stroke) |
| sway | ±50 mm | 2 TL actuators at Y = ±255 mm, 100 mm working stroke |
| yaw | ±10° | TL actuators in opposite directions (`±yaw·255 mm`, 20° total) |
| spanX (L-R spacing) | 684 .. 826 mm, default 752 | moves the 4 vertical actuators, pucks and slick rings on the D beams |
| spanY (F-R spacing) | 1020 .. 1100 mm, default 1020 | same, along the D beams |

The spacing range is the intersection of eRacing-Lab's published chassis
requirement (660-830 x 1020-1100 mm) with what this reference geometry can
realise without a puck/slick ring leaving the D beam or hitting the E rails
(684-826 x 1020-1100 mm, see section 3a).  The pose sliders use the spacing
values; pitch/roll pure-axis limits are recomputed on the 0.05 deg lattice for
the current spacing and published through the driver's optional `limits(values)`
hook, which hardware-viewer's motion feature uses to update the range inputs
live.  The two spacing sliders are flagged `keep` so pose presets preserve the
current spacing, and are shown under their own subheading (`group`).

Actuator stroke constraints (millimetres of equivalent travel):

```
|heave ∓ (spanY/2)·pitch ∓ (spanX/2)·roll| ≤ 75      (four vertical corners, radians)
||T_upper(eye_i) - A_i| - 450| ≤ 50                  (2 TL + 1 surge, exact geometry)
```

`eye_i` is the neutral rod-end position moving with the upper layer
(`(-168, 255)`, `(168, -255)` and `(0, -520)` mm in plan); `A_i = eye_i + 450·u0`
is the fixed motor-end trunnion (`(282, 255)`, `(-282, -255)`, `(0, -70)` mm).
The rod-end height is unaffected by yaw/surge/sway so the extension is the plan
distance `|T_upper(eye_i) - A_i| - 450`.

Slider ranges are the pure-axis feasible travel, rounded to the slider step
(8.40° pitch = 74.8 mm at the corners at the default 1020 mm spacing; 11.40°
roll = 74.8 mm at 752 mm; at 10° yaw the longest horizontal extension is
46.0 mm).  `constrain(values, changedId)` clamps spacing, clamps pose sliders
to the spacing's pure-axis limits and then holds the dragged slider fixed while
cyclically projecting the other five (in mm-equivalent coordinates) onto the
four vertical slabs and the three horizontal extension constraints using their
gradients, so conflicting sliders smoothly return toward centre - e.g. full
lean back 8.4°, then heave 20 / 40 / 60 / 75 mm gives pitch 6.17 / 3.90 /
1.64 / 0.00°; widening spacing to 1100 mm while leaning pulls pitch back to
7.8°, and at 7.8° / 1100 mm the same heave ramp returns pitch to 0°.  A
1000-drag random test including spacing changes keeps every stroke inside its
limit (< 1e-6 mm excess) and always honours the dragged slider within its
effective range.

Rigid transforms (glTF metres; `x = model X`, `y = model Z` up, `z = -model Y`).
All 7 actuators are the same RS unit (cylinder assembly + piston rod with
conical foot), each modelled as two solids.  Because spacing moves the four
vertical stations, slick rings, pucks, vertical cylinder assemblies and
vertical piston rods are split into per-corner GLB nodes (32 GLB nodes total,
exposed as the same 20 sidebar layer categories):

- `upper` group (upper_frame, actuator_upper_mounts): `T(sway, 0, -surge) ·
  RotY(yaw)` about the platform centre.
- `centre` group (omni_pod, pivot_bridge): `T(sway, 0, 0) · RotY(yaw)` - the
  Slick Pod slides laterally (sway) and pivots about the centre axis (yaw)
  with the upper layer but stays on the B crossmember in fore-aft position;
  the upper layer slides fore-aft over the pivot bridge pad for surge.  This
  matches the Slick Pod's "centre pivot and lateral movement" role and keeps
  the pod / bridge clear of the fixed surge motor-end riser through the full
  surge stroke.
- `rig` group (chassis_overlay): the upper transform, then
  `T(0, heave, 0) · RotX(-pitch) · RotZ(-roll)` about the actuator-foot plane at
  model Z = 200 mm.
- Per-corner upper pieces (`slick_tire_*`, `suspension_puck_*`; motion group
  `upper_corner_<fl|fr|rr|rl>`): `upperModel · T(Δ)` where
  `Δ = (signX·(spanX-752)/2, signY·(spanY-1020)/2, 0)` mm moves the geometry
  baked at the default 752 x 1020 mm corner home to the current spacing.
- Per-corner vertical cylinder assemblies (`vertical_actuator_body_*`; motion
  group `rig_corner_*`): `rigModel · T(Δ)` - they rise, pitch and roll with the
  rig at the current spacing.
- Per-corner vertical piston rods (`vertical_actuator_rod_*`; motion group
  `rod_*`): `T(upper(P0 + Δ)) · R_rig · T(-P0)`, where `P0` is the default
  corner foot point at Z = 200 mm and `R_rig = RotZ(yaw)·RotX(-pitch)·RotY(roll)`.
  The foot therefore stays anchored on the (moved) puck while the rod takes the
  cylinder's rotation, so rod and cylinder stay collinear (no kink at the front
  cap) and the rod slides out/in along the axis as the rig moves.  The rigid rig
  rotation shifts the cylinder foot plane a few millimetres sideways at full
  tilt; that small offset is absorbed by the foot's ball joint / puck in
  reality and is ignored here.
- Horizontal actuators are two-piece, per actuator (`tl_actuator_rear_body`,
  `tl_actuator_rear_rod`, `tl_actuator_front_body`, `tl_actuator_front_rod`,
  `surge_actuator_body`, `surge_actuator_rod`): the cylinder assembly rotates
  about its fixed trunnion `A` by the shortest-arc rotation taking `u0` to
  `u = normalize(T_upper(rod_end) - A)`; the piston rod uses the same rotation,
  mapped so the foot lands on `T_upper(rod_end)`.  The rod therefore
  extends/retracts out of the body and stays collinear with it while the body
  swings to point at the clevis.  These nodes do not depend on the vertical
  spacing.
- Static: bottom_frame, corner_brackets, sliding_plates, actuator_lower_mounts,
  electronics.

All seven two-piece actuators use the same cylinder assembly and the same
piston rod with its conical foot; the horizontal ones keep that foot (captured
in 72 mm clevis forks) and pivot in plan about their fixed motor-end trunnions
(TL saddles and the surge riser have widened cheek spacing for the ~11-13 deg
swing).  The whole mechanism was checked with boolean intersections at the
extreme constrained poses (yaw ±10, sway ±50, surge ±50, yaw + surge, narrow /
wide spacing with max roll / pitch, max lean-back + roll, heave ±75): the only
remaining overlap is the intentional piston rod inside its own cylinder.

The chassis overlay in the viewer is the TK Racing Pro base frame at the mounted
height used by `rs_ultimate.attach`: underside at **RS Z 300 mm** (130 mm above
the E-rail tops, `RSParams.z_mounted_base_mm`), clamped along the vertical
actuator bodies (frame RS Z 300..420 overlaps the actuator front cap/body at
RS Z 318..780).  The height was chosen by sweeping the rigid 40120 frame
(580 x 1450 x 120, rear/front crossmembers at Y ±705) through the full
heave/pitch/roll envelope (|heave| + |pitchW| + |rollW| <= 75 with
pitchW = pitch·spanY/2, rollW = roll·spanX/2) at every spacing, against the
highest obstacles under it (pucks top RS Z 200, E rails 170, pucks reach under
the side rails at narrow spacing).  Minimum clearance is ~25 mm (heave -75
alone puts the underside at 225 mm); the previous 50 mm-above-E-rails mount
(RS Z 220) was ~55 mm short at full lean + heave, and the earlier `attach`
offset Z = -220 inherited that collision.  Boolean intersection of the overlay
with all RS parts is empty at the extreme poses, and no TK Racing Pro rig node
overlaps the RS at the new offset.  The sliders therefore show the
actuator-limited envelope of the rig at the chosen spacing with the base frame
staying clear of the platform.

## 4. Assumptions, approximations and known unknowns

1. **Actuators are clean-room blockouts, not vendor CAD.**  eRacing-Lab does
   not publish STEP files for the RS actuators.  The model matches their
   published 80 x 80 x 580 mm envelope and renders (conical rod foot with 30 mm
   collar, Ø16 rod, 80 mm square extruded body with grooves, 84 mm motor mount
   block with side windows, finned 80 mm-flange servo motor, round rear cap).
   All 7 actuators in the kit are the same RS unit: the RS ULTIMATE renders show
   four identical vertical actuators with the conical foot, and the RS SOLO
   traction-loss renders show the same actuator (same conical foot) captured in
   the clevis brackets, so the model uses one `rs-actuator-body` and one
   `rs-actuator-rod` design for all 7.  The internal ball screw / linear rail /
   bearings are not modelled (hidden).
2. **No SFX-150 CAD was vendored.**  A search for openly licensed SFX-100/150
   actuator CAD found: the SimFeedback open-source repository
   (<https://github.com/SimFeedback/SimFeedback-AC-Servo>) publishes STL print
   files only (no actuator STEP); GrabCAD's "SFX linear actuator" model is
   SolidWorks-only, login-gated and contains no assembly STEP; vendor pages
   (RobotDigg, extrusionandcnc) list dimensions (e.g. SFX-150: 465 mm without
   motor, 615 mm with motor) but no CAD.  eRacing-Lab's RS actuators are also
   their own design rather than literal SFX-150s (580 mm including motor), so
   a parametric blockout was used.
3. **Actuator mounting to the cockpit rig is not included.**  The kit clamps
   the four vertical actuator bodies to the cockpit's 40-series base frame with
   brackets; no cockpit is part of this model.  The installed stack therefore
   shows the actuators rising above the platform corners, as in the RS ULTIMATE
   Gen 2 hero render.
4. **Horizontal actuator positions** are reconstructed from renders (see
   section 3), not from dimensioned drawings.  TL Y = +/-255 mm was measured
   from the RS COMPETITION top view; the surge actuator's routing and its
   clevis/riser are the model's own arrangement chosen to keep everything
   clear.
5. **Slick hardware and Omni Pod** are simplified shapes (plates, rings, pucks,
   pod) measured from renders.  The 8 perimeter bolts on each sliding plate,
   the rib detail of the slick tyres and the pod's carbon rods are represented
   but not fastener-accurate.
6. **Corner brackets**: 8 flat triangular brackets (42 mm legs, 8 mm thick,
   2 holes) are placed as drawn in the top view; the drawing's 4 additional
   corner brackets (12 supplied) are unlocated.  Real brackets are likely
   vertical/inside-corner gussets; shape is approximate.
7. **Electronics** (controller, drivers, power unit) are box-level blockouts;
   cables, connectors detail, E-stop and the 139 bolts/T-nuts are not modelled.
8. **Finishes**: "Red on Black" and "All Black" share the same geometry; only
   viewer colours differ.
9. **Chassis presets** for P1X Pro and TR160 use published overall base
   dimensions only (profile family, width, length); crossmember positions,
   uprights and actual clamp-bracket geometry are not public and not modelled.
   The TK Racing Pro preset is exact because its reference CAD is first-party.
   The chassis overlay is reference geometry only - it is not part of the
   product and no claim is made about fitment beyond the checks above.
10. **Spacer logic** assumes the eRacing-Lab 40 mm universal spacers fill the
    horizontal gap between the actuator body and the cockpit side rail; the
    real clamp brackets may span a different distance.  Treat the suggested
    spacer counts as guidance and verify against eRacing-Lab's brackets.

## 5. Generating and using the model

```powershell
# from the repository root
uv run python -m rs_ultimate.export        # STEP, parts, chassis fits, metrics, BOM under exports/
uv run pytest -q                           # geometry, chassis-fit, viewer and export checks
uv run python tools/generate_viewer.py
python ../hardware-viewer/tools/build_viewer.py viewer.json
```

Python quick start:

```python
from rs_ultimate import (
    RS, build_assembly, build_platform_assembly, build_unique_parts, bom,
)
from rs_ultimate.chassis import CHASSIS_PRESETS, check_chassis, build_with_chassis

platform = build_platform_assembly()   # 11 extrusions + 8 brackets, 1100 x 1390 x 170 mm
kit = build_assembly()                 # 53-solid mechanical assembly, 1100 x 1390 x 780 mm
kit_e = build_assembly(include_electronics=True)   # 62 solids
parts = build_unique_parts()           # 20 unique part designs in local frames
rows = bom()                           # full BOM (quantities, modelled counts, materials)

custom = RS.with_spacing(800.0, 1080.0)            # validated actuator spacing
kit_custom = build_assembly(custom)
report = check_chassis(CHASSIS_PRESETS["tk-racing-pro"])
on_tk = build_with_chassis(CHASSIS_PRESETS["tk-racing-pro"])
```

Outputs:

| File | Contents |
|---|---|
| `exports/rs-ultimate.step` | 53-solid mechanical assembly (platform + two-piece actuators) |
| `exports/rs-ultimate-platform.step` | 19-solid aluminium platform only (11 extrusions + 8 brackets) |
| `exports/rs-ultimate-with-electronics.step` | 62 solids incl. controller, 7 drivers, power unit display layout |
| `exports/parts/*.step` | 20 unique part designs |
| `exports/chassis/<preset>-overlay.step` | chassis base-frame overlay (4 presets) |
| `exports/chassis/<preset>-fit.json` | fit report per preset |
| `exports/chassis/tk-racing-pro-on-platform.step` | RS platform + TK Racing Pro chassis overlay (58 solids) |
| `exports/chassis/chassis-fits.json` | all preset fit reports |
| `exports/metrics.json`, `exports/bom.json` | volumes, envelopes, spacing limits, BOM |
| `docs/index.html`, `exports/rs-ultimate-viewer.html` | self-contained interactive viewer |
| `models/rs-ultimate-red-black.glb`, `models/rs-ultimate-all-black.glb` | viewer colourways |
| `viewer.json` | viewer manifest (20 sidebar layers / 32 GLB nodes incl. chassis overlay, 2 finishes, 10 presets, 8 motion + spacing sliders) |

## 6. Source images inspected during research

All under `https://cdn.shopify.com/s/files/1/0357/2976/8585/files/` unless noted
(not redistributed; local working copies were kept outside the repository):

- `RS_COMPETITION_profile.jpg` / `RS_COMPETITION_profiles_b.jpg` — aluminium
  profile schedule and layer drawings (primary source for section 2).
- `RS_COMPETITION_Size_and_Dimension.jpg` — top / side / rear dimension
  drawings (1100 x 1390, 130 mm, 1020 mm, 752 mm, 660 mm).
- `RS_COMPETITION_full_assembled.jpg`, `..._black...jpg`,
  `..._trans.jpg` — assembled platform renders (slick hardware placement).
- `RS_Ultimate_G2_Red_new.jpg`, `RS_Ultimate_G2_Black.jpg`,
  `RS_Ultimate_G2_Red.jpg`, `RS_COMPETITION_ULTIMATE_V2_....jpg` — RS ULTIMATE
  Gen 2 hero renders (7-actuator layout).
- `RS_COMPETITION_DBTL_SUR.jpg`, `RSCOMPETITION_supensionb.jpg`,
  `RSCOMPETITION_supension4.jpg`, `RS_COMPETITION_slick_tyre_single.jpg`,
  `RS_COMPETITION_SlickPod_Motion.jpg`, `RS_COMPETITION_OmniPod_2.jpg` —
  component renders.
- `RSMEGAV2Vertical_Red.jpg`, `RSMEGAV2Horizontal_Black.jpg`,
  `RSMEGAV2Close_Red.jpg`, `ThanosAMC.jpg`, `AASD15AWhite-Angle.jpg` — RS
  MEGA+ actuator, controller, and driver references.
- `RS_COMP_-_Profile_Up.jpg`, `RS_COMP_-_Profile_Down.jpg` — aluminium profile
  pack top views (bracket locations, countersunk hole pattern).
- `RS_SOLO_-_YAW_n_SWAY_Profile.jpg`, `RS_SOLO_-_YAW_n_SWAY_No_cockpit_BLACK.jpg`
  — RS SOLO TL-only variant top view (TL actuator positions, pivot bridge).
- Customer photos: eRacing-Lab news posts (`/blogs/news/rs-ultimate-in-1`,
  `/blogs/news/you-guys-nailed-it`) and Reddit/forum threads (installation
  context only).

Text sources: RS ULTIMATE Gen 2, RS COMPETITION, RS MEGA+, RS SOLO YAW & SWAY
and Aluminium Profile Pack product pages; `/pages/new-release-rs-ultimate`,
`/pages/rs-competition-kit`, `/pages/simple-and-flexible`,
`/pages/compatibility`, `/pages/actuator-length-and-position`,
`/pages/resources` (all on eracing-lab.com).
