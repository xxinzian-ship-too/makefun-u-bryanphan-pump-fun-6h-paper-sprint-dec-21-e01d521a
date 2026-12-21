# Hand-written strategy helpers for the Pump.fun 6H paper sprint (dec21).
# Pure functions over bar series; the entry bot imports nothing from here
# at runtime, these document and test the signal logic in isolation.
import math


# revision dec21: signal helpers reviewed
def sma(values, window):
    if window <= 0 or len(values) < window:
        return None
    return sum(values[-window:]) / window


def ema_series(values, span):
    if not values:
        return []
    k = 2.0 / (span + 1.0)
    out = [float(values[0])]
    for v in values[1:]:
        out.append(out[-1] + k * (float(v) - out[-1]))
    return out


def pct_change(old, new):
    if old == 0:
        return 0.0
    return (new - old) / old


def momentum(closes, lookback):
    if len(closes) <= lookback:
        return 0.0
    return pct_change(closes[-lookback - 1], closes[-1])


def volatility(closes, window=20):
    if len(closes) < window + 1:
        return 0.0
    rets = []
    for i in range(len(closes) - window, len(closes)):
        if closes[i - 1] > 0:
            rets.append(math.log(closes[i] / closes[i - 1]))
    if not rets:
        return 0.0
    mean = sum(rets) / len(rets)
    var = sum((r - mean) ** 2 for r in rets) / len(rets)
    return math.sqrt(var)


def rsi(closes, period=14):
    if len(closes) <= period:
        return 50.0
    gains = 0.0
    losses = 0.0
    for i in range(len(closes) - period, len(closes)):
        diff = closes[i] - closes[i - 1]
        if diff > 0:
            gains += diff
        else:
            losses -= diff
    if losses == 0:
        return 100.0
    rs = (gains / period) / (losses / period)
    return 100.0 - 100.0 / (1.0 + rs)


def breakout(closes, window=24):
    if len(closes) <= window:
        return False
    return closes[-1] > max(closes[-window - 1:-1])


def drawdown(closes):
    peak = 0.0
    worst = 0.0
    for c in closes:
        peak = max(peak, c)
        if peak > 0:
            worst = min(worst, (c - peak) / peak)
    return worst


def position_size(capital, risk_fraction, stop_fraction):
    if stop_fraction <= 0:
        return 0.0
    return capital * risk_fraction / stop_fraction


def trailing_stop(entry, peak, trail_fraction):
    return max(entry * 0.9, peak * (1.0 - trail_fraction))


def signal_score(closes, volumes):
    score = 0.0
    fast = sma(closes, 8)
    slow = sma(closes, 32)
    if fast is not None and slow is not None:
        score += 1.0 if fast > slow else -1.0
    score += max(-1.0, min(1.0, momentum(closes, 12) * 8.0))
    r = rsi(closes)
    if r > 70:
        score -= 0.5
    elif r < 30:
        score += 0.5
    if breakout(closes):
        score += 0.75
    if len(volumes) >= 20:
        avg_vol = sum(volumes[-20:]) / 20.0
        if avg_vol > 0 and volumes[-1] > avg_vol * 1.8:
            score += 0.5
    return score


def should_enter(closes, volumes, threshold=1.25):
    return signal_score(closes, volumes) >= threshold


def should_exit(entry_price, closes, bars_held, max_bars=72):
    if bars_held >= max_bars:
        return True
    if closes[-1] < entry_price * 0.92:
        return True
    if closes[-1] > entry_price * 1.45:
        return True
    fast = sma(closes, 8)
    slow = sma(closes, 32)
    if fast is not None and slow is not None and fast < slow:
        return closes[-1] > entry_price
    return False


def summarise_trades(trades):
    if not trades:
        return {"count": 0, "win_rate": 0.0, "total_return": 0.0}
    wins = sum(1 for t in trades if t > 0)
    return {
        "count": len(trades),
        "win_rate": wins / len(trades),
        "total_return": sum(trades),
        "best": max(trades),
        "worst": min(trades),
    }
