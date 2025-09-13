"""
Main risk analysis engine.

This module contains the RiskAnalyzer class, which is the main interface
for running risk analysis on time-series data.
"""

from typing import Dict, Any, List, Optional
import pandas as pd
from datetime import datetime

from .risk_function import RiskFunction


class RiskAnalyzer:
    """
    Main risk analysis engine that coordinates multiple risk functions.
    
    This class manages a collection of risk functions and provides methods
    to run analysis on time-series data. It handles function registration,
    data preprocessing, and result aggregation.
    """
    
    def __init__(self):
        """Initialize the risk analyzer."""
        self.risk_functions: Dict[str, RiskFunction] = {}
        self.results: Optional[Dict[str, Any]] = None
    
    def add_heuristic(self, risk_function: RiskFunction) -> None:
        """
        Add a risk function to the analyzer.
        
        Args:
            risk_function: RiskFunction instance to add
            
        Raises:
            ValueError: If a function with the same name already exists
        """
        if risk_function.name in self.risk_functions:
            raise ValueError(f"Risk function '{risk_function.name}' already exists")
        
        self.risk_functions[risk_function.name] = risk_function
    
    def remove_heuristic(self, name: str) -> None:
        """
        Remove a risk function from the analyzer.
        
        Args:
            name: Name of the risk function to remove
        """
        if name in self.risk_functions:
            del self.risk_functions[name]
    
    def get_heuristic(self, name: str) -> Optional[RiskFunction]:
        """
        Get a risk function by name.
        
        Args:
            name: Name of the risk function
            
        Returns:
            RiskFunction instance or None if not found
        """
        return self.risk_functions.get(name)
    
    def list_heuristics(self) -> List[str]:
        """
        Get list of all registered risk function names.
        
        Returns:
            List of risk function names
        """
        return list(self.risk_functions.keys())
    
    def get_applicable_heuristics(self, data: pd.DataFrame) -> Dict[str, RiskFunction]:
        """
        Get risk functions that can be applied to the given data.
        
        Args:
            data: DataFrame to analyze
            
        Returns:
            Dictionary of applicable risk functions
        """
        applicable = {}
        for name, func in self.risk_functions.items():
            if func.is_applicable(data):
                applicable[name] = func
        return applicable
    
    def analyze(self, data: pd.DataFrame, verbose: bool = False) -> Dict[str, Any]:
        """
        Run risk analysis on the provided data.
        
        Args:
            data: DataFrame containing time-series data
            verbose: Whether to print detailed progress information
            
        Returns:
            Dictionary containing analysis results for each risk function
        """
        if data.empty:
            return {"error": "No data provided for analysis"}
        
        if verbose:
            print(f"Analyzing data with {len(self.risk_functions)} risk functions...")
            print(f"Data shape: {data.shape}")
            print(f"Time range: {data.index.min()} to {data.index.max()}")
        
        # Get applicable risk functions
        applicable_functions = self.get_applicable_heuristics(data)
        
        if not applicable_functions:
            return {"error": "No applicable risk functions found for the provided data"}
        
        if verbose:
            print(f"Found {len(applicable_functions)} applicable risk functions:")
            for name, func in applicable_functions.items():
                print(f"  - {name}: {func.description}")
        
        # Run analysis for each applicable function
        results = {}
        for name, func in applicable_functions.items():
            try:
                if verbose:
                    print(f"Running {name}...")
                
                result = func.analyze(data)
                results[name] = result
                
                if verbose:
                    events_count = len(result.get('events', []))
                    score = result.get('score', 0.0)
                    print(f"  ✓ {name}: score={score:.3f}, events={events_count}")
                    
            except Exception as e:
                error_msg = f"Error in {name}: {str(e)}"
                if verbose:
                    print(f"  ✗ {error_msg}")
                results[name] = {"error": error_msg}
        
        self.results = results
        return results
    
    def get_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the last analysis results.
        
        Returns:
            Dictionary containing summary statistics
        """
        if self.results is None:
            return {"error": "No analysis results available"}
        
        summary = {
            "total_functions": len(self.results),
            "successful_functions": 0,
            "failed_functions": 0,
            "total_events": 0,
            "functions_with_events": 0,
            "max_risk_score": 0.0,
            "function_summaries": {}
        }
        
        for name, result in self.results.items():
            if "error" in result:
                summary["failed_functions"] += 1
                summary["function_summaries"][name] = {
                    "status": "failed",
                    "error": result["error"]
                }
            else:
                summary["successful_functions"] += 1
                events_count = len(result.get('events', []))
                score = result.get('score', 0.0)
                
                summary["total_events"] += events_count
                summary["max_risk_score"] = max(summary["max_risk_score"], score)
                
                if events_count > 0:
                    summary["functions_with_events"] += 1
                
                summary["function_summaries"][name] = {
                    "status": "success",
                    "score": score,
                    "events": events_count
                }
        
        return summary
    
    def clear_results(self):
        """Clear the stored analysis results."""
        self.results = None
