#!/usr/bin/env python3
"""
calc_heuristic.py - Load data from database and calculate risk heuristics

This script:
1. Connects to the PostgreSQL database using .env configuration
2. Loads data from main_table for the last week (or specified end date) in 5-minute intervals
3. Examines available columns to determine which heuristics can be calculated
4. Runs applicable heuristic functions from basic_heuristics.py
5. Pretty prints the risk results
"""

import os
import sys
import argparse
import json
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import pandas as pd
from dotenv import load_dotenv

from db import get_db
import basic_heuristics as bh

# Load environment variables
load_dotenv()

def get_table_columns(table_name: str) -> List[str]:
    """Get column names from the specified table."""
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        cursor.execute(f"""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = %s
            ORDER BY ordinal_position
        """, (table_name,))
        columns = [row[0] for row in cursor.fetchall()]
        return columns
    finally:
        cursor.close()
        conn.close()

def load_data_from_db(table_name: str, end_date: Optional[datetime] = None, days_back: int = 7, interval_minutes: int = 5) -> pd.DataFrame:
    """
    Load data from the database for the specified time period.
    
    Args:
        table_name: Name of the table to query
        end_date: End date for the query (defaults to now)
        days_back: Number of days to look back from end_date
        interval_minutes: Time interval for aggregation in minutes (5, 15, 30, 60, etc.)
    
    Returns:
        DataFrame with the loaded data
    """
    if end_date is None:
        end_date = datetime.now()
    
    start_date = end_date - timedelta(days=days_back)
    
    conn = get_db()
    cursor = conn.cursor()
    
    try:
        # Query data with configurable interval aggregation
        query = f"""
            SELECT 
                DATE_TRUNC('minute', time) + 
                INTERVAL '{interval_minutes} minute' * FLOOR(EXTRACT('minute' FROM time) / {interval_minutes}) as timestamp_interval,
                *
            FROM {table_name}
            WHERE time >= %s AND time <= %s
            ORDER BY timestamp_interval
        """
        
        cursor.execute(query, (start_date, end_date))
        rows = cursor.fetchall()
        
        if not rows:
            print(f"No data found in table '{table_name}' for the specified time period")
            return pd.DataFrame()
        
        # Get column names
        columns = [desc[0] for desc in cursor.description]
        
        # Create DataFrame
        df = pd.DataFrame(rows, columns=columns)
        
        # Use the interval-aggregated timestamp as index
        df['timestamp'] = pd.to_datetime(df['timestamp_interval'])
        df = df.set_index('timestamp').sort_index()
        
        # Drop the temporary timestamp_interval column and original time column to avoid duplication
        df = df.drop(['timestamp_interval', 'time'], axis=1, errors='ignore')
        
        print(f"Loaded {len(df)} rows from {start_date} to {end_date}")
        print(f"Available columns: {list(df.columns)}")
        
        return df
        
    finally:
        cursor.close()
        conn.close()

