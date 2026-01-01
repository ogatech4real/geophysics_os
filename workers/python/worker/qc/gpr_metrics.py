"""
GPR QC metrics (baseline implementation).
"""

from typing import Dict, Any, List
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCPlotSpec
from .common import compute_basic_stats, check_missing_values


class GPRQCAdapter(QCAdapter):
    """QC adapter for GPR data."""
    
    def __init__(self):
        super().__init__("gpr")
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute GPR QC metrics."""
        traces = canonical.get("traces", [])
        
        if not traces:
            return QCMetrics(
                method="gpr",
                format=detected.get("format", "unknown"),
                detected=detected,
                summary="No traces found",
                flags=[QCFlag(
                    code="NO_TRACES",
                    severity=Severity.ERROR,
                    message="No traces in dataset",
                )],
            )
        
        # Extract trace statistics
        amplitudes = []
        for trace in traces:
            if trace:
                amplitudes.extend([abs(v) for v in trace if v is not None])
        
        amp_stats = compute_basic_stats(amplitudes)
        
        # DC drift check
        dc_drift = self._check_dc_drift(traces)
        
        # Clipping detection
        clipping_count = self._detect_clipping(amplitudes)
        
        # Missing/NaN detection
        missing_info = check_missing_values(amplitudes)
        
        # Build flags
        flags = []
        
        if dc_drift > 0.1:
            flags.append(QCFlag(
                code="DC_DRIFT",
                severity=Severity.WARNING,
                message="Significant DC drift detected",
                evidence={"drift": dc_drift},
            ))
        
        if clipping_count > 0:
            flags.append(QCFlag(
                code="CLIPPING",
                severity=Severity.WARNING,
                message=f"Potential clipping detected in {clipping_count} samples",
            ))
        
        if missing_info["has_missing"]:
            flags.append(QCFlag(
                code="MISSING_DATA",
                severity=Severity.WARNING,
                message=f"Missing data detected: {missing_info['missing_pct']:.1f}%",
            ))
        
        # Build summary
        summary = (
            f"GPR dataset with {len(traces)} traces. "
            f"Amplitude range: {amp_stats.get('min', 0):.2f} - {amp_stats.get('max', 0):.2f}"
        )
        
        # Build metrics
        metrics = {
            "trace_count": len(traces),
            "amplitude_stats": amp_stats,
            "dc_drift": dc_drift,
            "clipping_count": clipping_count,
            "missing_data": missing_info,
        }
        
        return QCMetrics(
            method="gpr",
            format=detected.get("format", "unknown"),
            detected=detected,
            summary=summary,
            metrics=metrics,
            flags=flags,
            recommendations=["Review DC drift and clipping"],
            provenance=provenance,
        )
    
    def generate_plots(
        self,
        canonical: Dict[str, Any],
        metrics: QCMetrics,
    ) -> List[QCPlotSpec]:
        """Generate GPR QC plots."""
        from .plotter import plot_radargram, plot_histogram
        
        traces = canonical.get("traces", [])
        plots = []
        
        # Radargram (2D)
        if traces:
            positions = canonical.get("positions", None)
            time_axis = canonical.get("time_axis", None)
            _, png_bytes = plot_radargram(
                traces,
                positions=positions,
                time_axis=time_axis,
                title="GPR Radargram (2D)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_radargram",
                title="GPR Radargram (2D)",
                description="2D GPR radargram showing time vs distance",
                format="png",
            ))
        
        # Amplitude histogram
        amplitudes = []
        for trace in traces:
            if trace:
                amplitudes.extend([abs(v) for v in trace if v is not None])
        if amplitudes:
            _, png_bytes = plot_histogram(
                amplitudes,
                title="Amplitude Distribution",
                xlabel="Amplitude",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_amplitude_histogram",
                title="Amplitude Distribution",
                description="Histogram of trace amplitudes",
                format="png",
            ))
        
        return plots
    
    def _check_dc_drift(self, traces: List[List[float]]) -> float:
        """Check for DC drift (mean removal indicator)."""
        if not traces:
            return 0.0
        means = []
        for trace in traces:
            if trace:
                clean = [v for v in trace if v is not None]
                if clean:
                    means.append(sum(clean) / len(clean))
        if not means:
            return 0.0
        return max(means) - min(means) if means else 0.0
    
    def _detect_clipping(self, amplitudes: List[float]) -> int:
        """Detect potential clipping."""
        if not amplitudes:
            return 0
        max_amp = max(amplitudes)
        threshold = max_amp * 0.99
        return sum(1 for a in amplitudes if a >= threshold)

