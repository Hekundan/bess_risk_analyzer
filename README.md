# Risk Analyzer

A modular system for detecting anomalies and risks in time-series data, specifically designed for battery energy storage systems (BESS).

## Features

- **Modular Architecture**: Easy to add custom risk detection functions
- **Database Integration**: Direct connection to PostgreSQL databases
- **Sliding Window Analysis**: Time-windowed analysis for historical data
- **Comprehensive Heuristics**: Built-in detection for thermal, electrical, and environmental anomalies
- **Test Data Generation**: Synthetic datasets with known fault patterns for validation
- **CLI Interface**: Command-line tools for easy operation

## Installation

1. **Clone or download the repository**
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables** (create `.env` file):
   ```
   db_link=postgres://username:password@host:port/database
   main_table=your_data_table
   risk_table=your_risk_table
   ```

## Quick Start

### Basic Analysis

```python
from risk_analyzer import RiskAnalyzer
from risk_analyzer.heuristics import ThermalAnomaly, VoltageImbalance

# Create analyzer
analyzer = RiskAnalyzer()

# Add risk detection functions
analyzer.add_heuristic(ThermalAnomaly())
analyzer.add_heuristic(VoltageImbalance())

# Run analysis on your data
results = analyzer.analyze(your_dataframe)
```

### Command Line Usage

```bash
# Single analysis on database
python -m risk_analyzer.cli --table bess_table --days-back 7

# Sliding window analysis
python -m risk_analyzer.cli --sliding-window --table bess_table --total-days 30 --window-size 7 --step-hours 24

# Test with synthetic data
python -m risk_analyzer.cli --test thermal_anomaly
```

## Architecture

### Core Components

- **`RiskAnalyzer`**: Main analysis engine that coordinates risk functions
- **`RiskFunction`**: Base class for implementing custom risk detection
- **`DatabaseConnector`**: Handles database operations and data loading
- **`SlidingWindowAnalyzer`**: Performs time-windowed analysis

### Built-in Heuristics

1. **`ThermalAnomaly`**: Detects cell temperature spreads and HVAC anomalies
2. **`VoltageImbalance`**: Monitors cell voltage imbalances
3. **`InverterEfficiencyDrop`**: Tracks inverter efficiency degradation
4. **`HvacStress`**: Identifies HVAC system stress conditions
5. **`IgbtOvertemp`**: Monitors IGBT overtemperature conditions
6. **`HumidityHigh`**: Detects high humidity conditions

## Creating Custom Risk Functions

```python
from risk_analyzer.core.risk_function import RiskFunction, RiskEvent
import pandas as pd

class MyCustomRisk(RiskFunction):
    def __init__(self):
        super().__init__(
            name="my_custom_risk",
            description="Detects my specific type of anomaly"
        )
    
    def get_required_columns(self):
        return ['column1', 'column2']  # Required data columns
    
    def analyze(self, data, **kwargs):
        # Your detection logic here
        events = []
        score = 0.0
        
        # Example: detect values above threshold
        if 'my_column' in data.columns:
            threshold = 100.0
            exceedances = data['my_column'] > threshold
            
            for timestamp, value in data[exceedances].iterrows():
                event = RiskEvent(
                    timestamp=timestamp,
                    metric="my_column",
                    value=value,
                    threshold=threshold,
                    severity="medium",
                    note="Custom anomaly detected"
                )
                events.append(event)
            
            score = float(exceedances.mean())
        
        return {
            "score": score,
            "events": self._events_to_dataframe(events),
            "metadata": {"threshold": 100.0}
        }
```

## Test Data

The system includes a test data generator that creates synthetic datasets with known fault patterns:

```python
from risk_analyzer.data.test_data_generator import TestDataGenerator

generator = TestDataGenerator()
datasets = generator.generate_all_test_datasets()

# Available test datasets:
# - normal: Normal operating conditions
# - thermal_anomaly: Temperature spread anomalies
# - voltage_imbalance: Cell voltage imbalances
# - inverter_efficiency_drop: Efficiency degradation
# - hvac_stress: HVAC system stress
# - igbt_overtemp: IGBT overtemperature
# - high_humidity: High humidity conditions
# - multi_fault: Multiple fault types
```

## API Reference

### RiskAnalyzer

Main analysis engine class.

#### Methods

- `add_heuristic(risk_function)`: Add a risk detection function
- `remove_heuristic(name)`: Remove a risk function by name
- `analyze(data, verbose=False)`: Run analysis on data
- `get_summary()`: Get summary of last analysis results

### RiskFunction

Base class for all risk detection functions.

#### Abstract Methods

- `analyze(data, **kwargs)`: Perform risk analysis
- `get_required_columns()`: Return required column names

#### Properties

- `name`: Function name
- `description`: Human-readable description
- `enabled`: Whether function is enabled

### DatabaseConnector

Handles database operations.

#### Methods

- `load_data(table_name, end_date, days_back, interval_minutes)`: Load time-series data
- `get_table_info(table_name)`: Get table schema and statistics

### SlidingWindowAnalyzer

Performs sliding window analysis.

#### Methods

- `analyze(data, window_days, step_hours, start_date, end_date)`: Run sliding window analysis
- `get_summary_dataframe(results_df)`: Convert results to summary DataFrame
- `get_detected_events(results_df)`: Extract all detected events

## Examples

### Example 1: Basic Analysis

```python
import pandas as pd
from risk_analyzer import RiskAnalyzer
from risk_analyzer.heuristics import ThermalAnomaly

# Create sample data
data = pd.DataFrame({
    'pack1_cell1_temp': [25, 26, 27, 28, 29],
    'pack1_cell2_temp': [24, 25, 26, 27, 28],
    'pack1_cell3_temp': [25, 26, 27, 28, 29]
}, index=pd.date_range('2023-01-01', periods=5, freq='5T'))

# Run analysis
analyzer = RiskAnalyzer()
analyzer.add_heuristic(ThermalAnomaly())
results = analyzer.analyze(data)

print(f"Thermal anomaly score: {results['thermal_anomaly']['score']}")
```

### Example 2: Sliding Window Analysis

```python
from risk_analyzer.core.sliding_window import SlidingWindowAnalyzer

# Create sliding window analyzer
sliding_analyzer = SlidingWindowAnalyzer(analyzer)

# Run analysis
results_df = sliding_analyzer.analyze(
    data=your_data,
    window_days=7,
    step_hours=24
)

# Get summary
summary_df = sliding_analyzer.get_summary_dataframe(results_df)
print(summary_df)
```

### Example 3: Custom Risk Function

```python
class TemperatureTrend(RiskFunction):
    def __init__(self, trend_threshold=2.0):
        super().__init__(
            name="temperature_trend",
            description="Detects unusual temperature trends"
        )
        self.trend_threshold = trend_threshold
    
    def get_required_columns(self):
        return ['temperature']
    
    def analyze(self, data, **kwargs):
        if 'temperature' not in data.columns:
            return {"score": 0.0, "events": pd.DataFrame()}
        
        # Calculate temperature trend
        temp = data['temperature'].astype(float)
        trend = temp.diff().rolling(window=10).mean()
        
        # Detect significant trends
        significant_trends = abs(trend) > self.trend_threshold
        
        events = []
        for timestamp, value in data[significant_trends].iterrows():
            event = RiskEvent(
                timestamp=timestamp,
                metric="temperature_trend",
                value=float(trend.loc[timestamp]),
                threshold=self.trend_threshold,
                severity="medium",
                note=f"Temperature trend {value:.2f}°C/min"
            )
            events.append(event)
        
        score = float(significant_trends.mean())
        
        return {
            "score": score,
            "events": self._events_to_dataframe(events),
            "metadata": {"trend_threshold": self.trend_threshold}
        }

# Use custom function
analyzer.add_heuristic(TemperatureTrend(trend_threshold=1.5))
```

## Configuration

### Environment Variables

- `db_link`: PostgreSQL connection string
- `main_table`: Name of the main data table
- `risk_table`: Name of the risk events table

### Risk Function Parameters

Each risk function can be configured with custom parameters:

```python
# Thermal anomaly with custom thresholds
thermal = ThermalAnomaly(
    delta_t_thresh_c=15.0,  # Temperature difference threshold
    hold_minutes=20,        # Minimum duration for sustained anomaly
    hvac_dt_thresh_c=10.0   # HVAC temperature difference threshold
)

# Voltage imbalance with custom parameters
voltage = VoltageImbalance(
    threshold_mv=75.0,      # Voltage difference threshold in mV
    min_consecutive=5       # Minimum consecutive samples
)
```

## Testing

Run the test suite to validate all risk functions:

```bash
python -m pytest risk_analyzer/tests/
```

Generate and test with synthetic data:

```bash
python -m risk_analyzer.cli --test thermal_anomaly --verbose
```

## Contributing

1. **Adding New Risk Functions**: Inherit from `RiskFunction` and implement required methods
2. **Adding New Data Sources**: Extend `DatabaseConnector` or create new connector classes
3. **Adding New Analysis Types**: Create new analyzer classes following the existing patterns

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For questions, issues, or contributions, please open an issue on the project repository.
