"""Tests for Moving Average Crossover strategy."""

import pytest
import pandas as pd
import numpy as np
from decimal import Decimal

from src.strategy.ma_crossover import MACrossoverStrategy, Signal


class TestMACrossoverStrategy:
    """Test suite for MA Crossover strategy."""

    @pytest.fixture
    def strategy(self):
        """Create strategy instance."""
        return MACrossoverStrategy(
            short_period=20,
            long_period=50,
        )

    def test_initialization(self, strategy):
        """Test strategy initializes with correct parameters."""
        assert strategy.short_period == 20
        assert strategy.long_period == 50
        assert strategy.name == "MA_Crossover_20_50"

    def test_calculate_moving_averages(self, strategy):
        """Test MA calculation."""
        # Create sample price data
        prices = pd.Series([100 + i for i in range(100)])

        short_ma, long_ma = strategy.calculate_moving_averages(prices)

        assert len(short_ma) == len(prices)
        assert len(long_ma) == len(prices)
        assert short_ma.iloc[-1] > 0
        assert long_ma.iloc[-1] > 0
        # In uptrend, short MA should be above long MA
        assert short_ma.iloc[-1] > long_ma.iloc[-1]

    def test_generate_signal_no_crossover(self, strategy):
        """Test that no signal is generated when there's no crossover."""
        # Create data where short MA is consistently above long MA (no crossover)
        prices = pd.Series([100 + i * 2 for i in range(100)])

        signal = strategy.generate_signal(prices)

        assert signal == Signal.HOLD

    def test_generate_signal_bullish_crossover(self):
        """Test bullish crossover (short MA crosses above long MA)."""
        # Use smaller periods for easier testing
        strategy = MACrossoverStrategy(short_period=5, long_period=10)

        # Create V-shaped price pattern: stable -> sharp decline -> sharp recovery
        # This creates crossover at the end
        prices_data = []
        for i in range(15):
            prices_data.append(200)  # Stable
        for i in range(10):
            prices_data.append(200 - i * 15)  # Sharp decline to 50
        for i in range(6):
            prices_data.append(50 + i * 20)  # Sharp recovery to 150

        prices = pd.Series(prices_data)
        signal = strategy.generate_signal(prices)

        # Should detect bullish crossover
        assert signal == Signal.LONG

    def test_generate_signal_bearish_crossover(self):
        """Test bearish crossover (short MA crosses below long MA)."""
        # Use smaller periods for easier testing
        strategy = MACrossoverStrategy(short_period=5, long_period=10)

        # Create inverted V-shaped pattern: stable -> sharp rise -> sharp decline
        # This creates bearish crossover at the end
        prices_data = []
        for i in range(15):
            prices_data.append(100)  # Stable
        for i in range(10):
            prices_data.append(100 + i * 15)  # Sharp rise to 250
        for i in range(6):
            prices_data.append(250 - i * 20)  # Sharp decline to 150

        prices = pd.Series(prices_data)
        signal = strategy.generate_signal(prices)

        # Should detect bearish crossover
        assert signal == Signal.SHORT

    def test_insufficient_data(self, strategy):
        """Test that HOLD is returned when insufficient data."""
        # Less than long_period data points
        prices = pd.Series([100 + i for i in range(40)])

        signal = strategy.generate_signal(prices)

        assert signal == Signal.HOLD

    def test_should_enter_long(self, strategy):
        """Test long entry logic."""
        assert strategy.should_enter_long(Signal.LONG, has_position=False) is True
        assert strategy.should_enter_long(Signal.LONG, has_position=True) is False
        assert strategy.should_enter_long(Signal.SHORT, has_position=False) is False
        assert strategy.should_enter_long(Signal.HOLD, has_position=False) is False

    def test_should_enter_short(self, strategy):
        """Test short entry logic."""
        assert strategy.should_enter_short(Signal.SHORT, has_position=False) is True
        assert strategy.should_enter_short(Signal.SHORT, has_position=True) is False
        assert strategy.should_enter_short(Signal.LONG, has_position=False) is False
        assert strategy.should_enter_short(Signal.HOLD, has_position=False) is False

    def test_should_close_position(self, strategy):
        """Test position close logic."""
        # Should close long when SHORT signal
        assert strategy.should_close_position(
            Signal.SHORT, current_position="long"
        ) is True

        # Should close short when LONG signal
        assert strategy.should_close_position(
            Signal.LONG, current_position="short"
        ) is True

        # Should not close on HOLD
        assert strategy.should_close_position(
            Signal.HOLD, current_position="long"
        ) is False

        # Should not close when no position
        assert strategy.should_close_position(
            Signal.SHORT, current_position=None
        ) is False

    def test_format_price_data(self, strategy):
        """Test formatting candle data to price series."""
        candles = [
            {"close": "100", "timestamp": 1000},
            {"close": "101", "timestamp": 2000},
            {"close": "102", "timestamp": 3000},
        ]

        prices = strategy.format_price_data(candles)

        assert len(prices) == 3
        assert prices.iloc[0] == 100.0
        assert prices.iloc[-1] == 102.0

    def test_crossover_detection(self, strategy):
        """Test the crossover detection logic."""
        # Create scenario where we know exactly when crossover happens
        short_ma = pd.Series([95, 98, 102])  # Crosses above 100
        long_ma = pd.Series([100, 100, 100])  # Stays at 100

        # At index -2: short (98) < long (100)
        # At index -1: short (102) > long (100)
        # This is a bullish crossover

        prev_short = short_ma.iloc[-2]
        prev_long = long_ma.iloc[-2]
        curr_short = short_ma.iloc[-1]
        curr_long = long_ma.iloc[-1]

        # Bullish crossover: short was below, now above
        is_bullish = (prev_short <= prev_long) and (curr_short > curr_long)
        assert is_bullish == True

        # Bearish crossover: short was above, now below
        is_bearish = (prev_short >= prev_long) and (curr_short < curr_long)
        assert is_bearish == False
