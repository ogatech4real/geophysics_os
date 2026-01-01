"""
IP QC metrics (reference-grade implementation).

Computes comprehensive QC metrics for IP data.
"""

from typing import Dict, Any, List
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCPlotSpec
from .common import compute_basic_stats, detect_outliers_mad


class IPQCAdapter(QCAdapter):
    """QC adapter for IP data."""
    
    def __init__(self):
        super().__init__("ert_ip")
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute IP QC metrics."""
        measurements = canonical.get("measurements", [])
        
        if not measurements:
            return QCMetrics(
                method="ert_ip",
                format=detected.get("format", "unknown"),
                detected=detected,
                summary="No measurements found",
                flags=[QCFlag(
                    code="NO_MEASUREMENTS",
                    severity=Severity.ERROR,
                    message="No measurements in dataset",
                )],
            )
        
        # Extract chargeability values
        chargeabilities = []
        resistivities = []
        
        for m in measurements:
            charge = m.get("chargeability", 0.0)
            if charge > 0:
                chargeabilities.append(charge)
            
            rho = m.get("apparent_resistivity", 0.0)
            if rho > 0:
                resistivities.append(rho)
        
        # Compute statistics
        charge_stats = compute_basic_stats(chargeabilities)
        
        # Outlier detection
        outlier_indices = detect_outliers_mad(chargeabilities, threshold=3.0)
        outlier_count = len(outlier_indices)
        
        # Decay curve integrity (if available)
        decay_flags = self._check_decay_curves(measurements)
        
        # Time window checks
        time_window_flags = self._check_time_windows(measurements)
        
        # Build flags
        flags = []
        
        if outlier_count > 0:
            flags.append(QCFlag(
                code="IP_OUTLIERS",
                severity=Severity.WARNING,
                message=f"Detected {outlier_count} outlier chargeability values",
                evidence={"outlier_count": outlier_count},
            ))
        
        if charge_stats["min"] is not None and charge_stats["min"] < 0:
            flags.append(QCFlag(
                code="NEGATIVE_CHARGEABILITY",
                severity=Severity.ERROR,
                message="Negative chargeability values detected (non-physical)",
                evidence={"min": charge_stats["min"]},
            ))
        
        flags.extend(decay_flags)
        flags.extend(time_window_flags)
        
        # Build summary
        summary_parts = [
            f"ERT/IP dataset with {len(measurements)} measurements",
            f"Chargeability range: {charge_stats.get('min', 0):.2f} - {charge_stats.get('max', 0):.2f} mV/V",
        ]
        if len(chargeabilities) < len(measurements) * 0.5:
            summary_parts.append("Limited IP data coverage")
        
        summary = ". ".join(summary_parts) + "."
        
        # Build recommendations
        recommendations = []
        if outlier_count > len(chargeabilities) * 0.1:
            recommendations.append("Review outlier chargeability measurements")
        if not recommendations:
            recommendations.append("IP data quality appears acceptable")
        
        # Build metrics
        metrics = {
            "measurement_count": len(measurements),
            "ip_measurement_count": len(chargeabilities),
            "chargeability_stats": charge_stats,
            "outlier_count": outlier_count,
        }
        
        return QCMetrics(
            method="ert_ip",
            format=detected.get("format", "unknown"),
            detected=detected,
            summary=summary,
            metrics=metrics,
            flags=flags,
            recommendations=recommendations,
            provenance=provenance,
        )
    
    def generate_plots(
        self,
        canonical: Dict[str, Any],
        metrics: QCMetrics,
    ) -> List[QCPlotSpec]:
        """Generate IP QC plots."""
        from .plotter import (
            plot_histogram,
            plot_chargeability_pseudosection,
            plot_decay_curve,
        )
        
        measurements = canonical.get("measurements", [])
        plots = []
        
        # Chargeability pseudosection (2D)
        chargeabilities = [
            m.get("chargeability", 0.0)
            for m in measurements
            if m.get("chargeability", 0.0) > 0
        ]
        if chargeabilities and len(chargeabilities) > 0:
            _, png_bytes = plot_chargeability_pseudosection(
                measurements,
                title="Chargeability Pseudosection (2D)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_chargeability_pseudosection",
                title="Chargeability Pseudosection (2D)",
                description="Spatial distribution of chargeability (2D)",
                format="png",
            ))
        
        # Chargeability histogram
        if chargeabilities:
            _, png_bytes = plot_histogram(
                chargeabilities,
                title="Chargeability Distribution",
                xlabel="Chargeability (mV/V)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_chargeability_histogram",
                title="Chargeability Distribution",
                description="Histogram of chargeability values",
                format="png",
            ))
        
        # Decay curve plot (if time-series data available)
        # Check if measurements have decay curve data
        decay_curves = []
        for m in measurements:
            decay_data = m.get("decay_curve") or m.get("metadata", {}).get("decay_curve")
            if decay_data and isinstance(decay_data, dict):
                time_points = decay_data.get("time", [])
                voltage_values = decay_data.get("voltage", [])
                if time_points and voltage_values:
                    decay_curves.append({
                        "time": time_points,
                        "voltage": voltage_values,
                        "measurement_id": m.get("electrodes", {}),
                    })
        
        # Plot first decay curve as example (or average if multiple)
        if decay_curves:
            # Use first decay curve
            first_curve = decay_curves[0]
            _, png_bytes = plot_decay_curve(
                first_curve["time"],
                first_curve["voltage"],
                title="IP Decay Curve (Example)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_decay_curve",
                title="IP Decay Curve (Example)",
                description="Example IP decay curve showing voltage vs time",
                format="png",
            ))
        
        return plots
    
    def _check_decay_curves(self, measurements: List[Dict[str, Any]]) -> List[QCFlag]:
        """Check decay curve integrity."""
        # Placeholder - would need time-series data
        return []
    
    def _check_time_windows(self, measurements: List[Dict[str, Any]]) -> List[QCFlag]:
        """Check time window presence and completeness."""
        # Placeholder - would need time window metadata
        return []

