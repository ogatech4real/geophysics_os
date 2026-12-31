# R09C.2B — Matrix-free ERT sensitivity and data objective qualification

## Scope and baseline

R09C.2A was accepted at `ce581223b907f064f927a3e12986f824cdabaac1` after
all four jobs in GitHub Actions run `53009338273` passed.
This gate adds exact first-order products of the R09C.2A numerical model,
not an inversion workflow. No production dependencies, database migrations,
routes, worker dispatch, or scientific readiness flags are changed. The
R09C.2A numerical and all previous regression gates remain mandatory.

## Model and weighting contract

Let m be the natural log of resistivity (numerical value in ohm-m),
with core rows surface-first and columns increasing in x. The forward
adapter extends each core edge value through the appropriate padding cells,
then reverses rows and flattens in the backend's ordering. Denote this linear
extension/permutation by E. Full conductivity s = exp(-E m).
For signed unit-current transfer-resistance prediction F(s), the Jacobian
with respect to m is

    J = dF/ds (-diag(s) E).

The matrix is not materialized. The forward product applies the chain rule,
calls SimPEG Jvec, then restores the original observation order. The adjoint
first permutes data into the solver's order, calls SimPEG Jtvec and maps
back through -E^T diag(s). Padding derivative accumulation is mandatory:
cropping the padded gradient would silently omit the contributions
of replicated edge cells. All ABMN polarities remain signed in ohms.

Let d be admitted signed transfer resistance, sigma its positive absolute
standard deviation in ohms, and W = diag(1/sigma). Whitened residual
r = W(F-d), unregularized data objective phi = 0.5 r^T r, and
gradient = J^T W r. Weighted forward and adjoint products are W J v and
J^T W w, respectively. This assumes diagonal independent data uncertainty;
it does not claim calibrated field uncertainties or model covariance.
If the admitted representation was apparent resistivity, the original
observation contract converts its standard deviation by abs(K) and its
measurement by signed K.

## Offline API

Use the isolated pinned Python 3.12 candidate environment only. From
`engine/kernel/python`, the following example uses the synthetic native
example package; the digest is computed here solely for demonstration.
Callers in a future workflow must supply a trusted revision digest.

```python
from pathlib import Path
import hashlib
import numpy as np
from geophos_engine.ert_simpeg_forward import ERTMeshSpec
from geophos_engine.ert_simpeg_sensitivity import linearize_ert

blob = Path("../../../apps/web/nextjs-app/public/examples/ert-observation-package-v1.json").read_bytes()
spec = ERTMeshSpec(-5, 0.5, 50, 30, tuple(0.5*1.5**i for i in range(1, 11)))
m = np.full((spec.nz, spec.nx), np.log(100.0))
linear = linearize_ert(blob, hashlib.sha256(blob).hexdigest(), spec, m)
diagnostics = linear.report()
jv = linear.jvec(np.ones_like(m))
wjv = linear.weighted_jvec(np.ones_like(m))
adjoint = linear.jtvec(np.ones(len(jv)))
gradient = linear.gradient()
```

Each linearization owns its solver fields and fixed model. Reuse the object
only for products at that model; construct another for a different model.
Do not share a mutable solver instance across threads. Model values must be
strictly inside 0.01–1e6 ohm-m; hard-bound tangent policies are not qualified.
The sensitivity budget is 20,000 full cells and 128 observations; existing
forward byte, geometry and electrode limits also apply. These are guards
rather than a production memory guarantee. Invalid shapes, nonfinite
directions, hashes, model bounds, backend output and numerical overflow
fail rather than silently clipping. The report retains the forward
provenance, exact log-model digest, row-ordered data, weights and objective.
No inverse solution, optimizer, uncertainty estimate or dense Jacobian
is produced.

## Independent numerical acceptance

`python -m benchmarks.r09c2b_sensitivity_qualification` compares numerical
products with central differences of the original forward adapter, not
finite differences of its own Jacobian. It uses 16 synthetic observations,
a 5,920-cell mesh (30 x 128 core plus padding), and three different
resistivity models: homogeneous, two-layer and lateral body.
The survey includes mixed array geometries, non-contiguous repeated source
groups, reciprocity and reversed polarities. Three fixed directions
(smooth, deterministic random and core edge) probe each model, including
the differentiated padding. Central steps 1e-2, 1e-3 and 1e-4 are tested;
the second-to-first error ratio checks actual refinement, not merely one
small residual. A separate finite difference of the scalar weighted data
objective checks its gradient. A physically equivalent apparent-resistivity
package challenges weighting and signed conversion consistency.

Local results from the pinned Python 3.12 environment:

| Metric | Result | Predeclared limit |
|---|---:|---:|
| Maximum fine directional derivative relative L2 error | 1.591e-9 | <=1e-4 |
| Maximum fine whitened derivative relative L2 error | 1.229e-9 | <=1e-4 |
| Maximum finite-difference refinement error ratio | 0.010011 | <=0.2 |
| Maximum raw adjoint scalar relative error | 1.717e-15 | <=1e-8 |
| Maximum whitened adjoint scalar relative error | 1.590e-15 | <=1e-8 |
| Maximum uniform log-scaling derivative relative L2 error | 6.887e-15 | <=1e-8 |
| Maximum data objective gradient directional relative error | 2.093e-7 | <=1e-4 |
| Maximum polarity/reciprocity/repeated-row derivative relative L2 error | 3.795e-16 | <=1e-8 |
| Maximum equivalent representation relative L2 error | 9.859e-17 | <=1e-9 |
| Maximum repeated-product relative L2 error | 0 | <=1e-12 |
| Minimum edge-direction signed-response L2 norm | 0.071274 ohm | >=1e-5 ohm |

The JSON report records exact row IDs, hashes, raw and whitened vectors,
finite differences, objective slopes, gradients, model-specific metrics,
limits, backend versions and explicit `field_inversion_qualified: false`.
The edge gate demonstrates nonzero derivative response, not spatial
resolution or a general guarantee of edge recoverability. A non-degenerate
adjoint test uses its own data direction, and compares both raw and
weighted products. Repeated products catch numerical state drift.

CI retains the complete report as an artifact and prints a compact summary;
the benchmark returns nonzero if any of its eleven checks fails. These
results are controlled synthetic derivative-consistency evidence, not
absolute model accuracy on arbitrary meshes, field measurement uncertainty,
inverse identifiability, or convergence of an optimizer.

## Next gate

If R09C.2B CI passes, R09C.3A should add a bounded and regularized synthetic
inverse-problem benchmark. Use fixed external synthetic truth, a separately
specified starting model, weighted data residuals, explicitly defined
regularizer/gradient, descent and termination checks, held-out predictions,
and evidence for nonuniqueness and mesh/model recovery limitations. Avoid
inverse crime by generating a separate validation dataset on a distinct
mesh. The field/production inversion workflow remains blocked until later
qualification and tenant-safe publication gates.

R09C.2B was accepted at `025e4da` (CI run `53014842538`).
See [R09C.3A bounded synthetic inverse-problem qualification](R09C3A_ert_inversion_qualification.md)
for the next offline candidate gate. Field inversion remains disabled.
