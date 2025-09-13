"""
Thermal anomaly detection for battery energy storage systems.

This module implements thermal anomaly detection by monitoring cell temperature
spreads and HVAC system performance.
"""

from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np
from datetime import datetime

from ..core.risk_function import RiskFunction, RiskEvent


class ThermalAnomaly(RiskFunction):
    """
    Detect thermal anomalies in battery systems.
    
    This heuristic monitors:
    - Cell temperature spreads (ΔT) exceeding thresholds
    - HVAC system temperature differentials
    - Sustained thermal anomalies over time
    """
    
    def __init__(self, 
                 delta_t_thresh_c: float = 10.0,
                 hold_minutes: int = 15,
                 hvac_dt_thresh_c: float = 8.0):
        """
        Initialize thermal anomaly detector.
        
        Args:
            delta_t_thresh_c: Temperature difference threshold in Celsius
            hold_minutes: Minimum duration for sustained anomaly
            hvac_dt_thresh_c: HVAC temperature difference threshold
        """
        super().__init__(
            name="thermal_anomaly",
            description="Detects cell temperature spreads and HVAC thermal anomalies"
        )
        self.delta_t_thresh_c = delta_t_thresh_c
        self.hold_minutes = hold_minutes
        self.hvac_dt_thresh_c = hvac_dt_thresh_c
    
    def get_required_columns(self) -> List[str]:
        """Get required columns for thermal anomaly detection."""
        return ['pack1_cell1_temp', 'pack1_cell2_temp']  # Minimum required
    
    def analyze(self, data: pd.DataFrame, **kwargs) -> Dict[str, Any]:
        """
        Analyze data for thermal anomalies.
        
        Args:
            data: DataFrame with time-series data
            **kwargs: Additional parameters
            
        Returns:
            Dictionary with score, events, and metadata
        """
        if data.empty:
            return {"score": 0.0, "events": pd.DataFrame(), "metadata": {}}
        
        events = []
        exceed_rate = 0.0
        
        # Calculate cell temperature differences
        cell_temp_cols = [col for col in data.columns if 'cell' in col and 'temp' in col]
        
        if len(cell_temp_cols) >= 2:
            # Calculate temperature spreads
            cell_temps = data[cell_temp_cols].astype(float)
            cell_max_temp = cell_temps.max(axis=1)
            cell_min_temp = cell_temps.min(axis=1)
            cell_dt = cell_max_temp - cell_min_temp
            
            # Check for sustained exceedances
            sustained = (
                cell_dt.rolling(f"{self.hold_minutes}T").min() > self.delta_t_thresh_c
            )
            
            recent = self._get_recent_window(sustained, "1D")
            exceed_rate = float(recent.mean()) if len(recent) else 0.0
            
            # Create events for sustained anomalies
            recent_dt = self._get_recent_window(cell_dt, "1D")
            for timestamp, val in recent_dt[recent].items():
                event = RiskEvent(
                    timestamp=timestamp,
                    metric="cell_dT",
                    value=float(val),
                    threshold=self.delta_t_thresh_c,
                    severity="high",
                    note=f"ΔT>{self.delta_t_thresh_c}°C sustained ~{self.hold_minutes} min"
                )
                events.append(event)
        
        # Check HVAC temperature differentials if available
        hvac_cols = [col for col in data.columns if any(term in col.lower() 
                      for term in ['return_water_temp', 'outlet', 'hvac'])]
        
        if len(hvac_cols) >= 2:
            hvac_temps = data[hvac_cols].astype(float)
            hvac_dt = hvac_temps.max(axis=1) - hvac_temps.min(axis=1)
            
            recent_hvac = self._get_recent_window(hvac_dt, "1D")
            if len(recent_hvac):
                threshold = max(self.hvac_dt_thresh_c, float(recent_hvac.quantile(0.95)))
                hits = recent_hvac > threshold
                hvac_exceed_rate = float(hits.mean())
                exceed_rate = max(exceed_rate, hvac_exceed_rate)
                
                for timestamp, val in recent_hvac[hits].items():
                    event = RiskEvent(
                        timestamp=timestamp,
                        metric="hvac_dT",
                        value=float(val),
                        threshold=threshold,
                        severity="medium",
                        note="HVAC ΔT unusually large"
                    )
                    events.append(event)
        
        # Convert events to DataFrame
        events_df = self._events_to_dataframe(events)
        
        # Calculate risk score
        score = self._score_from_rate(exceed_rate)
        
        return {
            "score": score,
            "events": events_df,
            "metadata": {
                "delta_t_thresh_c": self.delta_t_thresh_c,
                "hold_minutes": self.hold_minutes,
                "hvac_dt_thresh_c": self.hvac_dt_thresh_c,
                "cell_temp_cols_found": len(cell_temp_cols),
                "hvac_cols_found": len(hvac_cols)
            }
        }
    
    def _get_recent_window(self, series: pd.Series, lookback: str = "1D") -> pd.Series:
        """Get recent data within the specified lookback period."""
        if series.empty:
            return series
        end = series.index.max()
        start = end - pd.to_timedelta(lookback)
        return series.loc[(series.index >= start) & (series.index <= end)]
    
    def _score_from_rate(self, exceed_rate: float) -> float:
        """Convert exceedance rate to risk score."""
        return float(np.clip(1 - np.exp(-3 * exceed_rate), 0, 1))
    
    def _events_to_dataframe(self, events: List[RiskEvent]) -> pd.DataFrame:
        """Convert events to DataFrame."""
        if not events:
            return pd.DataFrame(columns=["timestamp", "metric", "value", "threshold", "severity", "note"]).set_index("timestamp")
        
        rows = [event.to_dict() for event in events]
        df = pd.DataFrame(rows)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        return df.set_index("timestamp").sort_index()
