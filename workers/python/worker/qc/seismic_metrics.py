"""
Seismic QC metrics (baseline implementation).
"""

from typing import Dict, Any, List
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCPlotSpec
from .common import compute_basic_stats, check_missing_values


class SeismicQCAdapter(QCAdapter):
    """QC adapter for Seismic data."""
    
    def __init__(self):
        super().__init__("seismic")
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute Seismic QC metrics."""
        traces = canonical.get("traces", [])
        
        if not traces:
            return QCMetrics(
                method="seismic",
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
        trace_lengths = [len(t) for t in traces if t]
        amplitudes = []
        for trace in traces:
            if trace:
                amplitudes.extend([abs(v) for v in trace if v is not None])
        
        # Basic statistics
        trace_stats = compute_basic_stats(trace_lengths)
        amp_stats = compute_basic_stats(amplitudes)
        
        # Dead traces detection
        dead_traces = self._detect_dead_traces(traces)
        
        # Clipping detection
        clipping_count = self._detect_clipping(amplitudes)
        
        # Build flags
        flags = []
        
        if dead_traces > 0:
            flags.append(QCFlag(
                code="DEAD_TRACES",
                severity=Severity.WARNING,
                message=f"Detected {dead_traces} dead or near-zero traces",
                evidence={"dead_count": dead_traces, "total": len(traces)},
            ))
        
        if clipping_count > 0:
            flags.append(QCFlag(
                code="CLIPPING",
                severity=Severity.WARNING,
                message=f"Potential clipping detected in {clipping_count} samples",
                evidence={"clipping_count": clipping_count},
            ))
        
        # Build summary
        summary = (
            f"Seismic dataset with {len(traces)} traces, "
            f"average length {trace_stats.get('mean', 0):.0f} samples. "
            f"Amplitude range: {amp_stats.get('min', 0):.2f} - {amp_stats.get('max', 0):.2f}"
        )
        
        # Build metrics
        metrics = {
            "trace_count": len(traces),
            "trace_stats": trace_stats,
            "amplitude_stats": amp_stats,
            "dead_trace_count": dead_traces,
            "clipping_count": clipping_count,
        }
        
        return QCMetrics(
            method="seismic",
            format=detected.get("format", "unknown"),
            detected=detected,
            summary=summary,
            metrics=metrics,
            flags=flags,
            recommendations=["Review dead traces and clipping"],
            provenance=provenance,
        )
    
    def generate_plots(
        self,
        canonical: Dict[str, Any],
        metrics: QCMetrics,
    ) -> List[QCPlotSpec]:
        """Generate Seismic QC plots."""
        from .plotter import (
            plot_trace_preview,
            plot_histogram,
            plot_spectrum,
            plot_ray_coverage,
        )
        
        traces = canonical.get("traces", [])
        plots = []
        
        # Trace preview
        if traces:
            _, png_bytes = plot_trace_preview(traces, title="Seismic Trace Preview (2D)")
            plots.append(QCPlotSpec(
                name="qc_plot_trace_preview",
                title="Seismic Trace Preview (2D)",
                description="Sample of seismic traces (2D)",
                format="png",
            ))
        
        # Ray coverage plot (if sources/receivers available)
        sources = canonical.get("sources", [])
        receivers = canonical.get("receivers", [])
        if sources or receivers:
            _, png_bytes = plot_ray_coverage(
                sources,
                receivers,
                title="Seismic Ray Coverage (2D)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_ray_coverage",
                title="Seismic Ray Coverage (2D)",
                description="Source-receiver geometry and ray coverage (2D)",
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
        
        # Spectrum (if we have a representative trace)
        if traces and traces[0]:
            _, png_bytes = plot_spectrum(traces[0], title="Frequency Spectrum")
            plots.append(QCPlotSpec(
                name="qc_plot_spectrum",
                title="Frequency Spectrum",
                description="FFT spectrum of representative trace",
                format="png",
            ))
        
        return plots
    
    def _detect_dead_traces(self, traces: List[List[float]]) -> int:
        """Detect dead or near-zero energy traces."""
        dead_count = 0
        for trace in traces:
            if not trace:
                dead_count += 1
                continue
            clean = [abs(v) for v in trace if v is not None]
            if not clean or max(clean) < 1e-6:
                dead_count += 1
        return dead_count
    
    def _detect_clipping(self, amplitudes: List[float]) -> int:
        """Detect potential clipping."""
        if not amplitudes:
            return 0
        max_amp = max(amplitudes)
        # Clipping threshold: within 1% of max
        threshold = max_amp * 0.99
        return sum(1 for a in amplitudes if a >= threshold)

