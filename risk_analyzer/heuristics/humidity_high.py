"""
High humidity detection for battery energy storage systems.

This module implements humidity monitoring to detect conditions that
may lead to corrosion or other moisture-related issues.
"""

from typing import Dict, Any, List
import pandas as pd
import numpy as np

from ..core.risk_function import RiskFunction, RiskEvent


class HumidityHigh(RiskFunction):
    """
    Detect high humidity conditions.
    
    This heuristic monitors humidity levels and flags conditions
    that may lead to corrosion or moisture-related issues.
    """
    
    def __init__(self, threshold_pct: float = 80.0):
        """
        Initialize high humidity detector.
        
        Args:
            threshold_pct: Humidity threshold percentage
        """
        super().__init__(
            name="humidity_high",
            description="Detects high humidity conditions that may cause corrosion"
        )
        self.threshold_pct = threshold_pct
    
    def get_required_columns(self) -> List[str]:
        """Get required columns for humidity detection."""
        return ['humidity']  # Minimum required
    
    def analyze(self, data: pd.DataFrame, **kwargs) -> Dict[str, Any]:
        """
        Analyze data for high humidity conditions.
        
        Args:
            data: DataFrame with time-series data
            **kwargs: Additional parameters
            
        Returns:
            Dictionary with score, events, and metadata
        """
        if data.empty:
            return {"score": 0.0, "events": pd.DataFrame(), "metadata": {}}
        
        events = []
        
        # Find humidity columns
        humidity_cols = [col for col in data.columns if 'humidity' in col.lower()]
        
        if not humidity_cols:
            return {
                "score": 0.0, 
                "events": pd.DataFrame(), 
                "metadata": {"error": "No humidity columns found"}
            }
        
        humidity = data[humidity_cols[0]].astype(float)
        recent = self._get_recent_window(humidity, "1D")
        
        # Check for high humidity
        hits = recent > self.threshold_pct
        exceed_rate = float(hits.mean()) if len(recent) else 0.0
        
        # Create events for high humidity
        for timestamp, val in recent[hits].items():
            event = RiskEvent(
                timestamp=timestamp,
                metric="humidity_pct",
                value=float(val),
                threshold=self.threshold_pct,
                severity="low",
                note="High humidity inside container"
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
                "threshold_pct": self.threshold_pct,
                "humidity_cols_found": len(humidity_cols),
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
