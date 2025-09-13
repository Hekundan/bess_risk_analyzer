"""
Unit tests for risk analysis heuristics.

This module contains tests for all built-in risk detection functions
to ensure they work correctly with various data patterns.
"""

import unittest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import sys
import os

# Add the parent directory to the path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from risk_analyzer.heuristics import (
    ThermalAnomaly, VoltageImbalance, InverterEfficiencyDrop,
    HvacStress, IgbtOvertemp, HumidityHigh
)
from risk_analyzer.data.test_data_generator import TestDataGenerator


class TestHeuristics(unittest.TestCase):
    """Test cases for risk analysis heuristics."""
    
    def setUp(self):
        """Set up test data."""
        self.generator = TestDataGenerator(
            start_date=datetime.now() - timedelta(days=7),
            end_date=datetime.now()
        )
        
        # Generate test datasets
        self.normal_data = self.generator.generate_normal_data()
        self.thermal_anomaly_data = self.generator.generate_thermal_anomaly_data()
        self.voltage_imbalance_data = self.generator.generate_voltage_imbalance_data()
        self.inverter_efficiency_data = self.generator.generate_inverter_efficiency_drop_data()
        self.hvac_stress_data = self.generator.generate_hvac_stress_data()
        self.igbt_overtemp_data = self.generator.generate_igbt_overtemp_data()
        self.high_humidity_data = self.generator.generate_high_humidity_data()
    
    def test_thermal_anomaly_normal_data(self):
        """Test thermal anomaly detection on normal data."""
        thermal = ThermalAnomaly()
        
        # Should be applicable
        self.assertTrue(thermal.is_applicable(self.normal_data))
        
        # Run analysis
        result = thermal.analyze(self.normal_data)
        
        # Check result structure
        self.assertIn('score', result)
        self.assertIn('events', result)
        self.assertIn('metadata', result)
        
        # Score should be low for normal data
        self.assertLess(result['score'], 0.5)
        
        # Should have few or no events
        self.assertLessEqual(len(result['events']), 5)
    
    def test_thermal_anomaly_fault_data(self):
        """Test thermal anomaly detection on fault data."""
        thermal = ThermalAnomaly()
        
        # Run analysis on thermal anomaly data
        result = thermal.analyze(self.thermal_anomaly_data)
        
        # Should detect thermal anomalies
        self.assertGreater(result['score'], 0.0)
        
        # Should have events
        self.assertGreater(len(result['events']), 0)
        
        # Check event structure
        if len(result['events']) > 0:
            event = result['events'].iloc[0]
            self.assertIn('metric', event)
            self.assertIn('value', event)
            self.assertIn('threshold', event)
            self.assertIn('severity', event)
            self.assertIn('note', event)
    
    def test_voltage_imbalance_normal_data(self):
        """Test voltage imbalance detection on normal data."""
        voltage = VoltageImbalance()
        
        # Should be applicable
        self.assertTrue(voltage.is_applicable(self.normal_data))
        
        # Run analysis
        result = voltage.analyze(self.normal_data)
        
        # Check result structure
        self.assertIn('score', result)
        self.assertIn('events', result)
        self.assertIn('metadata', result)
        
        # Score should be low for normal data
        self.assertLess(result['score'], 0.5)
    
    def test_voltage_imbalance_fault_data(self):
        """Test voltage imbalance detection on fault data."""
        voltage = VoltageImbalance()
        
        # Run analysis on voltage imbalance data
        result = voltage.analyze(self.voltage_imbalance_data)
        
        # Should detect voltage imbalances
        self.assertGreater(result['score'], 0.0)
        
        # Should have events
        self.assertGreater(len(result['events']), 0)
    
    def test_inverter_efficiency_normal_data(self):
        """Test inverter efficiency detection on normal data."""
        efficiency = InverterEfficiencyDrop()
        
        # Should be applicable
        self.assertTrue(efficiency.is_applicable(self.normal_data))
        
        # Run analysis
        result = efficiency.analyze(self.normal_data)
        
        # Check result structure
        self.assertIn('score', result)
        self.assertIn('events', result)
        self.assertIn('metadata', result)
    
    def test_inverter_efficiency_fault_data(self):
        """Test inverter efficiency detection on fault data."""
        efficiency = InverterEfficiencyDrop()
        
        # Run analysis on efficiency drop data
        result = efficiency.analyze(self.inverter_efficiency_data)
        
        # Should detect efficiency drops
        self.assertGreater(result['score'], 0.0)
        
        # Should have events
        self.assertGreater(len(result['events']), 0)
    
    def test_hvac_stress_normal_data(self):
        """Test HVAC stress detection on normal data."""
        hvac = HvacStress()
        
        # Should be applicable
        self.assertTrue(hvac.is_applicable(self.normal_data))
        
        # Run analysis
        result = hvac.analyze(self.normal_data)
        
        # Check result structure
        self.assertIn('score', result)
        self.assertIn('events', result)
        self.assertIn('metadata', result)
    
    def test_hvac_stress_fault_data(self):
        """Test HVAC stress detection on fault data."""
        hvac = HvacStress()
        
        # Run analysis on HVAC stress data
        result = hvac.analyze(self.hvac_stress_data)
        
        # Should detect HVAC stress
        self.assertGreater(result['score'], 0.0)
        
        # Should have events
        self.assertGreater(len(result['events']), 0)
    
    def test_igbt_overtemp_normal_data(self):
        """Test IGBT overtemperature detection on normal data."""
        igbt = IgbtOvertemp()
        
        # Should be applicable
        self.assertTrue(igbt.is_applicable(self.normal_data))
        
        # Run analysis
        result = igbt.analyze(self.normal_data)
        
        # Check result structure
        self.assertIn('score', result)
        self.assertIn('events', result)
        self.assertIn('metadata', result)
    
    def test_igbt_overtemp_fault_data(self):
        """Test IGBT overtemperature detection on fault data."""
        igbt = IgbtOvertemp()
        
        # Run analysis on IGBT overtemperature data
        result = igbt.analyze(self.igbt_overtemp_data)
        
        # Should detect IGBT overtemperature
        self.assertGreater(result['score'], 0.0)
        
        # Should have events
        self.assertGreater(len(result['events']), 0)
    
    def test_humidity_high_normal_data(self):
        """Test high humidity detection on normal data."""
        humidity = HumidityHigh()
        
        # Should be applicable
        self.assertTrue(humidity.is_applicable(self.normal_data))
        
        # Run analysis
        result = humidity.analyze(self.normal_data)
        
        # Check result structure
        self.assertIn('score', result)
        self.assertIn('events', result)
        self.assertIn('metadata', result)
    
    def test_humidity_high_fault_data(self):
        """Test high humidity detection on fault data."""
        humidity = HumidityHigh()
        
        # Run analysis on high humidity data
        result = humidity.analyze(self.high_humidity_data)
        
        # Should detect high humidity
        self.assertGreater(result['score'], 0.0)
        
        # Should have events
        self.assertGreater(len(result['events']), 0)
    
    def test_heuristic_with_insufficient_data(self):
        """Test heuristics with insufficient data."""
        # Create minimal data with only one column
        minimal_data = pd.DataFrame({
            'pack1_cell1_temp': [25, 26, 27]
        }, index=pd.date_range('2023-01-01', periods=3, freq='5T'))
        
        thermal = ThermalAnomaly()
        
        # Should not be applicable
        self.assertFalse(thermal.is_applicable(minimal_data))
        
        # Should return error result
        result = thermal.analyze(minimal_data)
        self.assertIn('error', result)
    
    def test_heuristic_with_empty_data(self):
        """Test heuristics with empty data."""
        empty_data = pd.DataFrame()
        
        thermal = ThermalAnomaly()
        result = thermal.analyze(empty_data)
        
        # Should handle empty data gracefully
        self.assertEqual(result['score'], 0.0)
        self.assertTrue(result['events'].empty)
    
    def test_heuristic_parameter_validation(self):
        """Test heuristic parameter validation."""
        # Test with custom parameters
        thermal = ThermalAnomaly(
            delta_t_thresh_c=5.0,
            hold_minutes=10,
            hvac_dt_thresh_c=5.0
        )
        
        # Should use custom parameters
        self.assertEqual(thermal.delta_t_thresh_c, 5.0)
        self.assertEqual(thermal.hold_minutes, 10)
        self.assertEqual(thermal.hvac_dt_thresh_c, 5.0)
        
        # Should still work
        result = thermal.analyze(self.normal_data)
        self.assertIn('score', result)
    
    def test_heuristic_metadata(self):
        """Test heuristic metadata in results."""
        thermal = ThermalAnomaly()
        result = thermal.analyze(self.normal_data)
        
        # Should include metadata
        self.assertIn('metadata', result)
        metadata = result['metadata']
        
        # Should include parameter values
        self.assertIn('delta_t_thresh_c', metadata)
        self.assertIn('hold_minutes', metadata)
        self.assertIn('hvac_dt_thresh_c', metadata)
        
        # Should include column counts
        self.assertIn('cell_temp_cols_found', metadata)
        self.assertIn('hvac_cols_found', metadata)


