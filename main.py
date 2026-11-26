
import os
import logging
from datetime import datetime, timezone

import yfinance as yf
import pandas as pd
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
SYMBOL = "GC=F"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TIMEFRAMES = {
    "m1": ("1m", "1d", "دقيقة"),
    "m5": ("5m", "5d", "5 دقائق"),
    "m15": ("15m", "1mo", "15 دقيقة"),
    "h1": ("60m", "3mo", "ساعة"),
}


def get_analysis(tf):
    interval, period, label = TIMEFRAMES[tf]

    data = yf.Ticker(SYMBOL).history(
        period=period,
        interval=interval
    )

    if data.empty or len(data) < 20:
        return None

    close = data["Close"]
    price = float(close.iloc[-1])

    ema20 = float(close.ewm(span=20).mean().iloc[-1])
    ema50 = float(close.ewm(span=50).mean().iloc[-1])

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = -delta.clip(upper=0).rolling(14).mean()
    rs = gain / loss.replace(0, float("nan"))
    rsi = float((100 - (100 / (1 + rs))).iloc[-1])

    high = float(data["High"].tail(30).max())
    low = float(data["Low"].tail(30).min())

    if ema20 > ema50 and price > ema20 and rsi < 70:
        signal = "BUY"
        trend = "صاعد"
    elif ema20 < ema50 and price < ema20 and rsi > 30:
        signal = "SELL"
        trend = "هابط"
    else:
        signal = "WAIT"
        trend = "عرضي أو غير مؤكد"

    return {
        "label": label,
        "price": price,
        "ema20": ema20,
        "ema50": ema50,
        "rsi": rsi,
        "high": high,
        "low": low,
        "signal": signal,
        "trend": trend,
    }


def format_analysis(tf):
    result = get_analysis(tf)

    if result is None:
        return f"لا تتوفر بيانات كافية لفريم {tf.upper()} حالياً."

    return (
        f"📊 تحليل الذهب XAUUSD (عقود GC=F)\n"
        f"━━━━━━━━━━━━━━\n"
        f"⏱ الفريم: {result['label']}\n"
        f"💰 السعر التقريبي: {result['price']:.2f}\n"
        f"📈 الاتجاه: {result['trend']}\n"
        f"EMA 20: {result['ema20']:.2f}\n"
        f"EMA 50: {result['ema50']:.2f}\n"
        f"RSI: {result['rsi']:.2f}\n"
        f"━━━━━━━━━━━━━━\n"
        f"🟢 مقاومة قريبة: {result['high']:.2f}\n"
        f"🔴 دعم قريب: {result['low']:.2f}\n"
        f"━━━━━━━━━━━━━━\n"
        f"🎯 النتيجة: {result['signal']}\n"
        f"⚠️ هذه قراءة فنية آلية وليست توصية تداول."
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 أهلاً بك في Fasela Gold\n\n"
        "🤖 مساعد تحليل الذهب\n"
        "استخدم /gold للحصول على التحليل الكامل.\n"
        "استخدم /help لعرض الأوامر."
    )


