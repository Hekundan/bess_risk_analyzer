"""
Base class for implementing risk analysis functions.

This module provides the RiskFunction base class that all risk analysis
functions must inherit from. It defines the interface and common functionality
for risk detection algorithms.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
import pandas as pd
from datetime import datetime


class RiskFunction(ABC):
    """
    Abstract base class for risk analysis functions.
    
    All risk analysis functions must inherit from this class and implement
    the required methods. This ensures a consistent interface for the
    risk analysis system.
    """
    
    def __init__(self, name: str, description: str = ""):
        """
        Initialize the risk function.
        
        Args:
            name: Unique name for this risk function
            description: Human-readable description of what this function detects
        """
        self.name = name
        self.description = description
        self.enabled = True
        
    @abstractmethod
    def analyze(self, data: pd.DataFrame, **kwargs) -> Dict[str, Any]:
        """
        Analyze the data and return risk assessment results.
        
        This method must be implemented by all risk functions. It should
        analyze the provided DataFrame and return a dictionary containing
        the risk assessment results.
        
        Args:
            data: DataFrame containing time-series data to analyze
            **kwargs: Additional parameters specific to the risk function
            
        Returns:
            Dictionary containing:
                - score: float - Risk score (0.0 = no risk, 1.0 = maximum risk)
                - events: pd.DataFrame - DataFrame of detected risk events
                - metadata: dict - Additional information about the analysis
                
        Raises:
            NotImplementedError: If not implemented by subclass
        """
        pass
    
    @abstractmethod
    def get_required_columns(self) -> List[str]:
        """
        Get the list of column names required by this risk function.
        
        Returns:
            List of column names that must be present in the input data
        """
        pass
    
    def is_applicable(self, data: pd.DataFrame) -> bool:
        """
        Check if this risk function can be applied to the given data.
        
        Args:
            data: DataFrame to check
            
        Returns:
            True if the function can be applied, False otherwise
        """
        if not self.enabled:
            return False
            
        required_columns = self.get_required_columns()
        available_columns = set(data.columns)
        
        return all(col in available_columns for col in required_columns)
    
    def get_missing_columns(self, data: pd.DataFrame) -> List[str]:
        """
        Get the list of missing columns required by this risk function.
        
        Args:
            data: DataFrame to check
            
        Returns:
            List of missing column names
        """
        required_columns = self.get_required_columns()
        available_columns = set(data.columns)
        
        return [col for col in required_columns if col not in available_columns]
    
    def enable(self):
        """Enable this risk function."""
        self.enabled = True
    
    def disable(self):
        """Disable this risk function."""
        self.enabled = False
    
    def __str__(self) -> str:
        """String representation of the risk function."""
        status = "enabled" if self.enabled else "disabled"
        return f"{self.name} ({status}): {self.description}"
    
    def __repr__(self) -> str:
        """Detailed string representation."""
        return f"RiskFunction(name='{self.name}', enabled={self.enabled})"


class RiskEvent:
    """
    Represents a single risk event detected by a risk function.
    """
    
    def __init__(self, 
                 timestamp: datetime,
                 metric: str,
                 value: float,
                 threshold: float,
                 severity: str,
                 note: str = ""):
        """
        Initialize a risk event.
        
        Args:
            timestamp: When the event occurred
            metric: Name of the metric that triggered the event
            value: Actual value that exceeded the threshold
            threshold: Threshold value that was exceeded
            severity: Severity level (low, medium, high, critical)
            note: Additional details about the event
        """
        self.timestamp = timestamp
        self.metric = metric
        self.value = value
        self.threshold = threshold
        self.severity = severity
        self.note = note
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the event to a dictionary."""
        return {
            'timestamp': self.timestamp,
            'metric': self.metric,
            'value': self.value,
            'threshold': self.threshold,
            'severity': self.severity,
            'note': self.note
        }
    
    def __str__(self) -> str:
        """String representation of the event."""
        return f"{self.timestamp}: {self.metric}={self.value:.3f} (threshold={self.threshold:.3f}) [{self.severity}] - {self.note}"
