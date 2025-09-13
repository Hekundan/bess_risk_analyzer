"""
Risk Analyzer - A modular system for detecting anomalies and risks in time-series data.

This package provides a flexible framework for implementing and running risk analysis
heuristics on time-series data, with support for database integration and sliding window analysis.

Main Components:
- RiskAnalyzer: Core analysis engine
- RiskFunction: Base class for implementing custom risk functions
- DatabaseConnector: Handles database operations
- SlidingWindowAnalyzer: Performs time-windowed analysis

Example:
    from risk_analyzer import RiskAnalyzer
    from risk_analyzer.heuristics import ThermalAnomaly, VoltageImbalance
    
    analyzer = RiskAnalyzer()
    analyzer.add_heuristic(ThermalAnomaly())
    analyzer.add_heuristic(VoltageImbalance())
    
    results = analyzer.analyze(dataframe)
"""

from .core.analyzer import RiskAnalyzer
from .core.risk_function import RiskFunction
from .core.database_connector import DatabaseConnector
from .core.sliding_window import SlidingWindowAnalyzer

__version__ = "1.0.0"
__author__ = "Data Management Team"

__all__ = [
    "RiskAnalyzer",
    "RiskFunction", 
    "DatabaseConnector",
    "SlidingWindowAnalyzer"
]
