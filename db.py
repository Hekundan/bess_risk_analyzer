import os
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def get_db():
    """
    Establish and return a PostgreSQL database connection.
    Uses the db_link environment variable for connection string.
    """
    db_url = os.getenv('db_link')
    if not db_url:
        raise ValueError("Database connection string 'db_link' not found in environment variables")
    
    try:
        # Create connection with RealDictCursor for dictionary-like access to rows
        conn = psycopg2.connect(
            db_url,
            cursor_factory=RealDictCursor
        )
        return conn
    except psycopg2.Error as e:
        raise ConnectionError(f"Failed to connect to PostgreSQL database: {e}")
