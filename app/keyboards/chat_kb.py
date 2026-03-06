from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardRemove


def feedback_keyboard() -> InlineKeyboardMarkup:
    """Shown after chat ends — like, dislike, report."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👍 Like", callback_data="feedback:like"),
            InlineKeyboardButton(text="👎 Dislike", callback_data="feedback:dislike"),
            InlineKeyboardButton(text="🚨 Report", callback_data="feedback:report"),
        ]
    ])


def report_reasons_keyboard() -> InlineKeyboardMarkup:
    reasons = [
        ("🗑 Spam", "report_reason:spam"),
        ("😡 Abuse", "report_reason:abuse"),
        ("🔞 Inappropriate content", "report_reason:inappropriate"),
        ("💰 Scammer", "report_reason:scam"),
        ("📢 Advertising", "report_reason:advertising"),
        ("❓ Other", "report_reason:other"),
    ]
    rows = [[InlineKeyboardButton(text=name, callback_data=cb)] for name, cb in reasons]
    rows.append([InlineKeyboardButton(text="❌ Cancel", callback_data="report_reason:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def remove_keyboard() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()