def run_sliding_window_analysis(table_name: str, end_date: Optional[datetime] = None, 
                               total_days: int = 60, analysis_window_days: int = 7, 
                               step_hours: int = 1) -> pd.DataFrame:
    """
    Run heuristic analysis for multiple time windows across a longer period.
    Loads all data in one database query and performs sliding window analysis in memory.
    
    Args:
        table_name: Name of the table to query
        end_date: End date for the analysis (defaults to now)
        total_days: Total time period to analyze (e.g., 60 days = 2 months)
        analysis_window_days: Size of each analysis window (e.g., 7 days)
        step_hours: Step size between analyses in hours (e.g., 1 hour)
    
    Returns:
        DataFrame with time series of risk scores
    """
    if end_date is None:
        end_date = datetime.now()
    
    start_date = end_date - timedelta(days=total_days)
    
    # Calculate number of steps
    total_hours = total_days * 24
    analysis_window_hours = analysis_window_days * 24
    num_steps = (total_hours - analysis_window_hours) // step_hours + 1
    
    print(f"Running sliding window analysis:")
    print(f"  Total period: {total_days} days ({start_date} to {end_date})")
    print(f"  Analysis window: {analysis_window_days} days")
    print(f"  Step size: {step_hours} hour(s)")
    print(f"  Number of analyses: {num_steps}")
    
    # Safety check for long-running analyses
    if total_days > 1:
        estimated_time_min = num_steps * 2 / 60  # Rough estimate: 2 seconds per analysis
        response = input(f"\nThis will analyze {total_days} days with {num_steps} windows (estimated {estimated_time_min:.1f} minutes).\nContinue? (y/N): ")
        if response.lower() not in ['y', 'yes']:
            print("Analysis cancelled.")
            return pd.DataFrame()
    
    # Load ALL data in one query
    print(f"\nLoading all data from {start_date} to {end_date}...")
    full_df = load_data_from_db(table_name, end_date, total_days, interval_minutes=5)
    
    if full_df.empty:
        print("No data loaded. Exiting.")
        return pd.DataFrame()
    
    print(f"Loaded {len(full_df)} total data points")
    
    # Get available columns and map to heuristics (do this once)
    columns = list(full_df.columns)
    heuristics = map_columns_to_heuristics(columns)
    
    if not heuristics:
        print("No applicable heuristics found for the available columns.")
        return pd.DataFrame()
    
    print(f"Found {len(heuristics)} applicable heuristics: {list(heuristics.keys())}")
    
    results_list = []
    
    for i in range(num_steps):
        # Calculate current window times
        window_start_time = start_date + timedelta(hours=i * step_hours)
        window_end_time = window_start_time + timedelta(days=analysis_window_days)
        
        # Skip if window_end exceeds overall end_date
        if window_end_time > end_date:
            break
        
        print(f"\rAnalyzing window {i+1}/{num_steps}: {window_start_time.strftime('%Y-%m-%d %H:%M')} to {window_end_time.strftime('%Y-%m-%d %H:%M')}", end='', flush=True)
        
        try:
            # Extract data for this time window from the full dataset
            # Convert times to pandas Timestamp for proper timezone handling
            window_start_ts = pd.Timestamp(window_start_time)
            window_end_ts = pd.Timestamp(window_end_time)
            
            # If the DataFrame index has timezone info, localize our timestamps
            if full_df.index.tz is not None:
                if window_start_ts.tz is None:
                    window_start_ts = window_start_ts.tz_localize(full_df.index.tz)
                if window_end_ts.tz is None:
                    window_end_ts = window_end_ts.tz_localize(full_df.index.tz)
            
            window_df = full_df[(full_df.index >= window_start_ts) & (full_df.index < window_end_ts)]
            
            if window_df.empty:
                continue
            
            # Calculate heuristics (suppress detailed output)
            results = calculate_heuristics(window_df, heuristics, verbose=False)
            
            # Calculate overall score
            overall_score = bh.aggregate_scores(results) if results else 0.0
            
            # Count events
            total_events = sum(len(r.get("events", [])) for r in results.values() if "error" not in r)
            
            # Store complete results (individual result dictionaries)
            window_result = {
                'timestamp': window_end_time,
                'window_start': window_start_time,
                'window_end': window_end_time,
                'data_points': len(window_df),
                'heuristic_results': results  # Store the complete individual result dictionaries
            }
            
            results_list.append(window_result)
            
        except Exception as e:
            print(f"\n  ✗ Error in window {i+1}: {str(e)}")
            continue
    
    print()  # New line after progress indicator
    
    if not results_list:
        print("No results generated")
        return pd.DataFrame()
    
    # Convert to DataFrame
    results_df = pd.DataFrame(results_list)
    results_df = results_df.set_index('timestamp').sort_index()
    
    print(f"\nCompleted sliding window analysis: {len(results_df)} time points")
    return results_df

