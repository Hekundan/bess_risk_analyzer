"""
HVAC stress detection for battery energy storage systems.

This module implements HVAC stress detection by monitoring temperature
differentials and auxiliary power consumption.
"""

from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np

from ..core.risk_function import RiskFunction, RiskEvent


class HvacStress(RiskFunction):
    """
    Detect HVAC system stress.
    
    This heuristic monitors HVAC temperature differentials and auxiliary
    power consumption to identify system stress conditions.
    """
    
    def __init__(self, 
                 delta_t_thresh_c: float = 8.0,
                 aux_z_thresh: float = 2.0):
        """
        Initialize HVAC stress detector.
        
        Args:
            delta_t_thresh_c: Temperature difference threshold in Celsius
            aux_z_thresh: Z-score threshold for auxiliary power
        """
        super().__init__(
            name="hvac_stress",
            description="Detects HVAC system stress from temperature differentials and power consumption"
        )
        self.delta_t_thresh_c = delta_t_thresh_c
        self.aux_z_thresh = aux_z_thresh
    
    def get_required_columns(self) -> List[str]:
        """Get required columns for HVAC stress detection."""
        return ['return_water_temp', 'outside_temp']  # Minimum required
    
    def analyze(self, data: pd.DataFrame, **kwargs) -> Dict[str, Any]:
        """
        Analyze data for HVAC stress.
        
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
        
        # Check for temperature differentials
        temp_cols = [col for col in data.columns if any(term in col.lower() 
                    for term in ['return_water_temp', 'outside_temp', 'temp_ambient'])]
        
        if len(temp_cols) >= 2:
            temp_data = data[temp_cols].astype(float)
            temp_diff = temp_data.max(axis=1) - temp_data.min(axis=1)
            
            recent = self._get_recent_window(temp_diff, "1D")
            hits_dt = recent > self.delta_t_thresh_c
            exceed_rate = float(hits_dt.mean()) if len(recent) else 0.0
            
            # Create events for temperature differentials
            for timestamp, val in recent[hits_dt].items():
                event = RiskEvent(
                    timestamp=timestamp,
                    metric="hvac_dT",
                    value=float(val),
                    threshold=self.delta_t_thresh_c,
                    severity="medium",
                    note="HVAC ΔT above threshold"
                )
                events.append(event)
        
        # Check for auxiliary power anomalies if available
        aux_power_cols = [col for col in data.columns if any(term in col.lower() 
                          for term in ['aux', 'hvac', 'cooling', 'fan'])]
        
        if aux_power_cols:
            aux_power = data[aux_power_cols[0]].astype(float)
            z_scores = self._calculate_zscore(aux_power)
            
            recent_z = self._get_recent_window(z_scores, "1D")
            hits_z = recent_z > self.aux_z_thresh
            aux_exceed_rate = float(hits_z.mean()) if len(recent_z) else 0.0
            exceed_rate = max(exceed_rate, aux_exceed_rate)
            
            # Create events for auxiliary power anomalies
            for timestamp, val in recent_z[hits_z].items():
                event = RiskEvent(
                    timestamp=timestamp,
                    metric="aux_power_z",
                    value=float(val),
                    threshold=self.aux_z_thresh,
                    severity="low",
                    note="Aux power unusually high"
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
                "aux_z_thresh": self.aux_z_thresh,
                "temp_cols_found": len(temp_cols),
                "aux_power_cols_found": len(aux_power_cols)
            }
        }
    
    def _get_recent_window(self, series: pd.Series, lookback: str = "1D") -> pd.Series:
        """Get recent data within the specified lookback period."""
        if series.empty:
            return series
        end = series.index.max()
        start = end - pd.to_timedelta(lookback)
        return series.loc[(series.index >= start) & (series.index <= end)]
    
    def _calculate_zscore(self, series: pd.Series) -> pd.Series:
        """Calculate z-scores for a series."""
        series = series.astype(float)
        mean_val = series.mean(skipna=True)
        std_val = series.std(skipna=True)
        return (series - mean_val) / (std_val + 1e-9)
    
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
