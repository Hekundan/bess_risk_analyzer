"""
IGBT overtemperature detection for battery energy storage systems.

This module implements IGBT overtemperature detection by monitoring
IGBT temperatures and thermal margins.
"""

from typing import Dict, Any, List, Optional
import pandas as pd
import numpy as np

from ..core.risk_function import RiskFunction, RiskEvent


class IgbtOvertemp(RiskFunction):
    """
    Detect IGBT overtemperature conditions.
    
    This heuristic monitors IGBT temperatures and thermal margins
    to identify potential thermal stress conditions.
    """
    
    def __init__(self, 
                 abs_limit_c: float = 85.0,
                 margin_c: float = 30.0):
        """
        Initialize IGBT overtemperature detector.
        
        Args:
            abs_limit_c: Absolute temperature limit in Celsius
            margin_c: Thermal margin over ambient in Celsius
        """
        super().__init__(
            name="igbt_overtemp",
            description="Detects IGBT overtemperature conditions"
        )
        self.abs_limit_c = abs_limit_c
        self.margin_c = margin_c
    
    def get_required_columns(self) -> List[str]:
        """Get required columns for IGBT overtemperature detection."""
        return ['temp_igbt']  # Minimum required
    
    def analyze(self, data: pd.DataFrame, **kwargs) -> Dict[str, Any]:
        """
        Analyze data for IGBT overtemperature.
        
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
        
        # Check IGBT temperature
        igbt_temp_cols = [col for col in data.columns if 'igbt' in col.lower() and 'temp' in col.lower()]
        
        if not igbt_temp_cols:
            return {
                "score": 0.0, 
                "events": pd.DataFrame(), 
                "metadata": {"error": "No IGBT temperature columns found"}
            }
        
        igbt_temp = data[igbt_temp_cols[0]].astype(float)
        recent = self._get_recent_window(igbt_temp, "1D")
        
        # Check absolute temperature limit
        hits_abs = recent > self.abs_limit_c
        exceed_rate = float(hits_abs.mean()) if len(recent) else 0.0
        
        # Create events for absolute limit exceedances
        for timestamp, val in recent[hits_abs].items():
            event = RiskEvent(
                timestamp=timestamp,
                metric="igbt_temp",
                value=float(val),
                threshold=self.abs_limit_c,
                severity="high",
                note="IGBT temperature above absolute limit"
            )
            events.append(event)
        
        # Check thermal margin if ambient temperature is available
        ambient_cols = [col for col in data.columns if any(term in col.lower() 
                      for term in ['ambient', 'outside', 'env'])]
        
        if ambient_cols:
            ambient_temp = data[ambient_cols[0]].astype(float)
            thermal_margin = igbt_temp - ambient_temp
            
            recent_margin = self._get_recent_window(thermal_margin, "1D")
            hits_margin = recent_margin > self.margin_c
            margin_exceed_rate = float(hits_margin.mean()) if len(recent_margin) else 0.0
            exceed_rate = max(exceed_rate, margin_exceed_rate)
            
            # Create events for thermal margin exceedances
            for timestamp, val in recent_margin[hits_margin].items():
                event = RiskEvent(
                    timestamp=timestamp,
                    metric="igbt_margin",
                    value=float(val),
                    threshold=self.margin_c,
                    severity="medium",
                    note="IGBT over ambient margin"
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
                "abs_limit_c": self.abs_limit_c,
                "margin_c": self.margin_c,
                "igbt_temp_cols_found": len(igbt_temp_cols),
                "ambient_cols_found": len(ambient_cols)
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
