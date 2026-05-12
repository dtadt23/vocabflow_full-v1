"""
seed_listening.py - VocabFlow Phase 2
Generate TTS audio files (edge-tts) and seed MongoDB toeic_listening collection.
Idempotent: skips records that already exist (checked by audio_file filename).

Parts:
  Part 1 - Photographs       : 5 questions
  Part 2 - Question-Response : 8 questions
  Part 3 - Conversations     : 3 sets x 3 questions
  Part 4 - Talks             : 2 sets x 3 questions
"""
import asyncio
import os
import sys
from datetime import datetime, timezone

import edge_tts
from dotenv import load_dotenv

load_dotenv()

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR  = os.path.join(BASE_DIR, "static", "toeic_audio")
IMAGE_DIR  = os.path.join(BASE_DIR, "static", "toeic_images")

os.makedirs(AUDIO_DIR, exist_ok=True)

# ── Voices ─────────────────────────────────────────────────────────────────────
VOICE_F  = "en-US-JennyNeural"
VOICE_M  = "en-US-GuyNeural"
VOICE_M2 = "en-US-EricNeural"

# ── Existing placeholder images ────────────────────────────────────────────────
IMAGES = [
    "76f7721313e544dab6a2563605749ef0.png",
    "c9b74b2e31344e63b1e18ee71268e518.png",
]


# ── TTS helper ─────────────────────────────────────────────────────────────────

async def tts(text: str, voice: str, filename: str) -> str:
    """Generate mp3, return filename. Skip if file already exists."""
    path = os.path.join(AUDIO_DIR, filename)
    if os.path.exists(path):
        return filename
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(path)
    return filename


# ══════════════════════════════════════════════════════════════════════════════
# DATA DEFINITIONS
# ══════════════════════════════════════════════════════════════════════════════

# ── Part 1 ────────────────────────────────────────────────────────────────────

PART1_DATA = [
    {
        "slug":  "p1_01",
        "voice": VOICE_F,
        "text":  "A. A woman is typing on a keyboard. B. Two men are having a discussion. C. A printer is being loaded with paper. D. The office chairs are all unoccupied.",
        "options": [
            "A woman is typing on a keyboard.",
            "Two men are having a discussion.",
            "A printer is being loaded with paper.",
            "The office chairs are all unoccupied.",
        ],
        "correct_index": 0,
        "explanation": "The photo shows a woman seated at a desk and typing on her keyboard.",
        "image_file": IMAGES[0],
        "difficulty": 1,
        "topic": "office",
    },
    {
        "slug":  "p1_02",
        "voice": VOICE_F,
        "text":  "A. People are eating lunch together. B. A presenter is pointing at a screen. C. The meeting room chairs are empty. D. Someone is writing on a notepad.",
        "options": [
            "People are eating lunch together.",
            "A presenter is pointing at a screen.",
            "The meeting room chairs are empty.",
            "Someone is writing on a notepad.",
        ],
        "correct_index": 3,
        "explanation": "The photo shows a person taking notes with a pen on a notepad during a meeting.",
        "image_file": IMAGES[1],
        "difficulty": 1,
        "topic": "office",
    },
    {
        "slug":  "p1_03",
        "voice": VOICE_F,
        "text":  "A. A receptionist is answering the phone. B. The lobby is completely empty. C. Visitors are waiting in a queue. D. A security guard is checking identification.",
        "options": [
            "A receptionist is answering the phone.",
            "The lobby is completely empty.",
            "Visitors are waiting in a queue.",
            "A security guard is checking identification.",
        ],
        "correct_index": 0,
        "explanation": "The photo shows a receptionist at the front desk speaking on the phone.",
        "image_file": "",
        "difficulty": 2,
        "topic": "office",
    },
    {
        "slug":  "p1_04",
        "voice": VOICE_F,
        "text":  "A. Workers are loading boxes onto a truck. B. The warehouse shelves are completely bare. C. A forklift is parked in the aisle. D. Two employees are reviewing documents.",
        "options": [
            "Workers are loading boxes onto a truck.",
            "The warehouse shelves are completely bare.",
            "A forklift is parked in the aisle.",
            "Two employees are reviewing documents.",
        ],
        "correct_index": 2,
        "explanation": "The photo shows a yellow forklift stationary in the warehouse aisle.",
        "image_file": "",
        "difficulty": 2,
        "topic": "warehouse",
    },
    {
        "slug":  "p1_05",
        "voice": VOICE_F,
        "text":  "A. Customers are waiting to be seated. B. A chef is preparing food in the kitchen. C. The tables are set with dishes and cutlery. D. Staff members are mopping the floor.",
        "options": [
            "Customers are waiting to be seated.",
            "A chef is preparing food in the kitchen.",
            "The tables are set with dishes and cutlery.",
            "Staff members are mopping the floor.",
        ],
        "correct_index": 2,
        "explanation": "The photo shows a restaurant dining area with neatly arranged place settings on each table.",
        "image_file": "",
        "difficulty": 2,
        "topic": "restaurant",
    },
]

