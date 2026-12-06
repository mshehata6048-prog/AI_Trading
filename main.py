
import os
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime, timezone

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

MARKETS = {
    "GOLD": "GC=F",
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X"
}


def send_telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        raise ValueError("Telegram secrets are missing!")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        data={
            "chat_id": CHAT_ID,
            "text": message
        },
        timeout=20
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(f"Telegram error: {result}")

    print("Telegram message sent successfully")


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

        if data.empty:
            return f"{name}: No market data available"

        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        data = data.loc[:, ~data.columns.duplicated()]

        if len(data) < 210:
            return f"{name}: Not enough market data"

        close = pd.to_numeric(data["Close"], errors="coerce")
        high = pd.to_numeric(data["High"], errors="coerce")
        low = pd.to_numeric(data["Low"], errors="coerce")

        df = pd.DataFrame({
            "Close": close,
            "High": high,
            "Low": low
        }).dropna()

        if len(df) < 210:
            return f"{name}: Not enough valid data"

        close = df["Close"]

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
        rsi = rsi.fillna(100)

        exp12 = close.ewm(span=12, adjust=False).mean()
        exp26 = close.ewm(span=26, adjust=False).mean()

        macd = exp12 - exp26
        signal_line = macd.ewm(span=9, adjust=False).mean()

        previous = close.shift(1)

        tr = pd.concat([
            df["High"] - df["Low"],
            (df["High"] - previous).abs(),
            (df["Low"] - previous).abs()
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

        message = (
            f"📊 AI TRADING SIGNAL\n\n"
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
            f"\nTime: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC\n"
            f"Analysis only - confirm before trading."
        )

        print(name, direction, price)

        return message

    except Exception as error:
        print(f"{name} ERROR: {error}")
        return f"⚠️ {name}: Analysis failed\nError: {error}"


def main():
    print("AI TRADING SYSTEM STARTED")

    messages = [
        "🚀 AI TRADING SYSTEM\n"
        "New hourly analysis started."
    ]

    for name, symbol in MARKETS.items():
        result = analyze_market(symbol, name)
        messages.append(result)

    messages.append("✅ Analysis cycle finished.")

    send_telegram("\n\n".join(messages))

    print("ANALYSIS FINISHED")


if __name__ == "__main__":
    main()
