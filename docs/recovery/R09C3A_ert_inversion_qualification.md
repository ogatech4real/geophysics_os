# R09C.3A — Bounded, regularized synthetic ERT inversion

## Baseline and scope

R09C.2B was accepted at `025e4daaa5a1dc7517c3d6612e1719d4e3554fb1`
after all four jobs in GitHub Actions run `53014842538` passed.
R09C.3A builds an isolated inverse solver on the qualified signed
forward/adjoint contracts. It does not change worker dispatch, routes,
database migrations, dependencies, or production scientific readiness.

The API requires an explicitly declared synthetic observation package.
That declaration is not authenticated field acquisition evidence. Do not
route operational surveys through this candidate. All reports retain
`field_inversion_qualified: false`.

## Computational formulation

The independent parameters are natural-log resistivities on a rectangular,
surface-first equal-block grid. Each block exactly partitions a set of
forward core cells. The block expansion B repeats each value; its adjoint
B^T sums core gradients. The forward solver and sensitivity adapter retain
their signed ABMN order and padded mesh rules.

For block log model q, fixed reference q_ref, signed measured transfer
resistance d, standard deviation sigma, and diagonal W=diag(1/sigma):

    phi_d = 0.5 ||W (F(B q) - d)||²
    phi_m = 0.5 a_s ||q - q_ref||²
          + 0.5 a_x ||D_x q||² + 0.5 a_z ||D_z q||²
    phi   = phi_d + phi_m

D_x and D_z are first differences between neighboring parameter blocks,
in index coordinates; there is no cyclic boundary or hidden padding
penalty. These are dimensionless discrete penalties with explicit weights,
not physical derivative norms or a calibrated statistical prior.
The gradient sums the qualified data adjoint through B^T and the exact
smallness and first-difference gradients.

SciPy L-BFGS-B operates directly on bounded log parameters, rather than
clipping the recovered physical model. The initial model, reference,
bounds, regularization and budgets are mandatory arguments. The optimizer
evaluates the full weighted sum, not an averaged data misfit. The algorithm
uses matrix-free sensitivity products and no dense Jacobian.
Every accepted iterate retains total/data/penalty objectives, weighted RMS,
projected-gradient diagnostic, model digest and evaluation count. Failed
trial points are not accepted. A strict evaluation cap counts every new
expensive forward/gradient evaluation. Budget exhaustion returns the last
accepted model with explicit nonconvergence; invalid/nonfinite physics or
non-descent accepted iterates fail rather than publish a result.

Hard candidate limits: 10,000 full forward cells, 96 observations, 256
parameters, 120 accepted iterations, 200 expensive objective evaluations.
These are resource guards, not operational concurrency guarantees.

## Offline usage

Run only in the existing pinned Python 3.12 candidate environment from
`engine/kernel/python`. For a reproducible small synthetic example:

```python
from pathlib import Path
import hashlib
import numpy as np
from geophos_engine.ert_simpeg_forward import ERTMeshSpec
from geophos_engine.ert_simpeg_inversion import ERTInversionSpec, invert_ert

blob = Path("../../../apps/web/nextjs-app/public/examples/ert-observation-package-v1.json").read_bytes()
mesh = ERTMeshSpec(-5, .5, 50, 30, tuple(.5*1.5**i for i in range(1, 9)))
config = ERTInversionSpec(10, 5, 10, 300, .6, 3, 3, 50, 80, .04, 2e-6)
initial = np.full(config.shape, np.log(90.))
reference = np.full(config.shape, np.log(100.))
result = invert_ert(blob, hashlib.sha256(blob).hexdigest(), mesh,
                    config, initial, reference)
```

The local hash above is for demonstration; future workflow callers require
a trusted pinned revision. The report includes bounds, reference and starting
models, final block and expanded core model, model hashes, predictions, signed
observations, weights, residuals, objective history, termination and backend
versions. A returned model is not a guarantee of convergence, uniqueness,
precision, or a scientifically fit field result.

## Numerical benchmark and developmental record

The benchmark creates a 20 ohm-m conductive body in an 80 ohm-m background,
x in [8.5, 15.5) m and depth in [0.75, 3.25) m, from grid centers on a fine
0.25 m forward mesh with wider padding. It adds seeded independent Gaussian
noise with standard deviation 3% of absolute signed resistance plus 0.005
ohm. The inversion forward mesh is 0.5 m and the parameter grid is coarser
than the truth grid. This reduces discretization inverse crime, but uses the
same physics backend, not a different solver or independent field truth.

The initial development fit uses 50 observations (Wenner and dipole-dipole) and starts from
110 ohm-m with a separate homogeneous 100 ohm-m reference. A fixed 17-row
development holdout is disjoint in reciprocal/signed quadrupole classes.
The optimizer receives only the training package.

The initial 2 m block-grid development run converged in 85 accepted
iterations (98 objective evaluations). It improved training weighted RMS
from 33.917 to 1.174 and held-out RMS from 33.003 to 3.608. However, the
predeclared held-out absolute RMS ceiling of 2.5 failed. This is retained
as an explicit negative result in
[R09C3A_initial_coarse_evidence.json](R09C3A_initial_coarse_evidence.json).
To reproduce, run `python -m benchmarks.r09c3a_inversion_qualification --initial-coarse`;
a failing gate/nonzero exit is expected. Do not treat that run as accepted.

