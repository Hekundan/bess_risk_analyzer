"""
Sliding window analysis example for the Risk Analyzer system.

This script demonstrates how to use sliding window analysis to detect
risks over time with overlapping or non-overlapping windows.
"""

import pandas as pd
from datetime import datetime, timedelta
import sys
import os

# Add the parent directory to the path so we can import risk_analyzer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from risk_analyzer import RiskAnalyzer
from risk_analyzer.core.sliding_window import SlidingWindowAnalyzer
from risk_analyzer.heuristics import (
    ThermalAnomaly, VoltageImbalance, InverterEfficiencyDrop,
    HvacStress, IgbtOvertemp, HumidityHigh
)
from risk_analyzer.data.test_data_generator import TestDataGenerator


def main():
    """Demonstrate sliding window analysis workflow."""
    print("Risk Analyzer - Sliding Window Analysis Example")
    print("=" * 60)
    
    # 1. Generate test data with multiple fault types
    print("\n1. Generating test data with multiple fault types...")
    generator = TestDataGenerator(
        start_date=datetime.now() - timedelta(days=30),
        end_date=datetime.now()
    )
    
    # Generate data with multiple faults
    multi_fault_data = generator.generate_multi_fault_data()
    
    print(f"   Multi-fault data shape: {multi_fault_data.shape}")
    print(f"   Time range: {multi_fault_data.index.min()} to {multi_fault_data.index.max()}")
    
    # 2. Create risk analyzer
    print("\n2. Creating risk analyzer...")
    analyzer = RiskAnalyzer()
    
    # Add risk detection functions
    analyzer.add_heuristic(ThermalAnomaly())
    analyzer.add_heuristic(VoltageImbalance())
    analyzer.add_heuristic(InverterEfficiencyDrop())
    analyzer.add_heuristic(HvacStress())
    analyzer.add_heuristic(IgbtOvertemp())
    analyzer.add_heuristic(HumidityHigh())
    
    print(f"   Added {len(analyzer.list_heuristics())} risk functions")
    
    # 3. Create sliding window analyzer
    print("\n3. Creating sliding window analyzer...")
    sliding_analyzer = SlidingWindowAnalyzer(analyzer)
    
    # 4. Run sliding window analysis
    print("\n4. Running sliding window analysis...")
    print("   Parameters:")
    print("   - Window size: 7 days")
    print("   - Step size: 24 hours")
    print("   - Total period: 30 days")
    
    results_df = sliding_analyzer.analyze(
        data=multi_fault_data,
        window_days=7,
        step_hours=24
    )
    
    if results_df.empty:
        print("   No results generated.")
        return
    
    print(f"   Generated {len(results_df)} analysis windows")
    
    # 5. Display summary results
    print("\n5. Sliding Window Results Summary:")
    print("   " + "-" * 40)
    
    summary_df = sliding_analyzer.get_summary_dataframe(results_df)
    
    # Show first few rows
    print("\n   First 5 analysis windows:")
    print(summary_df.head().to_string(index=False))
    
    # Show statistics
    print(f"\n   Statistics:")
    print(f"   - Total windows: {len(summary_df)}")
    print(f"   - Windows with data: {summary_df['data_points'].sum()}")
    
    # Count windows with events
    event_columns = [col for col in summary_df.columns if col.endswith('_events')]
    windows_with_events = 0
    for col in event_columns:
        windows_with_events += (summary_df[col] > 0).sum()
    
    print(f"   - Total event detections: {windows_with_events}")
    
    # 6. Show detected events
    print("\n6. Detected Risk Events:")
    print("   " + "-" * 30)
    
    events = sliding_analyzer.get_detected_events(results_df)
    
    if events:
        print(f"   Found {len(events)} total events:")
        
        # Group events by heuristic
        events_by_heuristic = {}
        for event in events:
            heuristic = event['heuristic_name']
            if heuristic not in events_by_heuristic:
                events_by_heuristic[heuristic] = []
            events_by_heuristic[heuristic].append(event)
        
        for heuristic, heuristic_events in events_by_heuristic.items():
            print(f"\n   {heuristic.upper()} ({len(heuristic_events)} events):")
            for event in heuristic_events[:3]:  # Show first 3 events
                print(f"     • {event['window_timestamp']}: {event['metric']}={event['value']:.3f} "
                      f"(threshold={event['threshold']:.3f}) [{event['severity']}] - {event['note']}")
            if len(heuristic_events) > 3:
                print(f"     ... and {len(heuristic_events) - 3} more events")
    else:
        print("   No risk events detected")
    
    # 7. Demonstrate different window configurations
    print("\n7. Comparing different window configurations...")
    
    # Smaller windows, more frequent analysis
    print("\n   Running with smaller windows (3 days, 12-hour steps)...")
    small_window_results = sliding_analyzer.analyze(
        data=multi_fault_data,
        window_days=3,
        step_hours=12
    )
    
    if not small_window_results.empty:
        small_summary = sliding_analyzer.get_summary_dataframe(small_window_results)
        small_events = sliding_analyzer.get_detected_events(small_window_results)
        
        print(f"   Small windows: {len(small_summary)} windows, {len(small_events)} events")
    
    # Larger windows, less frequent analysis
    print("\n   Running with larger windows (14 days, 48-hour steps)...")
    large_window_results = sliding_analyzer.analyze(
        data=multi_fault_data,
        window_days=14,
        step_hours=48
    )
    
    if not large_window_results.empty:
        large_summary = sliding_analyzer.get_summary_dataframe(large_window_results)
        large_events = sliding_analyzer.get_detected_events(large_window_results)
        
        print(f"   Large windows: {len(large_summary)} windows, {len(large_events)} events")
    
    # 8. Show risk score trends
    print("\n8. Risk Score Trends:")
    print("   " + "-" * 25)
    
    if not results_df.empty:
        # Calculate average risk scores over time
        score_columns = [col for col in summary_df.columns if col.endswith('_score')]
        
        print("\n   Average risk scores by time window:")
        for col in score_columns:
            heuristic_name = col.replace('_score', '')
            avg_score = summary_df[col].mean()
            max_score = summary_df[col].max()
            print(f"   {heuristic_name}: avg={avg_score:.3f}, max={max_score:.3f}")
        
        # Show time series of total risk
        summary_df['total_risk'] = summary_df[score_columns].mean(axis=1)
        print(f"\n   Total risk trend:")
        print(f"   - Average: {summary_df['total_risk'].mean():.3f}")
        print(f"   - Maximum: {summary_df['total_risk'].max():.3f}")
        print(f"   - Standard deviation: {summary_df['total_risk'].std():.3f}")
    
    print("\n" + "=" * 60)
    print("Sliding window analysis example completed successfully!")


if __name__ == "__main__":
    main()
