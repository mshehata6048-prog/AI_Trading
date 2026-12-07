
import os
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime, timezone

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
print("CHAT_ID:", CHAT_ID)
print("TOKEN EXISTS:", bool(BOT_TOKEN))

MARKETS = {
    "GOLD": "GC=F",
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X"
}


def send_telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        raise ValueError(
            "Telegram settings are missing! Check GitHub Secrets."
        )

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    try:
        response = requests.post(
            url,
            json={
                "chat_id": CHAT_ID,
                "text": message
            },
            timeout=30
        )

        print("Telegram HTTP Status:", response.status_code)
        print("Telegram Response:", response.text)

        response.raise_for_status()

        result = response.json()

        if not result.get("ok"):
            raise RuntimeError(
                f"Telegram rejected message: {result}"
            )

        print("TELEGRAM MESSAGE SENT SUCCESSFULLY")

    except requests.exceptions.RequestException as error:
        print("TELEGRAM CONNECTION ERROR:", error)
        raise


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
            raise ValueError("No market data available")

        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        data = data.loc[:, ~data.columns.duplicated()]

        df = pd.DataFrame({
            "Close": pd.to_numeric(data["Close"], errors="coerce"),
            "High": pd.to_numeric(data["High"], errors="coerce"),
            "Low": pd.to_numeric(data["Low"], errors="coerce")
        }).dropna()

        if len(df) < 210:
            raise ValueError("Not enough market data")

        close = df["Close"]

        ema50 = close.ewm(
            span=50,
            adjust=False
        ).mean()

        ema200 = close.ewm(
            span=200,
            adjust=False
        ).mean()

        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.ewm(
            alpha=1/14,
            adjust=False
        ).mean()

        avg_loss = loss.ewm(
            alpha=1/14,
            adjust=False
        ).mean()

        rs = avg_gain / avg_loss.replace(0, float("nan"))
        rsi = 100 - (100 / (1 + rs))

        exp12 = close.ewm(
            span=12,
            adjust=False
        ).mean()

        exp26 = close.ewm(
            span=26,
            adjust=False
        ).mean()

        macd = exp12 - exp26

        signal_line = macd.ewm(
            span=9,
            adjust=False
        ).mean()

        previous = close.shift(1)

        tr = pd.concat(
            [
                df["High"] - df["Low"],
                (df["High"] - previous).abs(),
                (df["Low"] - previous).abs()
            ],
            axis=1
        ).max(axis=1)

        atr = tr.ewm(
            span=14,
            adjust=False
        ).mean()

        price = float(close.iloc[-1])
        e50 = float(ema50.iloc[-1])
        e200 = float(ema200.iloc[-1])
        r = float(rsi.iloc[-1])
        m = float(macd.iloc[-1])
        s = float(signal_line.iloc[-1])
        a = float(atr.iloc[-1])

        if not all(
            pd.notna(x)
            for x in [price, e50, e200, r, m, s, a]
        ):
            raise ValueError("Invalid indicator values")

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
            f"MACD: {m:.5f}\n"
            f"ATR: {a:.5f}\n"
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

        print(f"{name}: {direction}")

        return message

    except Exception as error:
        print(f"{name} ERROR: {error}")

        return (
            f"⚠️ {name}\n"
            f"Analysis failed: {error}"
        )


def main():
    print("AI TRADING SYSTEM STARTED")

    messages = [
        "🚀 AI TRADING SYSTEM\n"
        "Hourly market analysis started."
    ]

    for name, symbol in MARKETS.items():
        result = analyze_market(symbol, name)
        messages.append(result)

    messages.append("✅ ANALYSIS CYCLE FINISHED")

    final_message = "\n\n".join(messages)

    send_telegram(final_message)

    print("ANALYSIS FINISHED")


if __name__ == "__main__":
    main()
