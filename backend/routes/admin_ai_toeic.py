"""
routes/admin_ai_toeic.py — VocabFlow Backend
AI-assisted bulk content generation cho admin TOEIC.

POST /api/admin/toeic/ai/generate/questions   - AI tạo cau hoi Part 5 tu chu de
POST /api/admin/toeic/ai/generate/passage     - AI tao bai doan van Part 6/7
POST /api/admin/toeic/ai/generate/vocab       - AI tao tu vung theo chu de
POST /api/admin/toeic/ai/generate/listening   - AI tao kich ban bai nghe Part 2/3/4

POST /api/admin/toeic/ai/import/questions     - Tao + luu ngay vao DB (Part 5)
POST /api/admin/toeic/ai/import/passage       - Tao + luu ngay vao DB (Part 6/7)
POST /api/admin/toeic/ai/import/vocab         - Tao + luu ngay vao DB (vocab)
"""
import json
import logging
import re
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request

import db
import services.ai_service as ai_service
from utils import admin_required

logger = logging.getLogger(__name__)
admin_ai_toeic_bp = Blueprint("admin_ai_toeic", __name__)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _call_ai_json(prompt: str) -> dict | list:
    """Gọi AI và parse kết quả JSON. Raise RuntimeError nếu lỗi."""
    raw = ai_service._call_with_rotation(
        [{"role": "user", "parts": [{"text": prompt}]}],
        ai_service._resolve_model(),
    )
    # Strip markdown code block nếu có
    clean = re.sub(r"```(?:json)?\s*", "", raw).replace("```", "").strip()
    match = re.search(r"(\[.*\]|\{.*\})", clean, re.DOTALL)
    if match:
        clean = match.group(1)
    return json.loads(clean)


def _validate_question(q: dict, index: int) -> str | None:
    """Trả về error string nếu câu hỏi Part 5 không hợp lệ, None nếu OK."""
    if not q.get("stem"):
        return f"Câu {index+1}: thiếu stem"
    opts = q.get("options", [])
    if len(opts) != 4:
        return f"Câu {index+1}: cần đúng 4 options"
    ci = q.get("correct_index")
    if ci is None or int(ci) not in range(4):
        return f"Câu {index+1}: correct_index không hợp lệ (cần 0-3)"
    return None


# ── Part 5 Questions ──────────────────────────────────────────────────────────

_PART5_PROMPT = """Bạn là chuyên gia ra đề TOEIC. Tạo {count} câu hỏi Part 5 (Grammar/Vocabulary Cloze) về chủ đề "{topic}", độ khó {difficulty}/3.

YÊU CẦU NGHIÊM NGẶT:
- Mỗi câu có một chỗ trống _____ trong câu tiếng Anh hoàn chỉnh (ngữ cảnh văn phòng/kinh doanh).
- Luôn đủ 4 đáp án A/B/C/D, chỉ 1 đáp án đúng.
- Có giải thích ngắn gọn tại sao đáp án đúng (1-2 câu).
- grammar_point: điểm ngữ pháp hoặc từ vựng được kiểm tra.

TRẢ VỀ JSON ARRAY THUẦN TÚY (không markdown, không giải thích ngoài):
[
  {{
    "stem": "The manager _____ the report before the deadline.",
    "options": ["submitted", "submitting", "to submit", "submission"],
    "correct_index": 0,
    "explanation": "'Submitted' is the correct past tense form as the subject 'manager' needs a finite verb.",
    "grammar_point": "Verb tense - Simple Past",
    "difficulty": {difficulty},
    "topic": "{topic}"
  }}
]"""


