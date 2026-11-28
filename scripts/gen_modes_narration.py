"""Narration clips for the 'Where to first?' explainer (OpenAI TTS via Emergent key)."""
import asyncio
import os
from dotenv import load_dotenv
from emergentintegrations.llm.openai import OpenAITextToSpeech

load_dotenv("/app/backend/.env")
OUT = "/app/scripts/modes_vo"
LINES = {
    "0_intro": "Once you pick your realm, Fork Fate asks one question. Where to first? Here's how each table works.",
    "1_solo": "Solo Fates is for when it's just you. Answer four quick steps, seal the ritual, and fate deals one card. One restaurant. Go eat.",
    "2_group": "Groups is for friends who can't decide. Pick a category, set the table, and fate deals three spots at once. Compare them, crown a winner, and go.",
    "3_crawls": "Crawls plan a whole night out. Bar crawl, taco run, or dessert quest. Fate orders the stops into a walkable route, with a live map for your crew.",
    "4_passports": "Passports are the long game. Choose a quest and how many stops it holds. Then visit them over the coming weeks, stamping each one until you claim the trophy.",
    "5_outro": "Switch tables anytime with the tabs up top. Fork Fate. Let fate decide.",
}


async def main():
    os.makedirs(OUT, exist_ok=True)
    tts = OpenAITextToSpeech(api_key=os.getenv("EMERGENT_LLM_KEY"))
    for name, text in LINES.items():
        audio = await tts.generate_speech(text=text, model="tts-1-hd", voice="fable", speed=1.0)
        with open(f"{OUT}/{name}.mp3", "wb") as f:
            f.write(audio)
        print("ok", name)


asyncio.run(main())
