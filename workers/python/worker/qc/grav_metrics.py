"""
Gravity QC metrics (baseline implementation).
"""

from typing import Dict, Any, List
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCPlotSpec
from .common import compute_basic_stats, detect_outliers_mad


class GravityQCAdapter(QCAdapter):
    """QC adapter for Gravity data."""
    
    def __init__(self):
        super().__init__("gravity")
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute Gravity QC metrics."""
        values = canonical.get("values", [])
        station_ids = canonical.get("station_ids", [])
        
        if not values:
            return QCMetrics(
                method="gravity",
                format=detected.get("format", "unknown"),
                detected=detected,
                summary="No values found",
                flags=[QCFlag(
                    code="NO_DATA",
                    severity=Severity.ERROR,
                    message="No gravity values in dataset",
                )],
            )
        
        # Compute statistics
        stats = compute_basic_stats(values)
        
        # Outlier detection
        outlier_indices = detect_outliers_mad(values, threshold=3.0)
        outlier_count = len(outlier_indices)
        
        # Repeat station consistency (if station IDs available)
        repeat_flags = self._check_repeat_stations(values, station_ids)
        
        # Build flags
        flags = []
        
        if outlier_count > 0:
            flags.append(QCFlag(
                code="OUTLIERS",
                severity=Severity.WARNING,
                message=f"Detected {outlier_count} outlier values",
            ))
        
        flags.extend(repeat_flags)
        
        # Build summary
        summary = (
            f"Gravity dataset with {len(values)} measurements. "
            f"Value range: {stats.get('min', 0):.4f} - {stats.get('max', 0):.4f} mGal"
        )
        
        # Build metrics
        metrics = {
            "measurement_count": len(values),
            "stats": stats,
            "outlier_count": outlier_count,
            "station_count": len(set(station_ids)) if station_ids else 0,
        }
        
        return QCMetrics(
            method="gravity",
            format=detected.get("format", "unknown"),
            detected=detected,
            summary=summary,
            metrics=metrics,
            flags=flags,
            recommendations=["Review outliers and repeat station consistency"],
            provenance=provenance,
        )
    
    def generate_plots(
        self,
        canonical: Dict[str, Any],
        metrics: QCMetrics,
    ) -> List[QCPlotSpec]:
        """Generate Gravity QC plots."""
        from .plotter import plot_histogram, plot_anomaly_profile
        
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
                    title="Gravity Anomaly Profile",
                    ylabel="Gravity Anomaly (mGal)",
                    dimensionality=dimensionality,
                )
                plots.append(QCPlotSpec(
                    name="qc_plot_anomaly_profile",
                    title=f"Gravity Anomaly Profile ({dimensionality.upper()})",
                    description=f"Gravity anomaly profile ({dimensionality})",
                    format="png",
                ))
        
        # Histogram
        if values:
            _, png_bytes = plot_histogram(
                values,
                title="Gravity Distribution",
                xlabel="Gravity (mGal)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_histogram",
                title="Gravity Distribution",
                description="Histogram of gravity values",
                format="png",
            ))
        
        return plots
    
    def _check_repeat_stations(self, values: List[float], station_ids: List[str]) -> List[QCFlag]:
        """Check repeat station consistency."""
        if not station_ids or len(station_ids) != len(values):
            return []
        
        # Group by station ID
        station_groups = {}
        for sid, val in zip(station_ids, values):
            if sid not in station_groups:
                station_groups[sid] = []
            station_groups[sid].append(val)
        
        # Check consistency
        flags = []
        for sid, vals in station_groups.items():
            if len(vals) > 1:
                std = max(vals) - min(vals)
                if std > 0.1:  # Threshold in mGal
                    flags.append(QCFlag(
                        code="REPEAT_INCONSISTENCY",
                        severity=Severity.WARNING,
                        message=f"Repeat station {sid} shows inconsistency",
                        evidence={"station": sid, "range": std},
                    ))
        
        return flags

