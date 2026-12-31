# R09C.0A — Scientific readiness and forward feasibility

Baseline: recovery/integration-baseline at 4d41d2906836306f9c3b1ce6613a1a4d09a509ad.
Candidate branch: recovery/scientific-baseline.

## Decision and scope

The validated ERT QC path stays enabled, unchanged. No database migration,
storage-policy change, hosted reset, runtime dependency change or new field
inversion capability is introduced. The old ERT inversion workflow previously
substituted synthetic observations for field datasets (in both 2D and 3D).
Its handler now returns the explicit failed result ERT_INVERSION_NOT_QUALIFIED
with no artifacts or updates, even if invoked directly through the registry.
Its historical experimental implementation remains in Git at the baseline.

The legacy model identifier ert:ert_2d_fdm:1.0.0 refers to the homogeneous
half-space approximation, not a spatial finite-difference forward. Its
scalar reference and existing unit tests are retained. The diagnostic
records five Wenner responses, compares equal-mean laterally swapped grids,
and measures the actual existing Gauss-Newton finite-difference Jacobian.
The expected rank-one signature (three insensitive columns of four) is a
documented blocker, not a scientific pass.

An independent two-layer surface Wenner analytic fixture evaluates the
image-source series in geophos_engine/ert_scientific_readiness.py. An upper
20 ohm-m layer of 5 m thickness over 100 ohm-m half-space produces a
spacing-dependent apparent response, from approximately 20.09 ohm-m at
1 m spacing to 86.16 ohm-m at 64 m. The legacy vector mapping produces 20
ohm-m at every spacing. This reference is synthetic and restricted to
moderate contrasts; not an inversion backend, not a field-data fixture.

## Backend shortlist and decision

- SimPEG: preferred candidate for the next bounded 2.5D forward/inverse
  research stage. MIT license; Python-based DC resistivity nodal model,
  discretize meshes and explicit conductivity mappings. The pinned
  experiment uses SimPEG 0.25.2 (Python >=3.11), but the pinned discretize
  0.13.0, geoana 0.9.0 and pymatsolver 0.5.1 require Python >=3.12.
  Use Python 3.12 for the isolated candidate and leave the existing engine
  and worker environments unchanged. Verify runtime image fit, transitive
  licenses and full dependency lock before adoption.
- pyGIMLi: strong independent comparator or alternative, including a
  documented 2.5D point-source ERT formulation and ERTManager. Apache-2.0
  license; its recommended conda/mamba install would be a distinct packaging
  decision. Not executed in this phase.
- ResIPy: useful external comparison workflow wrapping the R* codes. Treat
  the external executable, platform support and license as separate
  qualifications. Not executed in this phase.
- Native solver development: only if measured evidence shows a supported
  external approach is unsuitable. Retain the analytical half-space as a
  regression reference.

Primary documentation:
- https://pypi.org/project/simpeg/0.25.2/
- https://github.com/simpeg/simpeg/blob/main/LICENSE
- https://www.pygimli.org/_examples_auto/3_ert/plot_04_ert_2_5d_potential/
- https://www.pygimli.org/about/
- https://www.pygimli.org/user-guide/getting-started/installation/
- https://resipy.org/

## Reproduce

From the existing engine venv, with the engine directory as cwd:

    python -m pytest tests -q --tb=short
    python -m geophos_engine.ert_scientific_readiness --expect-blocked

Without --expect-blocked, the diagnostic returns exit 2 on purpose: the
legacy solver has NOT qualified. With --expect-blocked, exit 0 means that
the known blocker was reproduced; unexpected signature changes fail CI.
No CLI flag approves field inversion.

The optional candidate benchmark uses an isolated environment. It does not
change engine/worker requirements. The scientific dependencies are pinned;
CI records the exact resolved transitive environment (not yet a full runtime
lock). In Windows CMD from the repository root, after installing Python
3.12 if necessary:

    py -3.12 -m venv C:\ProjectFiles\GeophysicsOS-ERT-Benchmark-py312
    C:\ProjectFiles\GeophysicsOS-ERT-Benchmark-py312\Scripts\python.exe -m pip install -r engine\kernel\python\benchmarks\r09c0-simpeg-requirements.txt
    cd engine\kernel\python
    set OPENBLAS_NUM_THREADS=1
    set OMP_NUM_THREADS=1
    set MPLBACKEND=Agg
    C:\ProjectFiles\GeophysicsOS-ERT-Benchmark-py312\Scripts\python.exe -m benchmarks.r09c0_simpeg_forward_spike

