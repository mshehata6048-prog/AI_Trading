
import os
import yfinance as yf
import pandas as pd
import requests
from datetime import datetime

# TELEGRAM SETTINGS
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

MARKETS = {
    "GOLD": "GC=F",
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X"
}

def send_telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        print("Telegram settings are missing")
        return

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        data={"chat_id": CHAT_ID, "text": message},
        timeout=20
    )
    response.raise_for_status()

def analyze_market(symbol, name):
    try:
        data = yf.download(
            symbol,
            period="2y",
            interval="1d",
            auto_adjust=True,
            progress=False,
            threads=False
        )

        if data.empty or len(data) < 210:
            print(f"{name}: Not enough data")
            return

        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        close = data["Close"].dropna()

        ema50 = close.ewm(span=50, adjust=False).mean()
        ema200 = close.ewm(span=200, adjust=False).mean()

        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.ewm(
            alpha=1/14, adjust=False
        ).mean()

        avg_loss = loss.ewm(
            alpha=1/14, adjust=False
        ).mean()

        rs = avg_gain / avg_loss.replace(0, float("nan"))
        rsi = 100 - (100 / (1 + rs))

        exp12 = close.ewm(span=12, adjust=False).mean()
        exp26 = close.ewm(span=26, adjust=False).mean()

        macd = exp12 - exp26
        signal_line = macd.ewm(span=9, adjust=False).mean()

        high = data["High"]
        low = data["Low"]
        previous = close.shift(1)

        tr = pd.concat([
            high - low,
            (high - previous).abs(),
            (low - previous).abs()
        ], axis=1).max(axis=1)

        atr = tr.ewm(span=14, adjust=False).mean()

        price = float(close.iloc[-1])
        e50 = float(ema50.iloc[-1])
        e200 = float(ema200.iloc[-1])
        r = float(rsi.iloc[-1])
        m = float(macd.iloc[-1])
        s = float(signal_line.iloc[-1])
        a = float(atr.iloc[-1])

        if e50 > e200 and r > 50 and m > s:
            direction = "BUY"
            stop_loss = price - (2 * a)
            take_profit = price + (3 * a)

        elif e50 < e200 and r < 50 and m < s:
            direction = "SELL"
            stop_loss = price + (2 * a)
            take_profit = price - (3 * a)

        else:
            direction = "WAIT"
            stop_loss = None
            take_profit = None

        print(name, direction, price)

        message = (
            f"AI TRADING SIGNAL\n"
            f"Market: {name}\n"
            f"Signal: {direction}\n"
            f"Price: {price:.5f}\n"
            f"RSI: {r:.2f}\n"
            f"EMA 50: {e50:.5f}\n"
            f"EMA 200: {e200:.5f}\n"
        )

        if direction != "WAIT":
            message += (
                f"Stop Loss: {stop_loss:.5f}\n"
                f"Take Profit: {take_profit:.5f}\n"
            )

        message += (
            f"Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC\n"
            f"Analysis only - confirm before trading."
        )

        def send_telegram(message):

    except Exception as error:
        print(f"{name} ERROR: {error}")

def main():
    print("AI TRADING SYSTEM STARTED")

    for name, symbol in MARKETS.items():
        analyze_market(symbol, name)

    print("ANALYSIS FINISHED")

if __name__ == "__main__":
    main()

