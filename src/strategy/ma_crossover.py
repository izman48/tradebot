"""Moving Average Crossover trading strategy."""

from enum import Enum
from typing import List, Dict, Any, Tuple, Optional
import pandas as pd


class Signal(str, Enum):
    """Trading signal enum."""
    LONG = "long"
    SHORT = "short"
    HOLD = "hold"


class MACrossoverStrategy:
    """Moving Average Crossover strategy.

    Generates signals based on the crossover of two moving averages:
    - Bullish signal (LONG): When short MA crosses above long MA
    - Bearish signal (SHORT): When short MA crosses below long MA
    - HOLD: No crossover detected
    """

    def __init__(self, short_period: int = 20, long_period: int = 50):
        """Initialize MA Crossover strategy.

        Args:
            short_period: Period for short moving average
            long_period: Period for long moving average
        """
        if short_period >= long_period:
            raise ValueError("short_period must be less than long_period")

        self.short_period = short_period
        self.long_period = long_period
        self.name = f"MA_Crossover_{short_period}_{long_period}"

    def calculate_moving_averages(
        self, prices: pd.Series
    ) -> Tuple[pd.Series, pd.Series]:
        """Calculate short and long moving averages.

        Args:
            prices: Series of closing prices

        Returns:
            Tuple of (short_ma, long_ma) as pandas Series
        """
        short_ma = prices.rolling(window=self.short_period).mean()
        long_ma = prices.rolling(window=self.long_period).mean()

        return short_ma, long_ma

    def generate_signal(self, prices: pd.Series) -> Signal:
        """Generate trading signal based on MA crossover.

        Args:
            prices: Series of closing prices

        Returns:
            Signal enum (LONG, SHORT, or HOLD)
        """
        # Need enough data for both MAs
        if len(prices) < self.long_period + 1:
            return Signal.HOLD

        short_ma, long_ma = self.calculate_moving_averages(prices)

        # Get current and previous values (need 2 points to detect crossover)
        curr_short = short_ma.iloc[-1]
        curr_long = long_ma.iloc[-1]
        prev_short = short_ma.iloc[-2]
        prev_long = long_ma.iloc[-2]

        # Check for NaN values
        if pd.isna([curr_short, curr_long, prev_short, prev_long]).any():
            return Signal.HOLD

        # Bullish crossover: short MA crosses above long MA
        if prev_short <= prev_long and curr_short > curr_long:
            return Signal.LONG

        # Bearish crossover: short MA crosses below long MA
        if prev_short >= prev_long and curr_short < curr_long:
            return Signal.SHORT

        return Signal.HOLD

    def should_enter_long(self, signal: Signal, has_position: bool) -> bool:
        """Determine if should enter a long position.

        Args:
            signal: Current trading signal
            has_position: Whether already in a position

        Returns:
            True if should enter long, False otherwise
        """
        return signal == Signal.LONG and not has_position

    def should_enter_short(self, signal: Signal, has_position: bool) -> bool:
        """Determine if should enter a short position.

        Args:
            signal: Current trading signal
            has_position: Whether already in a position

        Returns:
            True if should enter short, False otherwise
        """
        return signal == Signal.SHORT and not has_position

    def should_close_position(
        self, signal: Signal, current_position: Optional[str]
    ) -> bool:
        """Determine if should close current position.

        Args:
            signal: Current trading signal
            current_position: Current position type ("long", "short", or None)

        Returns:
            True if should close position, False otherwise
        """
        if current_position is None:
            return False

        # Close long position on SHORT signal
        if current_position == "long" and signal == Signal.SHORT:
            return True

        # Close short position on LONG signal
        if current_position == "short" and signal == Signal.LONG:
            return True

        return False

    def format_price_data(self, candles: List[Dict[str, Any]]) -> pd.Series:
        """Format candle data into a price series.

        Args:
            candles: List of candle dictionaries with 'close' prices

        Returns:
            Pandas Series of closing prices
        """
        prices = [float(candle["close"]) for candle in candles]
        return pd.Series(prices)