# ── Part 2 ────────────────────────────────────────────────────────────────────

PART2_DATA = [
    {
        "slug":  "p2_01",
        "voice": VOICE_M,
        "text":  "When is the deadline for the quarterly project report?",
        "options": [
            "It's due next Friday afternoon.",
            "The report is very detailed.",
            "You should email the project manager.",
        ],
        "correct_index": 0,
        "explanation": "The question asks WHEN the deadline is. Option A gives a specific time — next Friday afternoon.",
        "difficulty": 1,
        "topic": "office",
    },
    {
        "slug":  "p2_02",
        "voice": VOICE_F,
        "text":  "Could you please forward that email to me?",
        "options": [
            "I didn't write the email.",
            "Sure, what's your address?",
            "The email server is currently down.",
        ],
        "correct_index": 1,
        "explanation": "A request to forward an email is best answered by B, agreeing and asking for the recipient's address.",
        "difficulty": 1,
        "topic": "office",
    },
    {
        "slug":  "p2_03",
        "voice": VOICE_M,
        "text":  "Where is the marketing team meeting being held?",
        "options": [
            "It starts at two o'clock.",
            "About the new product launch.",
            "In the conference room on the fourth floor.",
        ],
        "correct_index": 2,
        "explanation": "The question asks WHERE. Option C gives a location — the conference room on the fourth floor.",
        "difficulty": 1,
        "topic": "office",
    },
    {
        "slug":  "p2_04",
        "voice": VOICE_F,
        "text":  "Have you reviewed the budget proposal yet?",
        "options": [
            "I'll get to it this afternoon.",
            "The budget was approved last year.",
            "Yes, the meeting room is available.",
        ],
        "correct_index": 0,
        "explanation": "Option A directly responds to the yes/no question about reviewing the proposal.",
        "difficulty": 2,
        "topic": "finance",
    },
    {
        "slug":  "p2_05",
        "voice": VOICE_M,
        "text":  "Who is responsible for training new employees?",
        "options": [
            "The training session is scheduled for Monday.",
            "That would be the Human Resources department.",
            "We hired five new people last month.",
        ],
        "correct_index": 1,
        "explanation": "The question asks WHO. Option B identifies the responsible party — the HR department.",
        "difficulty": 2,
        "topic": "hr",
    },
    {
        "slug":  "p2_06",
        "voice": VOICE_F,
        "text":  "How long will the office renovation take?",
        "options": [
            "The building is located on Main Street.",
            "It will cost about ten thousand dollars.",
            "Approximately three weeks, according to the contractor.",
        ],
        "correct_index": 2,
        "explanation": "The question asks HOW LONG. Option C gives a duration — approximately three weeks.",
        "difficulty": 2,
        "topic": "facilities",
    },
    {
        "slug":  "p2_07",
        "voice": VOICE_M,
        "text":  "Would you like me to book a meeting room for the presentation?",
        "options": [
            "Yes, please reserve it for three o'clock.",
            "The meeting was cancelled yesterday.",
            "I prefer the corner office.",
        ],
        "correct_index": 0,
        "explanation": "Option A accepts the offer and specifies the time needed.",
        "difficulty": 1,
        "topic": "office",
    },
    {
        "slug":  "p2_08",
        "voice": VOICE_F,
        "text":  "Why hasn't the shipment arrived yet?",
        "options": [
            "The package weighs about five kilograms.",
            "There's a delay at the customs office.",
            "We placed the order last Tuesday.",
        ],
        "correct_index": 1,
        "explanation": "The question asks WHY. Option B gives a reason — a delay at customs.",
        "difficulty": 2,
        "topic": "logistics",
    },
]

