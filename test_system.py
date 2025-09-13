"""
Test script to validate the Risk Analyzer system works correctly.

This script runs a comprehensive test of the modular risk analysis system
to ensure all components work together properly.
"""

import sys
import os
from datetime import datetime, timedelta

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """Test that all modules can be imported."""
    print("Testing imports...")
    
    try:
        from risk_analyzer import RiskAnalyzer
        from risk_analyzer.core.risk_function import RiskFunction, RiskEvent
        from risk_analyzer.core.database_connector import DatabaseConnector
        from risk_analyzer.core.sliding_window import SlidingWindowAnalyzer
        from risk_analyzer.heuristics import (
            ThermalAnomaly, VoltageImbalance, InverterEfficiencyDrop,
            HvacStress, IgbtOvertemp, HumidityHigh
        )
        from risk_analyzer.data.test_data_generator import TestDataGenerator
        print("✓ All imports successful")
        return True
    except ImportError as e:
        print(f"✗ Import error: {e}")
        return False

def test_risk_functions():
    """Test risk function creation and basic functionality."""
    print("\nTesting risk functions...")
    
    try:
        from risk_analyzer.heuristics import ThermalAnomaly, VoltageImbalance
        
        # Test thermal anomaly
        thermal = ThermalAnomaly()
        assert thermal.name == "thermal_anomaly"
        assert thermal.enabled == True
        print("✓ Thermal anomaly function created")
        
        # Test voltage imbalance
        voltage = VoltageImbalance()
        assert voltage.name == "voltage_imbalance"
        assert voltage.enabled == True
        print("✓ Voltage imbalance function created")
        
        return True
    except Exception as e:
        print(f"✗ Risk function error: {e}")
        return False

def test_analyzer():
    """Test risk analyzer creation and functionality."""
    print("\nTesting risk analyzer...")
    
    try:
        from risk_analyzer import RiskAnalyzer
        from risk_analyzer.heuristics import ThermalAnomaly, VoltageImbalance
        
        # Create analyzer
        analyzer = RiskAnalyzer()
        assert len(analyzer.list_heuristics()) == 0
        print("✓ Risk analyzer created")
        
        # Add heuristics
        analyzer.add_heuristic(ThermalAnomaly())
        analyzer.add_heuristic(VoltageImbalance())
        assert len(analyzer.list_heuristics()) == 2
        print("✓ Heuristics added to analyzer")
        
        # Test heuristic retrieval
        thermal = analyzer.get_heuristic("thermal_anomaly")
        assert thermal is not None
        assert thermal.name == "thermal_anomaly"
        print("✓ Heuristic retrieval works")
        
        return True
    except Exception as e:
        print(f"✗ Analyzer error: {e}")
        return False

def test_data_generation():
    """Test test data generation."""
    print("\nTesting data generation...")
    
    try:
        from risk_analyzer.data.test_data_generator import TestDataGenerator
        
        # Create generator
        generator = TestDataGenerator(
            start_date=datetime.now() - timedelta(days=7),
            end_date=datetime.now()
        )
        print("✓ Test data generator created")
        
        # Generate normal data
        normal_data = generator.generate_normal_data()
        assert not normal_data.empty
        assert len(normal_data) > 0
        print(f"✓ Normal data generated: {normal_data.shape}")
        
        # Generate thermal anomaly data
        thermal_data = generator.generate_thermal_anomaly_data()
        assert not thermal_data.empty
        assert len(thermal_data) == len(normal_data)
        print(f"✓ Thermal anomaly data generated: {thermal_data.shape}")
        
        # Generate all datasets
        all_datasets = generator.generate_all_test_datasets()
        expected_datasets = [
            'normal', 'thermal_anomaly', 'voltage_imbalance',
            'inverter_efficiency_drop', 'hvac_stress', 'igbt_overtemp',
            'high_humidity', 'multi_fault'
        ]
        for dataset_name in expected_datasets:
            assert dataset_name in all_datasets
        print(f"✓ All test datasets generated: {list(all_datasets.keys())}")
        
        return True
    except Exception as e:
        print(f"✗ Data generation error: {e}")
        return False

