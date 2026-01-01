"""
Magnetics QC metrics (baseline implementation).
"""

from typing import Dict, Any, List
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCPlotSpec
from .common import compute_basic_stats, detect_outliers_mad


class MagneticsQCAdapter(QCAdapter):
    """QC adapter for Magnetics data."""
    
    def __init__(self):
        super().__init__("magnetics")
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute Magnetics QC metrics."""
        values = canonical.get("values", [])
        coordinates = canonical.get("coordinates", [])
        
        if not values:
            return QCMetrics(
                method="magnetics",
                format=detected.get("format", "unknown"),
                detected=detected,
                summary="No values found",
                flags=[QCFlag(
                    code="NO_DATA",
                    severity=Severity.ERROR,
                    message="No magnetic values in dataset",
                )],
            )
        
        # Compute statistics
        stats = compute_basic_stats(values)
        
        # Outlier detection
        outlier_indices = detect_outliers_mad(values, threshold=3.0)
        outlier_count = len(outlier_indices)
        
        # Range checks (typical magnetic field range)
        range_flags = self._check_range(values)
        
        # Drift trend (if time series)
        drift_flags = self._check_drift(values)
        
        # Build flags
        flags = []
        
        if outlier_count > 0:
            flags.append(QCFlag(
                code="OUTLIERS",
                severity=Severity.WARNING,
                message=f"Detected {outlier_count} outlier values",
            ))
        
        flags.extend(range_flags)
        flags.extend(drift_flags)
        
        # Build summary
        summary = (
            f"Magnetics dataset with {len(values)} measurements. "
            f"Value range: {stats.get('min', 0):.2f} - {stats.get('max', 0):.2f} nT"
        )
        
        # Build metrics
        metrics = {
            "measurement_count": len(values),
            "stats": stats,
            "outlier_count": outlier_count,
            "coordinate_count": len(coordinates),
        }
        
        return QCMetrics(
            method="magnetics",
            format=detected.get("format", "unknown"),
            detected=detected,
            summary=summary,
            metrics=metrics,
            flags=flags,
            recommendations=["Review outliers and drift"],
            provenance=provenance,
        )
    
    def generate_plots(
        self,
        canonical: Dict[str, Any],
        metrics: QCMetrics,
    ) -> List[QCPlotSpec]:
        """Generate Magnetics QC plots."""
        from .plotter import plot_histogram, plot_scatter, plot_anomaly_profile
        
        values = canonical.get("values", [])
        coordinates = canonical.get("coordinates", [])
        plots = []
        
        # Determine dimensionality (2D or 2.5D)
        dimensionality = "2d"  # Default
        if coordinates and len(coordinates) > 0:
            # Check if y coordinates vary (3D) or are constant (2D/2.5D)
            y_coords = [c[1] for c in coordinates if len(c) >= 2]
            if y_coords:
                y_variance = max(y_coords) - min(y_coords) if y_coords else 0.0
                if y_variance > 1e-6:
                    dimensionality = "2.5d"  # Multiple profiles aggregated
        
        # Anomaly profile (2D or 2.5D)
        if coordinates and values and len(coordinates) == len(values):
            # Extract x positions
            x_positions = [c[0] for c in coordinates if len(c) >= 1]
            if x_positions and len(x_positions) == len(values):
                _, png_bytes = plot_anomaly_profile(
                    x_positions,
                    values,
                    title="Magnetic Anomaly Profile",
                    ylabel="Magnetic Anomaly (nT)",
                    dimensionality=dimensionality,
                )
                plots.append(QCPlotSpec(
                    name="qc_plot_anomaly_profile",
                    title=f"Magnetic Anomaly Profile ({dimensionality.upper()})",
                    description=f"Magnetic anomaly profile ({dimensionality})",
                    format="png",
                ))
        
        # Histogram
        if values:
            _, png_bytes = plot_histogram(
                values,
                title="Magnetic Field Distribution",
                xlabel="Magnetic Field (nT)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_histogram",
                title="Magnetic Field Distribution",
                description="Histogram of magnetic field values",
                format="png",
            ))
        
        # Coverage plot (if coordinates available)
        if coordinates and len(coordinates) == len(values):
            x_coords = [c[0] for c in coordinates if len(c) >= 1]
            y_coords = [c[1] for c in coordinates if len(c) >= 2]
            if x_coords and y_coords:
                _, png_bytes = plot_scatter(
                    x_coords,
                    y_coords,
                    title="Survey Coverage",
                    xlabel="X (m)",
                    ylabel="Y (m)",
                )
                plots.append(QCPlotSpec(
                    name="qc_plot_coverage",
                    title="Survey Coverage",
                    description="Station locations",
                    format="png",
                ))
        
        return plots
    
    def _check_range(self, values: List[float]) -> List[QCFlag]:
        """Check if values are within plausible range."""
        flags = []
        if values:
            min_val = min(values)
            max_val = max(values)
            # Typical magnetic field range: -100000 to 100000 nT
            if abs(min_val) > 100000 or abs(max_val) > 100000:
                flags.append(QCFlag(
                    code="UNUSUAL_RANGE",
                    severity=Severity.WARNING,
                    message="Values outside typical magnetic field range",
                    evidence={"min": min_val, "max": max_val},
                ))
        return flags
    
    def _check_drift(self, values: List[float]) -> List[QCFlag]:
        """Check for drift trend."""
        # Simple linear trend check
        if len(values) < 10:
            return []
        
        # Compute linear trend
        n = len(values)
        x = list(range(n))
        x_mean = sum(x) / n
        y_mean = sum(values) / n
        
        numerator = sum((x[i] - x_mean) * (values[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))
        
        if denominator == 0:
            return []
        
        slope = numerator / denominator
        
        # Flag significant drift
        if abs(slope) > 10:  # Threshold in nT per sample
            return [QCFlag(
                code="DRIFT_DETECTED",
                severity=Severity.INFO,
                message="Significant drift trend detected",
                evidence={"slope": slope},
            )]
        
        return []