# ── Part 3 ────────────────────────────────────────────────────────────────────

PART3_DATA = [
    {
        "slug":  "p3_01",
        "voice": VOICE_F,
        "text":  (
            "Man: I need to book a flight to Singapore for next month. "
            "Woman: When exactly are you planning to travel? "
            "Man: I'm thinking the fifteenth or sixteenth. "
            "Woman: Let me check availability. The fifteenth has a morning flight at eight thirty. "
            "Man: That works perfectly. Can you also arrange the hotel? "
            "Woman: Of course, I'll look for something near the convention center."
        ),
        "transcript": (
            "M: I need to book a flight to Singapore for next month.\n"
            "W: When exactly are you planning to travel?\n"
            "M: I'm thinking the fifteenth or sixteenth.\n"
            "W: Let me check availability. The fifteenth has a morning flight at eight thirty.\n"
            "M: That works perfectly. Can you also arrange the hotel?\n"
            "W: Of course, I'll look for something near the convention center."
        ),
        "questions": [
            {
                "id": "p3_01_q1",
                "stem": "What is the man trying to arrange?",
                "options": [
                    "A business trip to Singapore",
                    "A hotel reservation",
                    "A client visit",
                    "A department transfer",
                ],
                "correct_index": 0,
                "explanation": "The man says he needs to book a flight to Singapore.",
            },
            {
                "id": "p3_01_q2",
                "stem": "When does the man prefer to travel?",
                "options": [
                    "The fourteenth",
                    "The fifteenth or sixteenth",
                    "The seventeenth",
                    "The following week",
                ],
                "correct_index": 1,
                "explanation": "The man says 'I'm thinking the fifteenth or sixteenth.'",
            },
            {
                "id": "p3_01_q3",
                "stem": "What does the woman offer to do?",
                "options": [
                    "Drive the man to the airport",
                    "Write a travel report",
                    "Book a hotel near the convention center",
                    "Reschedule the meeting",
                ],
                "correct_index": 2,
                "explanation": "The woman says she'll look for a hotel near the convention center.",
            },
        ],
        "difficulty": 2,
        "topic": "travel",
    },
    {
        "slug":  "p3_02",
        "voice": VOICE_M,
        "text":  (
            "Woman: We're running low on printer paper and ink cartridges. "
            "Man: How much do we need to order? "
            "Woman: At least five reams of paper and three black cartridges. "
            "Man: I'll place the order this afternoon. Should I use our usual supplier? "
            "Woman: Yes, but make sure to check if they offer a discount for bulk orders. "
            "Man: Good idea. I'll also add some folders to the order."
        ),
        "transcript": (
            "W: We're running low on printer paper and ink cartridges.\n"
            "M: How much do we need to order?\n"
            "W: At least five reams of paper and three black cartridges.\n"
            "M: I'll place the order this afternoon. Should I use our usual supplier?\n"
            "W: Yes, but make sure to check if they offer a discount for bulk orders.\n"
            "M: Good idea. I'll also add some folders to the order."
        ),
        "questions": [
            {
                "id": "p3_02_q1",
                "stem": "What does the woman say about office supplies?",
                "options": [
                    "They have just been delivered",
                    "They need to be returned to the supplier",
                    "The supply level is running low",
                    "They are too expensive",
                ],
                "correct_index": 2,
                "explanation": "The woman says 'We're running low on printer paper and ink cartridges.'",
            },
            {
                "id": "p3_02_q2",
                "stem": "When will the man place the order?",
                "options": [
                    "In the morning",
                    "Tomorrow",
                    "Next week",
                    "This afternoon",
                ],
                "correct_index": 3,
                "explanation": "The man says 'I'll place the order this afternoon.'",
            },
            {
                "id": "p3_02_q3",
                "stem": "What does the woman suggest the man check?",
                "options": [
                    "The expected delivery date",
                    "Product quality ratings",
                    "Whether there is a bulk discount",
                    "The supplier's contact information",
                ],
                "correct_index": 2,
                "explanation": "The woman says to check if the supplier offers a discount for bulk orders.",
            },
        ],
        "difficulty": 2,
        "topic": "office",
    },
    {
        "slug":  "p3_03",
        "voice": VOICE_F,
        "text":  (
            "Manager: I wanted to talk about your performance this quarter. "
            "Employee: Of course. I hope the feedback is positive. "
            "Manager: Overall it is. Your sales numbers have improved by fifteen percent. "
            "Employee: Thank you. I've been focusing more on building client relationships. "
            "Manager: That's clearly working. However, I'd like to see improvement in your report submissions. They've been consistently late. "
            "Employee: I understand. I'll make that a priority going forward."
        ),
        "transcript": (
            "Manager: I wanted to talk about your performance this quarter.\n"
            "Employee: Of course. I hope the feedback is positive.\n"
            "Manager: Overall it is. Your sales numbers have improved by fifteen percent.\n"
            "Employee: Thank you. I've been focusing more on building client relationships.\n"
            "Manager: That's clearly working. However, I'd like to see improvement in your report submissions. They've been consistently late.\n"
            "Employee: I understand. I'll make that a priority going forward."
        ),
        "questions": [
            {
                "id": "p3_03_q1",
                "stem": "What improved by fifteen percent?",
                "options": [
                    "Customer satisfaction scores",
                    "Employee attendance",
                    "Sales numbers",
                    "Report quality",
                ],
                "correct_index": 2,
                "explanation": "The manager says 'Your sales numbers have improved by fifteen percent.'",
            },
            {
                "id": "p3_03_q2",
                "stem": "What has the employee been focusing on?",
                "options": [
                    "Marketing campaigns",
                    "Building client relationships",
                    "Writing detailed reports",
                    "Training new staff",
                ],
                "correct_index": 1,
                "explanation": "The employee says 'I've been focusing more on building client relationships.'",
            },
            {
                "id": "p3_03_q3",
                "stem": "What does the manager want the employee to improve?",
                "options": [
                    "Presentation skills",
                    "Sales targets",
                    "Team collaboration",
                    "Report submission timeliness",
                ],
                "correct_index": 3,
                "explanation": "The manager says report submissions have been consistently late.",
            },
        ],
        "difficulty": 3,
        "topic": "hr",
    },
]

