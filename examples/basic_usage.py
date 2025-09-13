"""
Basic usage example for the Risk Analyzer system.

This script demonstrates how to use the risk analyzer with synthetic data
and shows the basic workflow for risk analysis.
"""

import pandas as pd
from datetime import datetime, timedelta
import sys
import os

# Add the parent directory to the path so we can import risk_analyzer
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from risk_analyzer import RiskAnalyzer
from risk_analyzer.heuristics import (
    ThermalAnomaly, VoltageImbalance, InverterEfficiencyDrop,
    HvacStress, IgbtOvertemp, HumidityHigh
)
from risk_analyzer.data.test_data_generator import TestDataGenerator


def main():
    """Demonstrate basic risk analysis workflow."""
    print("Risk Analyzer - Basic Usage Example")
    print("=" * 50)
    
    # 1. Generate test data
    print("\n1. Generating test data...")
    generator = TestDataGenerator(
        start_date=datetime.now() - timedelta(days=7),
        end_date=datetime.now()
    )
    
    # Generate normal data and data with thermal anomaly
    normal_data = generator.generate_normal_data()
    thermal_anomaly_data = generator.generate_thermal_anomaly_data()
    
    print(f"   Normal data shape: {normal_data.shape}")
    print(f"   Thermal anomaly data shape: {thermal_anomaly_data.shape}")
    
    # 2. Create risk analyzer
    print("\n2. Creating risk analyzer...")
    analyzer = RiskAnalyzer()
    
    # Add risk detection functions
    analyzer.add_heuristic(ThermalAnomaly())
    analyzer.add_heuristic(VoltageImbalance())
    analyzer.add_heuristic(InverterEfficiencyDrop())
    analyzer.add_heuristic(HvacStress())
    analyzer.add_heuristic(IgbtOvertemp())
    analyzer.add_heuristic(HumidityHigh())
    
    print(f"   Added {len(analyzer.list_heuristics())} risk functions")
    
    # 3. Analyze normal data
    print("\n3. Analyzing normal data...")
    normal_results = analyzer.analyze(normal_data, verbose=True)
    
    print("\n   Normal Data Results:")
    print("   " + "-" * 30)
    for name, result in normal_results.items():
        if "error" not in result:
            score = result.get('score', 0.0)
            events_count = len(result.get('events', []))
            print(f"   {name}: score={score:.3f}, events={events_count}")
        else:
            print(f"   {name}: ERROR - {result['error']}")
    
    # 4. Analyze thermal anomaly data
    print("\n4. Analyzing thermal anomaly data...")
    thermal_results = analyzer.analyze(thermal_anomaly_data, verbose=True)
    
    print("\n   Thermal Anomaly Data Results:")
    print("   " + "-" * 35)
    for name, result in thermal_results.items():
        if "error" not in result:
            score = result.get('score', 0.0)
            events_count = len(result.get('events', []))
            print(f"   {name}: score={score:.3f}, events={events_count}")
            
            # Show event details for thermal anomaly
            if name == "thermal_anomaly" and events_count > 0:
                events = result.get('events', pd.DataFrame())
                print(f"     Event details:")
                for _, event in events.head(3).iterrows():
                    timestamp = event.name if hasattr(event, 'name') else 'N/A'
                    metric = event.get('metric', 'N/A')
                    value = event.get('value', 'N/A')
                    threshold = event.get('threshold', 'N/A')
                    severity = event.get('severity', 'N/A')
                    note = event.get('note', 'N/A')
                    print(f"       • {timestamp}: {metric}={value:.2f} (threshold={threshold:.2f}) [{severity}] - {note}")
        else:
            print(f"   {name}: ERROR - {result['error']}")
    
    # 5. Show summary
    print("\n5. Analysis Summary:")
    print("   " + "-" * 20)
    
    normal_summary = analyzer.get_summary()
    print(f"   Normal data - Total functions: {normal_summary['total_functions']}")
    print(f"   Normal data - Functions with events: {normal_summary['functions_with_events']}")
    print(f"   Normal data - Max risk score: {normal_summary['max_risk_score']:.3f}")
    
    # 6. Demonstrate custom risk function
    print("\n6. Adding custom risk function...")
    
    from risk_analyzer.core.risk_function import RiskFunction, RiskEvent
    
    class TemperatureSpike(RiskFunction):
        def __init__(self, spike_threshold=5.0):
            super().__init__(
                name="temperature_spike",
                description="Detects sudden temperature spikes"
            )
            self.spike_threshold = spike_threshold
        
        def get_required_columns(self):
            return ['pack1_cell1_temp']
        
        def analyze(self, data, **kwargs):
            if 'pack1_cell1_temp' not in data.columns:
                return {"score": 0.0, "events": pd.DataFrame()}
            
            temp = data['pack1_cell1_temp'].astype(float)
            temp_diff = temp.diff().abs()
            
            spikes = temp_diff > self.spike_threshold
            events = []
            
            for timestamp, value in data[spikes].iterrows():
                event = RiskEvent(
                    timestamp=timestamp,
                    metric="temperature_spike",
                    value=float(temp_diff.loc[timestamp]),
                    threshold=self.spike_threshold,
                    severity="medium",
                    note=f"Temperature spike {value:.2f}°C"
                )
                events.append(event)
            
            score = float(spikes.mean())
            
            return {
                "score": score,
                "events": self._events_to_dataframe(events),
                "metadata": {"spike_threshold": self.spike_threshold}
            }
        
        def _events_to_dataframe(self, events):
            if not events:
                return pd.DataFrame(columns=["timestamp", "metric", "value", "threshold", "severity", "note"]).set_index("timestamp")
            
            rows = [event.to_dict() for event in events]
            df = pd.DataFrame(rows)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            return df.set_index("timestamp").sort_index()
    
    # Add custom function
    analyzer.add_heuristic(TemperatureSpike(spike_threshold=3.0))
    
    # Analyze with custom function
    print("   Running analysis with custom temperature spike detector...")
    custom_results = analyzer.analyze(thermal_anomaly_data, verbose=False)
    
    if "temperature_spike" in custom_results:
        result = custom_results["temperature_spike"]
        if "error" not in result:
            score = result.get('score', 0.0)
            events_count = len(result.get('events', []))
            print(f"   Temperature spike: score={score:.3f}, events={events_count}")
    
    print("\n" + "=" * 50)
    print("Example completed successfully!")


if __name__ == "__main__":
    main()
