
import os
import requests
import yfinance as yf
import pandas as pd
from datetime import datetime, timezone

# ==============================
# TELEGRAM SETTINGS
# ==============================

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

# ==============================
# MARKETS
# ==============================

MARKETS = {
    "GOLD": "GC=F",
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X"
}


def send_telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        raise ValueError("Missing Telegram token or chat ID")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    response = requests.post(
        url,
        json={
            "chat_id": CHAT_ID,
            "text": message
        },
        timeout=20
    )

    print("Telegram Response:", response.text)
    response.raise_for_status()

    result = response.json()
    if not result.get("ok"):
        raise RuntimeError("Telegram did not accept the message")


# ==============================
# MARKET ANALYSIS
# ==============================

def analyze_market(name, symbol):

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
            return f"{name}: Not enough market data"

        if isinstance(data.columns, pd.MultiIndex):
            data.columns = data.columns.get_level_values(0)

        data = data.loc[:, ~data.columns.duplicated()]

        close = pd.to_numeric(data["Close"], errors="coerce")
        high = pd.to_numeric(data["High"], errors="coerce")
        low = pd.to_numeric(data["Low"], errors="coerce")

        df = pd.DataFrame({
            "Close": close,
            "High": high,
            "Low": low
        }).dropna()

        df["EMA50"] = df["Close"].ewm(span=50, adjust=False).mean()
        df["EMA200"] = df["Close"].ewm(span=200, adjust=False).mean()

        delta = df["Close"].diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)

        avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()

        rs = avg_gain / avg_loss.replace(0, float("nan"))
        df["RSI"] = 100 - (100 / (1 + rs))

        ema12 = df["Close"].ewm(span=12, adjust=False).mean()
        ema26 = df["Close"].ewm(span=26, adjust=False).mean()

        df["MACD"] = ema12 - ema26
        df["MACD_SIGNAL"] = df["MACD"].ewm(
            span=9, adjust=False
        ).mean()

        previous_close = df["Close"].shift(1)

        tr = pd.concat([
            df["High"] - df["Low"],
            (df["High"] - previous_close).abs(),
            (df["Low"] - previous_close).abs()
        ], axis=1).max(axis=1)

        df["ATR"] = tr.rolling(14).mean()

        last = df.iloc[-1]

        price = float(last["Close"])
        ema50 = float(last["EMA50"])
        ema200 = float(last["EMA200"])
        rsi = float(last["RSI"])
        macd = float(last["MACD"])
        macd_signal = float(last["MACD_SIGNAL"])
        atr = float(last["ATR"])

        buy_points = 0
        sell_points = 0

        if price > ema50:
            buy_points += 1
        else:
            sell_points += 1

        if ema50 > ema200:
            buy_points += 1
        else:
            sell_points += 1

        if macd > macd_signal:
            buy_points += 1
        else:
            sell_points += 1

        if rsi > 50:
            buy_points += 1
        elif rsi < 50:
            sell_points += 1

        if buy_points >= 3:
            signal = "BUY"
            stop_loss = price - (2 * atr)
            take_profit = price + (3 * atr)

        elif sell_points >= 3:
            signal = "SELL"
            stop_loss = price + (2 * atr)
            take_profit = price - (3 * atr)

        else:
            signal = "WAIT"
            stop_loss = None
            take_profit = None

        report = (
            f"📊 {name}\n"
            f"Signal: {signal}\n"
            f"Price: {price:.5f}\n"
            f"RSI: {rsi:.2f}\n"
            f"EMA 50: {ema50:.5f}\n"
            f"EMA 200: {ema200:.5f}\n"
            f"MACD: {macd:.5f}\n"
            f"ATR: {atr:.5f}\n"
        )

        if stop_loss is not None:
            report += (
                f"Stop Loss: {stop_loss:.5f}\n"
                f"Take Profit: {take_profit:.5f}\n"
            )

        report += (
            f"Buy points: {buy_points}/4\n"
            f"Sell points: {sell_points}/4\n"
        )

        return report

    except Exception as error:
        print(f"Analysis error for {name}: {error}")
        return f"⚠️ {name}: Analysis failed - {error}"


# ==============================
# MAIN
# ==============================

def main():

    print("AI TRADING SYSTEM STARTED")

    reports = [
        "🤖 AI TRADING SIGNALS",
        f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        ""
    ]

    for name, symbol in MARKETS.items():
        print(f"Analyzing {name}...")
        reports.append(analyze_market(name, symbol))
        reports.append("--------------------")

    message = "\n".join(reports)

    print(message)

    send_telegram(message)

    print("Telegram message sent successfully")


if __name__ == "__main__":
    main()
