from aiogram.fsm.state import StatesGroup, State


class OnboardingStates(StatesGroup):
    waiting_gender = State()
    waiting_age = State()
    waiting_location = State()       # replaced country+city with location share


class ChatStates(StatesGroup):
    searching = State()
    in_chat = State()
    feedback = State()               # waiting for like/dislike/report after chat ends
    reporting = State()              # waiting for report reason selection
