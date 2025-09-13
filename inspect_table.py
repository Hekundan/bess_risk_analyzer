#!/usr/bin/env python3
"""
inspect_table.py - Inspect database table structure and sample data

This script:
1. Connects to the PostgreSQL database using .env configuration
2. Gets the table schema (columns, types)
3. Pulls the first few rows of data
4. Writes the information to a file for manual inspection
"""

import os
import sys
from datetime import datetime
import pandas as pd
from dotenv import load_dotenv

from db import get_db

# Load environment variables
load_dotenv()

def inspect_table(table_name: str, output_file: str = None, num_rows: int = 10):
    """
    Inspect table structure and sample data.
    
    Args:
        table_name: Name of the table to inspect
        output_file: Output file name (optional)
        num_rows: Number of sample rows to fetch
    """
    print(f"inspect_table called with: table_name='{table_name}', output_file='{output_file}', num_rows={num_rows}")
    
    if output_file is None:
        output_file = f"{table_name}_inspection.txt"
    
    print(f"Output file will be: {output_file}")
    print("Getting database connection...")
    
    conn = get_db()
    cursor = conn.cursor()
    print("Database connection established, cursor created")
    
    output_lines = []
    
    try:
        # Get table schema
        print(f"Querying schema for table '{table_name}'...")
        cursor.execute("""
            SELECT 
                column_name, 
                data_type, 
                is_nullable,
                column_default
            FROM information_schema.columns 
            WHERE table_name = %s
            ORDER BY ordinal_position
        """, (table_name,))
        
        schema_rows = cursor.fetchall()
        print(f"Schema query returned {len(schema_rows)} columns")
        
        if not schema_rows:
            print(f"Table '{table_name}' not found or no access")
            # Let's also try to list available tables
            print("Checking available tables...")
            cursor.execute("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
                ORDER BY table_name
            """)
            tables = cursor.fetchall()
            print(f"Available tables: {[t[0] for t in tables]}")
            return
        
        output_lines.append(f"TABLE INSPECTION: {table_name}")
        output_lines.append(f"Inspection Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        output_lines.append("=" * 80)
        
        # Table schema
        output_lines.append("\nTABLE SCHEMA:")
        output_lines.append("-" * 80)
        output_lines.append(f"{'Column Name':<30} {'Data Type':<20} {'Nullable':<10} {'Default':<20}")
        output_lines.append("-" * 80)
        
        columns = []
        for row in schema_rows:
            if isinstance(row, dict):
                col_name = row['column_name']
                data_type = row['data_type']
                is_nullable = row['is_nullable']
                col_default = row['column_default']
            else:
                col_name, data_type, is_nullable, col_default = row
            columns.append(col_name)
            default_str = str(col_default)[:18] if col_default else ''
            output_lines.append(f"{col_name:<30} {data_type:<20} {is_nullable:<10} {default_str:<20}")
        
        # Get sample data
        output_lines.append(f"\nSAMPLE DATA (first {num_rows} rows):")
        output_lines.append("-" * 80)
        
        # Find a timestamp-like column for ordering, or just use default order
        timestamp_col = None
        for row in schema_rows:
            if isinstance(row, dict):
                col_name = row['column_name']
            else:
                col_name = row[0]
            if any(term in col_name.lower() for term in ['timestamp', 'time', 'date', 'ts']):
                timestamp_col = col_name
                break
        
        if timestamp_col:
            cursor.execute(f"SELECT * FROM {table_name} ORDER BY {timestamp_col} DESC LIMIT %s", (num_rows,))
        else:
            cursor.execute(f"SELECT * FROM {table_name} LIMIT %s", (num_rows,))
        sample_rows = cursor.fetchall()
        
        if sample_rows:
            # Create DataFrame for better formatting
            df = pd.DataFrame(sample_rows, columns=columns)
            
            # Add column info
            output_lines.append(f"\nNumber of columns: {len(columns)}")
            output_lines.append(f"Number of sample rows: {len(sample_rows)}")
            output_lines.append(f"Columns: {', '.join(columns)}")
            
            # Show data types of sample data
            output_lines.append(f"\nSample data preview:")
            output_lines.append("-" * 80)
            
            # Format sample data nicely
            for i, (idx, row) in enumerate(df.iterrows()):
                output_lines.append(f"\nRow {i+1}:")
                for col in columns:
                    value = str(row[col])[:50] if row[col] is not None else 'NULL'
                    output_lines.append(f"  {col:<25}: {value}")
                
                if i >= 2:  # Show only first 3 rows in detail
                    break
            
            # Show summary statistics for numeric columns
            numeric_cols = df.select_dtypes(include=['number']).columns
            if len(numeric_cols) > 0:
                output_lines.append(f"\nNUMERIC COLUMNS SUMMARY:")
                output_lines.append("-" * 80)
                for col in numeric_cols:
                    series = df[col].dropna()
                    if len(series) > 0:
                        output_lines.append(f"{col:<25}: min={series.min():.3f}, max={series.max():.3f}, mean={series.mean():.3f}")
            
        else:
            output_lines.append("No data found in table")
        
        # Get row count
        cursor.execute(f"SELECT COUNT(*) as count FROM {table_name}")
        count_result = cursor.fetchone()
        total_rows = count_result['count'] if count_result else 0
        output_lines.append(f"\nTotal rows in table: {total_rows:,}")
        
        # Get date range if timestamp column exists
        if timestamp_col:
            cursor.execute(f"SELECT MIN({timestamp_col}) as min_ts, MAX({timestamp_col}) as max_ts FROM {table_name}")
            ts_result = cursor.fetchone()
            if ts_result and ts_result['min_ts'] and ts_result['max_ts']:
                output_lines.append(f"Date range ({timestamp_col}): {ts_result['min_ts']} to {ts_result['max_ts']}")
        
        # Column mapping suggestions
        output_lines.append(f"\nCOLUMN MAPPING SUGGESTIONS:")
        output_lines.append("-" * 80)
        output_lines.append("Based on the column names found, here are suggestions for calc_heuristic.py:")
        output_lines.append("")
        
        # Create mapping suggestions based on common patterns
        suggestions = {
            'thermal_anomaly': {
                'cell_temp_diff_col': [col for col in columns if any(term in col.lower() for term in ['cell_temp_diff', 'cell_dt', 'temp_diff'])],
                'cell_max_t_col': [col for col in columns if any(term in col.lower() for term in ['cell_max_temp', 'max_temp', 'cell_max_t'])],
                'cell_min_t_col': [col for col in columns if any(term in col.lower() for term in ['cell_min_temp', 'min_temp', 'cell_min_t'])],
                'hvac_out_t_col': [col for col in columns if any(term in col.lower() for term in ['hvac_out_temp', 'outlet_temp', 'hvac_out_t'])],
                'hvac_rtn_t_col': [col for col in columns if any(term in col.lower() for term in ['hvac_return_temp', 'return_temp', 'hvac_rtn_t'])]
            },
            'voltage_imbalance': {
                'cell_v_diff_col': [col for col in columns if any(term in col.lower() for term in ['cell_voltage_diff', 'cell_v_diff', 'voltage_diff', 'cell_dv'])]
            },
            'inverter_efficiency': {
                'ac_power_col': [col for col in columns if any(term in col.lower() for term in ['ac_power', 'ac_pwr', 'power_ac'])],
                'dc_voltage_col': [col for col in columns if any(term in col.lower() for term in ['dc_voltage', 'dc_volt', 'voltage_dc'])],
                'dc_current_col': [col for col in columns if any(term in col.lower() for term in ['dc_current', 'dc_curr', 'current_dc'])]
            }
        }
        
        for heuristic, mappings in suggestions.items():
            found_any = False
            for param, matches in mappings.items():
                if matches:
                    if not found_any:
                        output_lines.append(f"{heuristic}:")
                        found_any = True
                    output_lines.append(f"  {param}: {matches[0]} (candidates: {', '.join(matches)})")
            if found_any:
                output_lines.append("")
        
        # All columns for reference
        output_lines.append(f"ALL COLUMNS ({len(columns)}):")
        output_lines.append("-" * 80)
        for i, col in enumerate(columns, 1):
            output_lines.append(f"{i:3d}. {col}")
        
    finally:
        cursor.close()
        conn.close()
    
    # Write to file
    with open(output_file, 'w') as f:
        f.write('\n'.join(output_lines))
    
    print(f"Table inspection written to: {output_file}")
    print(f"Found {len(columns)} columns in table '{table_name}'")
    
    # Also print key info to console
    print(f"\nKey columns found:")
    for col in columns[:10]:  # Show first 10
        print(f"  - {col}")
    if len(columns) > 10:
        print(f"  ... and {len(columns) - 10} more (see {output_file} for full list)")

def main():
    import argparse
    
    print("Starting table inspection...")
    
    parser = argparse.ArgumentParser(description='Inspect database table structure and sample data')
    parser.add_argument('--table', type=str, help='Table name to inspect (defaults to main_table from .env)')
    parser.add_argument('--output', type=str, help='Output file name')
    parser.add_argument('--rows', type=int, default=10, help='Number of sample rows to fetch (default: 10)')
    
    args = parser.parse_args()
    print(f"Arguments parsed: table={args.table}, output={args.output}, rows={args.rows}")
    
    # Check environment variables
    print("Checking environment variables...")
    db_link = os.getenv('db_link')
    main_table = os.getenv('main_table')
    print(f"db_link found: {'Yes' if db_link else 'No'}")
    print(f"main_table found: {'Yes' if main_table else 'No'} (value: {main_table})")
    
    # Get table name
    table_name = args.table
    if not table_name:
        table_name = main_table
        if not table_name:
            print("ERROR: No table specified and 'main_table' not found in .env")
            print("Use --table <table_name> or set main_table in your .env file")
            sys.exit(1)
    
    print(f"Using table name: {table_name}")
    
    # Test database connection first
    print("Testing database connection...")
    try:
        conn = get_db()
        print("Database connection successful!")
        conn.close()
    except Exception as e:
        print(f"ERROR: Database connection failed: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    try:
        print(f"Starting inspection of table '{table_name}'...")
        inspect_table(table_name, args.output, args.rows)
        print("Inspection completed successfully!")
    except Exception as e:
        print(f"ERROR during inspection: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
