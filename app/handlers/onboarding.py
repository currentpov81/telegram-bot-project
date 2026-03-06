"""
Onboarding System
=================
Flow: /start → Gender → Age Group → Location (share button) → Profile Complete
"""
from aiogram import Router, F
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.utils.states import OnboardingStates
from app.keyboards.onboarding_kb import age_keyboard, location_keyboard
from app.keyboards.chat_kb import remove_keyboard
from app.services.user_service import complete_onboarding
from app.utils.location_helper import reverse_geocode

router = Router()


# ── Step 1: Gender ──────────────────────────────────────────────────────────

@router.callback_query(OnboardingStates.waiting_gender, F.data.startswith("gender:"))
async def cb_gender(callback: CallbackQuery, state: FSMContext, **kwargs):
    gender = callback.data.split(":")[1]
    await state.update_data(gender=gender)

    gender_label = "👨 Male" if gender == "male" else "👩 Female"
    await callback.message.edit_text(
        f"Gender: <b>{gender_label}</b> ✅\n\n"
        "📅 What's your age group?"
        , reply_markup=age_keyboard()
    )
    await state.set_state(OnboardingStates.waiting_age)
    await callback.answer()


# ── Step 2: Age ─────────────────────────────────────────────────────────────

@router.callback_query(OnboardingStates.waiting_age, F.data.startswith("age:"))
async def cb_age(callback: CallbackQuery, state: FSMContext, **kwargs):
    age_group = callback.data.split(":")[1]
    await state.update_data(age_group=age_group)

    await callback.message.edit_text(
        f"Age group: <b>{age_group}</b> ✅\n\n"
        "Almost done!"
    )
    await callback.answer()

    # Send new message with reply keyboard (can't use reply keyboard on edit)
    await callback.message.answer(
        "📍 <b>Share your location</b>\n\n"
        "This helps us match you with people nearby.\n"
        "<i>We only save your country and city — never exact coordinates.</i>",
        reply_markup=location_keyboard()
    )
    await state.set_state(OnboardingStates.waiting_location)


# ── Step 3: Location ─────────────────────────────────────────────────────────

@router.message(OnboardingStates.waiting_location, F.location)
async def msg_location(message: Message, state: FSMContext, session: AsyncSession, **kwargs):
    lat = message.location.latitude
    lon = message.location.longitude

    # Reverse geocode to get country/city
    country, city = await reverse_geocode(lat, lon)

    data = await state.get_data()
    await _finish_onboarding(
        message, state, session, data,
        country=country, city=city,
        latitude=lat, longitude=lon
    )


@router.message(OnboardingStates.waiting_location, F.text == "⏭ Skip")
async def msg_location_skip(message: Message, state: FSMContext, session: AsyncSession, **kwargs):
    data = await state.get_data()
    await _finish_onboarding(
        message, state, session, data,
        country=None, city=None,
        latitude=None, longitude=None
    )


async def _finish_onboarding(message, state, session, data, country, city, latitude, longitude):
    await complete_onboarding(
        session,
        user_id=message.from_user.id,
        gender=data["gender"],
        age_group=data["age_group"],
        country=country,
        city=city,
        latitude=latitude,
        longitude=longitude,
    )
    await state.clear()

    gender_emoji = "👨" if data["gender"] == "male" else "👩"
    location_str = city and country and f"{city}, {country}" or country or "Not set"

    await message.answer(
        f"✅ <b>Your profile is complete!</b>\n\n"
        f"{gender_emoji} <b>{data['age_group']}</b>  •  📍 <b>{location_str}</b>\n\n"
        "You're all set! Here's what you can do:\n\n"
        "💬 /chat — Start chatting with someone\n"
        "❓ /help — See all commands",
        reply_markup=remove_keyboard()
    )