def test_analysis():
    """Test risk analysis on generated data."""
    print("\nTesting risk analysis...")
    
    try:
        from risk_analyzer import RiskAnalyzer
        from risk_analyzer.heuristics import ThermalAnomaly, VoltageImbalance
        from risk_analyzer.data.test_data_generator import TestDataGenerator
        
        # Create analyzer and add heuristics
        analyzer = RiskAnalyzer()
        analyzer.add_heuristic(ThermalAnomaly())
        analyzer.add_heuristic(VoltageImbalance())
        
        # Generate test data
        generator = TestDataGenerator(
            start_date=datetime.now() - timedelta(days=7),
            end_date=datetime.now()
        )
        normal_data = generator.generate_normal_data()
        thermal_data = generator.generate_thermal_anomaly_data()
        
        # Test normal data analysis
        normal_results = analyzer.analyze(normal_data)
        assert isinstance(normal_results, dict)
        assert 'thermal_anomaly' in normal_results
        assert 'voltage_imbalance' in normal_results
        print("✓ Normal data analysis completed")
        
        # Test thermal anomaly data analysis
        thermal_results = analyzer.analyze(thermal_data)
        assert isinstance(thermal_results, dict)
        assert 'thermal_anomaly' in thermal_results
        assert 'voltage_imbalance' in thermal_results
        print("✓ Thermal anomaly data analysis completed")
        
        # Check that thermal anomaly is detected
        thermal_score = thermal_results['thermal_anomaly']['score']
        assert thermal_score > 0.0
        print(f"✓ Thermal anomaly detected with score: {thermal_score:.3f}")
        
        return True
    except Exception as e:
        print(f"✗ Analysis error: {e}")
        return False

def test_sliding_window():
    """Test sliding window analysis."""
    print("\nTesting sliding window analysis...")
    
    try:
        from risk_analyzer import RiskAnalyzer
        from risk_analyzer.core.sliding_window import SlidingWindowAnalyzer
        from risk_analyzer.heuristics import ThermalAnomaly
        from risk_analyzer.data.test_data_generator import TestDataGenerator
        
        # Create analyzer
        analyzer = RiskAnalyzer()
        analyzer.add_heuristic(ThermalAnomaly())
        
        # Create sliding window analyzer
        sliding_analyzer = SlidingWindowAnalyzer(analyzer)
        print("✓ Sliding window analyzer created")
        
        # Generate test data
        generator = TestDataGenerator(
            start_date=datetime.now() - timedelta(days=14),
            end_date=datetime.now()
        )
        multi_fault_data = generator.generate_multi_fault_data()
        
        # Run sliding window analysis
        results_df = sliding_analyzer.analyze(
            data=multi_fault_data,
            window_days=7,
            step_hours=24
        )
        
        assert not results_df.empty
        print(f"✓ Sliding window analysis completed: {len(results_df)} windows")
        
        # Test summary generation
        summary_df = sliding_analyzer.get_summary_dataframe(results_df)
        assert not summary_df.empty
        print(f"✓ Summary DataFrame generated: {summary_df.shape}")
        
        # Test event extraction
        events = sliding_analyzer.get_detected_events(results_df)
        print(f"✓ Event extraction completed: {len(events)} events")
        
        return True
    except Exception as e:
        print(f"✗ Sliding window error: {e}")
        return False

def test_cli_import():
    """Test CLI module can be imported."""
    print("\nTesting CLI import...")
    
    try:
        from risk_analyzer.cli import main, create_analyzer
        print("✓ CLI module imported successfully")
        
        # Test analyzer creation
        analyzer = create_analyzer()
        assert len(analyzer.list_heuristics()) > 0
        print("✓ CLI analyzer creation works")
        
        return True
    except Exception as e:
        print(f"✗ CLI import error: {e}")
        return False

def main():
    """Run all tests."""
    print("Risk Analyzer System Test")
    print("=" * 50)
    
    tests = [
        test_imports,
        test_risk_functions,
        test_analyzer,
        test_data_generation,
        test_analysis,
        test_sliding_window,
        test_cli_import
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"✗ Test {test.__name__} failed with exception: {e}")
    
    print("\n" + "=" * 50)
    print(f"Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! The Risk Analyzer system is working correctly.")
        return True
    else:
        print("❌ Some tests failed. Please check the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
