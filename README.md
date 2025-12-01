# Crypto Trading Bot

A paper trading bot for Hyperliquid DEX using trend following strategy.

## Features

- 📈 Trend following strategy (Moving Average Crossover)
- 🎯 Target: 20%+ returns
- 🔒 Risk management with stop-loss and take-profit
- 📊 Trade logging and P&L tracking
- 🧪 Paper trading on Hyperliquid testnet
- ✅ Comprehensive test coverage (80%+)

## Strategy

**Moving Average Crossover with Leverage:**
- Short MA (20 periods) crosses above Long MA (50 periods) → LONG
- Short MA crosses below Long MA → SHORT
- Stop-loss: 2% from entry
- Take-profit: 5% from entry
- Leverage: 2-3x

## Setup

1. Install dependencies:
```bash
pip install -e ".[dev]"
```

2. Configure environment:
```bash
cp .env.example .env
# Edit .env with your Hyperliquid testnet credentials
```

3. Run tests:
```bash
pytest
```

## Usage

```bash
# Paper trading mode
python -m src.main

# Run with custom config
python -m src.main --config config.yaml
```

## Project Structure

```
├── src/
│   ├── exchange/       # Hyperliquid API integration
│   ├── strategy/       # Trading strategies
│   ├── risk/          # Position and risk management
│   ├── data/          # Data fetching and storage
│   └── main.py        # Main bot entry point
├── tests/             # Test suite
└── pyproject.toml     # Project configuration
```

## Development

This project uses TDD (Test-Driven Development):
1. Write tests first
2. Implement functionality
3. Refactor

## Disclaimer

This is for educational purposes only. Trading cryptocurrencies carries risk.
Always test thoroughly with paper trading before using real funds.
