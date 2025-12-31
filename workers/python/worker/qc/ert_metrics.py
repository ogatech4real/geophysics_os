"""
ERT QC metrics (reference-grade implementation).

Computes comprehensive QC metrics for ERT data.
"""

from typing import Dict, Any, List
from .base import QCAdapter, QCMetrics, QCFlag, Severity, QCPlotSpec
from .common import (
    compute_basic_stats,
    detect_outliers_mad,
    check_missing_values,
)


class ERTQCAdapter(QCAdapter):
    """QC adapter for ERT data."""
    
    def __init__(self):
        super().__init__("ert")
    
    def compute_metrics(
        self,
        canonical: Dict[str, Any],
        detected: Dict[str, Any],
        provenance: Dict[str, Any],
    ) -> QCMetrics:
        """Compute ERT QC metrics."""
        measurements = canonical.get("measurements", [])
        
        if not measurements:
            return QCMetrics(
                method="ert",
                format=detected.get("format", "unknown"),
                detected=detected,
                summary="No measurements found",
                flags=[QCFlag(
                    code="NO_MEASUREMENTS",
                    severity=Severity.ERROR,
                    message="No measurements in dataset",
                )],
            )
        
        # Extract apparent resistivities
        resistivities = []
        currents = []
        voltages = []
        
        for m in measurements:
            rho = m.get("apparent_resistivity", 0.0)
            if rho > 0:
                resistivities.append(rho)
            
            curr = m.get("current", 0.0)
            if curr != 0:
                currents.append(curr)
            
            volt = m.get("voltage", 0.0)
            if volt != 0:
                voltages.append(volt)
        
        # Compute statistics
        rho_stats = compute_basic_stats(resistivities)
        
        # Outlier detection
        outlier_indices = detect_outliers_mad(resistivities, threshold=3.0)
        outlier_count = len(outlier_indices)
        
        # Geometry sanity checks
        electrode_ordering_errors = self._check_electrode_ordering(measurements)
        spacing_stats = self._compute_spacing_stats(measurements)
        
        # Coverage analysis
        coverage = self._analyze_coverage(measurements)
        
        # Reciprocity checks (if available)
        reciprocity_flags = self._check_reciprocity(measurements)
        
        # Build flags
        flags = []
        
        if outlier_count > 0:
            flags.append(QCFlag(
                code="OUTLIERS_DETECTED",
                severity=Severity.WARNING,
                message=f"Detected {outlier_count} outlier measurements",
                evidence={"outlier_count": outlier_count, "total": len(resistivities)},
            ))
        
        if electrode_ordering_errors > 0:
            flags.append(QCFlag(
                code="ELECTRODE_ORDERING",
                severity=Severity.WARNING,
                message=f"{electrode_ordering_errors} measurements with electrode ordering issues",
                evidence={"error_count": electrode_ordering_errors},
            ))
        
        if rho_stats["min"] is not None and rho_stats["min"] < 0.1:
            flags.append(QCFlag(
                code="LOW_RESISTIVITY",
                severity=Severity.WARNING,
                message="Very low apparent resistivity values detected",
                evidence={"min": rho_stats["min"]},
            ))
        
        if rho_stats["max"] is not None and rho_stats["max"] > 10000:
            flags.append(QCFlag(
                code="HIGH_RESISTIVITY",
                severity=Severity.INFO,
                message="Very high apparent resistivity values detected",
                evidence={"max": rho_stats["max"]},
            ))
        
        flags.extend(reciprocity_flags)
        
        # Build summary
        summary_parts = [
            f"ERT dataset with {len(measurements)} measurements",
            f"Apparent resistivity range: {rho_stats.get('min', 0):.2f} - {rho_stats.get('max', 0):.2f} Ω·m",
        ]
        if outlier_count > 0:
            summary_parts.append(f"{outlier_count} outliers detected")
        
        summary = ". ".join(summary_parts) + "."
        
        # Build recommendations
        recommendations = []
        if outlier_count > len(measurements) * 0.1:
            recommendations.append("Review outlier measurements - may indicate data quality issues")
        if electrode_ordering_errors > 0:
            recommendations.append("Check electrode numbering and measurement geometry")
        if not recommendations:
            recommendations.append("Data quality appears acceptable")
        
        # Build metrics dictionary
        metrics = {
            "measurement_count": len(measurements),
            "valid_resistivity_count": len(resistivities),
            "resistivity_stats": rho_stats,
            "outlier_count": outlier_count,
            "electrode_count": canonical.get("electrode_count", 0),
            "spacing_stats": spacing_stats,
            "coverage": coverage,
        }
        
        return QCMetrics(
            method="ert",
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
        """Generate ERT QC plots."""
        from .plotter import plot_pseudosection, plot_coverage, plot_histogram
        
        measurements = canonical.get("measurements", [])
        plots = []
        
        # Pseudosection plot
        if measurements:
            _, png_bytes = plot_pseudosection(measurements)
            plots.append(QCPlotSpec(
                name="qc_plot_pseudosection",
                title="Apparent Resistivity Pseudosection",
                description="Spatial distribution of apparent resistivity",
                format="png",
            ))
        
        # Coverage plot
        if measurements:
            _, png_bytes = plot_coverage(measurements)
            plots.append(QCPlotSpec(
                name="qc_plot_coverage",
                title="Measurement Coverage",
                description="Electrode usage and coverage",
                format="png",
            ))
        
        # Histogram
        resistivities = [
            m.get("apparent_resistivity", 0.0)
            for m in measurements
            if m.get("apparent_resistivity", 0.0) > 0
        ]
        if resistivities:
            _, png_bytes = plot_histogram(
                resistivities,
                title="Apparent Resistivity Distribution",
                xlabel="Apparent Resistivity (Ω·m)",
            )
            plots.append(QCPlotSpec(
                name="qc_plot_histogram",
                title="Apparent Resistivity Distribution",
                description="Histogram of apparent resistivity values",
                format="png",
            ))
        
        return plots
    
    def _check_electrode_ordering(self, measurements: List[Dict[str, Any]]) -> int:
        """Check electrode ordering sanity."""
        errors = 0
        for m in measurements:
            electrodes = m.get("electrodes", {})
            a = electrodes.get("a", 0)
            b = electrodes.get("b", 0)
            m_pos = electrodes.get("m", 0)
            n_pos = electrodes.get("n", 0)
            
            # Basic sanity: electrodes should be positive
            if any(e < 1 for e in [a, b, m_pos, n_pos]):
                errors += 1
                continue
            
            # Check that electrodes are distinct
            if len(set([a, b, m_pos, n_pos])) < 4:
                errors += 1
        
        return errors
    
    def _compute_spacing_stats(self, measurements: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Compute spacing statistics."""
        spacings = []
        for m in measurements:
            electrodes = m.get("electrodes", {})
            positions = [
                electrodes.get("a", 0),
                electrodes.get("b", 0),
                electrodes.get("m", 0),
                electrodes.get("n", 0),
            ]
            if positions:
                spacing = max(positions) - min(positions)
                spacings.append(spacing)
        
        return compute_basic_stats(spacings)
    
    def _analyze_coverage(self, measurements: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze measurement coverage."""
        all_electrodes = set()
        for m in measurements:
            electrodes = m.get("electrodes", {})
            all_electrodes.add(electrodes.get("a", 0))
            all_electrodes.add(electrodes.get("b", 0))
            all_electrodes.add(electrodes.get("m", 0))
            all_electrodes.add(electrodes.get("n", 0))
        
        return {
            "electrode_count": len(all_electrodes),
            "electrode_range": {
                "min": min(all_electrodes) if all_electrodes else 0,
                "max": max(all_electrodes) if all_electrodes else 0,
            },
        }
    
    def _check_reciprocity(self, measurements: List[Dict[str, Any]]) -> List[QCFlag]:
        """Check reciprocity (if available)."""
        # Placeholder - would need reciprocal measurements
        return []

