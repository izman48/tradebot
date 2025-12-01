"""Tests for Hyperliquid client."""

import pytest
from unittest.mock import Mock, patch, AsyncMock
from decimal import Decimal

from src.exchange.hyperliquid_client import HyperliquidClient, OrderSide, OrderType


@pytest.fixture
def mock_info_api():
    """Mock Hyperliquid Info API."""
    mock = AsyncMock()
    mock.user_state = AsyncMock(return_value={
        "assetPositions": [
            {
                "position": {
                    "coin": "BTC",
                    "szi": "0.1",
                    "entryPx": "50000",
                }
            }
        ],
        "marginSummary": {
            "accountValue": "10000",
            "totalMarginUsed": "1000",
        }
    })
    mock.all_mids = AsyncMock(return_value={"BTC": "50000"})
    mock.candles_snapshot = AsyncMock(return_value=[
        {"t": 1638316800000, "o": "49000", "h": "51000", "l": "48000", "c": "50000", "v": "100"},
        {"t": 1638320400000, "o": "50000", "h": "52000", "l": "49000", "c": "51000", "v": "150"},
    ])
    return mock


@pytest.fixture
def mock_exchange_api():
    """Mock Hyperliquid Exchange API."""
    mock = AsyncMock()
    mock.order = AsyncMock(return_value={
        "status": "ok",
        "response": {
            "type": "order",
            "data": {
                "statuses": [{"filled": {"totalSz": "0.1", "avgPx": "50000"}}]
            }
        }
    })
    return mock


@pytest.fixture
def client(mock_info_api, mock_exchange_api):
    """Create a HyperliquidClient instance with mocked APIs."""
    with patch("src.exchange.hyperliquid_client.Info", return_value=mock_info_api), \
         patch("src.exchange.hyperliquid_client.Exchange", return_value=mock_exchange_api):
        client = HyperliquidClient(
            testnet=True,
            private_key="0x" + "1" * 64,
            account_address="0x" + "a" * 40,
        )
        client.info = mock_info_api
        client.exchange = mock_exchange_api
        return client


class TestHyperliquidClient:
    """Test suite for HyperliquidClient."""

    def test_initialization_testnet(self):
        """Test client initializes correctly for testnet."""
        with patch("src.exchange.hyperliquid_client.Info") as mock_info, \
             patch("src.exchange.hyperliquid_client.Exchange") as mock_exchange:
            client = HyperliquidClient(
                testnet=True,
                private_key="0x" + "1" * 64,
                account_address="0x" + "a" * 40,
            )
            assert client.testnet is True
            mock_info.assert_called_once()
            mock_exchange.assert_called_once()

    def test_initialization_mainnet_raises_warning(self):
        """Test that mainnet requires explicit confirmation."""
        with pytest.raises(ValueError, match="paper trading only"):
            HyperliquidClient(
                testnet=False,
                private_key="0x" + "1" * 64,
                account_address="0x" + "a" * 40,
            )

    @pytest.mark.asyncio
    async def test_get_account_info(self, client, mock_info_api):
        """Test getting account information."""
        account_info = await client.get_account_info()

        assert account_info["accountValue"] == "10000"
        assert account_info["totalMarginUsed"] == "1000"
        mock_info_api.user_state.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_positions(self, client, mock_info_api):
        """Test getting open positions."""
        positions = await client.get_positions()

        assert len(positions) == 1
        assert positions[0]["coin"] == "BTC"
        assert positions[0]["size"] == "0.1"
        assert positions[0]["entryPrice"] == "50000"

    @pytest.mark.asyncio
    async def test_get_current_price(self, client, mock_info_api):
        """Test getting current market price."""
        price = await client.get_current_price("BTC")

        assert price == Decimal("50000")
        mock_info_api.all_mids.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_historical_candles(self, client, mock_info_api):
        """Test fetching historical candle data."""
        candles = await client.get_historical_candles(
            symbol="BTC",
            interval="1h",
            lookback_periods=100,
        )

        assert len(candles) == 2
        assert candles[0]["close"] == "50000"
        assert candles[1]["close"] == "51000"

    @pytest.mark.asyncio
    async def test_place_order_long(self, client, mock_exchange_api):
        """Test placing a long order."""
        result = await client.place_order(
            symbol="BTC",
            side=OrderSide.BUY,
            size=Decimal("0.1"),
            price=Decimal("50000"),
            reduce_only=False,
        )

        assert result["status"] == "ok"
        mock_exchange_api.order.assert_called_once()

    @pytest.mark.asyncio
    async def test_place_order_short(self, client, mock_exchange_api):
        """Test placing a short order."""
        result = await client.place_order(
            symbol="BTC",
            side=OrderSide.SELL,
            size=Decimal("0.1"),
            price=Decimal("50000"),
            reduce_only=False,
        )

        assert result["status"] == "ok"
        mock_exchange_api.order.assert_called_once()

    @pytest.mark.asyncio
    async def test_close_position(self, client, mock_exchange_api):
        """Test closing an open position."""
        result = await client.close_position(
            symbol="BTC",
            size=Decimal("0.1"),
        )

        assert result["status"] == "ok"
        mock_exchange_api.order.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_account_value(self, client, mock_info_api):
        """Test getting total account value."""
        account_value = await client.get_account_value()

        assert account_value == Decimal("10000")
        mock_info_api.user_state.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_available_margin(self, client, mock_info_api):
        """Test calculating available margin."""
        available_margin = await client.get_available_margin()

        # accountValue (10000) - totalMarginUsed (1000) = 9000
        assert available_margin == Decimal("9000")
