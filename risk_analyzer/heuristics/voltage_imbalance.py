"""
Voltage imbalance detection for battery energy storage systems.

This module implements voltage imbalance detection by monitoring cell voltage
spreads and identifying sustained imbalances that may indicate cell degradation.
"""

from typing import Dict, Any, List
import pandas as pd
import numpy as np

from ..core.risk_function import RiskFunction, RiskEvent


class VoltageImbalance(RiskFunction):
    """
    Detect voltage imbalances in battery systems.
    
    This heuristic monitors cell voltage spreads and flags sustained
    imbalances that exceed acceptable thresholds.
    """
    
    def __init__(self, 
                 threshold_mv: float = 50.0,
                 min_consecutive: int = 3):
        """
        Initialize voltage imbalance detector.
        
        Args:
            threshold_mv: Voltage difference threshold in millivolts
            min_consecutive: Minimum consecutive samples for sustained imbalance
        """
        super().__init__(
            name="voltage_imbalance",
            description="Detects sustained cell voltage imbalances"
        )
        self.threshold_mv = threshold_mv
        self.min_consecutive = min_consecutive
    
    def get_required_columns(self) -> List[str]:
        """Get required columns for voltage imbalance detection."""
        return ['pack1_cell1_voltage', 'pack1_cell2_voltage']  # Minimum required
    
    def analyze(self, data: pd.DataFrame, **kwargs) -> Dict[str, Any]:
        """
        Analyze data for voltage imbalances.
        
        Args:
            data: DataFrame with time-series data
            **kwargs: Additional parameters
            
        Returns:
            Dictionary with score, events, and metadata
        """
        if data.empty:
            return {"score": 0.0, "events": pd.DataFrame(), "metadata": {}}
        
        events = []
        
        # Find voltage columns
        voltage_cols = [col for col in data.columns if 'cell' in col and 'voltage' in col]
        
        if len(voltage_cols) < 2:
            return {
                "score": 0.0, 
                "events": pd.DataFrame(), 
                "metadata": {"error": "Insufficient voltage columns found"}
            }
        
        # Calculate voltage differences
        voltage_data = data[voltage_cols].astype(float)
        voltage_max = voltage_data.max(axis=1)
        voltage_min = voltage_data.min(axis=1)
        voltage_diff = voltage_max - voltage_min
        
        # Convert threshold from mV to V
        threshold_v = self.threshold_mv / 1000.0
        
        # Check for exceedances
        recent = self._get_recent_window(voltage_diff, "1D")
        hits = recent > threshold_v
        
        # Find sustained exceedances
        consec = (hits != hits.shift()).cumsum()
        run_lengths = hits.groupby(consec).cumsum()
        sustained = hits & (run_lengths >= self.min_consecutive)
        
        # Create events for sustained imbalances
        for timestamp in recent.index[sustained]:
            val = recent.loc[timestamp]
            event = RiskEvent(
                timestamp=timestamp,
                metric="cell_dV",
                value=float(val),
                threshold=threshold_v,
                severity="high",
                note=f"ΔV>{self.threshold_mv} mV for ≥{self.min_consecutive} samples"
            )
            events.append(event)
        
        # Calculate exceedance rate
        exceed_rate = float(hits.mean()) if len(recent) else 0.0
        
        # Convert events to DataFrame
        events_df = self._events_to_dataframe(events)
        
        # Calculate risk score
        score = self._score_from_rate(exceed_rate)
        
        return {
            "score": score,
            "events": events_df,
            "metadata": {
                "threshold_mv": self.threshold_mv,
                "min_consecutive": self.min_consecutive,
                "voltage_cols_found": len(voltage_cols),
                "exceedance_rate": exceed_rate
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