@admin_ai_toeic_bp.route("/api/admin/toeic/ai/generate/questions", methods=["POST"])
@admin_required()
def ai_generate_questions():
    """AI tạo câu hỏi Part 5 để admin review trước khi lưu."""
    data       = request.get_json() or {}
    topic      = (data.get("topic") or "business").strip()
    count      = min(20, max(1, int(data.get("count", 5))))
    difficulty = min(3, max(1, int(data.get("difficulty", 2))))

    prompt = _PART5_PROMPT.format(topic=topic, count=count, difficulty=difficulty)
    try:
        questions = _call_ai_json(prompt)
        if not isinstance(questions, list):
            raise ValueError("AI không trả về array")

        # Validate và annotate
        valid, errors = [], []
        for i, q in enumerate(questions):
            err = _validate_question(q, i)
            if err:
                errors.append(err)
            else:
                q["difficulty"]    = int(q.get("difficulty", difficulty))
                q["topic"]         = q.get("topic", topic)
                q["grammar_point"] = q.get("grammar_point", "")
                valid.append(q)

        return jsonify({
            "questions": valid,
            "count":     len(valid),
            "errors":    errors,
            "topic":     topic,
        }), 200

    except (json.JSONDecodeError, ValueError) as e:
        logger.error(f"AI generate questions JSON error: {e}")
        return jsonify({"msg": "AI trả về định dạng không hợp lệ. Thử lại."}), 502
    except Exception as e:
        logger.error(f"AI generate questions error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500


@admin_ai_toeic_bp.route("/api/admin/toeic/ai/import/questions", methods=["POST"])
@admin_required()
def ai_import_questions():
    """AI tạo + lưu thẳng vào DB. Trả về IDs đã insert."""
    data       = request.get_json() or {}
    topic      = (data.get("topic") or "business").strip()
    count      = min(20, max(1, int(data.get("count", 5))))
    difficulty = min(3, max(1, int(data.get("difficulty", 2))))

    prompt = _PART5_PROMPT.format(topic=topic, count=count, difficulty=difficulty)
    try:
        questions = _call_ai_json(prompt)
        if not isinstance(questions, list):
            raise ValueError("AI không trả về array")

        now = datetime.utcnow()
        to_insert, errors = [], []
        for i, q in enumerate(questions):
            err = _validate_question(q, i)
            if err:
                errors.append(err)
                continue
            to_insert.append({
                "part":          5,
                "stem":          q["stem"].strip(),
                "options":       [str(o).strip() for o in q["options"]],
                "correct_index": int(q["correct_index"]),
                "explanation":   (q.get("explanation") or "").strip(),
                "grammar_point": (q.get("grammar_point") or "").strip(),
                "difficulty":    int(q.get("difficulty", difficulty)),
                "topic":         q.get("topic", topic).strip(),
                "is_active":     True,
                "source":        "ai_generated",
                "created_at":    now,
                "updated_at":    now,
            })

        inserted_ids = []
        if to_insert:
            result = db.get_db().toeic_questions.insert_many(to_insert)
            inserted_ids = [str(x) for x in result.inserted_ids]

        return jsonify({
            "msg":      f"Đã tạo và lưu {len(inserted_ids)} câu hỏi Part 5",
            "inserted": len(inserted_ids),
            "ids":      inserted_ids,
            "errors":   errors,
        }), 201

    except Exception as e:
        logger.error(f"AI import questions error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500


# ── Part 6 / 7 Passages ───────────────────────────────────────────────────────

_PASSAGE_PROMPT = """Bạn là chuyên gia ra đề TOEIC. Tạo 1 bài đọc Part {part} về chủ đề "{topic}", độ khó {difficulty}/3.

{"Part 6 YÊU CẦU: Đoạn văn kinh doanh 150-200 từ có 4 chỗ trống đánh số [1],[2],[3],[4]. Mỗi blank là 1 câu hỏi riêng (chọn từ/cụm từ phù hợp nhất)." if part == 6 else "Part 7 YÊU CẦU: Đoạn văn kinh doanh 200-300 từ (email/memo/thông báo/quảng cáo). Tạo 3-4 câu hỏi đọc hiểu."}

TRẢ VỀ JSON OBJECT THUẦN TÚY:
{{
  "title": "Tiêu đề ngắn mô tả nội dung",
  "part": {part},
  "type": "single",
  "topic": "{topic}",
  "difficulty": {difficulty},
  "texts": ["<nội dung đoạn văn đầy đủ>"],
  "questions": [
    {{
      "stem": "Câu hỏi đầy đủ?",
      "options": ["A", "B", "C", "D"],
      "correct_index": 0,
      "explanation": "Giải thích ngắn gọn"
    }}
  ]
}}"""


@admin_ai_toeic_bp.route("/api/admin/toeic/ai/generate/passage", methods=["POST"])
@admin_required()
def ai_generate_passage():
    """AI tạo bài đọc Part 6 hoặc Part 7 để admin review."""
    data       = request.get_json() or {}
    part       = int(data.get("part", 7))
    topic      = (data.get("topic") or "business communication").strip()
    difficulty = min(3, max(1, int(data.get("difficulty", 2))))

    if part not in (6, 7):
        return jsonify({"msg": "part phải là 6 hoặc 7"}), 400

    prompt = _PASSAGE_PROMPT.format(part=part, topic=topic, difficulty=difficulty)
    try:
        passage = _call_ai_json(prompt)
        if not isinstance(passage, dict):
            raise ValueError("AI không trả về object")
        if not passage.get("texts") or not passage.get("questions"):
            raise ValueError("Thiếu texts hoặc questions")

        # Gán ID cho từng sub-question
        for q in passage.get("questions", []):
            if not q.get("id"):
                q["id"] = f"q-{uuid.uuid4().hex[:8]}"

        return jsonify({"passage": passage}), 200

    except (json.JSONDecodeError, ValueError) as e:
        logger.error(f"AI generate passage JSON error: {e}")
        return jsonify({"msg": "AI trả về định dạng không hợp lệ. Thử lại."}), 502
    except Exception as e:
        logger.error(f"AI generate passage error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500


@admin_ai_toeic_bp.route("/api/admin/toeic/ai/import/passage", methods=["POST"])
@admin_required()
def ai_import_passage():
    """AI tạo + lưu thẳng bài đọc Part 6/7 vào DB."""
    data       = request.get_json() or {}
    part       = int(data.get("part", 7))
    topic      = (data.get("topic") or "business communication").strip()
    difficulty = min(3, max(1, int(data.get("difficulty", 2))))

    if part not in (6, 7):
        return jsonify({"msg": "part phải là 6 hoặc 7"}), 400

    prompt = _PASSAGE_PROMPT.format(part=part, topic=topic, difficulty=difficulty)
    try:
        passage = _call_ai_json(prompt)
        if not isinstance(passage, dict) or not passage.get("texts") or not passage.get("questions"):
            raise ValueError("AI trả về cấu trúc không hợp lệ")

        for q in passage.get("questions", []):
            if not q.get("id"):
                q["id"] = f"q-{uuid.uuid4().hex[:8]}"

        now = datetime.utcnow()
        doc = {
            "part":       part,
            "type":       passage.get("type", "single"),
            "title":      (passage.get("title") or "").strip(),
            "texts":      [str(t).strip() for t in passage["texts"]],
            "questions":  passage["questions"],
            "topic":      passage.get("topic", topic).strip(),
            "difficulty": int(passage.get("difficulty", difficulty)),
            "is_active":  True,
            "source":     "ai_generated",
            "created_at": now,
            "updated_at": now,
        }
        result = db.get_db().toeic_passages.insert_one(doc)
        return jsonify({
            "msg": f"Đã tạo và lưu bài đọc Part {part}",
            "id":  str(result.inserted_id),
        }), 201

    except Exception as e:
        logger.error(f"AI import passage error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500


# ── Vocab (TOEIC topics) ──────────────────────────────────────────────────────

_VOCAB_PROMPT = """Bạn là chuyên gia từ vựng TOEIC. Tạo {count} từ vựng TOEIC quan trọng về chủ đề "{topic}", độ khó {difficulty}/3 (1=cơ bản, 2=trung cấp, 3=nâng cao).

TRẢ VỀ JSON ARRAY THUẦN TÚY:
[
  {{
    "word": "negotiate",
    "ipa": "/nɪˈɡoʊʃieɪt/",
    "type": "v.",
    "meaning": "đàm phán, thương lượng",
    "example_en": "They will negotiate the terms of the contract next week.",
    "example_vi": "Họ sẽ đàm phán các điều khoản hợp đồng vào tuần tới.",
    "difficulty": 2,
    "topics": ["{topic}"],
    "parts": [5, 6, 7]
  }}
]"""


@admin_ai_toeic_bp.route("/api/admin/toeic/ai/generate/vocab", methods=["POST"])
@admin_required()
def ai_generate_vocab():
    """AI tạo danh sách từ vựng TOEIC để admin review."""
    data       = request.get_json() or {}
    topic      = (data.get("topic") or "business").strip()
    count      = min(30, max(1, int(data.get("count", 10))))
    difficulty = min(3, max(1, int(data.get("difficulty", 2))))

    prompt = _VOCAB_PROMPT.format(topic=topic, count=count, difficulty=difficulty)
    try:
        vocab_list = _call_ai_json(prompt)
        if not isinstance(vocab_list, list):
            raise ValueError("AI không trả về array")

        # Filter hợp lệ
        valid = [v for v in vocab_list if v.get("word") and v.get("meaning")]
        return jsonify({"vocab": valid, "count": len(valid)}), 200

    except Exception as e:
        logger.error(f"AI generate vocab error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500


@admin_ai_toeic_bp.route("/api/admin/toeic/ai/import/vocab", methods=["POST"])
@admin_required()
def ai_import_vocab():
    """AI tạo + lưu thẳng từ vựng TOEIC vào DB, skip từ trùng."""
    data       = request.get_json() or {}
    topic      = (data.get("topic") or "business").strip()
    count      = min(30, max(1, int(data.get("count", 10))))
    difficulty = min(3, max(1, int(data.get("difficulty", 2))))

    prompt = _VOCAB_PROMPT.format(topic=topic, count=count, difficulty=difficulty)
    try:
        vocab_list = _call_ai_json(prompt)
        if not isinstance(vocab_list, list):
            raise ValueError("AI không trả về array")

        # Lấy danh sách từ đã có để dedup
        existing = {
            v["word"].lower()
            for v in db.get_db().toeic_vocab.find({}, {"word": 1})
        }

        now = datetime.utcnow()
        to_insert, skipped = [], 0
        for item in vocab_list:
            word = (item.get("word") or "").strip()
            if not word or not item.get("meaning") or word.lower() in existing:
                skipped += 1
                continue
            to_insert.append({
                "word":       word,
                "ipa":        (item.get("ipa") or "").strip(),
                "type":       (item.get("type") or "").strip(),
                "meaning":    (item.get("meaning") or "").strip(),
                "example_en": (item.get("example_en") or "").strip(),
                "example_vi": (item.get("example_vi") or "").strip(),
                "difficulty": int(item.get("difficulty", difficulty)),
                "topics":     item.get("topics", [topic]),
                "parts":      item.get("parts", [5, 6, 7]),
                "is_active":  True,
                "source":     "ai_generated",
                "created_at": now,
                "updated_at": now,
            })
            existing.add(word.lower())

        inserted = 0
        if to_insert:
            result = db.get_db().toeic_vocab.insert_many(to_insert)
            inserted = len(result.inserted_ids)

        return jsonify({
            "msg":      f"Đã tạo và lưu {inserted} từ vựng (bỏ qua {skipped} trùng lặp)",
            "inserted": inserted,
            "skipped":  skipped,
        }), 201

    except Exception as e:
        logger.error(f"AI import vocab error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500


# ── Listening Script (Part 2/3/4) ─────────────────────────────────────────────

_LISTENING_PROMPT = """Bạn là chuyên gia ra đề TOEIC Listening Part {part}. Tạo 1 bài nghe về chủ đề "{topic}", độ khó {difficulty}/3.

{part_instruction}

TRẢ VỀ JSON OBJECT THUẦN TÚY:
{json_schema}"""

_P2_INSTRUCTION = """Part 2: Câu hỏi-Trả lời ngắn (Question-Response).
Tạo 1 câu hỏi ngắn và 3 câu trả lời (A/B/C), chỉ 1 câu đúng."""

_P2_SCHEMA = """{
  "part": 2,
  "topic": "topic_name",
  "difficulty": 2,
  "transcript": "Man: Are you coming to the meeting tomorrow?\\nWoman: Yes, I'll be there at 9.",
  "options": ["Yes, I'll be there at 9.", "No, I don't have time.", "It was cancelled."],
  "correct_index": 0,
  "explanation": "The man asked about the meeting, and option A directly answers it."
}"""

_P34_INSTRUCTION = """Part {part}: {"Hội thoại (Conversations)" if part==3 else "Bài nói (Short Talks)"}.
Tạo 1 bài nghe hoàn chỉnh (100-150 từ) với 3 câu hỏi nghe hiểu."""

_P34_SCHEMA = """{
  "part": 3,
  "topic": "topic_name",
  "difficulty": 2,
  "transcript": "Nội dung bài nghe đầy đủ bằng tiếng Anh...",
  "questions": [
    {
      "stem": "What are the speakers mainly discussing?",
      "options": ["Option A", "Option B", "Option C", "Option D"],
      "correct_index": 0,
      "explanation": "Giải thích ngắn"
    }
  ]
}"""


@admin_ai_toeic_bp.route("/api/admin/toeic/ai/generate/listening", methods=["POST"])
@admin_required()
def ai_generate_listening():
    """
    AI tạo script/câu hỏi bài nghe Part 2/3/4.
    Admin review transcript → tự thu âm → upload audio → lưu vào DB.
    """
    data       = request.get_json() or {}
    part       = int(data.get("part", 3))
    topic      = (data.get("topic") or "business meeting").strip()
    difficulty = min(3, max(1, int(data.get("difficulty", 2))))

    if part not in (2, 3, 4):
        return jsonify({"msg": "part phải là 2, 3 hoặc 4"}), 400

    if part == 2:
        instruction = _P2_INSTRUCTION
        schema      = _P2_SCHEMA
    else:
        instruction = _P34_INSTRUCTION.format(part=part)
        schema      = _P34_SCHEMA

    prompt = _LISTENING_PROMPT.format(
        part=part, topic=topic, difficulty=difficulty,
        part_instruction=instruction, json_schema=schema,
    )

    try:
        result = _call_ai_json(prompt)
        if not isinstance(result, dict):
            raise ValueError("AI không trả về object")

        # Gán ID cho sub-questions nếu có
        for q in result.get("questions", []):
            if not q.get("id"):
                q["id"] = uuid.uuid4().hex[:12]

        return jsonify({
            "script":   result,
            "note":     "Thu âm transcript, upload audio, sau đó dùng API /api/admin/toeic/listening để lưu.",
            "part":     part,
            "topic":    topic,
        }), 200

    except (json.JSONDecodeError, ValueError) as e:
        logger.error(f"AI generate listening JSON error: {e}")
        return jsonify({"msg": "AI trả về định dạng không hợp lệ. Thử lại."}), 502
    except Exception as e:
        logger.error(f"AI generate listening error: {e}")
        return jsonify({"msg": f"Lỗi AI: {str(e)}"}), 500
