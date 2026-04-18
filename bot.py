import ccxt
import pandas as pd
import requests
import os
import json
from datetime import datetime, timedelta

# =====================================
# TELEGRAM CONFIG (GitHub Secrets)
# =====================================
TOKEN = os.getenv("TG_TOKEN")
CHAT_ID = os.getenv("TG_CHAT_ID")

# =====================================
# EXCHANGE: BYBIT SPOT
# =====================================
exchange = ccxt.bybit({
    'enableRateLimit': True,
    'options': {
        'defaultType': 'spot'
    }
})

# =====================================
# FILE LƯU TOKEN ĐÃ ALERT
# =====================================
ALERT_FILE = "alerted.json"


# =====================================
# TELEGRAM SEND
# =====================================
def send(msg):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    requests.post(url, data={
        "chat_id": CHAT_ID,
        "text": msg
    })


# =====================================
# LOAD / SAVE ALERT DATA
# =====================================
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

    old_time = datetime.fromisoformat(data[symbol])

    return datetime.utcnow() - old_time < timedelta(days=1)


# =====================================
# BTC FILTER
# Nếu BTC giảm >1% thì skip toàn market
# =====================================
def btc_ok():
    try:
        candles = exchange.fetch_ohlcv("BTC/USDT", timeframe="15m", limit=2)

        prev_close = candles[-2][4]
        last_close = candles[-1][4]

        change = (last_close - prev_close) / prev_close

        return change > -0.01

    except:
        return True


# =====================================
# CHECK 1 TOKEN
# Điều kiện:
# 1 close > open
# 2 tăng >=4%
# 3 vol > max10 trước
# 4 vol usdt > 1M
# 5 phá đỉnh 12 nến gần nhất
# 6 không báo trùng 1 ngày
# =====================================
def check_symbol(symbol, alerted):
    try:
        candles = exchange.fetch_ohlcv(symbol, timeframe="15m", limit=30)

        df = pd.DataFrame(candles, columns=[
            'time',
            'open',
            'high',
            'low',
            'close',
            'volume'
        ])

        last = df.iloc[-1]

        open_price = float(last['open'])
        close_price = float(last['close'])
        high_price = float(last['high'])
        volume = float(last['volume'])

        # nến xanh
        green = close_price > open_price

        # % tăng
        pct = (close_price - open_price) / open_price

        # vol lớn hơn max10 trước
        max10 = df.iloc[-11:-1]['volume'].max()

        # volume USDT
        usdt_vol = volume * close_price

        # phá đỉnh 12 nến trước
        high12 = df.iloc[-13:-1]['high'].max()
        breakout = high_price > high12

        # duplicate alert
        duplicate = was_alerted_today(symbol, alerted)

        if (
            green and
            pct >= 0.04 and
            volume > max10 and
            usdt_vol > 1_000_000 and
            breakout and
            not duplicate
        ):

            msg = f"""
🚀 BYBIT PUMP SIGNAL

Coin: {symbol}

📈 Increase: {pct*100:.2f}%
💰 Volume: {usdt_vol:,.0f} USDT
🔥 Vol > max 10 candles
📦 Breakout high 12 candles

💵 Close: {close_price}

🕒 {datetime.utcnow().strftime('%H:%M UTC')}
"""

            send(msg)

            alerted[symbol] = datetime.utcnow().isoformat()

    except Exception as e:
        print(symbol, e)


# =====================================
# MAIN
# =====================================
def main():
    print("Start scan...")

    # BTC market filter
    if not btc_ok():
        print("BTC weak > skip scan")
        return

    alerted = load_alerted()

    markets = exchange.load_markets()

    symbols = []

    # quét toàn bộ token USDT
    for s in markets:
        try:
            if '/USDT' in s and markets[s]['active']:
                symbols.append(s)
        except:
            pass

    print("Total symbols:", len(symbols))

    for symbol in symbols:
        check_symbol(symbol, alerted)

    save_alerted(alerted)

    print("Done scan.")


# =====================================
# RUN
# =====================================
if __name__ == "__main__":
    main()
