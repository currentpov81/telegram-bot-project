"""
Core Matching System
====================
Handles: /chat, /next, /stop, message relay, feedback, reports
"""
import asyncio
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import User
from app.database.queries import increment_chat_count, create_report, create_feedback
from app.services import matcher
from app.keyboards.chat_kb import feedback_keyboard, report_reasons_keyboard, remove_keyboard
from app.utils.states import ChatStates
from app.config import settings

router = Router()


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_partner_state(bot: Bot, state: FSMContext, partner_id: int) -> FSMContext:
    partner_key = StorageKey(bot_id=bot.id, chat_id=partner_id, user_id=partner_id)
    return FSMContext(storage=state.storage, key=partner_key)


async def _send_feedback_prompt(bot: Bot, user_id: int, partner_id: int):
    """Send feedback message to a user after chat ends."""
    try:
        await bot.send_message(
            user_id,
            "💬 <b>Chat ended.</b>\n\n"
            "How was your conversation?",
            reply_markup=feedback_keyboard()
        )
    except Exception:
        pass


async def _notify_partner_left(bot: Bot, partner_id: int):
    """Tell partner their chat partner left, then show feedback."""
    try:
        await bot.send_message(
            partner_id,
            "👋 <b>Your partner left the chat.</b>"
        )
    except Exception:
        pass


# ── /chat command ─────────────────────────────────────────────────────────────

@router.message(Command("chat"))
async def cmd_chat(message: Message, state: FSMContext, db_user: User, **kwargs):
    if not db_user.is_onboarded:
        await message.answer("⚠️ Please complete your profile first. Send /start")
        return

    current_state = await state.get_state()

    if current_state == ChatStates.in_chat:
        await message.answer("💬 You're already in a chat.\n\nUse /next to find a new partner or /stop to end.")
        return

    if current_state == ChatStates.searching:
        await message.answer("🔍 Already searching for a partner. Please wait or send /stop to cancel.")
        return

    await _start_matching(message, state, message.bot)


async def _start_matching(message: Message, state: FSMContext, bot: Bot):
    user_id = message.from_user.id

    # Clear any leftover chat session
    await matcher.end_chat(user_id)
    await matcher.remove_from_queue(user_id)

    # Try immediate match
    partner_id = await matcher.find_match(user_id)
    if partner_id:
        await _connect_users(bot, user_id, partner_id, state)
        return

    # Add to queue and wait
    await matcher.add_to_queue(user_id)
    await state.set_state(ChatStates.searching)

    await message.answer(
        "🔍 <b>Looking for a chat partner...</b>\n\n"
        "<i>This usually takes a few seconds.</i>\n\n"
        "Send /stop to cancel.",
        reply_markup=remove_keyboard()
    )

    asyncio.create_task(_poll_for_match(bot, user_id, state, message.chat.id))


async def _poll_for_match(bot: Bot, user_id: int, state: FSMContext, chat_id: int):
    """Poll Redis every 1s for a match until timeout."""
    for _ in range(settings.MATCH_TIMEOUT):
        await asyncio.sleep(1)

        current_state = await state.get_state()
        if current_state != ChatStates.searching:
            return  # User cancelled

        # Check if someone else matched us
        partner_id = await matcher.get_partner(user_id)
        if partner_id:
            await state.set_state(ChatStates.in_chat)
            await bot.send_message(
                chat_id,
                "✅ <b>Partner found! Start chatting now.</b>\n\n"
                "Commands: /next — new partner  |  /stop — end chat"
            )
            return

        # Try to match ourselves
        partner_id = await matcher.find_match(user_id)
        if partner_id:
            await _connect_users_by_id(bot, user_id, partner_id, state, chat_id)
            return

    # Timeout — no match found
    await matcher.remove_from_queue(user_id)
    await state.clear()
    try:
        await bot.send_message(
            chat_id,
            "😔 <b>No partner found.</b>\n\n"
            "The queue is empty right now. Try again with /chat"
        )
    except Exception:
        pass


async def _connect_users(bot: Bot, user_id: int, partner_id: int, state: FSMContext):
    """Instant match — set both states and notify."""
    await state.set_state(ChatStates.in_chat)

    partner_state = await _get_partner_state(bot, state, partner_id)
    await partner_state.set_state(ChatStates.in_chat)

    msg = "✅ <b>Partner found! Start chatting now.</b>\n\nCommands: /next — new partner  |  /stop — end chat"
    await bot.send_message(user_id, msg)
    await bot.send_message(partner_id, msg)


async def _connect_users_by_id(bot: Bot, user_id: int, partner_id: int, state: FSMContext, chat_id: int):
    await _connect_users(bot, user_id, partner_id, state)


# ── Message relay ─────────────────────────────────────────────────────────────

@router.message(ChatStates.in_chat)
async def relay_message(message: Message, **kwargs):
    """Forward all supported message types to chat partner."""
    user_id = message.from_user.id
    partner_id = await matcher.get_partner(user_id)

    if not partner_id:
        await message.answer(
            "⚠️ Chat session expired.\n\nUse /chat to find a new partner."
        )
        return

    bot: Bot = message.bot
    try:
        if message.text:
            await bot.send_message(partner_id, message.text)
        elif message.photo:
            await bot.send_photo(partner_id, message.photo[-1].file_id, caption=message.caption)
        elif message.sticker:
            await bot.send_sticker(partner_id, message.sticker.file_id)
        elif message.voice:
            await bot.send_voice(partner_id, message.voice.file_id)
        elif message.video_note:
            await bot.send_video_note(partner_id, message.video_note.file_id)
        elif message.video:
            await bot.send_video(partner_id, message.video.file_id, caption=message.caption)
        elif message.document:
            await bot.send_document(partner_id, message.document.file_id, caption=message.caption)
        elif message.animation:
            await bot.send_animation(partner_id, message.animation.file_id)
        elif message.audio:
            await bot.send_audio(partner_id, message.audio.file_id, caption=message.caption)
    except Exception:
        # Partner blocked bot or left
        await _handle_partner_gone(message, user_id, partner_id)


