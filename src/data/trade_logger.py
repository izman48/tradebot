"""Trade logging and P&L tracking."""

import sqlite3
from decimal import Decimal
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path


class TradeLogger:
    """Logs trades and tracks P&L to SQLite database."""

    def __init__(self, db_path: str = "trades.db"):
        """Initialize TradeLogger.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self._init_database()

    def _init_database(self):
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Create trades table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                symbol TEXT NOT NULL,
                side TEXT NOT NULL,
                entry_price REAL NOT NULL,
                exit_price REAL,
                size REAL NOT NULL,
                pnl REAL,
                pnl_pct REAL,
                stop_loss REAL,
                take_profit REAL,
                status TEXT NOT NULL,
                exit_reason TEXT
            )
        """)

        conn.commit()
        conn.close()

    def log_trade_open(
        self,
        symbol: str,
        side: str,
        entry_price: Decimal,
        size: Decimal,
        stop_loss: Decimal,
        take_profit: Decimal,
    ) -> int:
        """Log a new trade opening.

        Args:
            symbol: Trading pair symbol
            side: Position side (long/short)
            entry_price: Entry price
            size: Position size
            stop_loss: Stop-loss price
            take_profit: Take-profit price

        Returns:
            Trade ID
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO trades (
                timestamp, symbol, side, entry_price, size,
                stop_loss, take_profit, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now().isoformat(),
            symbol,
            side,
            float(entry_price),
            float(size),
            float(stop_loss),
            float(take_profit),
            "open",
        ))

        trade_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return trade_id

    def log_trade_close(
        self,
        trade_id: int,
        exit_price: Decimal,
        pnl: Decimal,
        pnl_pct: Decimal,
        exit_reason: str,
    ):
        """Log a trade closing.

        Args:
            trade_id: ID of the trade to close
            exit_price: Exit price
            pnl: Profit/loss in USD
            pnl_pct: Profit/loss percentage
            exit_reason: Reason for closing (stop_loss, take_profit, signal)
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            UPDATE trades
            SET exit_price = ?, pnl = ?, pnl_pct = ?, status = ?, exit_reason = ?
            WHERE id = ?
        """, (
            float(exit_price),
            float(pnl),
            float(pnl_pct),
            "closed",
            exit_reason,
            trade_id,
        ))

        conn.commit()
        conn.close()

    def get_all_trades(self) -> List[Dict[str, Any]]:
        """Get all trades from database.

        Returns:
            List of trade dictionaries
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM trades ORDER BY timestamp DESC")
        rows = cursor.fetchall()

        trades = [dict(row) for row in rows]
        conn.close()

        return trades

    def get_open_trades(self) -> List[Dict[str, Any]]:
        """Get all open trades.

        Returns:
            List of open trade dictionaries
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM trades WHERE status = 'open' ORDER BY timestamp DESC")
        rows = cursor.fetchall()

        trades = [dict(row) for row in rows]
        conn.close()

        return trades

    def get_closed_trades(self) -> List[Dict[str, Any]]:
        """Get all closed trades.

        Returns:
            List of closed trade dictionaries
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("SELECT * FROM trades WHERE status = 'closed' ORDER BY timestamp DESC")
        rows = cursor.fetchall()

        trades = [dict(row) for row in rows]
        conn.close()

        return trades

    def get_total_pnl(self) -> Decimal:
        """Calculate total P&L from all closed trades.

        Returns:
            Total P&L in USD
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("SELECT SUM(pnl) as total_pnl FROM trades WHERE status = 'closed'")
        result = cursor.fetchone()

        conn.close()

        if result[0] is None:
            return Decimal("0")

        return Decimal(str(result[0]))

    def get_win_rate(self) -> float:
        """Calculate win rate percentage.

        Returns:
            Win rate as percentage (0-100)
        """
        closed_trades = self.get_closed_trades()

        if not closed_trades:
            return 0.0

        winning_trades = sum(1 for trade in closed_trades if trade["pnl"] and trade["pnl"] > 0)
        win_rate = (winning_trades / len(closed_trades)) * 100

        return win_rate

    def get_stats(self) -> Dict[str, Any]:
        """Get trading statistics.

        Returns:
            Dictionary with trading stats
        """
        all_trades = self.get_all_trades()
        closed_trades = self.get_closed_trades()
        open_trades = self.get_open_trades()

        total_pnl = self.get_total_pnl()
        win_rate = self.get_win_rate()

        return {
            "total_trades": len(all_trades),
            "open_trades": len(open_trades),
            "closed_trades": len(closed_trades),
            "total_pnl": float(total_pnl),
            "win_rate": win_rate,
        }
