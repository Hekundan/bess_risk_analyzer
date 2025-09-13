"""
Inverter efficiency monitoring for battery energy storage systems.

This module implements inverter efficiency drop detection by comparing
current efficiency to historical baselines.
"""

from typing import Dict, Any, List
import pandas as pd
import numpy as np

from ..core.risk_function import RiskFunction, RiskEvent


class InverterEfficiencyDrop(RiskFunction):
    """
    Detect inverter efficiency drops.
    
    This heuristic monitors inverter efficiency by comparing current
    performance to historical baselines and flagging significant drops.
    """
    
    def __init__(self, 
                 short_window: str = "24H",
                 baseline_window: str = "7D",
                 drop_pct: float = 2.0):
        """
        Initialize inverter efficiency detector.
        
        Args:
            short_window: Time window for current efficiency calculation
            baseline_window: Time window for baseline efficiency calculation
            drop_pct: Percentage drop threshold for alerting
        """
        super().__init__(
            name="inverter_efficiency_drop",
            description="Detects significant drops in inverter efficiency"
        )
        self.short_window = short_window
        self.baseline_window = baseline_window
        self.drop_pct = drop_pct
    
    def get_required_columns(self) -> List[str]:
        """Get required columns for inverter efficiency detection."""
        return ['ac_current_a', 'total_voltage', 'total_current']  # Minimum required
    
    def analyze(self, data: pd.DataFrame, **kwargs) -> Dict[str, Any]:
        """
        Analyze data for inverter efficiency drops.
        
        Args:
            data: DataFrame with time-series data
            **kwargs: Additional parameters
            
        Returns:
            Dictionary with score, events, and metadata
        """
        if data.empty:
            return {"score": 0.0, "events": pd.DataFrame(), "metadata": {}}
        
        events = []
        score = 0.0
        
        # Calculate AC power (approximation from current and voltage)
        ac_power = self._calculate_ac_power(data)
        
        if ac_power is not None:
            # Calculate DC power
            dc_power = data['total_voltage'].astype(float) * data['total_current'].astype(float)
            dc_power = dc_power.clip(lower=1e-6)  # Avoid division by zero
            
            # Calculate efficiency
            efficiency = (ac_power / dc_power).replace([np.inf, -np.inf], np.nan)
            
            # Get recent efficiency data
            short_eff = self._get_recent_window(efficiency, self.short_window)
            base_eff = self._get_recent_window(efficiency, self.baseline_window)
            
            if len(short_eff) > 0 and len(base_eff) > 0:
                short_median = float(short_eff.median())
                base_median = float(base_eff.median())
                
                if np.isfinite(short_median) and np.isfinite(base_median) and base_median > 0:
                    rel_drop = (base_median - short_median) / base_median * 100.0
                    
                    if rel_drop > self.drop_pct:
                        # Create event for efficiency drop
                        threshold = base_median * (1 - self.drop_pct / 100.0)
                        event = RiskEvent(
                            timestamp=short_eff.index.max(),
                            metric="inverter_efficiency",
                            value=short_median,
                            threshold=threshold,
                            severity="medium",
                            note=f"η drop {rel_drop:.1f}% (> {self.drop_pct}%)"
                        )
                        events.append(event)
                        
                        # Calculate score based on drop magnitude
                        score = self._score_from_rate(min(rel_drop / 20.0, 1.0))
        
        # Convert events to DataFrame
        events_df = self._events_to_dataframe(events)
        
        return {
            "score": score,
            "events": events_df,
            "metadata": {
                "short_window": self.short_window,
                "baseline_window": self.baseline_window,
                "drop_pct": self.drop_pct,
                "ac_power_calculated": ac_power is not None
            }
        }
    
    def _calculate_ac_power(self, data: pd.DataFrame) -> pd.Series:
        """Calculate AC power from available current and voltage data."""
        # Try to find AC power column first
        ac_power_cols = [col for col in data.columns if 'ac_power' in col.lower()]
        if ac_power_cols:
            return data[ac_power_cols[0]].astype(float)
        
        # Calculate from AC current and voltage if available
        ac_current_cols = [col for col in data.columns if 'ac_current' in col.lower()]
        ac_voltage_cols = [col for col in data.columns if 'ac_voltage' in col.lower()]
        
        if ac_current_cols and ac_voltage_cols:
            # Use first available AC current and voltage
            ac_current = data[ac_current_cols[0]].astype(float)
            ac_voltage = data[ac_voltage_cols[0]].astype(float)
            return ac_current * ac_voltage
        
        return None
    
    def _get_recent_window(self, series: pd.Series, lookback: str) -> pd.Series:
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
