"""
Database connector for loading time-series data.

This module provides the DatabaseConnector class for connecting to databases
and loading time-series data for risk analysis.
"""

import os
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
import pandas as pd
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv


class DatabaseConnector:
    """
    Handles database connections and data loading for risk analysis.
    
    This class provides methods to connect to PostgreSQL databases and load
    time-series data with various filtering and aggregation options.
    """
    
    def __init__(self, db_url: Optional[str] = None):
        """
        Initialize the database connector.
        
        Args:
            db_url: Database connection URL. If None, will try to load from .env file
        """
        load_dotenv()
        self.db_url = db_url or os.getenv('db_link')
        
        if not self.db_url:
            raise ValueError("Database connection string not provided and 'db_link' not found in environment variables")
    
    def get_connection(self):
        """
        Get a database connection.
        
        Returns:
            psycopg2 connection object
            
        Raises:
            ConnectionError: If connection fails
        """
        try:
            conn = psycopg2.connect(
                self.db_url,
                cursor_factory=RealDictCursor
            )
            return conn
        except psycopg2.Error as e:
            raise ConnectionError(f"Failed to connect to PostgreSQL database: {e}")
    
    def load_data(self, 
                  table_name: str,
                  end_date: Optional[datetime] = None,
                  days_back: int = 7,
                  interval_minutes: int = 5,
                  time_column: str = 'time') -> pd.DataFrame:
        """
        Load time-series data from the database.
        
        Args:
            table_name: Name of the table to load data from
            end_date: End date for the data range. If None, uses current time
            days_back: Number of days to look back from end_date
            interval_minutes: Aggregation interval in minutes
            time_column: Name of the timestamp column
            
        Returns:
            DataFrame with time-series data, indexed by timestamp
            
        Raises:
            ValueError: If required parameters are missing
            ConnectionError: If database connection fails
        """
        if not table_name:
            raise ValueError("Table name is required")
        
        if end_date is None:
            end_date = datetime.now()
        
        start_date = end_date - timedelta(days=days_back)
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Build the query with time-based aggregation
            query = f"""
                SELECT 
                    DATE_TRUNC('minute', {time_column}) + 
                    INTERVAL '{interval_minutes} minutes' * 
                    FLOOR(EXTRACT(EPOCH FROM {time_column} - DATE_TRUNC('minute', {time_column})) / {interval_minutes * 60}) as time,
                    AVG(ac_current_a) as ac_current_a,
                    AVG(ac_current_b) as ac_current_b,
                    AVG(ac_voltage_ca) as ac_voltage_ca,
                    AVG(common_airflow_energy) as common_airflow_energy,
                    AVG(humidity) as humidity,
                    AVG(motor_current) as motor_current,
                    AVG(outside_temp) as outside_temp,
                    AVG(pack1_cell1_temp) as pack1_cell1_temp,
                    AVG(pack1_cell1_voltage) as pack1_cell1_voltage,
                    AVG(pack1_cell2_temp) as pack1_cell2_temp,
                    AVG(pack1_cell2_voltage) as pack1_cell2_voltage,
                    AVG(pack1_cell3_temp) as pack1_cell3_temp,
                    AVG(pack1_cell3_voltage) as pack1_cell3_voltage,
                    AVG(pack1_cell4_temp) as pack1_cell4_temp,
                    AVG(pack1_cell4_voltage) as pack1_cell4_voltage,
                    AVG(pack1_cell5_temp) as pack1_cell5_temp,
                    AVG(pack1_cell5_voltage) as pack1_cell5_voltage,
                    AVG(pack1_cell6_voltage) as pack1_cell6_voltage,
                    AVG(pack1_cell7_temp) as pack1_cell7_temp,
                    AVG(pack1_cell9_voltage) as pack1_cell9_voltage,
                    AVG(pack2_cell1_temp) as pack2_cell1_temp,
                    AVG(pack2_cell1_voltage) as pack2_cell1_voltage,
                    AVG(pack2_cell2_temp) as pack2_cell2_temp,
                    AVG(pack2_cell2_voltage) as pack2_cell2_voltage,
                    AVG(pack2_cell3_temp) as pack2_cell3_temp,
                    AVG(pack2_cell3_voltage) as pack2_cell3_voltage,
                    AVG(pack2_cell4_temp) as pack2_cell4_temp,
                    AVG(pack2_cell4_voltage) as pack2_cell4_voltage,
                    AVG(pack2_cell5_temp) as pack2_cell5_temp,
                    AVG(pack2_cell5_voltage) as pack2_cell5_voltage,
                    AVG(pack2_cell6_temp) as pack2_cell6_temp,
                    AVG(pack2_cell6_voltage) as pack2_cell6_voltage,
                    AVG(pack2_cell7_voltage) as pack2_cell7_voltage,
                    AVG(pack2_cell9_voltage) as pack2_cell9_voltage,
                    AVG(pack3_cell1_temp) as pack3_cell1_temp,
                    AVG(pack3_cell1_voltage) as pack3_cell1_voltage,
                    AVG(pack3_cell2_temp) as pack3_cell2_temp,
                    AVG(pack3_cell2_voltage) as pack3_cell2_voltage,
                    AVG(pack3_cell3_temp) as pack3_cell3_temp,
                    AVG(pack3_cell3_voltage) as pack3_cell3_voltage,
                    AVG(pack3_cell4_temp) as pack3_cell4_temp,
                    AVG(pack3_cell4_voltage) as pack3_cell4_voltage,
                    AVG(pack3_cell5_temp) as pack3_cell5_temp,
                    AVG(pack3_cell5_voltage) as pack3_cell5_voltage,
                    AVG(pack3_cell6_voltage) as pack3_cell6_voltage,
                    AVG(pack3_cell9_voltage) as pack3_cell9_voltage,
                    AVG(pack4_cell1_temp) as pack4_cell1_temp,
                    AVG(pack4_cell1_voltage) as pack4_cell1_voltage,
                    AVG(pack4_cell2_temp) as pack4_cell2_temp,
                    AVG(pack4_cell2_voltage) as pack4_cell2_voltage,
                    AVG(pack4_cell3_temp) as pack4_cell3_temp,
                    AVG(pack4_cell3_voltage) as pack4_cell3_voltage,
                    AVG(pack4_cell4_temp) as pack4_cell4_temp,
                    AVG(pack4_cell4_voltage) as pack4_cell4_voltage,
                    AVG(pack4_cell5_temp) as pack4_cell5_temp,
                    AVG(pack4_cell5_voltage) as pack4_cell5_voltage,
                    AVG(pack5_cell1_temp) as pack5_cell1_temp,
                    AVG(pack5_cell1_voltage) as pack5_cell1_voltage,
                    AVG(pack5_cell2_temp) as pack5_cell2_temp,
                    AVG(pack5_cell2_voltage) as pack5_cell2_voltage,
                    AVG(pack5_cell3_temp) as pack5_cell3_temp,
                    AVG(pack5_cell3_voltage) as pack5_cell3_voltage,
                    AVG(pack5_cell4_temp) as pack5_cell4_temp,
                    AVG(pack5_cell4_voltage) as pack5_cell4_voltage,
                    AVG(pack5_cell5_temp) as pack5_cell5_temp,
                    AVG(pack5_cell5_voltage) as pack5_cell5_voltage,
                    AVG(pack5_cell6_voltage) as pack5_cell6_voltage,
                    AVG(pack5_cell8_temp) as pack5_cell8_temp,
                    AVG(pack5_cell9_temp) as pack5_cell9_temp,
                    AVG(pack5_cell9_voltage) as pack5_cell9_voltage,
                    AVG(return_water_temp) as return_water_temp,
                    AVG(soh) as soh,
                    AVG(temp_ambient) as temp_ambient,
                    AVG(temp_igbt) as temp_igbt,
                    AVG(temperature) as temperature,
                    AVG(total_current) as total_current,
                    AVG(total_voltage) as total_voltage,
                    AVG(is_generated) as is_generated
                FROM {table_name}
                WHERE {time_column} >= %s AND {time_column} <= %s
                GROUP BY 1
                ORDER BY 1
            """
            
            cursor.execute(query, (start_date, end_date))
            rows = cursor.fetchall()
            
            if not rows:
                return pd.DataFrame()
            
            # Convert to DataFrame
            df = pd.DataFrame(rows)
            df = df.set_index('time')
            
            # Convert index to datetime if it isn't already
            if not isinstance(df.index, pd.DatetimeIndex):
                df.index = pd.to_datetime(df.index)
            
            return df
            
        finally:
            cursor.close()
            conn.close()
    
    def get_table_info(self, table_name: str) -> Dict[str, Any]:
        """
        Get information about a database table.
        
        Args:
            table_name: Name of the table to inspect
            
        Returns:
            Dictionary containing table information
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            # Get table schema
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
            columns = [row['column_name'] for row in schema_rows]
            
            # Get row count
            cursor.execute(f"SELECT COUNT(*) as count FROM {table_name}")
            count_result = cursor.fetchone()
            total_rows = count_result['count'] if count_result else 0
            
            # Get date range
            date_range = {}
            for col in ['time', 'timestamp', 'created_at']:
                if col in columns:
                    cursor.execute(f"""
                        SELECT 
                            MIN({col}) as min_date,
                            MAX({col}) as max_date
                        FROM {table_name}
                    """)
                    range_result = cursor.fetchone()
                    if range_result and range_result['min_date']:
                        date_range = {
                            'min_date': range_result['min_date'],
                            'max_date': range_result['max_date']
                        }
                        break
            
            return {
                'table_name': table_name,
                'columns': columns,
                'total_rows': total_rows,
                'date_range': date_range,
                'schema': [dict(row) for row in schema_rows]
            }
            
        finally:
            cursor.close()
            conn.close()
    
    def write_risk_events(self, 
                         table_name: str,
                         events: list,
                         heuristic_name: str) -> int:
        """
        Write risk events to the risk table.
        
        Args:
            table_name: Name of the risk table
            events: List of RiskEvent objects or dictionaries
            heuristic_name: Name of the heuristic that generated the events
            
        Returns:
            Number of events written
        """
        if not events:
            return 0
        
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            written_count = 0
            
            for event in events:
                # Handle both RiskEvent objects and dictionaries
                if hasattr(event, 'to_dict'):
                    event_data = event.to_dict()
                else:
                    event_data = event
                
                # Add heuristic name to the note
                note = event_data.get('note', '')
                if note:
                    note = f"[{heuristic_name}] {note}"
                else:
                    note = f"[{heuristic_name}] Risk event detected"
                
                cursor.execute(f"""
                    INSERT INTO {table_name} (timestamp, metric, value, threshold, severity, note)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (
                    event_data['timestamp'],
                    event_data['metric'],
                    event_data['value'],
                    event_data['threshold'],
                    event_data['severity'],
                    note
                ))
                written_count += 1
            
            conn.commit()
            return written_count
            
        except Exception as e:
            conn.rollback()
            raise Exception(f"Failed to write risk events: {e}")
        finally:
            cursor.close()
            conn.close()
    
    def write_analysis_results(self, 
                              table_name: str,
                              results: dict) -> dict:
        """
        Write analysis results to the risk table.
        
        Args:
            table_name: Name of the risk table
            results: Dictionary of analysis results from RiskAnalyzer
            
        Returns:
            Dictionary with write statistics
        """
        write_stats = {
            'total_events': 0,
            'heuristics_processed': 0,
            'errors': []
        }
        
        for heuristic_name, result in results.items():
            if "error" in result:
                write_stats['errors'].append(f"{heuristic_name}: {result['error']}")
                continue
            
            events = result.get('events', pd.DataFrame())
            if events.empty:
                continue
            
            try:
                # Convert DataFrame to list of dictionaries
                events_list = []
                for _, event in events.iterrows():
                    # Handle both Series and dict-like objects
                    if hasattr(event, 'name'):
                        timestamp = event.name
                    else:
                        timestamp = event.get('timestamp', None)
                    
                    event_dict = {
                        'timestamp': timestamp,
                        'metric': event.get('metric', ''),
                        'value': float(event.get('value', 0.0)),
                        'threshold': float(event.get('threshold', 0.0)),
                        'severity': event.get('severity', 'unknown'),
                        'note': event.get('note', '')
                    }
                    events_list.append(event_dict)
                
                # Write events to database
                written_count = self.write_risk_events(table_name, events_list, heuristic_name)
                write_stats['total_events'] += written_count
                write_stats['heuristics_processed'] += 1
                
            except Exception as e:
                error_msg = f"{heuristic_name}: Failed to write events - {str(e)}"
                write_stats['errors'].append(error_msg)
        
        return write_stats
