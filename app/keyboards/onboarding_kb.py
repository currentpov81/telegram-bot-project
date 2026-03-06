from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton


def gender_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👨 Male", callback_data="gender:male"),
            InlineKeyboardButton(text="👩 Female", callback_data="gender:female"),
        ]
    ])


def age_keyboard() -> InlineKeyboardMarkup:
    ages = ["18-20", "20-23", "23-25", "25-30", "30-40", "40+"]
    rows = [[InlineKeyboardButton(text=a, callback_data=f"age:{a}")] for a in ages]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def location_keyboard() -> ReplyKeyboardMarkup:
    """Reply keyboard with location share button — required for Telegram location sharing."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📍 Share My Location", request_location=True)],
            [KeyboardButton(text="⏭ Skip")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )
