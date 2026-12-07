"""Built-in candle series for console backtests.

The console does not call an exchange. This series is the price path a
user runs when they leave candles unset. A long limit from 100 to 110
fills on 2024-01-03 and exits on 2024-01-07.
"""

SAMPLE_CANDLES = [
    {"time": "2024-01-01T00:00:00Z", "close": 102},
    {"time": "2024-01-02T00:00:00Z", "close": 101},
    {"time": "2024-01-03T00:00:00Z", "close": 100},
    {"time": "2024-01-04T00:00:00Z", "close": 103},
    {"time": "2024-01-05T00:00:00Z", "close": 106},
    {"time": "2024-01-06T00:00:00Z", "close": 109},
    {"time": "2024-01-07T00:00:00Z", "close": 110},
    {"time": "2024-01-08T00:00:00Z", "close": 108},
    {"time": "2024-01-09T00:00:00Z", "close": 104},
    {"time": "2024-01-10T00:00:00Z", "close": 101},
]