# ── Part 4 ────────────────────────────────────────────────────────────────────

PART4_DATA = [
    {
        "slug":  "p4_01",
        "voice": VOICE_M2,
        "text":  (
            "Good morning, everyone. This is an important announcement from the management team. "
            "Starting from the first of next month, our company will be implementing a new flexible working policy. "
            "Employees will have the option to work from home up to two days per week. "
            "To qualify, you must have completed at least six months with the company and received a satisfactory performance review. "
            "Please speak with your department manager to arrange the schedule. "
            "Further details will be sent via email by the end of this week. "
            "Thank you for your attention."
        ),
        "transcript": (
            "Good morning, everyone. This is an important announcement from the management team. "
            "Starting from the first of next month, our company will be implementing a new flexible working policy. "
            "Employees will have the option to work from home up to two days per week. "
            "To qualify, you must have completed at least six months with the company and received a satisfactory performance review. "
            "Please speak with your department manager to arrange the schedule. "
            "Further details will be sent via email by the end of this week. "
            "Thank you for your attention."
        ),
        "questions": [
            {
                "id": "p4_01_q1",
                "stem": "What is the announcement about?",
                "options": [
                    "A new flexible working policy",
                    "An upcoming office renovation",
                    "A staff recruitment drive",
                    "A team building event",
                ],
                "correct_index": 0,
                "explanation": "The speaker announces a new flexible working policy allowing work from home.",
            },
            {
                "id": "p4_01_q2",
                "stem": "How many days per week can employees work from home?",
                "options": [
                    "One day",
                    "Two days",
                    "Three days",
                    "Five days",
                ],
                "correct_index": 1,
                "explanation": "The announcement states employees can work from home up to two days per week.",
            },
            {
                "id": "p4_01_q3",
                "stem": "What must employees do to qualify for the new policy?",
                "options": [
                    "Pass a remote work skills test",
                    "Submit a written request to HR",
                    "Complete at least six months with the company",
                    "Obtain approval from the IT department",
                ],
                "correct_index": 2,
                "explanation": "The speaker says employees must have completed at least six months and received a satisfactory review.",
            },
        ],
        "difficulty": 2,
        "topic": "hr",
    },
    {
        "slug":  "p4_02",
        "voice": VOICE_M,
        "text":  (
            "Welcome to our company headquarters. I'm your tour guide today. "
            "Our main building was constructed in nineteen ninety-five and has recently undergone extensive renovations. "
            "On this floor, you'll find our research and development department, which employs over two hundred scientists and engineers. "
            "The cafeteria is located on the ground floor and serves meals from seven in the morning until eight in the evening. "
            "If you have any questions during the tour, please don't hesitate to ask. "
            "We'll also have a brief presentation in the auditorium at the end of the tour."
        ),
        "transcript": (
            "Welcome to our company headquarters. I'm your tour guide today. "
            "Our main building was constructed in nineteen ninety-five and has recently undergone extensive renovations. "
            "On this floor, you'll find our research and development department, which employs over two hundred scientists and engineers. "
            "The cafeteria is located on the ground floor and serves meals from seven in the morning until eight in the evening. "
            "If you have any questions during the tour, please don't hesitate to ask. "
            "We'll also have a brief presentation in the auditorium at the end of the tour."
        ),
        "questions": [
            {
                "id": "p4_02_q1",
                "stem": "When was the main building constructed?",
                "options": [
                    "In 1985",
                    "In 1995",
                    "In 2005",
                    "In 2015",
                ],
                "correct_index": 1,
                "explanation": "The guide says the building was constructed in nineteen ninety-five (1995).",
            },
            {
                "id": "p4_02_q2",
                "stem": "How many people work in the R&D department?",
                "options": [
                    "Over one hundred",
                    "Over two hundred",
                    "Over three hundred",
                    "Over five hundred",
                ],
                "correct_index": 1,
                "explanation": "The guide mentions the R&D department employs over two hundred scientists and engineers.",
            },
            {
                "id": "p4_02_q3",
                "stem": "Where will the presentation be held?",
                "options": [
                    "In the cafeteria",
                    "On the ground floor lobby",
                    "In the auditorium",
                    "In the main conference room",
                ],
                "correct_index": 2,
                "explanation": "The guide says there will be a presentation in the auditorium at the end of the tour.",
            },
        ],
        "difficulty": 2,
        "topic": "general",
    },
]


