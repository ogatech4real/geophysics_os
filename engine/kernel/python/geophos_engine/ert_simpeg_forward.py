"""R09C.2A: bounded, isolated flat-surface 2.5D DC ERT forward adapter.

This is a candidate numerical forward engine, not a worker workflow, an
inversion implementation, or proof of accuracy for arbitrary field data.
SimPEG is imported lazily in the dedicated Python 3.12 environment.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import importlib.metadata
import json
import math
from numbers import Real
import re

import numpy as np

from .ert_observation_package import load_ert_observation_package

FORWARD_SCHEMA_VERSION = "ert-simpeg-forward/v1"
MAX_FORWARD_CELLS = 50_000
MAX_FORWARD_OBSERVATIONS = 512
MAX_FORWARD_ELECTRODES = 1024
NODE_TOLERANCE_CELLS = 1e-7
MIN_RESISTIVITY_OHM_M = 0.01
MAX_RESISTIVITY_OHM_M = 1e6
N_WAVENUMBERS = 11
# The numerical comparison is version-specific. Do not silently run a
# differently resolved direct backend and label it with the same identity.
PINNED_BACKEND = {
    "simpeg": "0.25.2", "discretize": "0.13.0", "pymatsolver": "0.5.1",
    "geoana": "0.9.0", "libdlf": "0.3.0", "numpy": "2.0.1", "scipy": "1.14.0",
}


def _finite_real(value, field):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise ValueError(f"{field}: expected a finite real number")
    try:
        value = float(value)
    except (ValueError, OverflowError) as exc:
        raise ValueError(f"{field}: outside floating-point range") from exc
    if not math.isfinite(value):
        raise ValueError(f"{field}: expected a finite real number")
    return value


@dataclass(frozen=True)
class ERTMeshSpec:
    """Uniform square core with explicit, symmetric expanding exterior padding.

    Core cell rows in the model run from surface down; columns run left to
    right. Padding widths are ordered from the core outward, in metres.
    The core is shifted internally to local x=0 for numerical stability.
    """
    x_min_m: float
    cell_size_m: float
    nx: int
    nz: int
    padding_widths_m: tuple[float, ...]

    def __post_init__(self):
        x_min = _finite_real(self.x_min_m, "x_min_m")
        size = _finite_real(self.cell_size_m, "cell_size_m")
        if abs(x_min) > 1e7 or not 0.01 <= size <= 1000.0:
            raise ValueError("Mesh origin or cell size outside bounded candidate domain")
        if type(self.nx) is not int or type(self.nz) is not int or self.nx < 4 or self.nz < 2:
            raise ValueError("Core dimensions must be integers with nx>=4 and nz>=2")
        if not isinstance(self.padding_widths_m, (tuple, list)) or not 1 <= len(self.padding_widths_m) <= 24:
            raise ValueError("Require 1 to 24 explicit padding widths")
        pad = tuple(_finite_real(v, "padding width") for v in self.padding_widths_m)
        if any(v < size or v > 100_000 for v in pad) or any(a > b for a, b in zip(pad, pad[1:])):
            raise ValueError("Padding widths must be nondecreasing and at least the core cell size")
        if (self.nx + 2 * len(pad)) * (self.nz + len(pad)) > MAX_FORWARD_CELLS:
            raise ValueError("Mesh exceeds candidate cell budget")
        if max(self.nx * size + 2 * sum(pad), self.nz * size + sum(pad)) > 100_000:
            raise ValueError("Mesh extent exceeds bounded candidate domain")
        object.__setattr__(self, "x_min_m", x_min)
        object.__setattr__(self, "cell_size_m", size)
        object.__setattr__(self, "padding_widths_m", pad)

    @property
    def total_cells(self) -> int:
        p = len(self.padding_widths_m)
        return (self.nx + 2*p) * (self.nz + p)

    def to_json_bytes(self) -> bytes:
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode("utf-8")


def _core_resistivity(model, spec):
    # Validate declared cells before casting; mixed bool/float Python lists
    # must not accidentally become a numerical resistivity grid.
    try:
        values = np.asarray(model, dtype=object)
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid resistivity grid") from exc
    if values.shape != (spec.nz, spec.nx):
        raise ValueError("Core resistivity grid must have shape (nz, nx), surface-first")
    rho = np.asarray([_finite_real(v, "resistivity cell") for v in values.flat],
                     dtype=np.float64).reshape(values.shape)
    if np.any(rho < MIN_RESISTIVITY_OHM_M) or np.any(rho > MAX_RESISTIVITY_OHM_M):
        raise ValueError("Resistivity outside bounded candidate range 0.01–1e6 ohm-m")
    return rho


def _mesh_conductivity(core_rho, spec):
    """Extend core edge values into padding, then map to x-fastest cells."""
    p = len(spec.padding_widths_m)
    extended = np.pad(core_rho, ((0, p), (p, p)), mode="edge")
    # Discretize orders cells from bottom up, x fastest. Our user grid
    # is surface-first, hence reverse rows before C flattening.
    sigma = np.ascontiguousarray(1.0 / extended[::-1, :]).ravel(order="C")
    if sigma.shape != (spec.total_cells,) or not np.all(np.isfinite(sigma)):
        raise ValueError("Invalid conductivity mapping")
    return sigma


def _resolve_backend():
    versions = {}
    for name, pinned in PINNED_BACKEND.items():
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError as exc:
            raise RuntimeError("Install the isolated pinned ERT SimPEG environment") from exc
        if installed != pinned:
            raise RuntimeError(f"Unqualified backend version for {name}: expected {pinned}, found {installed}")
        versions[name] = installed
    return versions


def _group_sources(observations):
    """Group ordered current dipoles without changing published row order."""
    groups = {}
    for index, row in enumerate(observations):
        a, b, m, n = row.electrode_ids
        groups.setdefault((a, b), []).append((index, m, n))
    return groups


class ERTForwardProblem:
    """A validated geometry and reusable lazy numerical simulation.

    Construct with prepare_ert_forward; do not share a mutable solver
    instance concurrently. Each prediction identifies the model and package.
    """

    def __init__(self, package, package_digest, mesh_spec, node_indices, max_node_offset):
        self._package = package
        self._package_digest = package_digest
        self._spec = mesh_spec
        self._node_indices = node_indices
        self._max_node_offset = max_node_offset
        self._groups = _group_sources(package.observations.observations)
        self._simulation = None
        self._versions = None
        self._solver_order = None

    def _build_simulation(self):
        versions = _resolve_backend()
        from discretize import TensorMesh
        from pymatsolver import SolverLU
        from simpeg import maps
        from simpeg.electromagnetics.static import resistivity as dc

        spec = self._spec
        pad = np.asarray(spec.padding_widths_m, dtype=float)
        hx = np.r_[pad[::-1], np.full(spec.nx, spec.cell_size_m), pad]
        hz = np.r_[pad[::-1], np.full(spec.nz, spec.cell_size_m)]
        mesh = TensorMesh([hx, hz], x0=[-float(pad.sum()), -float(hz.sum())])
        if mesh.nC != spec.total_cells:
            raise RuntimeError("Unexpected backend mesh cell count")

        def location(electrode_id):
            # Only a node already matched within the declared tolerance.
            return np.array([mesh.nodes_x[len(pad) + self._node_indices[electrode_id]],
                             mesh.nodes_y[-1]], dtype=float)

        sources, solver_order = [], []
        for (a, b), receivers in self._groups.items():
            rx = dc.receivers.Dipole(
                np.array([location(m) for _, m, _ in receivers]),
                np.array([location(n) for _, _, n in receivers]), data_type="volt",
            )
            sources.append(dc.sources.Dipole([rx], location(a), location(b), current=1.0))
            solver_order.extend(i for i, _, _ in receivers)
        simulation = dc.Simulation2DNodal(
            mesh, survey=dc.Survey(sources), sigmaMap=maps.IdentityMap(nP=mesh.nC),
            solver=SolverLU, nky=N_WAVENUMBERS,
        )
        if simulation.survey.nD != len(solver_order):
            raise RuntimeError("Unexpected backend survey data count")
        self._versions = versions
        self._solver_order = np.asarray(solver_order, dtype=np.intp)
        self._simulation = simulation

    def predict(self, core_resistivity_ohm_m) -> dict:
        """Predict signed R (ohms) and derived apparent rho (ohm metres).

        No measurement value, uncertainty, or geometric factor is used as
        a model parameter or substituted for a calculation. The geometric
        factor is used only after the unit-current potential prediction.
        """
        rho = _core_resistivity(core_resistivity_ohm_m, self._spec)
        sigma = _mesh_conductivity(rho, self._spec)
        if self._simulation is None:
            self._build_simulation()
        # Volt for a 1 A ordered current dipole is numerically transfer R.
        return self._response(rho, self._simulation.dpred(sigma))

    def _response(self, rho, solver_values) -> dict:
        """Assemble the same signed prediction and provenance from solved fields."""
        solver_values = np.asarray(solver_values)
        rows = self._package.observations.observations
        if solver_values.shape != (len(rows),) or not np.isrealobj(solver_values) or not np.all(np.isfinite(solver_values)):
            raise RuntimeError("Invalid backend response shape or non-finite/complex prediction")
        signed_r = np.empty(len(rows), dtype=np.float64)
        signed_r[self._solver_order] = solver_values
        with np.errstate(over="ignore", invalid="ignore"):
            apparent = signed_r * np.array([row.geometric_factor_m for row in rows])
        # Do not take abs(), force positivity, or clip a signed prediction.
        if not np.all(np.isfinite(signed_r)) or not np.all(np.isfinite(apparent)):
            raise RuntimeError("Unrepresentable forward prediction")
        mesh_bytes = self._spec.to_json_bytes()
        model_digest = hashlib.sha256(
            b"ert-forward-model/v1\0" + mesh_bytes + b"\0"
            + rho.astype("<f8", copy=False).tobytes(order="C")
        ).hexdigest()
        return {
            "schema_version": FORWARD_SCHEMA_VERSION,
            "mode": "isolated_candidate_forward_only",
            "field_inversion_qualified": False,
            "observation_package_sha256": self._package_digest,
            "declared_data_origin": self._package.data_origin,
            "mesh_sha256": hashlib.sha256(mesh_bytes).hexdigest(),
            "model_sha256": model_digest,
            "mesh_spec": json.loads(mesh_bytes),
            "core_model_order": "surface_first_rows_x_increasing_columns",
            "padding_policy": "nearest_core_edge_extension",
            "total_cells": self._spec.total_cells,
            "max_electrode_node_offset_m": self._max_node_offset,
            "source_count": len(self._groups),
            "source_current_a": 1.0,
            "nky": N_WAVENUMBERS,
            "backend": "SimPEG.Simulation2DNodal/SolverLU",
            "backend_versions": dict(self._versions),
            "observation_ids": [row.id for row in rows],
            "predicted_transfer_resistance_ohm": signed_r.tolist(),
            "predicted_apparent_resistivity_ohm_m": apparent.tolist(),
        }


def prepare_ert_forward(package_bytes: bytes, expected_sha256: str,
                        mesh_spec: ERTMeshSpec) -> ERTForwardProblem:
    """Verify exact package identity and validate geometry before solver imports.

    Expected SHA-256 must come from the caller's trusted, pinned revision.
    This offline interface checks bytes, not database ownership or acquisition.
    """
    if (not isinstance(package_bytes, bytes) or not isinstance(expected_sha256, str)
            or re.fullmatch("[0-9a-f]{64}", expected_sha256) is None):
        raise ValueError("Require exact package bytes and lowercase SHA-256")
    if len(package_bytes) > 20 * 1024 * 1024:
        raise ValueError("Package exceeds byte budget")
    digest = hashlib.sha256(package_bytes).hexdigest()
    if digest != expected_sha256:
        raise ValueError("Observation package SHA-256 mismatch")
    if not isinstance(mesh_spec, ERTMeshSpec):
        raise ValueError("Require explicit ERTMeshSpec")
    package = load_ert_observation_package(package_bytes)
    data = package.observations
    if len(data.observations) > MAX_FORWARD_OBSERVATIONS or len(data.electrodes) > MAX_FORWARD_ELECTRODES:
        raise ValueError("Survey exceeds bounded candidate electrode/observation budget")
    nodes, max_offset = {}, 0.0
    for electrode in data.electrodes:
        local_x = electrode.x_m - mesh_spec.x_min_m
        index_float = local_x / mesh_spec.cell_size_m
        if not math.isfinite(index_float) or not 1 <= index_float <= mesh_spec.nx - 1:
            raise ValueError("Electrode outside core interior (one-cell margin required)")
        index = round(index_float)
        offset_cells = abs(index_float - index)
        if offset_cells > NODE_TOLERANCE_CELLS:
            raise ValueError("Electrode does not coincide with an explicit core surface node")
        nodes[electrode.id] = index
        max_offset = max(max_offset, offset_cells * mesh_spec.cell_size_m)
    if len(set(nodes.values())) != len(nodes):
        raise ValueError("Distinct electrodes collapse onto the same mesh node")
    return ERTForwardProblem(package, digest, mesh_spec, nodes, max_offset)
