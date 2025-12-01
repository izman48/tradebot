"""Tests for Position Manager."""

import pytest
from decimal import Decimal
from unittest.mock import Mock, AsyncMock

from src.risk.position_manager import PositionManager, Position, PositionSide


class TestPositionManager:
    """Test suite for PositionManager."""

    @pytest.fixture
    def manager(self):
        """Create PositionManager instance."""
        return PositionManager(
            stop_loss_pct=Decimal("2.0"),
            take_profit_pct=Decimal("5.0"),
            max_leverage=Decimal("3.0"),
        )

    def test_initialization(self, manager):
        """Test manager initializes correctly."""
        assert manager.stop_loss_pct == Decimal("2.0")
        assert manager.take_profit_pct == Decimal("5.0")
        assert manager.max_leverage == Decimal("3.0")

    def test_calculate_position_size(self, manager):
        """Test position size calculation."""
        # $10,000 account, 3x leverage, $50k BTC
        position_size = manager.calculate_position_size(
            account_value=Decimal("10000"),
            entry_price=Decimal("50000"),
            leverage=Decimal("3.0"),
        )

        # With 3x leverage, can use $30k
        # At $50k per BTC, that's 0.6 BTC
        expected = Decimal("0.6")
        assert abs(position_size - expected) < Decimal("0.001")

    def test_calculate_stop_loss_price_long(self, manager):
        """Test stop-loss calculation for long position."""
        entry_price = Decimal("50000")
        stop_loss = manager.calculate_stop_loss_price(
            entry_price=entry_price,
            side=PositionSide.LONG,
        )

        # 2% below entry for long
        expected = Decimal("49000")  # 50000 * 0.98
        assert stop_loss == expected

    def test_calculate_stop_loss_price_short(self, manager):
        """Test stop-loss calculation for short position."""
        entry_price = Decimal("50000")
        stop_loss = manager.calculate_stop_loss_price(
            entry_price=entry_price,
            side=PositionSide.SHORT,
        )

        # 2% above entry for short
        expected = Decimal("51000")  # 50000 * 1.02
        assert stop_loss == expected

    def test_calculate_take_profit_price_long(self, manager):
        """Test take-profit calculation for long position."""
        entry_price = Decimal("50000")
        take_profit = manager.calculate_take_profit_price(
            entry_price=entry_price,
            side=PositionSide.LONG,
        )

        # 5% above entry for long
        expected = Decimal("52500")  # 50000 * 1.05
        assert take_profit == expected

    def test_calculate_take_profit_price_short(self, manager):
        """Test take-profit calculation for short position."""
        entry_price = Decimal("50000")
        take_profit = manager.calculate_take_profit_price(
            entry_price=entry_price,
            side=PositionSide.SHORT,
        )

        # 5% below entry for short
        expected = Decimal("47500")  # 50000 * 0.95
        assert take_profit == expected

    def test_should_close_long_stop_loss(self, manager):
        """Test stop-loss trigger for long position."""
        position = Position(
            symbol="BTC",
            side=PositionSide.LONG,
            size=Decimal("0.1"),
            entry_price=Decimal("50000"),
            stop_loss=Decimal("49000"),
            take_profit=Decimal("52500"),
        )

        # Price drops below stop-loss
        assert manager.should_close_position(position, Decimal("48900")) is True

        # Price above stop-loss
        assert manager.should_close_position(position, Decimal("49100")) is False

    def test_should_close_long_take_profit(self, manager):
        """Test take-profit trigger for long position."""
        position = Position(
            symbol="BTC",
            side=PositionSide.LONG,
            size=Decimal("0.1"),
            entry_price=Decimal("50000"),
            stop_loss=Decimal("49000"),
            take_profit=Decimal("52500"),
        )

        # Price reaches take-profit
        assert manager.should_close_position(position, Decimal("52600")) is True

        # Price below take-profit
        assert manager.should_close_position(position, Decimal("52000")) is False

    def test_should_close_short_stop_loss(self, manager):
        """Test stop-loss trigger for short position."""
        position = Position(
            symbol="BTC",
            side=PositionSide.SHORT,
            size=Decimal("0.1"),
            entry_price=Decimal("50000"),
            stop_loss=Decimal("51000"),
            take_profit=Decimal("47500"),
        )

        # Price rises above stop-loss
        assert manager.should_close_position(position, Decimal("51100")) is True

        # Price below stop-loss
        assert manager.should_close_position(position, Decimal("50900")) is False

    def test_should_close_short_take_profit(self, manager):
        """Test take-profit trigger for short position."""
        position = Position(
            symbol="BTC",
            side=PositionSide.SHORT,
            size=Decimal("0.1"),
            entry_price=Decimal("50000"),
            stop_loss=Decimal("51000"),
            take_profit=Decimal("47500"),
        )

        # Price reaches take-profit
        assert manager.should_close_position(position, Decimal("47400")) is True

        # Price above take-profit
        assert manager.should_close_position(position, Decimal("48000")) is False

    def test_calculate_pnl_long(self, manager):
        """Test P&L calculation for long position."""
        position = Position(
            symbol="BTC",
            side=PositionSide.LONG,
            size=Decimal("0.1"),
            entry_price=Decimal("50000"),
            stop_loss=Decimal("49000"),
            take_profit=Decimal("52500"),
        )

        # Price up 10%
        pnl = manager.calculate_pnl(position, Decimal("55000"))
        expected = Decimal("500")  # 0.1 BTC * $5000 gain
        assert pnl == expected

        # Price down 10%
        pnl = manager.calculate_pnl(position, Decimal("45000"))
        expected = Decimal("-500")  # 0.1 BTC * $5000 loss
        assert pnl == expected

    def test_calculate_pnl_short(self, manager):
        """Test P&L calculation for short position."""
        position = Position(
            symbol="BTC",
            side=PositionSide.SHORT,
            size=Decimal("0.1"),
            entry_price=Decimal("50000"),
            stop_loss=Decimal("51000"),
            take_profit=Decimal("47500"),
        )

        # Price down 10% (profit for short)
        pnl = manager.calculate_pnl(position, Decimal("45000"))
        expected = Decimal("500")  # 0.1 BTC * $5000 gain
        assert pnl == expected

        # Price up 10% (loss for short)
        pnl = manager.calculate_pnl(position, Decimal("55000"))
        expected = Decimal("-500")  # 0.1 BTC * $5000 loss
        assert pnl == expected

    def test_calculate_pnl_percentage(self, manager):
        """Test P&L percentage calculation."""
        position = Position(
            symbol="BTC",
            side=PositionSide.LONG,
            size=Decimal("0.1"),
            entry_price=Decimal("50000"),
            stop_loss=Decimal("49000"),
            take_profit=Decimal("52500"),
        )

        # Price up 10%
        pnl_pct = manager.calculate_pnl_percentage(position, Decimal("55000"))
        assert pnl_pct == Decimal("10.0")

        # Price down 5%
        pnl_pct = manager.calculate_pnl_percentage(position, Decimal("47500"))
        assert pnl_pct == Decimal("-5.0")
