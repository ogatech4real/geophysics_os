"""
EM QC metrics (baseline implementation).
"""

from typing import Dict, Any, List
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCPlotSpec
from .common import compute_basic_stats, detect_outliers_mad, check_missing_values


class EMQCAdapter(QCAdapter):
    """QC adapter for EM data."""
    
    def __init__(self):
        super().__init__("em")
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute EM QC metrics."""
        channels = canonical.get("channels", [])
        frequencies = canonical.get("frequencies", [])
        
        if not channels:
            return QCMetrics(
                method="em",
                format=detected.get("format", "unknown"),
                detected=detected,
                summary="No channels found",
                flags=[QCFlag(
                    code="NO_DATA",
                    severity=Severity.ERROR,
                    message="No EM channels in dataset",
                )],
            )
        
        # Extract apparent conductivity/resistivity
        conductivities = []
        resistivities = []
        
        for channel in channels:
            if isinstance(channel, dict):
                cond = channel.get("apparent_conductivity", 0.0)
                res = channel.get("apparent_resistivity", 0.0)
                if cond > 0:
                    conductivities.append(cond)
                if res > 0:
                    resistivities.append(res)
        
        # Range checks
        range_flags = self._check_ranges(conductivities, resistivities)
        
        # Channel completeness
        completeness_flags = self._check_completeness(channels, frequencies)
        
        # Outlier detection
        all_values = conductivities + resistivities
        outlier_indices = detect_outliers_mad(all_values, threshold=3.0)
        outlier_count = len(outlier_indices)
        
        # Build flags
        flags = []
        
        if outlier_count > 0:
            flags.append(QCFlag(
                code="OUTLIERS",
                severity=Severity.WARNING,
                message=f"Detected {outlier_count} outlier values",
            ))
        
        flags.extend(range_flags)
        flags.extend(completeness_flags)
        
        # Build summary
        summary = (
            f"EM dataset with {len(channels)} channels, "
            f"{len(frequencies)} frequencies. "
            f"Conductivity range: {min(conductivities) if conductivities else 0:.2f} - "
            f"{max(conductivities) if conductivities else 0:.2f} mS/m"
        )
        
        # Build metrics
        metrics = {
            "channel_count": len(channels),
            "frequency_count": len(frequencies),
            "conductivity_stats": compute_basic_stats(conductivities),
            "resistivity_stats": compute_basic_stats(resistivities),
            "outlier_count": outlier_count,
        }
        
        return QCMetrics(
            method="em",
            format=detected.get("format", "unknown"),
            detected=detected,
            summary=summary,
            metrics=metrics,
            flags=flags,
            recommendations=["Review outliers and channel completeness"],
            provenance=provenance,
        )
    
    def generate_plots(
        self,
        canonical: Dict[str, Any],
        metrics: QCMetrics,
    ) -> List[QCPlotSpec]:
        """Generate EM QC plots."""
        from .plotter import plot_histogram, plot_scatter
        
        channels = canonical.get("channels", [])
        frequencies = canonical.get("frequencies", [])
        plots = []
        
        # Channel response plot
        if channels and frequencies:
            conductivities = [
                ch.get("apparent_conductivity", 0.0)
                for ch in channels
                if isinstance(ch, dict)
            ]
            if conductivities and len(conductivities) == len(frequencies):
                _, png_bytes = plot_scatter(
                    frequencies,
                    conductivities,
                    title="Channel Response",
                    xlabel="Frequency (Hz)",
                    ylabel="Apparent Conductivity (mS/m)",
                )
                plots.append(QCPlotSpec(
                    name="qc_plot_channel_response",
                    title="Channel Response",
                    description="EM response vs frequency",
                    format="png",
                ))
        
        # Histogram
        all_values = []
        for ch in channels:
            if isinstance(ch, dict):
                val = ch.get("apparent_conductivity", 0.0)
                if val > 0:
                    all_values.append(val)
        if all_values:
            _, png_bytes = plot_histogram(
                all_values,
                title="Conductivity Distribution",
                xlabel="Apparent Conductivity (mS/m)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_histogram",
                title="Conductivity Distribution",
                description="Histogram of conductivity values",
                format="png",
            ))
        
        return plots
    
    def _check_ranges(self, conductivities: List[float], resistivities: List[float]) -> List[QCFlag]:
        """Check for non-physical values."""
        flags = []
        
        # Negative conductivity
        neg_cond = sum(1 for c in conductivities if c < 0)
        if neg_cond > 0:
            flags.append(QCFlag(
                code="NEGATIVE_CONDUCTIVITY",
                severity=Severity.ERROR,
                message="Negative conductivity values detected (non-physical)",
            ))
        
        # Negative resistivity
        neg_res = sum(1 for r in resistivities if r < 0)
        if neg_res > 0:
            flags.append(QCFlag(
                code="NEGATIVE_RESISTIVITY",
                severity=Severity.ERROR,
                message="Negative resistivity values detected (non-physical)",
            ))
        
        return flags
    
    def _check_completeness(self, channels: List[Any], frequencies: List[float]) -> List[QCFlag]:
        """Check channel completeness."""
        flags = []
        
        if frequencies:
            expected_count = len(frequencies)
            actual_count = len(channels)
            if actual_count < expected_count:
                flags.append(QCFlag(
                    code="INCOMPLETE_CHANNELS",
                    severity=Severity.WARNING,
                    message=f"Missing channels: {expected_count - actual_count}",
                ))
        
        return flags