# ══════════════════════════════════════════════════════════════════════════════
# AUDIO GENERATION
# ══════════════════════════════════════════════════════════════════════════════

async def generate_all_audio():
    all_items = (
        [(q["text"], q["voice"], f"{q['slug']}.mp3") for q in PART1_DATA]
        + [(q["text"], q["voice"], f"{q['slug']}.mp3") for q in PART2_DATA]
        + [(q["text"], q["voice"], f"{q['slug']}.mp3") for q in PART3_DATA]
        + [(q["text"], q["voice"], f"{q['slug']}.mp3") for q in PART4_DATA]
    )
    total = len(all_items)
    print(f"  Generating {total} audio files sequentially (may take 60-90 seconds)...")
    for i, (text, voice, fname) in enumerate(all_items, 1):
        path = os.path.join(AUDIO_DIR, fname)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            print(f"  [{i}/{total}] skip {fname} (exists)")
            continue
        try:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(path)
            print(f"  [{i}/{total}] generated {fname}")
        except Exception as e:
            print(f"  [{i}/{total}] ERROR {fname}: {e}")
            sys.exit(1)
    print(f"  All {total} audio files ready.")


# ══════════════════════════════════════════════════════════════════════════════
# DB SEEDING
# ══════════════════════════════════════════════════════════════════════════════