def map_columns_to_heuristics(columns: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Map available columns to heuristic functions and their parameters.
    Adapted for BESS table structure with pack-based cell monitoring.
    
    Returns a dictionary of heuristic_name: {function, params} mappings.
    """
    heuristics = {}
    
    # Helper function to find column by exact name or pattern
    def find_column(patterns: List[str]) -> Optional[str]:
        # First try exact matches
        for pattern in patterns:
            if pattern in columns:
                return pattern
        # Then try pattern matching
        for pattern in patterns:
            for col in columns:
                if pattern.lower() in col.lower():
                    return col
        return None
    
    # Get all temperature and voltage columns for analysis
    temp_cols = [col for col in columns if 'temp' in col.lower() and 'cell' in col.lower()]
    voltage_cols = [col for col in columns if 'voltage' in col.lower() and 'cell' in col.lower()]
    
    print(f"Found {len(temp_cols)} cell temperature columns and {len(voltage_cols)} cell voltage columns")
    
    # 1. Thermal Anomaly - Use pack cell temperatures
    # We'll calculate temperature spread from individual cell temperatures
    if len(temp_cols) >= 2:
        heuristics['thermal_anomaly'] = {
            'function': bh.thermal_anomaly,
            'params': {
                'cell_temp_diff_col': None,  # We'll calculate this
                'cell_max_t_col': None,  # We'll calculate this
                'cell_min_t_col': None,  # We'll calculate this
                'hvac_out_t_col': find_column(['outlet_temp', 'outside_temp']),
                'hvac_rtn_t_col': find_column(['return_water_temp'])
            }
        }
    
    # 2. Voltage Imbalance - Use pack cell voltages
    # We'll calculate voltage spread from individual cell voltages
    if len(voltage_cols) >= 2:
        heuristics['voltage_imbalance'] = {
            'function': bh.voltage_imbalance,
            'params': {'cell_v_diff_col': None}  # We'll calculate this
        }
    
    # 3. Inverter Efficiency Drop - Use available power/current/voltage
    ac_power = find_column(['ac_power', 'ac_pwr'])  # May need to calculate from current/voltage
    dc_voltage = find_column(['total_voltage', 'dc_voltage'])
    dc_current = find_column(['total_current', 'dc_current'])
    
    # Calculate AC power from current and voltage if not available
    ac_current_a = find_column(['ac_current_a'])
    ac_voltage = find_column(['ac_voltage_ca', 'ac_voltage'])
    
    if (ac_power or (ac_current_a and ac_voltage)) and dc_voltage and dc_current:
        heuristics['inverter_efficiency_drop'] = {
            'function': bh.inverter_efficiency_drop,
            'params': {
                'ac_power_col': ac_power,
                'dc_voltage_col': dc_voltage,
                'dc_current_col': dc_current
            }
        }
    
    # 4. HVAC Stress - Use water temperature if available
    rtnwater_t = find_column(['return_water_temp'])
    outwater_t = find_column(['outside_temp', 'temp_ambient'])  # Using available temp sensors
    aux_power = find_column(['motor_current', 'common_airflow_energy'])  # Proxy for HVAC power
    
    if rtnwater_t and outwater_t:
        heuristics['hvac_stress'] = {
            'function': bh.hvac_stress,
            'params': {
                'rtnwater_t_col': rtnwater_t,
                'outwater_t_col': outwater_t,
                'aux_power_col': aux_power
            }
        }
    
    # 5. RTE Trend - Skip for now as we don't have energy cumulative data
    # Would need energy integration over time
    
    # 6. Alarm Hygiene - Skip as no alarm columns visible
    
    # 7. IGBT Overtemp - Use available IGBT temperature
    igbt_temp = find_column(['temp_igbt'])
    env_temp = find_column(['temp_ambient', 'outside_temp'])
    
    if igbt_temp:
        heuristics['igbt_overtemp'] = {
            'function': bh.igbt_overtemp,
            'params': {
                'igbt_temp_col': igbt_temp,
                'env_temp_col': env_temp
            }
        }
    
    # 8. AC Phase Imbalance - Use available AC currents
    ia_col = find_column(['ac_current_a'])
    ib_col = find_column(['ac_current_b'])
    ic_col = find_column(['ac_current_c'])  # May not exist
    
    # Only enable if we have at least 2 real AC current phases
    if ia_col and ib_col and ic_col:
        heuristics['ac_phase_imbalance'] = {
            'function': bh.ac_phase_imbalance,
            'params': {
                'ia_col': ia_col,
                'ib_col': ib_col,
                'ic_col': ic_col
            }
        }
    
    # 9. Humidity High - Use available humidity sensor
    humidity = find_column(['humidity'])
    if humidity:
        heuristics['humidity_high'] = {
            'function': bh.humidity_high,
            'params': {'humidity_col': humidity}
        }
    
    # 10. Pressure Anomaly - Skip as no pressure sensors visible
    
    return heuristics

def preprocess_dataframe(df: pd.DataFrame, verbose: bool = True) -> pd.DataFrame:
    """
    Preprocess the DataFrame to calculate derived columns needed for heuristics.
    """
    df_processed = df.copy()
    
    # Get all cell temperature columns
    temp_cols = [col for col in df.columns if 'temp' in col.lower() and 'cell' in col.lower()]
    if len(temp_cols) >= 2:
        # Calculate temperature spread (max - min) across all cells
        temp_data = df[temp_cols].apply(pd.to_numeric, errors='coerce')
        df_processed['cell_max_temp'] = temp_data.max(axis=1)
        df_processed['cell_min_temp'] = temp_data.min(axis=1)
        df_processed['cell_temp_diff'] = df_processed['cell_max_temp'] - df_processed['cell_min_temp']
        if verbose:
            print(f"Calculated temperature spread from {len(temp_cols)} cell temperature sensors")
    
    # Get all cell voltage columns
    voltage_cols = [col for col in df.columns if 'voltage' in col.lower() and 'cell' in col.lower()]
    if len(voltage_cols) >= 2:
        # Calculate voltage spread (max - min) across all cells
        voltage_data = df[voltage_cols].apply(pd.to_numeric, errors='coerce')
        df_processed['cell_max_voltage'] = voltage_data.max(axis=1)
        df_processed['cell_min_voltage'] = voltage_data.min(axis=1)
        df_processed['cell_voltage_diff'] = df_processed['cell_max_voltage'] - df_processed['cell_min_voltage']
        if verbose:
            print(f"Calculated voltage spread from {len(voltage_cols)} cell voltage sensors")
    
    # Calculate AC power if not available but current and voltage are
    if 'ac_power' not in df.columns:
        if 'ac_current_a' in df.columns and 'ac_voltage_ca' in df.columns:
            # Simple single-phase power calculation (would need all phases for accurate 3-phase)
            ac_curr = pd.to_numeric(df['ac_current_a'], errors='coerce')
            ac_volt = pd.to_numeric(df['ac_voltage_ca'], errors='coerce')
            df_processed['ac_power'] = ac_curr * ac_volt
            if verbose:
                print("Calculated AC power from current and voltage")
    
    return df_processed

def calculate_heuristics(df: pd.DataFrame, heuristics: Dict[str, Dict[str, Any]], verbose: bool = True) -> Dict[str, Any]:
    """
    Calculate all applicable heuristics on the given DataFrame.
    
    Returns:
        Dictionary of heuristic_name: result mappings
    """
    results = {}
    
    # Preprocess to add calculated columns
    df_processed = preprocess_dataframe(df, verbose)
    
    for heuristic_name, config in heuristics.items():
        try:
            if verbose:
                print(f"Calculating {heuristic_name}...")
            func = config['function']
            params = config['params'].copy()
            
            # Update parameters with calculated columns if they were None
            if heuristic_name == 'thermal_anomaly':
                if params.get('cell_temp_diff_col') is None and 'cell_temp_diff' in df_processed.columns:
                    params['cell_temp_diff_col'] = 'cell_temp_diff'
                if params.get('cell_max_t_col') is None and 'cell_max_temp' in df_processed.columns:
                    params['cell_max_t_col'] = 'cell_max_temp'
                if params.get('cell_min_t_col') is None and 'cell_min_temp' in df_processed.columns:
                    params['cell_min_t_col'] = 'cell_min_temp'
            
            elif heuristic_name == 'voltage_imbalance':
                if params.get('cell_v_diff_col') is None and 'cell_voltage_diff' in df_processed.columns:
                    params['cell_v_diff_col'] = 'cell_voltage_diff'
            
            elif heuristic_name == 'inverter_efficiency_drop':
                if params.get('ac_power_col') is None and 'ac_power' in df_processed.columns:
                    params['ac_power_col'] = 'ac_power'
            
            # Filter out None parameters
            filtered_params = {k: v for k, v in params.items() if v is not None}
            
            result = func(df_processed, **filtered_params)
            results[heuristic_name] = result
            
            if verbose:
                print(f"  ✓ {heuristic_name}: score = {result['score']:.3f}, events = {len(result['events'])}")
            
        except Exception as e:
            if verbose:
                print(f"  ✗ {heuristic_name}: Error - {str(e)}")
            results[heuristic_name] = {"score": 0.0, "events": pd.DataFrame(), "error": str(e)}
    
    return results

def pretty_print_results(results: Dict[str, Any]):
    """Pretty print the heuristic results."""
    print("\n" + "="*80)
    print("RISK HEURISTICS RESULTS")
    print("="*80)
    
    # Calculate overall score
    scores = [r["score"] for r in results.values() if "error" not in r]
    overall_score = bh.aggregate_scores(results) if scores else 0.0
    
    print(f"\nOVERALL RISK SCORE: {overall_score:.3f}")
    print(f"Number of heuristics calculated: {len([r for r in results.values() if 'error' not in r])}")
    print(f"Number of failed heuristics: {len([r for r in results.values() if 'error' in r])}")
    
    print("\n" + "-"*80)
    print("INDIVIDUAL HEURISTIC SCORES:")
    print("-"*80)
    
    for heuristic_name, result in results.items():
        if "error" in result:
            print(f"{heuristic_name:25} ERROR: {result['error']}")
        else:
            score = result["score"]
            events_count = len(result["events"])
            risk_level = "LOW" if score < 0.3 else "MEDIUM" if score < 0.7 else "HIGH"
            print(f"{heuristic_name:25} {score:6.3f} ({risk_level:6}) - {events_count} events")
    
    # Show recent events
    all_events = []
    for heuristic_name, result in results.items():
        if "error" not in result and len(result["events"]) > 0:
            events_df = result["events"].copy()
            events_df['heuristic'] = heuristic_name
            all_events.append(events_df)
    
    if all_events:
        combined_events = pd.concat(all_events).sort_index(ascending=False)
        
        print("\n" + "-"*80)
        print("RECENT RISK EVENTS (last 10):")
        print("-"*80)
        
        for i, (timestamp, event) in enumerate(combined_events.head(10).iterrows()):
            if i >= 10:
                break
            print(f"{timestamp.strftime('%Y-%m-%d %H:%M')} | {event['heuristic']:20} | {event['severity']:8} | {event['note']}")

def main():
    parser = argparse.ArgumentParser(description='Calculate risk heuristics from database data')
    parser.add_argument('--end-date', type=str, help='End date for data query (YYYY-MM-DD HH:MM:SS)')
    parser.add_argument('--days-back', type=int, default=7, help='Number of days to look back (default: 7)')
    parser.add_argument('--json-output', action='store_true', help='Output results as JSON')
    
    # Sliding window analysis options
    parser.add_argument('--sliding-window', action='store_true', 
                       help='Run sliding window analysis for longer timeframes')
    parser.add_argument('--total-days', type=int, default=60, 
                       help='Total days to analyze in sliding window mode (default: 60)')
    parser.add_argument('--window-size', type=int, default=7, 
                       help='Size of each analysis window in days (default: 7)')
    parser.add_argument('--step-hours', type=int, default=1, 
                       help='Step size between analyses in hours (default: 1)')
    
    args = parser.parse_args()
    
    # Get table name from environment
    main_table = os.getenv('main_table')
    if not main_table:
        print("ERROR: 'main_table' not found in environment variables")
        sys.exit(1)
    
    # Parse end date if provided
    end_date = None
    if args.end_date:
        try:
            end_date = datetime.strptime(args.end_date, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                end_date = datetime.strptime(args.end_date, '%Y-%m-%d')
            except ValueError:
                print("ERROR: Invalid date format. Use YYYY-MM-DD or YYYY-MM-DD HH:MM:SS")
                sys.exit(1)
    
    try:
        if args.sliding_window:
            # Sliding window analysis mode
            print(f"Running sliding window analysis on table: {main_table}")
            
            results_df = run_sliding_window_analysis(
                main_table, 
                end_date, 
                args.total_days, 
                args.window_size, 
                args.step_hours
            )
            
            if results_df.empty:
                print("No sliding window results generated. Exiting.")
                sys.exit(1)
            
            # Pretty print results
            if args.json_output:
                # Convert to JSON with individual result dictionaries
                json_output = []
                for _, row in results_df.iterrows():
                    json_result = {
                        'timestamp': row.name.isoformat(),
                        'window_start': row['window_start'].isoformat(),
                        'window_end': row['window_end'].isoformat(),
                        'data_points': int(row['data_points']),
                        'heuristic_results': {}
                    }
                    
                    # Convert DataFrame events to dictionaries for JSON serialization
                    for heuristic_name, result in row['heuristic_results'].items():
                        json_heuristic_result = result.copy()
                        if 'events' in json_heuristic_result and isinstance(json_heuristic_result['events'], pd.DataFrame):
                            json_heuristic_result['events'] = json_heuristic_result['events'].reset_index().to_dict('records')
                        json_result['heuristic_results'][heuristic_name] = json_heuristic_result
                    
                    json_output.append(json_result)
                
                print(json.dumps(json_output, indent=2, default=str))
            else:
                # Create a DataFrame from individual result dictionaries for easy viewing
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
                
                # Create and display the DataFrame
                results_display_df = pd.DataFrame(df_rows)
                
                print("\n" + "="*80)
                print("SLIDING WINDOW ANALYSIS RESULTS")
                print("="*80)
                print(f"Time range: {results_df.index.min()} to {results_df.index.max()}")
                print(f"Number of analyses: {len(results_df)}")
                print("\nIndividual Result Dictionaries as DataFrame:")
                print("-" * 80)
                
                # Display with better formatting
                with pd.option_context('display.max_columns', None, 'display.width', None, 'display.max_colwidth', 20):
                    print(results_display_df.to_string(index=False))
                
                # Show any detected events separately for clarity
                events_found = False
                for timestamp, row in results_df.iterrows():
                    for heuristic_name, result in row['heuristic_results'].items():
                        if "error" not in result:
                            events = result.get('events', pd.DataFrame())
                            if len(events) > 0:
                                if not events_found:
                                    print(f"\n" + "="*80)
                                    print("DETECTED RISK EVENTS:")
                                    print("="*80)
                                    events_found = True
                                
                                print(f"\n{timestamp} - {heuristic_name} ({len(events)} events):")
                                for _, event in events.iterrows():
                                    event_time = event.name if hasattr(event, 'name') else 'N/A'
                                    metric = event.get('metric', 'N/A')
                                    severity = event.get('severity', 'N/A')
                                    note = event.get('note', 'N/A')
                                    value = event.get('value', 'N/A')
                                    threshold = event.get('threshold', 'N/A')
                                    print(f"  • {event_time}: {metric}={value} (threshold={threshold}) [{severity}] - {note}")
                
                if not events_found:
                    print(f"\nNo risk events detected in any analysis window.")
                
        else:
            # Single analysis mode (original behavior)
            print(f"Loading data from table: {main_table}")
            print(f"Time period: {args.days_back} days back from {end_date or 'now'}")
            
            # Load data
            df = load_data_from_db(main_table, end_date, args.days_back)
            
            if df.empty:
                print("No data loaded. Exiting.")
                sys.exit(1)
            
            # Get available columns and map to heuristics
            columns = list(df.columns)
            heuristics = map_columns_to_heuristics(columns)
            
            print(f"\nFound {len(heuristics)} applicable heuristics:")
            for name in heuristics.keys():
                print(f"  - {name}")
            
            if not heuristics:
                print("No applicable heuristics found for the available columns.")
                sys.exit(1)
            
            # Calculate heuristics
            print(f"\nCalculating heuristics on {len(df)} data points...")
            results = calculate_heuristics(df, heuristics)
            
            # Output results
            if args.json_output:
                # Convert pandas DataFrames to dictionaries for JSON serialization
                json_results = {}
                for name, result in results.items():
                    json_result = result.copy()
                    if 'events' in json_result and isinstance(json_result['events'], pd.DataFrame):
                        json_result['events'] = json_result['events'].reset_index().to_dict('records')
                    json_results[name] = json_result
                
                print(json.dumps(json_results, indent=2, default=str))
            else:
                pretty_print_results(results)
            
    except Exception as e:
        print(f"ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
