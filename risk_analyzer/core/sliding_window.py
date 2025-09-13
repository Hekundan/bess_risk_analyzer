"""
Sliding window analysis for time-series risk detection.

This module provides the SlidingWindowAnalyzer class for performing
risk analysis over sliding time windows.
"""

from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import pandas as pd

from .analyzer import RiskAnalyzer


class SlidingWindowAnalyzer:
    """
    Performs risk analysis over sliding time windows.
    
    This class enables analysis of time-series data by moving a fixed-size
    window across the data and running risk analysis on each window.
    """
    
    def __init__(self, risk_analyzer: RiskAnalyzer):
        """
        Initialize the sliding window analyzer.
        
        Args:
            risk_analyzer: RiskAnalyzer instance to use for analysis
        """
        self.risk_analyzer = risk_analyzer
    
    def analyze(self, 
                data: pd.DataFrame,
                window_days: int = 7,
                step_hours: int = 24,
                start_date: Optional[datetime] = None,
                end_date: Optional[datetime] = None) -> pd.DataFrame:
        """
        Perform sliding window analysis on the data.
        
        Args:
            data: DataFrame containing time-series data
            window_days: Size of each analysis window in days
            step_hours: Step size between windows in hours
            start_date: Start date for analysis. If None, uses data start
            end_date: End date for analysis. If None, uses data end
            
        Returns:
            DataFrame containing results for each window
        """
        if data.empty:
            return pd.DataFrame()
        
        # Set default dates
        if start_date is None:
            start_date = data.index.min()
        if end_date is None:
            end_date = data.index.max()
        
        # Convert to timezone-aware timestamps if needed
        if data.index.tz is not None:
            if start_date.tzinfo is None:
                start_date = start_date.replace(tzinfo=data.index.tz)
            if end_date.tzinfo is None:
                end_date = end_date.replace(tzinfo=data.index.tz)
        
        # Calculate window parameters
        window_hours = window_days * 24
        total_hours = int((end_date - start_date).total_seconds() / 3600)
        num_windows = max(1, (total_hours - window_hours) // step_hours + 1)
        
        print(f"Running sliding window analysis:")
        print(f"  Data range: {start_date} to {end_date}")
        print(f"  Window size: {window_days} days")
        print(f"  Step size: {step_hours} hours")
        print(f"  Number of windows: {num_windows}")
        
        # Safety check for long-running analyses
        if window_days > 1:
            estimated_time_min = num_windows * 2 / 60  # Rough estimate
            response = input(f"\nThis will analyze {num_windows} windows (estimated {estimated_time_min:.1f} minutes).\nContinue? (y/N): ")
            if response.lower() not in ['y', 'yes']:
                print("Analysis cancelled.")
                return pd.DataFrame()
        
        results_list = []
        
        for i in range(num_windows):
            window_start = start_date + timedelta(hours=i * step_hours)
            window_end = window_start + timedelta(days=window_days)
            
            if window_end > end_date:
                break
            
            print(f"\rAnalyzing window {i+1}/{num_windows}: {window_start.strftime('%Y-%m-%d %H:%M')} to {window_end.strftime('%Y-%m-%d %H:%M')}", end='', flush=True)
            
            try:
                # Extract window data
                window_data = self._extract_window_data(data, window_start, window_end)
                
                if window_data.empty:
                    continue
                
                # Run risk analysis on window
                window_results = self.risk_analyzer.analyze(window_data, verbose=False)
                
                # Create result record
                result_record = {
                    'timestamp': window_end,
                    'window_start': window_start,
                    'window_end': window_end,
                    'data_points': len(window_data),
                    'heuristic_results': window_results
                }
                
                results_list.append(result_record)
                
            except Exception as e:
                print(f"\n  ✗ Error in window {i+1}: {str(e)}")
                continue
        
        print()
        
        if not results_list:
            print("No results generated")
            return pd.DataFrame()
        
        # Create results DataFrame
        results_df = pd.DataFrame(results_list)
        results_df = results_df.set_index('timestamp').sort_index()
        
        print(f"\nCompleted sliding window analysis: {len(results_df)} time points")
        return results_df
    
    def _extract_window_data(self, 
                           data: pd.DataFrame, 
                           window_start: datetime, 
                           window_end: datetime) -> pd.DataFrame:
        """
        Extract data for a specific time window.
        
        Args:
            data: Full dataset
            window_start: Start of the window
            window_end: End of the window
            
        Returns:
            DataFrame containing data for the specified window
        """
        # Convert to pandas timestamps for comparison
        window_start_ts = pd.Timestamp(window_start)
        window_end_ts = pd.Timestamp(window_end)
        
        # Ensure timezone consistency
        if data.index.tz is not None:
            if window_start_ts.tz is None:
                window_start_ts = window_start_ts.tz_localize(data.index.tz)
            if window_end_ts.tz is None:
                window_end_ts = window_end_ts.tz_localize(data.index.tz)
        
        # Extract window data
        window_data = data[(data.index >= window_start_ts) & (data.index < window_end_ts)]
        
        return window_data
    
    def get_summary_dataframe(self, results_df: pd.DataFrame) -> pd.DataFrame:
        """
        Convert sliding window results to a summary DataFrame.
        
        Args:
            results_df: Results from sliding window analysis
            
        Returns:
            DataFrame with heuristic scores and event counts as columns
        """
        if results_df.empty:
            return pd.DataFrame()
        
        df_rows = []
        for timestamp, row in results_df.iterrows():
            base_row = {
                'timestamp': timestamp,
                'window_start': row['window_start'],
                'window_end': row['window_end'], 
                'data_points': row['data_points']
            }
            
            # Add each heuristic's results as columns
            for heuristic_name, result in row['heuristic_results'].items():
                if "error" not in result:
                    base_row[f'{heuristic_name}_score'] = result['score']
                    base_row[f'{heuristic_name}_events'] = len(result.get('events', []))
                else:
                    base_row[f'{heuristic_name}_score'] = None
                    base_row[f'{heuristic_name}_events'] = None
            
            df_rows.append(base_row)
        
        return pd.DataFrame(df_rows)
    
    def get_detected_events(self, results_df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Extract all detected risk events from sliding window results.
        
        Args:
            results_df: Results from sliding window analysis
            
        Returns:
            List of dictionaries containing event details
        """
        events = []
        
        for timestamp, row in results_df.iterrows():
            for heuristic_name, result in row['heuristic_results'].items():
                if "error" not in result:
                    result_events = result.get('events', pd.DataFrame())
                    if len(result_events) > 0:
                        for _, event in result_events.iterrows():
                            event_data = {
                                'window_timestamp': timestamp,
                                'window_start': row['window_start'],
                                'window_end': row['window_end'],
                                'heuristic_name': heuristic_name,
                                'event_timestamp': event.name if hasattr(event, 'name') else 'N/A',
                                'metric': event.get('metric', 'N/A'),
                                'value': event.get('value', 'N/A'),
                                'threshold': event.get('threshold', 'N/A'),
                                'severity': event.get('severity', 'N/A'),
                                'note': event.get('note', 'N/A')
                            }
                            events.append(event_data)
        
        return events
