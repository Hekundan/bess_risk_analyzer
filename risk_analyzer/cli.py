"""
Command-line interface for the Risk Analyzer system.

This module provides a CLI for running risk analysis on time-series data
using the modular risk analysis framework.
"""

import argparse
import sys
from datetime import datetime, timedelta
from typing import Optional
import pandas as pd
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from .core.analyzer import RiskAnalyzer
from .core.database_connector import DatabaseConnector
from .core.sliding_window import SlidingWindowAnalyzer
from .heuristics import (
    ThermalAnomaly, VoltageImbalance, InverterEfficiencyDrop,
    HvacStress, IgbtOvertemp, HumidityHigh
)


def create_analyzer() -> RiskAnalyzer:
    """Create a risk analyzer with all available heuristics."""
    analyzer = RiskAnalyzer()
    
    # Add all available heuristics
    analyzer.add_heuristic(ThermalAnomaly())
    analyzer.add_heuristic(VoltageImbalance())
    analyzer.add_heuristic(InverterEfficiencyDrop())
    analyzer.add_heuristic(HvacStress())
    analyzer.add_heuristic(IgbtOvertemp())
    analyzer.add_heuristic(HumidityHigh())
    
    return analyzer


def run_single_analysis(table_name: str, 
                       end_date: Optional[datetime] = None,
                       days_back: int = 7,
                       verbose: bool = False,
                       write_risks: bool = False) -> None:
    """Run single analysis on database data."""
    print(f"Running single analysis on table: {table_name}")
    
    # Create analyzer
    analyzer = create_analyzer()
    
    # Connect to database
    db_connector = DatabaseConnector()
    
    # Load data
    print(f"Loading data from {table_name}...")
    data = db_connector.load_data(
        table_name=table_name,
        end_date=end_date,
        days_back=days_back,
        interval_minutes=5
    )
    
    if data.empty:
        print("No data found for the specified time period.")
        return
    
    print(f"Loaded {len(data)} data points")
    print(f"Time range: {data.index.min()} to {data.index.max()}")
    
    # Run analysis
    results = analyzer.analyze(data, verbose=verbose)
    
    # Display results
    print_results(results)
    
    # Write risks to database if requested
    if write_risks:
        print("\nWriting risks to database...")
        try:
            import os
            risk_table = os.getenv('risk_table')
            if not risk_table:
                print("Warning: 'risk_table' environment variable not set. Cannot write risks to database.")
                return
            
            write_stats = db_connector.write_analysis_results(risk_table, results)
            
            print(f"✓ Written {write_stats['total_events']} risk events from {write_stats['heuristics_processed']} heuristics")
            
            if write_stats['errors']:
                print("Errors encountered:")
                for error in write_stats['errors']:
                    print(f"  - {error}")
                    
        except Exception as e:
            print(f"Error writing risks to database: {e}")


def run_sliding_window_analysis(table_name: str,
                               end_date: Optional[datetime] = None,
                               total_days: int = 7,
                               window_days: int = 7,
                               step_hours: int = 24,
                               verbose: bool = False,
                               write_risks: bool = False) -> None:
    """Run sliding window analysis on database data."""
    print(f"Running sliding window analysis on table: {table_name}")
    
    # Create analyzer and sliding window analyzer
    analyzer = create_analyzer()
    sliding_analyzer = SlidingWindowAnalyzer(analyzer)
    
    # Connect to database
    db_connector = DatabaseConnector()
    
    # Load data
    print(f"Loading data from {table_name}...")
    data = db_connector.load_data(
        table_name=table_name,
        end_date=end_date,
        days_back=total_days,
        interval_minutes=5
    )
    
    if data.empty:
        print("No data found for the specified time period.")
        return
    
    print(f"Loaded {len(data)} data points")
    
    # Run sliding window analysis
    results_df = sliding_analyzer.analyze(
        data=data,
        window_days=window_days,
        step_hours=step_hours
    )
    
    if results_df.empty:
        print("No sliding window results generated.")
        return
    
    # Display results
    display_sliding_window_results(results_df, sliding_analyzer)
    
    # Write risks to database if requested
    if write_risks:
        print("\nWriting sliding window risks to database...")
        try:
            import os
            risk_table = os.getenv('risk_table')
            if not risk_table:
                print("Warning: 'risk_table' environment variable not set. Cannot write risks to database.")
                return
            
            # Extract all events from sliding window results
            all_events = sliding_analyzer.get_detected_events(results_df)
            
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
                    written_count = db_connector.write_risk_events(risk_table, events, heuristic_name)
                    total_written += written_count
                
                print(f"✓ Written {total_written} risk events from sliding window analysis")
            else:
                print("No risk events detected in sliding window analysis")
                
        except Exception as e:
            print(f"Error writing sliding window risks to database: {e}")


