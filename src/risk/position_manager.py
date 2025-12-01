"""Position and risk management."""

from decimal import Decimal
from enum import Enum
from typing import Optional
from dataclasses import dataclass


class PositionSide(str, Enum):
    """Position side enum."""
    LONG = "long"
    SHORT = "short"


@dataclass
class Position:
    """Represents a trading position."""
    symbol: str
    side: PositionSide
    size: Decimal  # Position size in base currency
    entry_price: Decimal
    stop_loss: Decimal
    take_profit: Decimal
    timestamp: Optional[int] = None


class PositionManager:
    """Manages trading positions and risk parameters."""

    def __init__(
        self,
        stop_loss_pct: Decimal,
        take_profit_pct: Decimal,
        max_leverage: Decimal = Decimal("3.0"),
    ):
        """Initialize PositionManager.

        Args:
            stop_loss_pct: Stop-loss percentage (e.g., 2.0 for 2%)
            take_profit_pct: Take-profit percentage (e.g., 5.0 for 5%)
            max_leverage: Maximum leverage to use (default: 3x)
        """
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.max_leverage = max_leverage

    def calculate_position_size(
        self,
        account_value: Decimal,
        entry_price: Decimal,
        leverage: Optional[Decimal] = None,
    ) -> Decimal:
        """Calculate position size based on account value and leverage.

        Args:
            account_value: Total account value in USD
            entry_price: Entry price for the position
            leverage: Leverage to use (defaults to max_leverage)

        Returns:
            Position size in base currency units
        """
        if leverage is None:
            leverage = self.max_leverage

        # Calculate notional value with leverage
        notional_value = account_value * leverage

        # Calculate position size
        position_size = notional_value / entry_price

        return position_size

    def calculate_stop_loss_price(
        self,
        entry_price: Decimal,
        side: PositionSide,
    ) -> Decimal:
        """Calculate stop-loss price.

        Args:
            entry_price: Position entry price
            side: Position side (LONG or SHORT)

        Returns:
            Stop-loss price
        """
        if side == PositionSide.LONG:
            # For long: stop-loss below entry (subtract percentage)
            multiplier = Decimal("1") - (self.stop_loss_pct / Decimal("100"))
            return entry_price * multiplier
        else:
            # For short: stop-loss above entry (add percentage)
            multiplier = Decimal("1") + (self.stop_loss_pct / Decimal("100"))
            return entry_price * multiplier

    def calculate_take_profit_price(
        self,
        entry_price: Decimal,
        side: PositionSide,
    ) -> Decimal:
        """Calculate take-profit price.

        Args:
            entry_price: Position entry price
            side: Position side (LONG or SHORT)

        Returns:
            Take-profit price
        """
        if side == PositionSide.LONG:
            # For long: take-profit above entry (add percentage)
            multiplier = Decimal("1") + (self.take_profit_pct / Decimal("100"))
            return entry_price * multiplier
        else:
            # For short: take-profit below entry (subtract percentage)
            multiplier = Decimal("1") - (self.take_profit_pct / Decimal("100"))
            return entry_price * multiplier

    def should_close_position(
        self,
        position: Position,
        current_price: Decimal,
    ) -> bool:
        """Determine if position should be closed based on stop-loss/take-profit.

        Args:
            position: Current position
            current_price: Current market price

        Returns:
            True if position should be closed, False otherwise
        """
        if position.side == PositionSide.LONG:
            # Long position: close if price hits stop-loss (below) or take-profit (above)
            if current_price <= position.stop_loss:
                return True
            if current_price >= position.take_profit:
                return True
        else:
            # Short position: close if price hits stop-loss (above) or take-profit (below)
            if current_price >= position.stop_loss:
                return True
            if current_price <= position.take_profit:
                return True

        return False

    def calculate_pnl(
        self,
        position: Position,
        current_price: Decimal,
    ) -> Decimal:
        """Calculate profit/loss for a position.

        Args:
            position: Current position
            current_price: Current market price

        Returns:
            P&L in USD
        """
        price_diff = current_price - position.entry_price

        if position.side == PositionSide.LONG:
            # Long: profit when price goes up
            pnl = position.size * price_diff
        else:
            # Short: profit when price goes down
            pnl = position.size * (-price_diff)

        return pnl

    def calculate_pnl_percentage(
        self,
        position: Position,
        current_price: Decimal,
    ) -> Decimal:
        """Calculate P&L as a percentage of entry value.

        Args:
            position: Current position
            current_price: Current market price

        Returns:
            P&L percentage
        """
        pnl = self.calculate_pnl(position, current_price)
        entry_value = position.size * position.entry_price

        if entry_value == 0:
            return Decimal("0")

        pnl_pct = (pnl / entry_value) * Decimal("100")
        return pnl_pct

    def create_position(
        self,
        symbol: str,
        side: PositionSide,
        size: Decimal,
        entry_price: Decimal,
    ) -> Position:
        """Create a new position with calculated stop-loss and take-profit.

        Args:
            symbol: Trading pair symbol
            side: Position side (LONG or SHORT)
            size: Position size
            entry_price: Entry price

        Returns:
            Position object
        """
        stop_loss = self.calculate_stop_loss_price(entry_price, side)
        take_profit = self.calculate_take_profit_price(entry_price, side)

        return Position(
            symbol=symbol,
            side=side,
            size=size,
            entry_price=entry_price,
            stop_loss=stop_loss,
            take_profit=take_profit,
        )
