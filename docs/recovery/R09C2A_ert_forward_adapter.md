# R09C.2A — Isolated ERT forward adapter and numerical qualification

## Baseline and scope

R09C.1B was accepted at commit `363dd00` after GitHub Actions run
`53003467272` succeeded. R09C.2A turns the separate SimPEG feasibility
experiment into a reusable, bounded, offline numerical adapter. The production
worker, database, web contracts, immutable observation admission and existing
half-space compatibility path are unchanged. The previous candidate spike and
scientific blocker checks remain mandatory.

This is a 2.5D DC resistivity candidate: point electrode sources on a flat
surface, with resistivity varying in the x–depth plane and invariant along
strike. It is not a 3D solver, topographic/buried-electrode solver, IP solver,
inversion, or qualification of measured field data.

## Explicit contract

`geophos_engine.ert_simpeg_forward.prepare_ert_forward` requires:

- Exact admitted native `ert-observation-package/v1` bytes and an expected
  lowercase SHA-256 from a trusted pinned revision. A caller-provided digest
  alone does not authenticate acquisition or grant tenant access.
- Explicit `ERTMeshSpec(x_min_m, cell_size_m, nx, nz, padding_widths_m)`.
  Square uniform core cells, symmetric lateral and bottom padding (widths
  nondecreasing from the core outward); surface elevation zero. All electrodes
  must match distinct interior core surface nodes within 1e-7 core cell units.
  No hidden topography, extrapolation of electrodes, or geometry sorting.
- `predict(core_resistivity_ohm_m)` with a finite real positive grid of
  shape `(nz, nx)`, surface-first rows and x-increasing columns.
  Padding repeats the nearest core edge values. Conductivity is 1/rho;
  the padded grid is converted to bottom-up, x-fastest backend cell order.
- Bounds: 50,000 total cells, 512 observations, 1,024 electrodes, 20 MiB
  input, 0.01–1e6 ohm-m resistivity. These are candidate guards, not a
  production concurrency or memory guarantee.
- The backend is lazily imported and requires the isolated pinned SimPEG,
  discretize, pymatsolver, geoana, libdlf, NumPy and SciPy versions. SimPEG
  Simulation2DNodal, SolverLU and 11 wavenumbers are used. No dependency is
  added to the production engine/worker environment.

Example (in the separate Python 3.12 candidate environment, from
`engine/kernel/python`; the example is synthetic and the hash is computed
here only for a local demonstration):

```python
from pathlib import Path
import hashlib
import numpy as np
from geophos_engine.ert_simpeg_forward import ERTMeshSpec, prepare_ert_forward

blob = Path("../../../apps/web/nextjs-app/public/examples/ert-observation-package-v1.json").read_bytes()
spec = ERTMeshSpec(-5, 0.5, 50, 30, tuple(0.5*1.5**i for i in range(1, 11)))
problem = prepare_ert_forward(blob, hashlib.sha256(blob).hexdigest(), spec)
result = problem.predict(np.full((spec.nz, spec.nx), 100.0))
```

For ordered current source A/B and receiver M/N, predicted transfer resistance
is the signed potential difference (V_M − V_N) divided by the injected current.
Current is 1 A; the backend volt prediction is numerically R in ohms.
Apparent resistivity is K times R, using the admitted signed geometric factor.
Source grouping preserves ordered A/B and restores original observation order,
including repeated and reciprocal configurations. Neither measured resistance
nor apparent resistivity, uncertainty, nor K is fed into the forward PDE.
K is used after the prediction, and negative outputs are not clipped.

Each result includes original row IDs, signed transfer R, apparent resistivity,
exact observation-package digest, mesh/model digests, mesh parameters, backend
versions and explicit unqualified inversion status. The digest binds the model
and mesh inputs, not every runtime condition or an authenticated database record.

## Numerical gate

`python -m benchmarks.r09c2a_forward_qualification` produces JSON evidence
with all signed vectors, row identifiers, analytical references, mesh and
model hashes, measured metrics, limits, checks and backend versions. It fails
nonzero if any check fails. CI retains the report with resolved dependencies.
The 87 observations include Wenner, dipole-dipole, Schlumberger-like,
irregular spacing, signed reversals, reciprocity and repeated source rows.

Independent references use the general four-point homogeneous half-space Green
function and a two-layer reflected-image series (20 over 100 ohm-m; 5 m
interface). The fine 0.25 m core (19,320 cells) is compared to a coarse 0.5 m
core (5,920 cells) and wider boundary (20,160 cells). Two laterally relocated
150 ohm-m bodies in a 50 ohm-m background test model sensitivity. This is
a forward response discrimination test, not proof of spatial resolution.

Local candidate environment results, with the pinned versions:

| Metric | Result | Gate |
|---|---:|---:|
| Fine half-space maximum relative error | 1.671% | <=5% |
| Fine two-layer maximum relative error | 1.663% | <=5% |
| Maximum coarse-to-fine relative difference (4 models) | 4.646% | <=7% |
| Maximum wider-boundary relative difference (3 models) | 0.274% | <=2% |
| Maximum polarity/reciprocity/repeated-row relative error | 2.09e-16 | <=1e-7 |
| Uniform model scaling relative error | 0 | <=1e-8 |
| Changed measurement representation/values relative difference | 0 | <=1e-10 |
| Maximum apparent-resistivity difference between relocated-body predictions | 9.746 ohm-m | >=2 ohm-m |

The above limits apply only to the declared synthetic fixture suite. Wider
boundary and two-grid comparisons are finite sensitivity checks, not a general
mesh-convergence proof or uncertainty bound. Different survey spacing,
contrast, depth, boundary conditions and topography require their own
validation. CI success at the submitted patch commit remains required.

## Next gate

R09C.2B should establish an independent synthetic inverse-problem benchmark
and derivative/Jacobian consistency, including weighted residuals and bounded
log-resistivity parametrisation. Before an inversion is exposed, quantify
noise sensitivity, nonuniqueness, regularisation, reconstruction limitations,
mesh error and held-out prediction accuracy. No production inversion route,
job, API, database migration or hosted Supabase change is authorised by this
forward-only evidence.

R09C.2A was accepted at `ce58122` (CI run `53009338273`).
See [R09C.2B sensitivity and Jacobian qualification](R09C2B_ert_sensitivity_qualification.md)
for the signed, uncertainty-weighted derivative contract. No inverse workflow
is activated by these synthetic gates.
