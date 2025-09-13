#!/usr/bin/env python3
"""
Sample risk analysis script that runs analysis on test data and writes results to the database.

This script demonstrates how to use the risk analyzer with sample data and write
the detected risks to the risk database table.
"""

import os
import sys
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from risk_analyzer import RiskAnalyzer
from risk_analyzer.core.database_connector import DatabaseConnector
from risk_analyzer.core.sliding_window import SlidingWindowAnalyzer
from risk_analyzer.heuristics import (
    ThermalAnomaly, VoltageImbalance, InverterEfficiencyDrop,
    HvacStress, IgbtOvertemp, HumidityHigh
)
from risk_analyzer.data.test_data_generator import TestDataGenerator


def create_risk_table_if_not_exists():
    """Create the risk table if it doesn't exist."""
    try:
        from create_table import create_metrics_table
        create_metrics_table()
        print("✓ Risk table created/verified")
    except Exception as e:
        print(f"Warning: Could not create risk table: {e}")


def run_sample_analysis():
    """Run sample analysis and write results to database."""
    print("Risk Analyzer - Sample Analysis with Database Writing")
    print("=" * 60)
    
    # Check environment variables
    risk_table = os.getenv('risk_table')
    if not risk_table:
        print("Error: 'risk_table' environment variable not set.")
        print("Please set it in your .env file or environment.")
        return False
    
    print(f"Risk table: {risk_table}")
    
    # Create risk table if it doesn't exist
    create_risk_table_if_not_exists()
    
    # Generate test data with multiple fault types
    print("\n1. Generating test data with multiple fault types...")
    generator = TestDataGenerator(
        start_date=datetime.now() - timedelta(days=14),
        end_date=datetime.now()
    )
    
    # Generate data with multiple faults for comprehensive testing
    multi_fault_data = generator.generate_multi_fault_data()
    print(f"   Generated data: {multi_fault_data.shape}")
    print(f"   Time range: {multi_fault_data.index.min()} to {multi_fault_data.index.max()}")
    
    # Create risk analyzer
    print("\n2. Setting up risk analyzer...")
    analyzer = RiskAnalyzer()
    
    # Add all available heuristics
    analyzer.add_heuristic(ThermalAnomaly())
    analyzer.add_heuristic(VoltageImbalance())
    analyzer.add_heuristic(InverterEfficiencyDrop())
    analyzer.add_heuristic(HvacStress())
    analyzer.add_heuristic(IgbtOvertemp())
    analyzer.add_heuristic(HumidityHigh())
    
    print(f"   Added {len(analyzer.list_heuristics())} risk functions")
    
    # Run single analysis
    print("\n3. Running single analysis...")
    single_results = analyzer.analyze(multi_fault_data, verbose=True)
    
    # Display single analysis results
    print("\n4. Single Analysis Results:")
    print("-" * 40)
    for name, result in single_results.items():
        if "error" not in result:
            score = result.get('score', 0.0)
            events_count = len(result.get('events', []))
            print(f"   {name}: score={score:.3f}, events={events_count}")
        else:
            print(f"   {name}: ERROR - {result['error']}")
    
    # Write single analysis results to database
    print("\n5. Writing single analysis results to database...")
    try:
        db_connector = DatabaseConnector()
        write_stats = db_connector.write_analysis_results(risk_table, single_results)
        
        print(f"   ✓ Written {write_stats['total_events']} risk events from {write_stats['heuristics_processed']} heuristics")
        
        if write_stats['errors']:
            print("   Errors encountered:")
            for error in write_stats['errors']:
                print(f"     - {error}")
                
    except Exception as e:
        print(f"   Error writing single analysis results: {e}")
        return False
    
    # Run sliding window analysis
    print("\n6. Running sliding window analysis...")
    sliding_analyzer = SlidingWindowAnalyzer(analyzer)
    
    # Run with smaller windows for demonstration
    results_df = sliding_analyzer.analyze(
        data=multi_fault_data,
        window_days=7,
        step_hours=24
    )
    
    if not results_df.empty:
        print(f"   Generated {len(results_df)} analysis windows")
        
        # Get summary statistics
        summary_df = sliding_analyzer.get_summary_dataframe(results_df)
        print(f"   Summary DataFrame: {summary_df.shape}")
        
        # Count total events
        all_events = sliding_analyzer.get_detected_events(results_df)
        print(f"   Total events detected: {len(all_events)}")
        
        # Write sliding window results to database
        print("\n7. Writing sliding window results to database...")
        try:
            if all_events:
                # Group events by heuristic for writing
                events_by_heuristic = {}
                for event in all_events:
                    heuristic = event['heuristic_name']
                    if heuristic not in events_by_heuristic:
                        events_by_heuristic[heuristic] = []
                    events_by_heuristic[heuristic].append(event)
                
                # Write events for each heuristic
                total_written = 0
                for heuristic_name, events in events_by_heuristic.items():
                    # Convert event dictionaries to the format expected by write_risk_events
                    formatted_events = []
                    for event in events:
                        formatted_event = {
                            'timestamp': event['event_timestamp'],
                            'metric': event['metric'],
                            'value': float(event['value']),
                            'threshold': float(event['threshold']),
                            'severity': event['severity'],
                            'note': event['note']
                        }
                        formatted_events.append(formatted_event)
                    
                    written_count = db_connector.write_risk_events(risk_table, formatted_events, heuristic_name)
                    total_written += written_count
                    print(f"   ✓ {heuristic_name}: {written_count} events")
                
                print(f"   ✓ Total written: {total_written} sliding window events")
            else:
                print("   No events detected in sliding window analysis")
                
        except Exception as e:
            print(f"   Error writing sliding window results: {e}")
            return False
    else:
        print("   No sliding window results generated")
    
    # Verify database contents
    print("\n8. Verifying database contents...")
    try:
        table_info = db_connector.get_table_info(risk_table)
        print(f"   Total rows in {risk_table}: {table_info['total_rows']}")
        
        if table_info['date_range']:
            print(f"   Date range: {table_info['date_range']['min_date']} to {table_info['date_range']['max_date']}")
        
        # Show sample of recent entries
        conn = db_connector.get_connection()
        cursor = conn.cursor()
        
        cursor.execute(f"""
            SELECT timestamp, metric, value, threshold, severity, note
            FROM {risk_table}
            ORDER BY timestamp DESC
            LIMIT 5
        """)
        
        recent_entries = cursor.fetchall()
        if recent_entries:
            print("\n   Recent entries:")
            for entry in recent_entries:
                print(f"     {entry['timestamp']}: {entry['metric']}={entry['value']:.3f} "
                      f"(threshold={entry['threshold']:.3f}) [{entry['severity']}] - {entry['note'][:50]}...")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"   Error verifying database: {e}")
        return False
    
    print("\n" + "=" * 60)
    print("✅ Sample analysis completed successfully!")
    print("Risk events have been written to the database.")
    return True


def main():
    """Main entry point."""
    try:
        success = run_sample_analysis()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\nAnalysis interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
