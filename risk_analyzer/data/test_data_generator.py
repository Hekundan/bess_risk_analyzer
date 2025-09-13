"""
Test data generator for risk analysis validation.

This module generates synthetic time-series data with known fault patterns
to validate the effectiveness of risk analysis heuristics.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List


class TestDataGenerator:
    """
    Generate synthetic test data with known fault patterns.
    
    This class creates realistic time-series data for battery energy storage
    systems with various types of faults and anomalies for testing purposes.
    """
    
    def __init__(self, 
                 start_date: Optional[datetime] = None,
                 end_date: Optional[datetime] = None,
                 freq: str = "5T"):
        """
        Initialize test data generator.
        
        Args:
            start_date: Start date for generated data
            end_date: End date for generated data
            freq: Data frequency (default: 5 minutes)
        """
        if start_date is None:
            start_date = datetime.now() - timedelta(days=30)
        if end_date is None:
            end_date = datetime.now()
        
        self.start_date = start_date
        self.end_date = end_date
        self.freq = freq
        
        # Create time index
        self.time_index = pd.date_range(
            start=start_date, 
            end=end_date, 
            freq=freq, 
            tz='UTC'
        )
        self.n_points = len(self.time_index)
    
    def generate_normal_data(self) -> pd.DataFrame:
        """
        Generate normal operating data without faults.
        
        Returns:
            DataFrame with normal operating parameters
        """
        np.random.seed(42)  # For reproducible results
        
        data = {}
        
        # Cell temperatures (normal range: 20-40°C)
        for pack in range(1, 6):
            for cell in range(1, 10):
                if cell <= 5:  # Only some cells have temperature sensors
                    base_temp = 25 + np.random.normal(0, 2)
                    data[f'pack{pack}_cell{cell}_temp'] = base_temp + np.random.normal(0, 1, self.n_points)
        
        # Cell voltages (normal range: 3.2-3.8V)
        for pack in range(1, 6):
            for cell in range(1, 10):
                base_voltage = 3.5 + np.random.normal(0, 0.05)
                data[f'pack{pack}_cell{cell}_voltage'] = base_voltage + np.random.normal(0, 0.02, self.n_points)
        
        # AC parameters
        data['ac_current_a'] = 50 + np.random.normal(0, 5, self.n_points)
        data['ac_current_b'] = 50 + np.random.normal(0, 5, self.n_points)
        data['ac_voltage_ca'] = 400 + np.random.normal(0, 10, self.n_points)
        
        # DC parameters
        data['total_current'] = 100 + np.random.normal(0, 10, self.n_points)
        data['total_voltage'] = 500 + np.random.normal(0, 20, self.n_points)
        
        # Environmental parameters
        data['humidity'] = 60 + np.random.normal(0, 5, self.n_points)
        data['outside_temp'] = 20 + np.random.normal(0, 3, self.n_points)
        data['temp_ambient'] = data['outside_temp'] + np.random.normal(0, 1, self.n_points)
        
        # IGBT temperature
        data['temp_igbt'] = data['temp_ambient'] + 15 + np.random.normal(0, 2, self.n_points)
        
        # HVAC parameters
        data['return_water_temp'] = 25 + np.random.normal(0, 2, self.n_points)
        data['common_airflow_energy'] = 1000 + np.random.normal(0, 100, self.n_points)
        
        # Other parameters
        data['soh'] = 95 + np.random.normal(0, 1, self.n_points)
        data['is_generated'] = np.random.choice([0, 1], self.n_points, p=[0.1, 0.9])
        
        df = pd.DataFrame(data, index=self.time_index)
        return df
    
    def generate_thermal_anomaly_data(self) -> pd.DataFrame:
        """
        Generate data with thermal anomalies.
        
        Returns:
            DataFrame with thermal fault patterns
        """
        df = self.generate_normal_data()
        
        # Introduce thermal anomaly in pack 1
        anomaly_start = self.n_points // 3
        anomaly_end = 2 * self.n_points // 3
        
        # Increase temperature spread in pack 1
        for cell in range(1, 6):
            if f'pack1_cell{cell}_temp' in df.columns:
                if cell == 1:  # Hot cell
                    df.iloc[anomaly_start:anomaly_end, df.columns.get_loc(f'pack1_cell{cell}_temp')] += 15
                elif cell == 2:  # Cold cell
                    df.iloc[anomaly_start:anomaly_end, df.columns.get_loc(f'pack1_cell{cell}_temp')] -= 10
        
        return df
    
    def generate_voltage_imbalance_data(self) -> pd.DataFrame:
        """
        Generate data with voltage imbalances.
        
        Returns:
            DataFrame with voltage imbalance patterns
        """
        df = self.generate_normal_data()
        
        # Introduce voltage imbalance in pack 2
        imbalance_start = self.n_points // 4
        imbalance_end = 3 * self.n_points // 4
        
        for cell in range(1, 6):
            if f'pack2_cell{cell}_voltage' in df.columns:
                if cell == 1:  # High voltage cell
                    df.iloc[imbalance_start:imbalance_end, df.columns.get_loc(f'pack2_cell{cell}_voltage')] += 0.1
                elif cell == 2:  # Low voltage cell
                    df.iloc[imbalance_start:imbalance_end, df.columns.get_loc(f'pack2_cell{cell}_voltage')] -= 0.08
        
        return df
    
    def generate_inverter_efficiency_drop_data(self) -> pd.DataFrame:
        """
        Generate data with inverter efficiency drops.
        
        Returns:
            DataFrame with efficiency drop patterns
        """
        df = self.generate_normal_data()
        
        # Introduce efficiency drop
        efficiency_drop_start = self.n_points // 2
        efficiency_drop_end = self.n_points
        
        # Reduce AC power while keeping DC power constant
        ac_power_reduction = 0.95  # 5% reduction
        df.iloc[efficiency_drop_start:efficiency_drop_end, df.columns.get_loc('ac_current_a')] *= ac_power_reduction
        df.iloc[efficiency_drop_start:efficiency_drop_end, df.columns.get_loc('ac_current_b')] *= ac_power_reduction
        
        return df
    
    def generate_hvac_stress_data(self) -> pd.DataFrame:
        """
        Generate data with HVAC stress conditions.
        
        Returns:
            DataFrame with HVAC stress patterns
        """
        df = self.generate_normal_data()
        
        # Introduce HVAC stress
        stress_start = self.n_points // 3
        stress_end = 2 * self.n_points // 3
        
        # Increase temperature differential
        df.iloc[stress_start:stress_end, df.columns.get_loc('return_water_temp')] += 10
        df.iloc[stress_start:stress_end, df.columns.get_loc('common_airflow_energy')] *= 1.5
        
        return df
    
    def generate_igbt_overtemp_data(self) -> pd.DataFrame:
        """
        Generate data with IGBT overtemperature.
        
        Returns:
            DataFrame with IGBT overtemperature patterns
        """
        df = self.generate_normal_data()
        
        # Introduce IGBT overtemperature
        overtemp_start = self.n_points // 2
        overtemp_end = self.n_points
        
        # Increase IGBT temperature above limit
        df.iloc[overtemp_start:overtemp_end, df.columns.get_loc('temp_igbt')] += 20
        
        return df
    
    def generate_high_humidity_data(self) -> pd.DataFrame:
        """
        Generate data with high humidity conditions.
        
        Returns:
            DataFrame with high humidity patterns
        """
        df = self.generate_normal_data()
        
        # Introduce high humidity
        humidity_start = self.n_points // 4
        humidity_end = 3 * self.n_points // 4
        
        # Increase humidity above threshold
        df.iloc[humidity_start:humidity_end, df.columns.get_loc('humidity')] += 25
        
        return df
    
    def generate_multi_fault_data(self) -> pd.DataFrame:
        """
        Generate data with multiple fault types.
        
        Returns:
            DataFrame with multiple fault patterns
        """
        df = self.generate_normal_data()
        
        # Thermal anomaly in pack 1
        thermal_start = self.n_points // 6
        thermal_end = self.n_points // 3
        for cell in range(1, 3):
            if f'pack1_cell{cell}_temp' in df.columns:
                if cell == 1:
                    df.iloc[thermal_start:thermal_end, df.columns.get_loc(f'pack1_cell{cell}_temp')] += 12
        
        # Voltage imbalance in pack 2
        voltage_start = self.n_points // 3
        voltage_end = 2 * self.n_points // 3
        for cell in range(1, 3):
            if f'pack2_cell{cell}_voltage' in df.columns:
                if cell == 1:
                    df.iloc[voltage_start:voltage_end, df.columns.get_loc(f'pack2_cell{cell}_voltage')] += 0.06
        
        # IGBT overtemperature
        igbt_start = 2 * self.n_points // 3
        igbt_end = self.n_points
        df.iloc[igbt_start:igbt_end, df.columns.get_loc('temp_igbt')] += 15
        
        return df
    
    def generate_all_test_datasets(self) -> Dict[str, pd.DataFrame]:
        """
        Generate all test datasets.
        
        Returns:
            Dictionary mapping dataset names to DataFrames
        """
        datasets = {
            'normal': self.generate_normal_data(),
            'thermal_anomaly': self.generate_thermal_anomaly_data(),
            'voltage_imbalance': self.generate_voltage_imbalance_data(),
            'inverter_efficiency_drop': self.generate_inverter_efficiency_drop_data(),
            'hvac_stress': self.generate_hvac_stress_data(),
            'igbt_overtemp': self.generate_igbt_overtemp_data(),
            'high_humidity': self.generate_high_humidity_data(),
            'multi_fault': self.generate_multi_fault_data()
        }
        
        return datasets
    
    def save_test_datasets(self, output_dir: str = "test_data"):
        """
        Save all test datasets to CSV files.
        
        Args:
            output_dir: Directory to save the datasets
        """
        import os
        os.makedirs(output_dir, exist_ok=True)
        
        datasets = self.generate_all_test_datasets()
        
        for name, df in datasets.items():
            filename = os.path.join(output_dir, f"{name}_data.csv")
            df.to_csv(filename)
            print(f"Saved {name} dataset to {filename}")
    
    def get_dataset_info(self, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Get information about a dataset.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            Dictionary with dataset information
        """
        info = {
            'shape': df.shape,
            'time_range': {
                'start': df.index.min(),
                'end': df.index.max(),
                'duration_days': (df.index.max() - df.index.min()).days
            },
            'columns': list(df.columns),
            'data_types': df.dtypes.to_dict(),
            'missing_values': df.isnull().sum().to_dict(),
            'statistics': df.describe().to_dict()
        }
        
        return info
