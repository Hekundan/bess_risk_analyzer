import os
from dotenv import load_dotenv
from db import get_db

load_dotenv()

def create_metrics_table():
    """
    Create a metrics table with the specified fields:
    - timestamp: DateTime
    - metric: String
    - value: float
    - threshold: float  
    - severity: string
    - note: string
    Table name is retrieved from the risk_table environment variable.
    """
    conn = get_db()
    cursor = conn.cursor()
    
    # Get table name from environment variable
    table_name = os.getenv('risk_table')
    if not table_name:
        raise ValueError("Table name 'risk_table' not found in environment variables")
    
    try:
        # Create the metrics table with PostgreSQL syntax using dynamic table name
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS {table_name} (
                id SERIAL PRIMARY KEY,
                timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                metric VARCHAR(255) NOT NULL,
                value REAL NOT NULL,
                threshold REAL NOT NULL,
                severity VARCHAR(50) NOT NULL,
                note TEXT
            )
        """)
        conn.commit()
        print(f"Table '{table_name}' created successfully!")
        
    except Exception as e:
        print(f"Error creating table: {e}")
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

def create_table():
    """Legacy function - kept for compatibility"""
    create_metrics_table()

if __name__ == "__main__":
    create_metrics_table()
    