def seed_db():
    import db as vf_db
    import os as _os
    mongo_uri = _os.getenv("MONGO_URI")
    if not mongo_uri:
        print("[ERROR] MONGO_URI not set in .env")
        sys.exit(1)
    vf_db.init_db(mongo_uri)
    col = vf_db.toeic_listening_col()

    now = datetime.now(timezone.utc)
    inserted = {"part1": 0, "part2": 0, "part3": 0, "part4": 0}
    skipped  = {"part1": 0, "part2": 0, "part3": 0, "part4": 0}

    # Part 1
    for q in PART1_DATA:
        fname = f"{q['slug']}.mp3"
        if col.find_one({"audio_file": fname}):
            skipped["part1"] += 1
            continue
        col.insert_one({
            "part":          1,
            "audio_file":    fname,
            "image_file":    q["image_file"],
            "options":       q["options"],
            "correct_index": q["correct_index"],
            "explanation":   q["explanation"],
            "difficulty":    q["difficulty"],
            "topic":         q["topic"],
            "is_active":     True,
            "created_at":    now,
            "updated_at":    now,
        })
        inserted["part1"] += 1

    # Part 2
    for q in PART2_DATA:
        fname = f"{q['slug']}.mp3"
        if col.find_one({"audio_file": fname}):
            skipped["part2"] += 1
            continue
        col.insert_one({
            "part":          2,
            "audio_file":    fname,
            "options":       q["options"],
            "correct_index": q["correct_index"],
            "explanation":   q["explanation"],
            "difficulty":    q["difficulty"],
            "topic":         q["topic"],
            "is_active":     True,
            "created_at":    now,
            "updated_at":    now,
        })
        inserted["part2"] += 1

    # Part 3
    for q in PART3_DATA:
        fname = f"{q['slug']}.mp3"
        if col.find_one({"audio_file": fname}):
            skipped["part3"] += 1
            continue
        col.insert_one({
            "part":       3,
            "audio_file": fname,
            "transcript": q["transcript"],
            "questions":  q["questions"],
            "difficulty": q["difficulty"],
            "topic":      q["topic"],
            "is_active":  True,
            "created_at": now,
            "updated_at": now,
        })
        inserted["part3"] += 1

    # Part 4
    for q in PART4_DATA:
        fname = f"{q['slug']}.mp3"
        if col.find_one({"audio_file": fname}):
            skipped["part4"] += 1
            continue
        col.insert_one({
            "part":       4,
            "audio_file": fname,
            "transcript": q["transcript"],
            "questions":  q["questions"],
            "difficulty": q["difficulty"],
            "topic":      q["topic"],
            "is_active":  True,
            "created_at": now,
            "updated_at": now,
        })
        inserted["part4"] += 1

    return inserted, skipped


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

async def main():
    print("\n=== VocabFlow Listening Seed (Phase 2) ===\n")

    print("Step 1: Generate TTS audio")
    await generate_all_audio()

    print("\nStep 2: Seed MongoDB")
    ins, skp = seed_db()

    print("\n  Results:")
    total_ins = sum(ins.values())
    total_skp = sum(skp.values())
    for part, label in [("part1","Part 1"),("part2","Part 2"),("part3","Part 3"),("part4","Part 4")]:
        print(f"    {label}: {ins[part]} inserted, {skp[part]} skipped")
    print(f"\n  Total: {total_ins} inserted, {total_skp} skipped")
    print("\nDone!\n")


if __name__ == "__main__":
    asyncio.run(main())