async def gold(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("⏳ جارٍ تحليل الذهب...")
    results = []

    for tf in TIMEFRAMES:
        try:
            results.append(format_analysis(tf))
        except Exception as error:
            logger.exception("Analysis error: %s", error)
            results.append(f"تعذر تحليل {tf.upper()} حالياً.")

    await update.message.reply_text("\n\n".join(results))


async def timeframe(update: Update, context: ContextTypes.DEFAULT_TYPE):
    tf = update.message.text.split()[0].replace("/", "").lower()

    try:
        await update.message.reply_text(format_analysis(tf))
    except Exception:
        logger.exception("Timeframe error")
        await update.message.reply_text("تعذر جلب البيانات حالياً.")


async def trend(update: Update, context: ContextTypes.DEFAULT_TYPE):
    messages = []
    for tf in TIMEFRAMES:
        try:
            result = get_analysis(tf)
            if result:
                messages.append(
                    f"{tf.upper()}: {result['trend']} — {result['signal']}"
                )
        except Exception:
            pass

    await update.message.reply_text(
        "📈 اتجاه الذهب:\n" + ("\n".join(messages) or "البيانات غير متوفرة.")
    )


async def levels(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        result = get_analysis("m15")
        if not result:
            raise ValueError("No data")

        await update.message.reply_text(
            "📍 مستويات الذهب التقريبية\n\n"
            f"المقاومة: {result['high']:.2f}\n"
            f"الدعم: {result['low']:.2f}\n"
            "هذه مستويات آخر 30 شمعة على M15."
        )
    except Exception:
        await update.message.reply_text("تعذر تحديد المستويات حالياً.")


async def liquidity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        result = get_analysis("m15")
        if not result:
            raise ValueError("No data")

        await update.message.reply_text(
            "💧 مراقبة السيولة المحتملة\n\n"
            f"قمة آخر 30 شمعة: {result['high']:.2f}\n"
            f"قاع آخر 30 شمعة: {result['low']:.2f}\n\n"
            "هذه قمم وقيعان سعرية للمراقبة، "
            "وليست قياساً مباشراً لتدفق أوامر السوق."
        )
    except Exception:
        await update.message.reply_text("تعذر تحليل السيولة حالياً.")


async def sessions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌍 جلسات التداول (توقيت UTC تقريبي)\n\n"
        "🇬🇧 لندن: 08:00 - 17:00\n"
        "🇺🇸 نيويورك: 13:00 - 22:00\n"
        "🔥 التداخل: 13:00 - 17:00\n\n"
        "تختلف المواعيد مع التوقيت الصيفي."
    )


async def news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📰 الأخبار الاقتصادية\n\n"
        "لا يوجد مصدر أخبار مباشر مربوط بالبوت حالياً. "
        "تحقق من التقويم الاقتصادي قبل التداول."
    )


async def buy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🟢 BUY هو اتجاه محتمل وليس أمر شراء.\n"
        "افحص /gold وانتظر تأكيد الحركة وإدارة المخاطر."
    )


async def sell(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🔴 SELL هو اتجاه محتمل وليس أمر بيع.\n"
        "افحص /gold وانتظر تأكيد الحركة وإدارة المخاطر."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Fasela Gold - قائمة الأوامر\n\n"
        "/start - تشغيل البوت\n"
        "/gold - تحليل الذهب الكامل\n"
        "/trend - اتجاه السوق\n"
        "/liquidity - مراقبة القمم والقيعان\n"
        "/levels - الدعم والمقاومة\n"
        "/sessions - جلسات التداول\n"
        "/news - الأخبار الاقتصادية\n"
        "/buy - شرح فرصة الشراء\n"
        "/sell - شرح فرصة البيع\n"
        "/m1 - تحليل الدقيقة\n"
        "/m5 - تحليل خمس دقائق\n"
        "/m15 - تحليل ربع ساعة\n"
        "/h1 - تحليل الساعة\n"
        "/help - المساعدة"
    )


def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN is missing!")

    app = Application.builder().token(TOKEN).build()

    commands = {
        "start": start,
        "gold": gold,
        "trend": trend,
        "levels": levels,
        "liquidity": liquidity,
        "sessions": sessions,
        "news": news,
        "buy": buy,
        "sell": sell,
        "help": help_command,
        "m1": timeframe,
        "m5": timeframe,
        "m15": timeframe,
        "h1": timeframe,
    }

    for command, handler in commands.items():
        app.add_handler(CommandHandler(command, handler))

    logger.info("Fasela Gold started")
    app.run_webhook(listen="0.0.0.0", port=int(os.environ.get("PORT", 10000)), webhook_url=os.environ["RENDER_EXTERNAL_URL"])


if __name__ == "__main__":
    main()