def run_test_analysis(test_dataset: str, verbose: bool = False, 
                     sliding_window: bool = False, total_days: int = 7,
                     window_days: int = 7, step_hours: int = 24,
                     write_risks: bool = False) -> None:
    """Run analysis on test datasets."""
    print(f"Running analysis on test dataset: {test_dataset}")
    
    # Import test data generator
    from .data.test_data_generator import TestDataGenerator
    
    # Generate test data
    generator = TestDataGenerator()
    datasets = generator.generate_all_test_datasets()
    
    if test_dataset not in datasets:
        print(f"Available test datasets: {list(datasets.keys())}")
        return
    
    data = datasets[test_dataset]
    print(f"Generated test data: {data.shape}")
    print(f"Time range: {data.index.min()} to {data.index.max()}")
    
    if sliding_window:
        # Run sliding window analysis
        from .core.sliding_window import SlidingWindowAnalyzer
        
        analyzer = create_analyzer()
        sliding_analyzer = SlidingWindowAnalyzer(analyzer)
        
        results_df = sliding_analyzer.analyze(
            data=data,
            window_days=window_days,
            step_hours=step_hours
        )
        
        if results_df.empty:
            print("No sliding window results generated.")
            return
        
        # Display results
        display_sliding_window_results(results_df, sliding_analyzer)
        
        # Write risks to database if requested
        if write_risks:
            print("\nWriting test sliding window risks to database...")
            try:
                import os
                risk_table = os.getenv('risk_table')
                if not risk_table:
                    print("Warning: 'risk_table' environment variable not set. Cannot write risks to database.")
                else:
                    # Extract all events from sliding window results
                    all_events = sliding_analyzer.get_detected_events(results_df)
                    
                    if all_events:
                        # Group events by heuristic for writing
                        events_by_heuristic = {}
                        for event in all_events:
                            heuristic = event['heuristic_name']
                            if heuristic not in events_by_heuristic:
                                events_by_heuristic[heuristic] = []
                            events_by_heuristic[heuristic].append(event)
                        
                        # Write events for each heuristic
                        from .core.database_connector import DatabaseConnector
                        db_connector = DatabaseConnector()
                        total_written = 0
                        for heuristic_name, events in events_by_heuristic.items():
                            written_count = db_connector.write_risk_events(risk_table, events, heuristic_name)
                            total_written += written_count
                        
                        print(f"✓ Written {total_written} risk events from test sliding window analysis")
                    else:
                        print("No risk events detected in test sliding window analysis")
                        
            except Exception as e:
                print(f"Error writing test sliding window risks to database: {e}")
    else:
        # Run single analysis
        analyzer = create_analyzer()
        results = analyzer.analyze(data, verbose=verbose)
        print_results(results)
        
        # Write risks to database if requested
        if write_risks:
            print("\nWriting test risks to database...")
            try:
                import os
                risk_table = os.getenv('risk_table')
                if not risk_table:
                    print("Warning: 'risk_table' environment variable not set. Cannot write risks to database.")
                else:
                    from .core.database_connector import DatabaseConnector
                    db_connector = DatabaseConnector()
                    write_stats = db_connector.write_analysis_results(risk_table, results)
                    
                    print(f"✓ Written {write_stats['total_events']} risk events from {write_stats['heuristics_processed']} heuristics")
                    
                    if write_stats['errors']:
                        print("Errors encountered:")
                        for error in write_stats['errors']:
                            print(f"  - {error}")
                            
            except Exception as e:
                print(f"Error writing test risks to database: {e}")


def print_results(results: dict) -> None:
    """Print analysis results in a formatted way."""
    print("\n" + "="*80)
    print("RISK ANALYSIS RESULTS")
    print("="*80)
    
    for heuristic_name, result in results.items():
        print(f"\n{heuristic_name.upper()}:")
        print("-" * 40)
        
        if "error" in result:
            print(f"  ERROR: {result['error']}")
        else:
            score = result.get('score', 0.0)
            events = result.get('events', pd.DataFrame())
            events_count = len(events)
            
            print(f"  Score: {score:.3f}")
            print(f"  Events: {events_count}")
            
            if events_count > 0:
                print("  Event details:")
                for _, event in events.head(5).iterrows():  # Show first 5 events
                    timestamp = event.name if hasattr(event, 'name') else 'N/A'
                    metric = event.get('metric', 'N/A')
                    value = event.get('value', 'N/A')
                    threshold = event.get('threshold', 'N/A')
                    severity = event.get('severity', 'N/A')
                    note = event.get('note', 'N/A')
                    print(f"    • {timestamp}: {metric}={value:.3f} (threshold={threshold:.3f}) [{severity}] - {note}")
                
                if events_count > 5:
                    print(f"    ... and {events_count - 5} more events")