The first one-metre parameter-grid refinement increased degrees of freedom;
smallness was area-scaled by 1/4 (from 0.6 to 0.15) while index-difference
weights were retained. The same original holdout still failed (3.036 versus
2.5), although a fresh half-metre-offset suite passed (2.400). Training RMS
of 0.575 indicates potential noise fitting. The original and fresh validation
sets were therefore examined and are now retrospective checks. See
[R09C3A_refined_grid_evidence.json](R09C3A_refined_grid_evidence.json);
`--refined-grid` reproduces this blocked developmental variant.

The third design systematically interleaves odd-x dipole-dipole quadrupoles
across every existing gap, increasing training coverage without taking any
original or later held-out reading into the fit. It preserves the original
50 observations and adds independently simulated/noisy training readings
with a separate fixed seed. Both smallness and smoothness weights are doubled
relative to the first refined grid to discourage noise fitting. This is a
declared survey/regularization design change following developmental
failures, not a comparison using the same training set. The final design
has the same 256 parameter blocks, the same physical bounds, and a modified
explicit optimizer budget/tolerance. No original acceptance threshold is
relaxed.

A final prospective validation suite includes new half-metre-offset
Schlumberger-like and unequal-length dipole-dipole configurations, with
a further fixed noise seed. It is disjoint in signed/reciprocal classes
from training and both inspected sets. Its data are generated/scored only
after fitting. All validation suites share the same synthetic truth; a
pass is not evidence of transfer to other geology or real data.
A separate homogeneous benchmark uses closed-form four-point half-space
resistance rather than simulated truth and recovers one uniform model
parameter against an analytical 65 ohm-m reference.

The primary gate checks descent, bounds, termination, training and held-out
weighted RMS, positive broad conductor contrast and localization, and
log-model RMSE relative to the starting model on common parameter blocks.
All validation suites apply the same held-out RMS and improvement limits. A
central-difference test of the full regularized objective on the starting
model independently checks the block-space gradient.

Run `python -m benchmarks.r09c3a_inversion_qualification` to obtain the
complete JSON evidence. CI prints compact metrics, retains exact input
package JSON/hash, truth/model grids, predicted vectors, objective history,
limits, checks and the solver provenance. It returns nonzero if any
primary gate fails. No gate converts a synthetic recovery into a qualified
field inversion or enables publication.

## Local qualified candidate results

Pinned Python 3.12 numerical candidate; 74 training observations
(24 added interleaved dipole-dipole rows), 17 original developmental holdout,
19 offset developmental validation and 19 final prospective observations.
The 6,216-cell truth mesh is distinct from the 2,050-cell inversion mesh,
which has 256 equal 1 m model blocks. The latter is highly underdetermined:
the regularizer selects one model, not a uniquely identified solution.

| Metric | Local result | Gate |
|---|---:|---:|
| Training weighted RMS ratio | 0.02912 | <=0.40 |
| Original holdout weighted RMS ratio | 0.05912 | <=0.50 |
| Training weighted RMS | 0.99343 | <=1.80 |
| Original holdout weighted RMS | 1.95116 | <=2.50 |
| Total objective ratio | 0.001603 | <=0.18 |
| Block log-model RMSE ratio | 0.34374 | <=0.90 |
| Target/flank mean log contrast | 0.99888 | >=0.15 |
| Shallow lateral contrast centroid error | 0.07183 m | <=5 m |
| Maximum accepted objective increase | 0 | <=1e-8 |
| Maximum log-bound violation | 0 | <=1e-12 |
| Accepted iterations | 70 | >=2 |
| Optimizer convergence flag | true | true |
| Offset developmental validation RMS ratio | 0.05121 | <=0.50 |
| Offset developmental validation RMS | 1.72865 | <=2.50 |
| Complete regularized objective gradient relative error | 1.996e-9 | <=1e-4 |
| Final prospective validation RMS ratio | 0.04870 | <=0.50 |
| Final prospective validation RMS | 1.73845 | <=2.50 |
| Analytical uniform recovery relative error | 0.002316 | <=0.05 |
| Analytical uniform recovery weighted RMS | 0.04970 | <=1.50 |
| Analytical uniform optimizer convergence flag | true | true |

The optimizer converged using 81 objective evaluations for the heterogeneous
model. The initial/final objective was approximately 43,084.88 / 69.04.
Log-model RMSE changed from 0.51523 to 0.17710. The recovered target-region
geometric mean was 30.52 ohm-m versus 82.86 ohm-m in the selected flanks, not
an exact reproduction of the 20 ohm-m inclusion. The reported centroid near
11.93 m is a broad synthetic contrast diagnostic, **not** a demonstrated
7 cm spatial resolution: the model blocks are 1 m wide, the centroid uses
the known fixture scoring masks, and model nonuniqueness remains.
The separate analytical homogeneous benchmark recovered 64.8495 ohm-m
from a known 65 ohm-m reference. The report contains all numerical evidence.
GitHub CI must independently pass on the submitted commit.

## Next gate

R09C.3B must examine noise, model and prior sensitivity, regularization
tradeoffs, starting-model dependence, mesh adequacy, confidence/coverage
limits and nonuniqueness across multiple distinct synthetic truth models.
Any uncertainty estimate must be described with its assumptions and tested
for calibration; do not interpret the present objective or centroid as
an uncertainty bound. Field-data validation and real deployment remain
separate later gates; no database or hosted service change is required.

R09C.3B1 extends this isolated candidate through a frozen multi-truth and
single-factor perturbation study. See
[R09C3B1_ert_robustness_protocol.md](R09C3B1_ert_robustness_protocol.md).
Neither a successful robustness gate nor a converged optimizer qualifies
field inversion, calibrated uncertainty, or mesh independence.
