"""Main trading bot orchestrator."""

import asyncio
import os
from decimal import Decimal
from typing import Optional
from dotenv import load_dotenv

from src.exchange.hyperliquid_client import HyperliquidClient, OrderSide
from src.strategy.ma_crossover import MACrossoverStrategy, Signal
from src.risk.position_manager import PositionManager, Position, PositionSide
from src.data.trade_logger import TradeLogger


class TradingBot:
    """Main trading bot that orchestrates all components."""

    def __init__(
        self,
        client: HyperliquidClient,
        strategy: MACrossoverStrategy,
        position_manager: PositionManager,
        trade_logger: TradeLogger,
        symbol: str = "BTC",
        check_interval: int = 60,  # seconds
    ):
        """Initialize TradingBot.

        Args:
            client: Hyperliquid exchange client
            strategy: Trading strategy
            position_manager: Position/risk manager
            trade_logger: Trade logger
            symbol: Trading pair symbol (default: BTC)
            check_interval: How often to check for signals in seconds
        """
        self.client = client
        self.strategy = strategy
        self.position_manager = position_manager
        self.trade_logger = trade_logger
        self.symbol = symbol
        self.check_interval = check_interval

        self.current_position: Optional[Position] = None
        self.current_trade_id: Optional[int] = None
        self.running = False

    async def start(self):
        """Start the trading bot."""
        print(f"🤖 Starting trading bot for {self.symbol}...")
        print(f"Strategy: {self.strategy.name}")
        print(f"Check interval: {self.check_interval}s")
        print(f"Stop-loss: {self.position_manager.stop_loss_pct}%")
        print(f"Take-profit: {self.position_manager.take_profit_pct}%")
        print(f"Max leverage: {self.position_manager.max_leverage}x")
        print("-" * 60)

        self.running = True

        while self.running:
            try:
                await self.run_iteration()
                await asyncio.sleep(self.check_interval)
            except KeyboardInterrupt:
                print("\n⏹ Stopping bot...")
                self.running = False
            except Exception as e:
                print(f"❌ Error in main loop: {e}")
                await asyncio.sleep(self.check_interval)

    async def run_iteration(self):
        """Run one iteration of the bot logic."""
        # 1. Fetch market data
        candles = await self.client.get_historical_candles(
            symbol=self.symbol,
            interval="1h",
            lookback_periods=100,
        )

        current_price = await self.client.get_current_price(self.symbol)

        # 2. Convert to price series and generate signal
        prices = self.strategy.format_price_data(candles)
        signal = self.strategy.generate_signal(prices)

        print(f"📊 {self.symbol}: ${current_price} | Signal: {signal.value}")

        # 3. Check if we need to close existing position
        if self.current_position:
            await self._check_position_exit(current_price, signal)

        # 4. Check if we should enter a new position
        if not self.current_position:
            await self._check_position_entry(current_price, signal)

        # 5. Print status
        await self._print_status()

    async def _check_position_exit(self, current_price: Decimal, signal: Signal):
        """Check if we should close the current position."""
        if not self.current_position:
            return

        exit_reason = None

        # Check stop-loss and take-profit
        if self.position_manager.should_close_position(self.current_position, current_price):
            if current_price <= self.current_position.stop_loss:
                exit_reason = "stop_loss"
            elif current_price >= self.current_position.take_profit:
                exit_reason = "take_profit"

        # Check strategy signal
        elif self.strategy.should_close_position(
            signal,
            self.current_position.side.value,
        ):
            exit_reason = "signal"

        if exit_reason:
            await self._close_position(current_price, exit_reason)

    async def _check_position_entry(self, current_price: Decimal, signal: Signal):
        """Check if we should enter a new position."""
        if self.current_position:
            return

        # Check if strategy signals entry
        should_long = self.strategy.should_enter_long(signal, has_position=False)
        should_short = self.strategy.should_enter_short(signal, has_position=False)

        if should_long:
            await self._open_position(current_price, PositionSide.LONG)
        elif should_short:
            await self._open_position(current_price, PositionSide.SHORT)

    async def _open_position(self, entry_price: Decimal, side: PositionSide):
        """Open a new position."""
        try:
            # Calculate position size
            account_value = await self.client.get_account_value()
            position_size = self.position_manager.calculate_position_size(
                account_value=account_value,
                entry_price=entry_price,
                leverage=self.position_manager.max_leverage,
            )

            # Create position
            position = self.position_manager.create_position(
                symbol=self.symbol,
                side=side,
                size=position_size,
                entry_price=entry_price,
            )

            # Place order on exchange
            order_side = OrderSide.BUY if side == PositionSide.LONG else OrderSide.SELL
            result = await self.client.place_order(
                symbol=self.symbol,
                side=order_side,
                size=position_size,
                price=entry_price,
                reduce_only=False,
            )

            # Log trade
            trade_id = self.trade_logger.log_trade_open(
                symbol=self.symbol,
                side=side.value,
                entry_price=entry_price,
                size=position_size,
                stop_loss=position.stop_loss,
                take_profit=position.take_profit,
            )

            self.current_position = position
            self.current_trade_id = trade_id

            print(f"✅ Opened {side.value.upper()} position:")
            print(f"   Entry: ${entry_price}, Size: {position_size}")
            print(f"   SL: ${position.stop_loss}, TP: ${position.take_profit}")

        except Exception as e:
            print(f"❌ Failed to open position: {e}")

    async def _close_position(self, exit_price: Decimal, exit_reason: str):
        """Close the current position."""
        if not self.current_position:
            return

        try:
            # Calculate P&L
            pnl = self.position_manager.calculate_pnl(self.current_position, exit_price)
            pnl_pct = self.position_manager.calculate_pnl_percentage(
                self.current_position, exit_price
            )

            # Close position on exchange
            result = await self.client.close_position(
                symbol=self.symbol,
                size=self.current_position.size,
            )

            # Log trade close
            if self.current_trade_id:
                self.trade_logger.log_trade_close(
                    trade_id=self.current_trade_id,
                    exit_price=exit_price,
                    pnl=pnl,
                    pnl_pct=pnl_pct,
                    exit_reason=exit_reason,
                )

            print(f"✅ Closed {self.current_position.side.value.upper()} position:")
            print(f"   Exit: ${exit_price}, Reason: {exit_reason}")
            print(f"   P&L: ${pnl} ({pnl_pct}%)")

            self.current_position = None
            self.current_trade_id = None

        except Exception as e:
            print(f"❌ Failed to close position: {e}")

    async def _print_status(self):
        """Print current bot status."""
        stats = self.trade_logger.get_stats()

        if self.current_position:
            current_price = await self.client.get_current_price(self.symbol)
            unrealized_pnl = self.position_manager.calculate_pnl(
                self.current_position, current_price
            )
            unrealized_pnl_pct = self.position_manager.calculate_pnl_percentage(
                self.current_position, current_price
            )

            print(f"📈 Position: {self.current_position.side.value.upper()}")
            print(f"   Unrealized P&L: ${unrealized_pnl} ({unrealized_pnl_pct}%)")

        print(f"📊 Stats: {stats['closed_trades']} trades | "
              f"Win rate: {stats['win_rate']:.1f}% | "
              f"Total P&L: ${stats['total_pnl']:.2f}")
        print("-" * 60)


async def main():
    """Main entry point."""
    # Load environment variables
    load_dotenv()

    # Initialize components
    client = HyperliquidClient(
        testnet=True,
        private_key=os.getenv("HYPERLIQUID_PRIVATE_KEY"),
        account_address=os.getenv("HYPERLIQUID_ACCOUNT_ADDRESS"),
    )

    strategy = MACrossoverStrategy(
        short_period=int(os.getenv("MA_SHORT_PERIOD", "20")),
        long_period=int(os.getenv("MA_LONG_PERIOD", "50")),
    )

    position_manager = PositionManager(
        stop_loss_pct=Decimal(os.getenv("STOP_LOSS_PCT", "2.0")),
        take_profit_pct=Decimal(os.getenv("TAKE_PROFIT_PCT", "5.0")),
        max_leverage=Decimal(os.getenv("MAX_LEVERAGE", "3.0")),
    )

    trade_logger = TradeLogger()

    # Create and start bot
    bot = TradingBot(
        client=client,
        strategy=strategy,
        position_manager=position_manager,
        trade_logger=trade_logger,
        symbol=os.getenv("TRADING_PAIR", "BTC"),
        check_interval=60,
    )

    await bot.start()


if __name__ == "__main__":
    asyncio.run(main())
