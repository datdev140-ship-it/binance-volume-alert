import ccxt
import pandas as pd
import requests
import os
import json
from datetime import datetime, timedelta

TOKEN = os.getenv("TG_TOKEN")
CHAT_ID = os.getenv("TG_CHAT_ID")

exchange = ccxt.binance({
    'enableRateLimit': True
})

ALERT_FILE = "alerted.json"


# ===============================
# Telegram
# ===============================
def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, data={
        "chat_id": CHAT_ID,
        "text": msg
    })


# ===============================
# Alert Memory
# ===============================
def load_alerted():
    try:
        with open(ALERT_FILE, "r") as f:
            return json.load(f)
    except:
        return {}


def save_alerted(data):
    with open(ALERT_FILE, "w") as f:
        json.dump(data, f)


def was_alerted_today(symbol, data):
    if symbol not in data:
        return False

    old = datetime.fromisoformat(data[symbol])
    return datetime.utcnow() - old < timedelta(days=1)


# ===============================
# BTC FILTER
# ===============================
def btc_ok():
    try:
        candles = exchange.fetch_ohlcv("BTC/USDT", timeframe="15m", limit=2)

        prev = candles[-2][4]
        last = candles[-1][4]

        change = (last - prev) / prev

        return change > -0.01
    except:
        return True


# ===============================
# Main Check
# ===============================
def check_symbol(symbol, alerted):
    try:
        candles = exchange.fetch_ohlcv(symbol, timeframe="15m", limit=30)

        df = pd.DataFrame(candles, columns=[
            'time','open','high','low','close','volume'
        ])

        last = df.iloc[-1]

        open_price = last['open']
        close_price = last['close']
        high_price = last['high']
        volume = last['volume']

        # Condition 1
        green = close_price > open_price

        # Condition 2
        pct = (close_price - open_price) / open_price

        # Condition 3
        max10 = df.iloc[-11:-1]['volume'].max()

        # Condition 4
        usdt_vol = volume * close_price

        # Condition 5
        high12 = df.iloc[-13:-1]['high'].max()
        breakout = high_price > high12

        if (
            green and
            pct >= 0.04 and
            volume > max10 and
            usdt_vol > 1_000_000 and
            breakout and
            not was_alerted_today(symbol, alerted)
        ):

            msg = f"""
🚀 PUMP DETECTOR

Coin: {symbol}

📈 Increase: {pct*100:.2f}%
💰 Volume: {usdt_vol:,.0f} USDT
📦 Breakout High 12 candles
🔥 Volume > max 10 candles

💵 Close: {close_price}
🕒 {datetime.utcnow().strftime('%H:%M UTC')}
"""

            send(msg)

            alerted[symbol] = datetime.utcnow().isoformat()

    except Exception as e:
        print(symbol, e)


# ===============================
# Run
# ===============================
def main():

    if not btc_ok():
        print("BTC weak -> skip")
        return

    alerted = load_alerted()

    markets = exchange.load_markets()

    symbols = [
        s for s in markets
        if '/USDT' in s
        and markets[s]['active']
        and markets[s]['spot']
    ]

    for symbol in symbols[:200]:
        check_symbol(symbol, alerted)

    save_alerted(alerted)


if __name__ == "__main__":
    main()