class TestRiskFunctionBase(unittest.TestCase):
    """Test cases for the RiskFunction base class."""
    
    def test_risk_function_interface(self):
        """Test RiskFunction interface compliance."""
        from risk_analyzer.core.risk_function import RiskFunction
        
        class TestRiskFunction(RiskFunction):
            def __init__(self):
                super().__init__("test_risk", "Test risk function")
            
            def analyze(self, data, **kwargs):
                return {"score": 0.0, "events": pd.DataFrame(), "metadata": {}}
            
            def get_required_columns(self):
                return ['test_column']
        
        risk_func = TestRiskFunction()
        
        # Test basic properties
        self.assertEqual(risk_func.name, "test_risk")
        self.assertEqual(risk_func.description, "Test risk function")
        self.assertTrue(risk_func.enabled)
        
        # Test enable/disable
        risk_func.disable()
        self.assertFalse(risk_func.enabled)
        
        risk_func.enable()
        self.assertTrue(risk_func.enabled)
        
        # Test applicability
        test_data = pd.DataFrame({'test_column': [1, 2, 3]})
        self.assertTrue(risk_func.is_applicable(test_data))
        
        insufficient_data = pd.DataFrame({'other_column': [1, 2, 3]})
        self.assertFalse(risk_func.is_applicable(insufficient_data))
        
        # Test missing columns
        missing = risk_func.get_missing_columns(insufficient_data)
        self.assertEqual(missing, ['test_column'])


if __name__ == '__main__':
    unittest.main()
