"""Hyperliquid DEX client for trading operations."""

from decimal import Decimal
from enum import Enum
from typing import Optional, Dict, List, Any

from hyperliquid.info import Info
from hyperliquid.exchange import Exchange
from hyperliquid.utils import constants
from eth_account import Account


class OrderSide(str, Enum):
    """Order side enum."""
    BUY = "buy"
    SELL = "sell"


class OrderType(str, Enum):
    """Order type enum."""
    LIMIT = "limit"
    MARKET = "market"


class HyperliquidClient:
    """Client for interacting with Hyperliquid DEX."""

    def __init__(
        self,
        testnet: bool = True,
        private_key: Optional[str] = None,
        account_address: Optional[str] = None,
    ):
        """Initialize Hyperliquid client.

        Args:
            testnet: Whether to use testnet (default: True for paper trading)
            private_key: Private key for signing transactions
            account_address: Wallet address

        Raises:
            ValueError: If trying to use mainnet (safety check)
        """
        if not testnet:
            raise ValueError(
                "This bot is configured for paper trading only. "
                "Set testnet=True to continue."
            )

        self.testnet = testnet
        self.private_key = private_key
        self.account_address = account_address

        # Initialize Hyperliquid SDK components
        base_url = constants.TESTNET_API_URL if testnet else constants.MAINNET_API_URL
        self.info = Info(base_url, skip_ws=True)

        if private_key:
            account = Account.from_key(private_key)
            self.exchange = Exchange(
                account,
                base_url,
                account_address=account_address,
            )
        else:
            self.exchange = None

    async def get_account_info(self) -> Dict[str, Any]:
        """Get account information including balance and margin.

        Returns:
            Dictionary with account information
        """
        user_state = await self.info.user_state(self.account_address)
        return user_state.get("marginSummary", {})

    async def get_positions(self) -> List[Dict[str, Any]]:
        """Get all open positions.

        Returns:
            List of position dictionaries
        """
        user_state = await self.info.user_state(self.account_address)
        asset_positions = user_state.get("assetPositions", [])

        positions = []
        for asset_pos in asset_positions:
            pos = asset_pos.get("position", {})
            if float(pos.get("szi", 0)) != 0:  # Only include non-zero positions
                positions.append({
                    "coin": pos.get("coin"),
                    "size": pos.get("szi"),
                    "entryPrice": pos.get("entryPx"),
                })

        return positions

    async def get_current_price(self, symbol: str) -> Decimal:
        """Get current market price for a symbol.

        Args:
            symbol: Trading pair symbol (e.g., "BTC")

        Returns:
            Current mid price as Decimal
        """
        all_mids = await self.info.all_mids()
        price_str = all_mids.get(symbol)

        if price_str is None:
            raise ValueError(f"Symbol {symbol} not found")

        return Decimal(price_str)

    async def get_historical_candles(
        self,
        symbol: str,
        interval: str = "1h",
        lookback_periods: int = 100,
    ) -> List[Dict[str, Any]]:
        """Fetch historical candle data.

        Args:
            symbol: Trading pair symbol (e.g., "BTC")
            interval: Candle interval (e.g., "1h", "4h", "1d")
            lookback_periods: Number of candles to fetch

        Returns:
            List of candle dictionaries with OHLCV data
        """
        candles = await self.info.candles_snapshot(
            coin=symbol,
            interval=interval,
            lookback=lookback_periods,
        )

        # Transform to standard format
        formatted_candles = []
        for candle in candles:
            formatted_candles.append({
                "timestamp": candle["t"],
                "open": candle["o"],
                "high": candle["h"],
                "low": candle["l"],
                "close": candle["c"],
                "volume": candle["v"],
            })

        return formatted_candles

    async def place_order(
        self,
        symbol: str,
        side: OrderSide,
        size: Decimal,
        price: Optional[Decimal] = None,
        reduce_only: bool = False,
        order_type: OrderType = OrderType.LIMIT,
    ) -> Dict[str, Any]:
        """Place a trading order.

        Args:
            symbol: Trading pair symbol (e.g., "BTC")
            side: Order side (BUY or SELL)
            size: Order size in base currency
            price: Limit price (required for limit orders)
            reduce_only: Whether this is a reduce-only order
            order_type: Type of order (LIMIT or MARKET)

        Returns:
            Order response dictionary

        Raises:
            ValueError: If exchange is not initialized or invalid parameters
        """
        if not self.exchange:
            raise ValueError("Exchange not initialized. Provide private_key to trade.")

        if order_type == OrderType.LIMIT and price is None:
            raise ValueError("Price required for limit orders")

        # Prepare order request
        is_buy = side == OrderSide.BUY
        order_request = {
            "coin": symbol,
            "is_buy": is_buy,
            "sz": float(size),
            "limit_px": float(price) if price else 0,
            "order_type": {"limit": {"tif": "Gtc"}},
            "reduce_only": reduce_only,
        }

        # Place order
        result = await self.exchange.order(order_request)
        return result

    async def close_position(
        self,
        symbol: str,
        size: Decimal,
    ) -> Dict[str, Any]:
        """Close an open position.

        Args:
            symbol: Trading pair symbol (e.g., "BTC")
            size: Position size to close (positive for long, negative for short)

        Returns:
            Order response dictionary
        """
        # If size is positive, we have a long position -> sell to close
        # If size is negative, we have a short position -> buy to close
        is_long = float(size) > 0
        side = OrderSide.SELL if is_long else OrderSide.BUY
        abs_size = abs(float(size))

        # Get current price for market order
        current_price = await self.get_current_price(symbol)

        # Place reduce-only order
        return await self.place_order(
            symbol=symbol,
            side=side,
            size=Decimal(str(abs_size)),
            price=current_price,
            reduce_only=True,
        )

    async def get_account_value(self) -> Decimal:
        """Get total account value.

        Returns:
            Account value as Decimal
        """
        account_info = await self.get_account_info()
        account_value_str = account_info.get("accountValue", "0")
        return Decimal(account_value_str)

    async def get_available_margin(self) -> Decimal:
        """Get available margin for trading.

        Returns:
            Available margin as Decimal
        """
        account_info = await self.get_account_info()
        account_value = Decimal(account_info.get("accountValue", "0"))
        margin_used = Decimal(account_info.get("totalMarginUsed", "0"))

        return account_value - margin_used
