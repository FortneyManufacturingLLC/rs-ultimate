<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Third-Party Notices

First-party material is licensed as described in `NOTICE`. Third-party tools and
dependencies are **not** relicensed by the first-party licenses and are not bundled here:

| Component | Use in this repo | Third-party terms |
|---|---|---|
| [build123d](https://github.com/gumyr/build123d) | CAD modelling (via `fortney-cad`) | Apache-2.0 |
| OpenCascade (OCP / OCCT) | Geometry kernel (via `build123d`) | LGPL-2.1 with OCCT exception |
| [fortney-cad](https://github.com/FortneyManufacturingLLC/fortney-cad) | STEP export and shape metrics toolkit | see upstream repository |
| [uv](https://docs.astral.sh/uv/) | Python environment and lockfile | Apache-2.0 / MIT |
| pytest | Tests | MIT |
| numpy, pygltflib | GLB generation for the hardware viewer (`tools/`) | BSD-3-Clause / MIT |
| [hardware-viewer](https://github.com/FortneyManufacturingLLC/hardware-viewer) | Shared viewer shell/engine embedded into `docs/index.html` and `exports/rs-ultimate-viewer.html` | GPL-3.0-only (engine); brand marks all rights reserved; embedded in the viewer HTML by its own builder |

The 40-series profile sections for 4040, 4080 and 40120 are inherited from the
Fortney `tk-racing-pro` reference CAD (first-party work, CERN-OHL-S-2.0); the
40160 section is synthesised from the same family. No vendor CAD, vendor
photos or third-party CAD files are redistributed in this repository.

Add a row here with source and license before adding any third-party CAD, images or code.