The existing Windows workstation need not install another interpreter for
this change; the separate CI job uses Python 3.12. The synthetic forward
test compares two meshes with fixed exterior padding, 78 Wenner observations,
a uniform model, a two-layer model, and two swapped-position bodies. Candidate
thresholds: finer mesh max relative analytic error <= 5% per model; max
relative difference with the coarser mesh <= 7%; max difference for relocated
body >= 2 ohm-m. These preliminary tolerances apply only to this fixture.
This geometry does not certify arbitrary electrode arrays, topography, IP,
buried geometries, anisotropy, inverse convergence or field-scale performance.
The benchmark never enables a workflow. It reports field_inversion_qualified
as false regardless of forward feasibility.

## Executed local evidence (31 December 2026)

Linux Python 3.12.16: pinned NumPy 2.0.1, SciPy 1.14.0, Pydantic 2.8.2;
engine suite with pytest 9.2.0: 89 passed and 30 subtests passed.
Worker suite with pytest 7.4.3 and loopback/dummy credentials: 188 passed.
The isolated SimPEG 0.25.2 forward experiment (78 observations, fixed exterior
padding) reproduced these values:

| Metric | 0.5 m grid | 0.25 m grid |
|---|---:|---:|
| Mesh cells | 5,920 | 19,320 |
| Max homogeneous relative error | 6.394% | 1.671% |
| Max two-layer relative error | 6.370% | 1.663% |
| Max relocated-body response difference | 8.530 ohm-m | 8.888 ohm-m |

Max core-refinement relative difference across all four models: 4.646%.
Wall time approximately 20 seconds on this audit environment, not a hosted
capacity benchmark. Preliminary forward thresholds passed. Field inversion
remains unqualified. Python 3.10/3.11 and live Supabase CI acceptance are
pending after application of the patch.

## CI acceptance

The same workflow now runs on recovery/scientific-baseline and retains the
existing recovery/integration-baseline trigger. It adds separate full engine
regression jobs (Python 3.10 and 3.11) and the Python 3.12 candidate spike,
while the previous real Supabase integration, worker, web build and security
checks remain unchanged. CI artifacts retain numerical JSON and candidate
dependency evidence. Full PR/main consolidation remains a separate release
gate. All constituent jobs must pass before accepting R09C.0A.

The initial R09C.0A CI run at b4f9dc8 passed both engine regression jobs
and the live Supabase integration job. The candidate never ran because pip
rejected discretize 0.13.0 on Python 3.11. R09C.0AA aligns only the isolated
candidate interpreter with the tested Python 3.12 environment. It does not
downgrade dependencies, relax numerical thresholds, or change the production
runtime. Repeat all four CI jobs before qualification of this forward spike.

## Next gate — R09C.0B

R09C.0B is staged: [R09C.0B1 retains append-only QC publication revisions](R09C0B1_qc_publication_revisions.md); R09C.0B2 must still verify and pin raw input revisions.

Design and enforce an append-only dataset revision contract before enabling
any field inversion: registration/hash verification, immutable raw bytes,
per-run pinned input revision and retained normalized object references,
parser/schema versions, explicitly validated arrays/units/axis convention,
and publication linked to a specific QC-successful revision. Two QC runs
against the same dataset must not make the first run's normalized bytes
unavailable. Test changed raw bytes, concurrent submissions, stale lease
rejection, previous-run read authorization, and cross-tenant revision access
using disposable Supabase. Do not apply hosted migrations until validated.

R09C.1 must separately qualify measured-observation mapping, positive/log
parameterization, observation standard deviations and weight semantics,
derivative/adjoint consistency, mesh-aware regularization, stopping reason,
residual recomputation, independent noisy synthetic anomaly recovery (avoid
an inverse crime as the only evidence), and resolution/coverage diagnostics.
No synthetic substitution for missing observed data; no claim of inversion
success merely because a solver terminates. Only after those gates may a
new versioned workflow be integrated into the existing leased publication
path. No expansion to other methods until this ERT slice is proved.

R09C.0B2 defines verified input registration and per-run source pinning in
[R09C0B2_verified_input_revisions.md](R09C0B2_verified_input_revisions.md).

R09C.0B2A was validated on commit
`2f2981dfcf287fa8b5056563c8a79f37681760c1` (GitHub Actions run
52994958277). R09C.1A introduces the bounded
[ERT observation contract and weighting rules](R09C1A_ert_observation_contract.md).
It deliberately does not enable field inversion or treat legacy QC as
scientifically qualified.