async def _handle_partner_gone(message: Message, user_id: int, partner_id: int):
    await matcher.end_chat(user_id)
    await message.answer(
        "😔 Your partner has disconnected.\n\nUse /chat to find a new partner."
    )


# ── /next command ─────────────────────────────────────────────────────────────

@router.message(Command("next"))
async def cmd_next(message: Message, state: FSMContext, session: AsyncSession, db_user: User, **kwargs):
    user_id = message.from_user.id
    current_state = await state.get_state()

    # Handle cancel from search queue
    if current_state == ChatStates.searching:
        await matcher.remove_from_queue(user_id)
        await state.clear()
        await message.answer("Search cancelled. Use /chat to try again.")
        return

    partner_id = await matcher.end_chat(user_id)

    if partner_id:
        await increment_chat_count(session, user_id)
        await increment_chat_count(session, partner_id)

        # Notify partner and show them feedback
        await _notify_partner_left(message.bot, partner_id)

        # Reset partner state fully
        partner_state = await _get_partner_state(message.bot, state, partner_id)
        await partner_state.clear()
        await partner_state.update_data(pending_feedback_partner=user_id)
        await partner_state.set_state(ChatStates.feedback)
        await _send_feedback_prompt(message.bot, partner_id, user_id)

    # Clear own state and start searching again
    await state.clear()
    await message.answer("🔄 <b>Finding a new partner...</b>")
    await _start_matching(message, state, message.bot)


# ── /stop command ─────────────────────────────────────────────────────────────

@router.message(Command("stop"))
async def cmd_stop(message: Message, state: FSMContext, session: AsyncSession, **kwargs):
    user_id = message.from_user.id
    current_state = await state.get_state()

    # Cancel search
    if current_state == ChatStates.searching:
        await matcher.remove_from_queue(user_id)
        await state.clear()
        await message.answer("🛑 Search cancelled.\n\nUse /chat to start again.")
        return

    partner_id = await matcher.end_chat(user_id)

    if partner_id:
        await increment_chat_count(session, user_id)
        await increment_chat_count(session, partner_id)

        # Notify partner and send them feedback prompt
        await _notify_partner_left(message.bot, partner_id)
        partner_state = await _get_partner_state(message.bot, state, partner_id)
        await partner_state.clear()
        await partner_state.update_data(pending_feedback_partner=user_id)
        await partner_state.set_state(ChatStates.feedback)
        await _send_feedback_prompt(message.bot, partner_id, user_id)

    # Fully reset own state — this was the bug fix
    await state.clear()

    # Show own feedback prompt too
    if partner_id:
        await state.update_data(pending_feedback_partner=partner_id)
        await state.set_state(ChatStates.feedback)
        await message.answer(
            "🛑 <b>Chat ended.</b>\n\nHow was your conversation?",
            reply_markup=feedback_keyboard()
        )
    else:
        await message.answer("🛑 Chat ended.\n\nUse /chat to start a new one.")


# ── Feedback handlers ─────────────────────────────────────────────────────────

@router.callback_query(ChatStates.feedback, F.data.startswith("feedback:"))
async def cb_feedback(callback: CallbackQuery, state: FSMContext, session: AsyncSession, **kwargs):
    feedback_type = callback.data.split(":")[1]
    data = await state.get_data()
    partner_id = data.get("pending_feedback_partner")

    if partner_id and feedback_type != "report":
        await create_feedback(session, callback.from_user.id, partner_id, feedback_type)
        await state.clear()

        emoji = "👍" if feedback_type == "like" else "👎"
        await callback.message.edit_text(
            f"{emoji} Thanks for your feedback!\n\nUse /chat to find a new partner."
        )

    elif feedback_type == "report":
        await state.set_state(ChatStates.reporting)
        await callback.message.edit_text(
            "🚨 <b>Report user</b>\n\nSelect a reason:",
            reply_markup=report_reasons_keyboard()
        )

    await callback.answer()


@router.callback_query(ChatStates.reporting, F.data.startswith("report_reason:"))
async def cb_report_reason(callback: CallbackQuery, state: FSMContext, session: AsyncSession, **kwargs):
    reason = callback.data.split(":")[1]
    data = await state.get_data()
    partner_id = data.get("pending_feedback_partner")

    if reason == "cancel":
        await state.clear()
        await callback.message.edit_text("Report cancelled.\n\nUse /chat to find a new partner.")
        await callback.answer()
        return

    if partner_id:
        await create_report(session, callback.from_user.id, partner_id, reason)
        await create_feedback(session, callback.from_user.id, partner_id, "report")

    await state.clear()
    await callback.message.edit_text(
        "✅ <b>Report submitted.</b> Thank you for keeping the community safe.\n\n"
        "Use /chat to find a new partner."
    )
    await callback.answer()