def display_sliding_window_results(results_df: pd.DataFrame, sliding_analyzer: SlidingWindowAnalyzer) -> None:
    """Display sliding window analysis results."""
    # Create summary DataFrame
    summary_df = sliding_analyzer.get_summary_dataframe(results_df)
    
    print("\n" + "="*80)
    print("SLIDING WINDOW ANALYSIS RESULTS")
    print("="*80)
    print(f"Time range: {results_df.index.min()} to {results_df.index.max()}")
    print(f"Number of analyses: {len(results_df)}")
    print("\nIndividual Result Dictionaries as DataFrame:")
    print("-" * 80)
    
    # Display with better formatting
    with pd.option_context('display.max_columns', None, 'display.width', None, 'display.max_colwidth', 20):
        print(summary_df.to_string(index=False))
    
    # Show detected events
    events = sliding_analyzer.get_detected_events(results_df)
    
    if events:
        print(f"\n" + "="*80)
        print("DETECTED RISK EVENTS:")
        print("="*80)
        
        for event in events:
            print(f"\n{event['window_timestamp']} - {event['heuristic_name']}:")
            print(f"  • {event['event_timestamp']}: {event['metric']}={event['value']} (threshold={event['threshold']}) [{event['severity']}] - {event['note']}")
    else:
        print(f"\nNo risk events detected in any analysis window.")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Risk Analyzer - Modular risk analysis for time-series data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single analysis on database
  python -m risk_analyzer.cli --table bess_table --days-back 7
  
  # Sliding window analysis
  python -m risk_analyzer.cli --sliding-window --table bess_table --total-days 30 --window-size 7 --step-hours 24
  
  # Test analysis
  python -m risk_analyzer.cli --test thermal_anomaly
        """
    )
    
    # Data source options
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument('--table', help='Database table name for analysis')
    source_group.add_argument('--test', help='Test dataset name for analysis')
    
    # Analysis type
    parser.add_argument('--sliding-window', action='store_true', 
                       help='Run sliding window analysis')
    
    # Time parameters
    parser.add_argument('--end-date', type=str, 
                       help='End date for analysis (YYYY-MM-DD format)')
    parser.add_argument('--days-back', type=int, default=7,
                       help='Days to look back from end date (default: 7)')
    parser.add_argument('--total-days', type=int, default=7,
                       help='Total days for sliding window analysis (default: 7)')
    parser.add_argument('--window-size', type=int, default=7,
                       help='Window size in days for sliding analysis (default: 7)')
    parser.add_argument('--step-hours', type=int, default=24,
                       help='Step size in hours for sliding analysis (default: 24)')
    
    # Output options
    parser.add_argument('--verbose', action='store_true',
                       help='Enable verbose output')
    parser.add_argument('--json-output', action='store_true',
                       help='Output results in JSON format')
    parser.add_argument('--write-risks', action='store_true',
                       help='Write detected risks to the risk database table')
    
    args = parser.parse_args()
    
    # Parse end date
    end_date = None
    if args.end_date:
        try:
            end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
        except ValueError:
            print("Error: Invalid date format. Use YYYY-MM-DD")
            sys.exit(1)
    
    try:
        if args.test:
            # Test analysis
            run_test_analysis(
                test_dataset=args.test,
                verbose=args.verbose,
                sliding_window=args.sliding_window,
                total_days=args.total_days,
                window_days=args.window_size,
                step_hours=args.step_hours,
                write_risks=args.write_risks
            )
        elif args.sliding_window:
            # Sliding window analysis
            if not args.table:
                print("Error: Table name required for sliding window analysis")
                sys.exit(1)
            run_sliding_window_analysis(
                table_name=args.table,
                end_date=end_date,
                total_days=args.total_days,
                window_days=args.window_size,
                step_hours=args.step_hours,
                verbose=args.verbose,
                write_risks=args.write_risks
            )
        else:
            # Single analysis
            if not args.table:
                print("Error: Table name required for single analysis")
                sys.exit(1)
            run_single_analysis(
                table_name=args.table,
                end_date=end_date,
                days_back=args.days_back,
                verbose=args.verbose,
                write_risks=args.write_risks
            )
    
    except Exception as e:
        print(f"Error: {str(e)}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
