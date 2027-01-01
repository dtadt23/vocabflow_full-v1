"""
routes/admin_import_toeic.py — VocabFlow Backend
Import dữ liệu TOEIC từ nhiều nguồn: CSV, Excel, JSON bulk, ZIP package.

POST /api/admin/toeic/import/vocab        - CSV/Excel/JSON → toeic_vocab
POST /api/admin/toeic/import/questions    - CSV/Excel/JSON → toeic_questions (Part 5)
POST /api/admin/toeic/import/passages     - JSON          → toeic_passages  (Part 6/7)
POST /api/admin/toeic/import/listening    - JSON          → toeic_listening  (Part 1-4 metadata, no audio)
POST /api/admin/toeic/import/zip          - ZIP package   → full set (all parts + audio + images)
GET  /api/admin/toeic/import/template/<kind> - Tải file template CSV/JSON mẫu
GET  /api/admin/toeic/import/template/zip    - Tải file ZIP mẫu
"""
import csv
import io
import json
import logging
import os
import re
import shutil
import tempfile
import uuid
import zipfile as zipmod
from datetime import datetime, timezone

from flask import Blueprint, Response, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

import db
from utils import admin_required

logger = logging.getLogger(__name__)
admin_import_toeic_bp = Blueprint("admin_import_toeic", __name__)

# openpyxl là optional — chỉ dùng khi upload .xlsx
try:
    import openpyxl
    _XLSX_SUPPORTED = True
except ImportError:
    _XLSX_SUPPORTED = False


# ── Template CSV strings (dùng để tải về) ────────────────────────────────────

_VOCAB_CSV_HEADER = "word,ipa,type,meaning,example_en,example_vi,difficulty,topics,parts"
_VOCAB_CSV_SAMPLE = (
    "negotiate,/nɪˈɡoʊʃieɪt/,v.,đàm phán,They will negotiate the contract.,Họ sẽ đàm phán hợp đồng.,2,\"business,office\",\"5,6,7\"\n"
    "revenue,/ˈrɛvənjuː/,n.,doanh thu,Annual revenue increased by 15%.,Doanh thu hàng năm tăng 15%.,1,finance,\"5,6,7\"\n"
    "allocate,/ˈæləkeɪt/,v.,phân bổ,The budget was allocated wisely.,Ngân sách được phân bổ khôn ngoan.,2,finance,\"5,6,7\"\n"
)

_PART5_CSV_HEADER = "stem,option_a,option_b,option_c,option_d,correct_index,explanation,grammar_point,difficulty,topic"
_PART5_CSV_SAMPLE = (
    "\"The company _____ its annual report last week.\",published,publishing,to publish,publication,0,"
    "\"'Published' is correct simple past form.\",Verb tense,1,business\n"
    "\"She is responsible _____ marketing strategy.\",for,to,with,at,0,"
    "\"'Responsible for' is the correct collocation.\",Preposition collocations,2,marketing\n"
)

_LISTENING_JSON_SAMPLE = json.dumps([
    {
        "part": 2,
        "audio_file": "upload_sau_khi_co_file.mp3",
        "options": ["Yes, I will.", "No, it's cancelled.", "At 3 PM."],
        "correct_index": 0,
        "explanation": "The response directly answers the yes/no question.",
        "transcript": "Man: Are you attending the meeting?\nWoman: Yes, I will.",
        "difficulty": 1,
        "topic": "office"
    },
    {
        "part": 3,
        "audio_file": "conversation_001.mp3",
        "transcript": "Man: Have you finished the report?\nWoman: Almost. I need one more hour.\nMan: OK, submit it by 5 PM.",
        "questions": [
            {
                "stem": "What are the speakers mainly discussing?",
                "options": ["A project deadline", "A job interview", "A product launch", "A business trip"],
                "correct_index": 0,
                "explanation": "They discuss finishing and submitting a report."
            }
        ],
        "difficulty": 2,
        "topic": "workplace"
    }
], ensure_ascii=False, indent=2)

_PASSAGE_JSON_SAMPLE = json.dumps([
    {
        "part": 7,
        "type": "single",
        "title": "Job Advertisement — Marketing Manager",
        "topic": "employment",
        "difficulty": 2,
        "texts": [
            "XYZ Corporation is seeking a Marketing Manager to join our team. "
            "The ideal candidate must have at least five years of experience in digital marketing. "
            "Responsibilities include developing marketing campaigns, managing social media accounts, "
            "and analyzing market trends. A bachelor's degree in Marketing or related field is required. "
            "Salary is competitive. Send your resume to hr@xyz.com by June 30."
        ],
        "questions": [
            {
                "stem": "What is the minimum experience required for this position?",
                "options": ["Two years", "Three years", "Five years", "Ten years"],
                "correct_index": 2,
                "explanation": "The ad states 'at least five years of experience in digital marketing.'"
            },
            {
                "stem": "How should applicants contact the company?",
                "options": ["By phone", "In person", "By email", "By fax"],
                "correct_index": 2,
                "explanation": "The ad says 'Send your resume to hr@xyz.com'."
            }
        ]
    }
], ensure_ascii=False, indent=2)


# ── Helper: parse CSV rows ────────────────────────────────────────────────────

def _read_csv(file_storage) -> list[dict]:
    """Đọc CSV file, trả về list of dicts. Hỗ trợ UTF-8 và UTF-8-BOM."""
    raw = file_storage.read()
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("Không thể đọc file CSV. Hãy lưu dưới định dạng UTF-8.")

    reader = csv.DictReader(io.StringIO(text))
    return [row for row in reader]


def _read_xlsx(file_storage) -> list[dict]:
    """Đọc Excel .xlsx file, trả về list of dicts (dùng hàng đầu làm header)."""
    if not _XLSX_SUPPORTED:
        raise RuntimeError("openpyxl chưa được cài. Chạy: pip install openpyxl")
    wb = openpyxl.load_workbook(io.BytesIO(file_storage.read()), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    headers = [str(h).strip() if h else "" for h in rows[0]]
    result  = []
    for row in rows[1:]:
        if all(v is None for v in row):
            continue
        result.append({headers[i]: (str(v).strip() if v is not None else "") for i, v in enumerate(row)})
    return result


def _detect_and_read(file_storage) -> list[dict]:
    """Tự động nhận dạng CSV/Excel và đọc về list[dict]."""
    fname = (file_storage.filename or "").lower()
    if fname.endswith(".xlsx") or fname.endswith(".xls"):
        return _read_xlsx(file_storage)
    return _read_csv(file_storage)


def _split_list(val: str) -> list:
    """'business,office' hoặc '5,6,7' → ['business','office'] / [5,6,7]."""
    val = val.strip().strip('"').strip("'")
    parts = [p.strip() for p in val.split(",") if p.strip()]
    # Nếu tất cả có thể cast int → trả về list[int]
    try:
        return [int(p) for p in parts]
    except ValueError:
        return parts


# ── Template download ─────────────────────────────────────────────────────────

@admin_import_toeic_bp.route("/api/admin/toeic/import/template/<string:kind>", methods=["GET"])
@admin_required()
def download_template(kind: str):
    """Tải file template CSV/JSON mẫu để điền dữ liệu."""
    templates = {
        "vocab": (
            f"{_VOCAB_CSV_HEADER}\n{_VOCAB_CSV_SAMPLE}",
            "text/csv",
            "template_toeic_vocab.csv",
        ),
        "questions": (
            f"{_PART5_CSV_HEADER}\n{_PART5_CSV_SAMPLE}",
            "text/csv",
            "template_toeic_part5.csv",
        ),
        "listening": (
            _LISTENING_JSON_SAMPLE,
            "application/json",
            "template_toeic_listening.json",
        ),
        "passages": (
            _PASSAGE_JSON_SAMPLE,
            "application/json",
            "template_toeic_passages.json",
        ),
    }
    if kind not in templates:
        return jsonify({"msg": f"Template không hợp lệ. Chọn: {list(templates.keys())}"}), 400

    content, mime, filename = templates[kind]
    return Response(
        content,
        mimetype=mime,
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


# ── Import Vocab (CSV / Excel / JSON) ─────────────────────────────────────────

@admin_import_toeic_bp.route("/api/admin/toeic/import/vocab", methods=["POST"])
@admin_required()
def import_vocab():
    """
    Import từ vựng TOEIC từ CSV, Excel, hoặc JSON.

    CSV/Excel columns: word, ipa, type, meaning, example_en, example_vi,
                       difficulty, topics, parts
    JSON body: {"items": [{...}]}  hoặc array trực tiếp
    """
    rows = _get_rows_from_request("items")
    if isinstance(rows, tuple):           # error response
        return rows

    now      = datetime.utcnow()
    existing = {v["word"].lower() for v in db.get_db().toeic_vocab.find({}, {"word": 1})}

    to_insert, skipped, errors = [], 0, []
    for i, row in enumerate(rows):
        word = (row.get("word") or "").strip()
        if not word:
            errors.append(f"Dòng {i+2}: thiếu 'word'")
            continue
        if not row.get("meaning", "").strip():
            errors.append(f"Dòng {i+2} ({word}): thiếu 'meaning'")
            continue
        if word.lower() in existing:
            skipped += 1
            continue

        # Parse topics/parts — có thể là chuỗi "business,office" hoặc "[5,6,7]"
        topics_raw = row.get("topics", "general")
        parts_raw  = row.get("parts", "5,6,7")
        topics = _split_list(topics_raw) if topics_raw else ["general"]
        parts  = _split_list(parts_raw)  if parts_raw  else [5, 6, 7]
        if not isinstance(topics, list):
            topics = [str(topics)]
        if not isinstance(parts, list):
            parts = [5, 6, 7]

        try:
            difficulty = int(float(row.get("difficulty", 1) or 1))
        except (ValueError, TypeError):
            difficulty = 1

        to_insert.append({
            "word":       word,
            "ipa":        (row.get("ipa") or "").strip(),
            "type":       (row.get("type") or "").strip(),
            "meaning":    row.get("meaning", "").strip(),
            "example_en": (row.get("example_en") or "").strip(),
            "example_vi": (row.get("example_vi") or "").strip(),
            "difficulty": max(1, min(3, difficulty)),
            "topics":     topics,
            "parts":      parts,
            "is_active":  True,
            "source":     "imported",
            "created_at": now,
            "updated_at": now,
        })
        existing.add(word.lower())

    inserted = 0
    if to_insert:
        result   = db.get_db().toeic_vocab.insert_many(to_insert)
        inserted = len(result.inserted_ids)

    return jsonify({
        "msg":      f"Hoàn thành: {inserted} từ mới, {skipped} bỏ qua (trùng), {len(errors)} lỗi",
        "inserted": inserted,
        "skipped":  skipped,
        "errors":   errors[:20],
    }), 200


# ── Import Part 5 Questions (CSV / Excel / JSON) ───────────────────────────────

@admin_import_toeic_bp.route("/api/admin/toeic/import/questions", methods=["POST"])
@admin_required()
def import_questions():
    """
    Import câu hỏi Part 5 từ CSV, Excel, hoặc JSON.

    CSV/Excel columns:
      stem, option_a, option_b, option_c, option_d,
      correct_index, explanation, grammar_point, difficulty, topic
    JSON body: {"items": [{stem, options[4], correct_index, ...}]}
    """
    rows = _get_rows_from_request("items")
    if isinstance(rows, tuple):
        return rows

    now = datetime.utcnow()
    to_insert, errors = [], []

    for i, row in enumerate(rows):
        stem = (row.get("stem") or "").strip()
        if not stem:
            errors.append(f"Dòng {i+2}: thiếu 'stem'")
            continue

        # Hỗ trợ cả CSV (option_a..d) và JSON (options[])
        if "options" in row and isinstance(row["options"], list):
            options = [str(o).strip() for o in row["options"]]
        else:
            options = [
                (row.get("option_a") or row.get("option_0") or "").strip(),
                (row.get("option_b") or row.get("option_1") or "").strip(),
                (row.get("option_c") or row.get("option_2") or "").strip(),
                (row.get("option_d") or row.get("option_3") or "").strip(),
            ]

        options = [o for o in options if o]
        if len(options) != 4:
            errors.append(f"Dòng {i+2}: cần đúng 4 đáp án (hiện có {len(options)})")
            continue

        try:
            ci = int(float(row.get("correct_index", 0) or 0))
        except (ValueError, TypeError):
            errors.append(f"Dòng {i+2}: correct_index không hợp lệ")
            continue
        if ci not in range(4):
            errors.append(f"Dòng {i+2}: correct_index phải là 0-3")
            continue

        try:
            difficulty = max(1, min(3, int(float(row.get("difficulty", 1) or 1))))
        except (ValueError, TypeError):
            difficulty = 1

        to_insert.append({
            "part":          5,
            "stem":          stem,
            "options":       options,
            "correct_index": ci,
            "explanation":   (row.get("explanation") or "").strip(),
            "grammar_point": (row.get("grammar_point") or "").strip(),
            "difficulty":    difficulty,
            "topic":         (row.get("topic") or "general").strip(),
            "is_active":     True,
            "source":        "imported",
            "created_at":    now,
            "updated_at":    now,
        })

    inserted = 0
    if to_insert:
        result   = db.get_db().toeic_questions.insert_many(to_insert)
        inserted = len(result.inserted_ids)

    return jsonify({
        "msg":      f"Hoàn thành: {inserted} câu hỏi, {len(errors)} lỗi",
        "inserted": inserted,
        "errors":   errors[:20],
    }), 200


# ── Import Part 6/7 Passages (JSON only — cấu trúc phức tạp) ─────────────────

@admin_import_toeic_bp.route("/api/admin/toeic/import/passages", methods=["POST"])
@admin_required()
def import_passages():
    """
    Import bài đọc Part 6/7 từ JSON.
    Body: {"items": [{part, type, title, texts[], questions[], topic, difficulty}]}
    Hoặc trực tiếp array JSON.
    """
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"msg": "Body phải là JSON"}), 400

    items = data if isinstance(data, list) else (data.get("items") or data.get("passages", []))
    if not items:
        return jsonify({"msg": "Không có dữ liệu. Dùng 'items' hoặc truyền array trực tiếp."}), 400

    now = datetime.utcnow()
    to_insert, errors = [], []

    for i, item in enumerate(items):
        part  = int(item.get("part", 7))
        texts = item.get("texts", [])
        qs    = item.get("questions", [])

        if part not in (6, 7):
            errors.append(f"Mục {i+1}: part phải là 6 hoặc 7")
            continue
        if not texts:
            errors.append(f"Mục {i+1}: thiếu 'texts'")
            continue
        if not qs:
            errors.append(f"Mục {i+1}: thiếu 'questions'")
            continue

        # Đảm bảo mỗi sub-question có ID
        for q in qs:
            if not q.get("id"):
                q["id"] = f"q-{uuid.uuid4().hex[:8]}"
            # Validate options
            if len(q.get("options", [])) not in (3, 4):
                errors.append(f"Mục {i+1}, câu hỏi '{q.get('stem','?')[:30]}': cần 4 options")

        try:
            difficulty = max(1, min(3, int(item.get("difficulty", 2))))
        except (ValueError, TypeError):
            difficulty = 2

        to_insert.append({
            "part":       part,
            "type":       item.get("type", "single"),
            "title":      (item.get("title") or "").strip(),
            "texts":      [str(t).strip() for t in texts],
            "questions":  qs,
            "topic":      (item.get("topic") or "general").strip(),
            "difficulty": difficulty,
            "is_active":  True,
            "source":     "imported",
            "created_at": now,
            "updated_at": now,
        })

    inserted = 0
    if to_insert:
        result   = db.get_db().toeic_passages.insert_many(to_insert)
        inserted = len(result.inserted_ids)

    return jsonify({
        "msg":      f"Hoàn thành: {inserted} bài đọc, {len(errors)} lỗi",
        "inserted": inserted,
        "errors":   errors[:20],
    }), 200


# ── Import Listening Metadata (JSON — audio file phải upload riêng) ────────────

@admin_import_toeic_bp.route("/api/admin/toeic/import/listening", methods=["POST"])
@admin_required()
def import_listening():
    """
    Import metadata bài nghe từ JSON (audio_file phải upload riêng trước).
    Body: {"items": [{part, audio_file, ...}]}

    Part 1/2: {part, audio_file, [image_file], options[], correct_index, explanation, difficulty, topic}
    Part 3/4: {part, audio_file, transcript, questions[{stem,options[],correct_index,explanation}], difficulty, topic}
    """
    data = request.get_json(force=True, silent=True)
    if not data:
        return jsonify({"msg": "Body phải là JSON"}), 400

    items = data if isinstance(data, list) else (data.get("items") or data.get("questions", []))
    if not items:
        return jsonify({"msg": "Không có dữ liệu"}), 400

    now = datetime.utcnow()
    to_insert, errors = [], []

    for i, item in enumerate(items):
        part       = int(item.get("part", 1))
        audio_file = (item.get("audio_file") or "").strip()

        if part not in (1, 2, 3, 4):
            errors.append(f"Mục {i+1}: part phải là 1-4")
            continue
        if not audio_file:
            errors.append(f"Mục {i+1}: thiếu 'audio_file' (tên file đã upload)")
            continue

        try:
            difficulty = max(1, min(3, int(item.get("difficulty", 1))))
        except (ValueError, TypeError):
            difficulty = 1

        if part in (1, 2):
            options = item.get("options", [])
            expected = 4 if part == 1 else 3
            if len(options) != expected:
                errors.append(f"Mục {i+1} (Part {part}): cần {expected} options")
                continue
            doc = {
                "part":          part,
                "audio_file":    audio_file,
                "image_file":    (item.get("image_file") or "").strip(),
                "options":       [str(o).strip() for o in options],
                "correct_index": int(item.get("correct_index", 0)),
                "explanation":   (item.get("explanation") or "").strip(),
                "transcript":    (item.get("transcript") or "").strip(),
                "difficulty":    difficulty,
                "topic":         (item.get("topic") or "general").strip(),
                "is_active":     True,
                "source":        "imported",
                "created_at":    now,
                "updated_at":    now,
            }
        else:  # part 3 or 4
            qs = item.get("questions", [])
            if not qs:
                errors.append(f"Mục {i+1} (Part {part}): thiếu 'questions'")
                continue
            for q in qs:
                if not q.get("id"):
                    q["id"] = uuid.uuid4().hex[:12]
            doc = {
                "part":        part,
                "audio_file":  audio_file,
                "transcript":  (item.get("transcript") or "").strip(),
                "questions":   qs,
                "difficulty":  difficulty,
                "topic":       (item.get("topic") or "general").strip(),
                "is_active":   True,
                "source":      "imported",
                "created_at":  now,
                "updated_at":  now,
            }

        to_insert.append(doc)

    inserted = 0
    if to_insert:
        result   = db.get_db().toeic_listening.insert_many(to_insert)
        inserted = len(result.inserted_ids)

    return jsonify({
        "msg":      f"Hoàn thành: {inserted} bài nghe, {len(errors)} lỗi",
        "inserted": inserted,
        "errors":   errors[:20],
    }), 200


# ── Import ZIP (full set package) ────────────────────────────────────────────

def _zip_slugify(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[àáảãạăắặẳẵấầẩẫậâ]", "a", s)
    s = re.sub(r"[èéẹẻẽêềếệểễ]", "e", s)
    s = re.sub(r"[ìíịỉĩ]", "i", s)
    s = re.sub(r"[òóọỏõôồốộổỗơờớợởỡ]", "o", s)
    s = re.sub(r"[ùúụủũưừứựửữ]", "u", s)
    s = re.sub(r"[ỳýỵỷỹ]", "y", s)
    s = re.sub(r"đ", "d", s)
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_]+", "-", s)
    return s[:60].strip("-")


@admin_import_toeic_bp.route("/api/admin/toeic/import/zip", methods=["POST"])
@admin_required()
def import_zip():
    """
    Import bộ đề TOEIC đầy đủ từ file ZIP.

    Cấu trúc ZIP:
      manifest.json          ← bắt buộc
      audio/p1_001.mp3       ← optional, cho Listening
      images/p1_001.jpg      ← optional, cho Part 1

    manifest.json schema:
    {
      "set": { "name", "code"?, "source"?, "year"?, "difficulty"?, "description"?, "tags"? },
      "part5": [{ stem, options[4], correct_index, explanation?, grammar_point?, difficulty?, topic? }],
      "part6": [{ title?, type?, texts[], questions[], topic?, difficulty? }],
      "part7": [{ title?, type?, texts[], questions[], topic?, difficulty? }],
      "listening": [{ part, audio?, image?, options?[], correct_index?, transcript?, questions?[], difficulty?, topic? }]
    }

    Query: ?overwrite=1  → ghi đè set cũ (thay IDs), mặc định là merge
    """
    if "file" not in request.files:
        return jsonify({"msg": "Không có file — gửi multipart/form-data với field 'file'"}), 400

    f = request.files["file"]
    if not f.filename or not f.filename.lower().endswith(".zip"):
        return jsonify({"msg": "Chỉ chấp nhận file .zip"}), 400

    overwrite = request.args.get("overwrite", "0") == "1"
    tmpdir = tempfile.mkdtemp(prefix="vf_zip_")
    try:
        return _process_zip(f, tmpdir, overwrite)
    except Exception as e:
        logger.exception("Lỗi không xử lý được khi import ZIP")
        return jsonify({"msg": f"Lỗi hệ thống: {str(e)}"}), 500
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def _process_zip(file_storage, tmpdir: str, overwrite: bool):
    from config import Config

    warnings = []  # khởi tạo sớm để dùng trong bước extract

    # ── 1. Extract (từng file, normalize tên để tránh WinError 3) ────────────
    # Windows không hỗ trợ trailing-space trong tên thư mục (vd: "Audio /PART 1")
    # → extract thủ công, strip spaces khỏi từng phần của đường dẫn
    try:
        # Đọc vào bộ nhớ: Python < 3.11 không mở được ZIP thẳng từ luồng upload
        # (SpooledTemporaryFile thiếu seekable) nên mọi file đều bị bỏ qua
        with zipmod.ZipFile(io.BytesIO(file_storage.read()), "r") as zf:
            # Bảo mật: chặn path traversal
            for name in zf.namelist():
                if ".." in name or name.startswith("/") or name.startswith("\\"):
                    return jsonify({"msg": f"Tên file không hợp lệ: '{name}'"}), 400
            # Giới hạn tổng size extracted: 500MB
            total_size = sum(i.file_size for i in zf.infolist())
            if total_size > 500 * 1024 * 1024:
                return jsonify({"msg": "ZIP quá lớn (giới hạn 500MB sau khi giải nén)"}), 413

            for zi in zf.infolist():
                # Bỏ qua directory entries
                if zi.filename.endswith("/") or zi.filename.endswith("\\"):
                    continue
                # Normalize: strip spaces từ mỗi phần đường dẫn
                # "Day 1/Audio /PART 1/file.mp3" → "Day 1/Audio/PART 1/file.mp3"
                parts = zi.filename.replace("\\", "/").split("/")
                safe_parts = [p.strip() for p in parts if p.strip()]
                if not safe_parts:
                    continue
                safe_rel  = os.path.join(*safe_parts)
                safe_full = os.path.join(tmpdir, safe_rel)
                os.makedirs(os.path.dirname(safe_full), exist_ok=True)
                try:
                    with zf.open(zi) as src, open(safe_full, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                except Exception as e:
                    warnings.append(f"Bỏ qua '{zi.filename}': {e}")

    except zipmod.BadZipFile:
        return jsonify({"msg": "File ZIP bị lỗi hoặc không đúng định dạng"}), 400

    # ── 2. Đọc manifest.json ──────────────────────────────────────────────────
    manifest_path = os.path.join(tmpdir, "manifest.json")
    if not os.path.exists(manifest_path):
        return jsonify({"msg": "Không tìm thấy manifest.json ở root của ZIP"}), 400

    try:
        with open(manifest_path, encoding="utf-8") as fp:
            manifest = json.load(fp)
    except json.JSONDecodeError as e:
        return jsonify({"msg": f"manifest.json không hợp lệ: {e}"}), 400

    # ── 3. Validate set metadata ──────────────────────────────────────────────
    set_meta = manifest.get("set") or {}
    set_name = (set_meta.get("name") or "").strip()
    if not set_name:
        return jsonify({"msg": "manifest.json thiếu 'set.name'"}), 400

    set_code = (set_meta.get("code") or _zip_slugify(set_name)).strip()
    now = datetime.now(timezone.utc)
    result = {"part5": 0, "part6": 0, "part7": 0, "listening": 0}
    file_counts = {"audio": 0, "images": 0}

    ALLOWED_AUDIO = {"mp3", "wav", "ogg", "m4a", "aac"}
    ALLOWED_IMAGE = {"jpg", "jpeg", "png", "webp"}

    # ── 4. Copy audio/image → static/ và build mapping ───────────────────────
    audio_map: dict[str, str] = {}  # "audio/p1_001.mp3" → "uuid.mp3"
    image_map: dict[str, str] = {}  # "images/p1_001.jpg" → "uuid.jpg"

    for root, _, files in os.walk(tmpdir):
        for fname in files:
            if fname == "manifest.json":
                continue
            full = os.path.join(root, fname)
            rel  = os.path.relpath(full, tmpdir).replace("\\", "/")
            ext  = fname.rsplit(".", 1)[-1].lower() if "." in fname else ""

            if ext in ALLOWED_AUDIO:
                new_name = f"{uuid.uuid4().hex}.{ext}"
                shutil.copy2(full, os.path.join(Config.TOEIC_AUDIO_DIR, new_name))
                audio_map[rel] = new_name
                file_counts["audio"] += 1
            elif ext in ALLOWED_IMAGE:
                new_name = f"{uuid.uuid4().hex}.{ext}"
                shutil.copy2(full, os.path.join(Config.TOEIC_IMAGE_DIR, new_name))
                image_map[rel] = new_name
                file_counts["images"] += 1

    # ── 5. Import Part 5 ──────────────────────────────────────────────────────
    p5_docs = []
    for i, item in enumerate(manifest.get("part5", [])):
        stem    = (item.get("stem") or "").strip()
        options = item.get("options", [])
        try:
            ci = int(item.get("correct_index", 0))
        except (ValueError, TypeError):
            ci = 0
        if not stem:
            warnings.append(f"part5[{i}]: thiếu stem — bỏ qua"); continue
        if len(options) != 4:
            warnings.append(f"part5[{i}]: cần 4 options — bỏ qua"); continue
        if ci not in range(4):
            warnings.append(f"part5[{i}]: correct_index phải 0-3 — bỏ qua"); continue
        p5_docs.append({
            "part": 5, "stem": stem,
            "options":       [str(o).strip() for o in options],
            "correct_index": ci,
            "explanation":   (item.get("explanation") or "").strip(),
            "grammar_point": (item.get("grammar_point") or "").strip(),
            "difficulty":    max(1, min(3, int(item.get("difficulty", 1)))),
            "topic":         (item.get("topic") or "general").strip(),
            "set_codes": [set_code], "is_active": True, "source": "zip",
            "created_at": now, "updated_at": now,
        })

    inserted_p5 = []
    if p5_docs:
        res = db.toeic_questions_col().insert_many(p5_docs)
        inserted_p5 = res.inserted_ids
        result["part5"] = len(inserted_p5)

    # ── 6. Import Part 6 & 7 ─────────────────────────────────────────────────
    inserted_p6, inserted_p7 = [], []
    for part_key, part_num, id_ref in [("part6", 6, inserted_p6), ("part7", 7, inserted_p7)]:
        docs = []
        for i, item in enumerate(manifest.get(part_key, [])):
            texts = item.get("texts", [])
            qs    = item.get("questions", [])
            if not texts:
                warnings.append(f"{part_key}[{i}]: thiếu texts — bỏ qua"); continue
            if not qs:
                warnings.append(f"{part_key}[{i}]: thiếu questions — bỏ qua"); continue
            for q in qs:
                if not q.get("id"):
                    q["id"] = f"q-{uuid.uuid4().hex[:8]}"
            docs.append({
                "part": part_num,
                "type":       item.get("type", "single"),
                "title":      (item.get("title") or "").strip(),
                "texts":      [str(t).strip() for t in texts],
                "questions":  qs,
                "topic":      (item.get("topic") or "general").strip(),
                "difficulty": max(1, min(3, int(item.get("difficulty", 2)))),
                "set_codes": [set_code], "is_active": True, "source": "zip",
                "created_at": now, "updated_at": now,
            })
        if docs:
            res = db.toeic_passages_col().insert_many(docs)
            id_ref.extend(res.inserted_ids)
            result[part_key] = len(res.inserted_ids)

    # ── 7. Import Listening ───────────────────────────────────────────────────
    ls_docs = []
    for i, item in enumerate(manifest.get("listening", [])):
        part = int(item.get("part", 1))
        if part not in (1, 2, 3, 4):
            warnings.append(f"listening[{i}]: part phải là 1-4 — bỏ qua"); continue

        audio_rel  = (item.get("audio") or "").strip()
        audio_file = audio_map.get(audio_rel, "")
        if audio_rel and not audio_file:
            warnings.append(f"listening[{i}]: audio '{audio_rel}' không có trong ZIP")

        image_rel  = (item.get("image") or "").strip()
        image_file = image_map.get(image_rel, "")

        try:
            diff = max(1, min(3, int(item.get("difficulty", 1))))
        except (ValueError, TypeError):
            diff = 1

        if part in (1, 2):
            options = item.get("options", [])
            expected = 4 if part == 1 else 3
            if len(options) not in (expected, 4):
                warnings.append(f"listening[{i}] Part{part}: cần {expected} options — bỏ qua"); continue
            ls_docs.append({
                "part": part, "audio_file": audio_file, "image_file": image_file,
                "options":       [str(o).strip() for o in options[:4 if part == 1 else 3]],
                "correct_index": int(item.get("correct_index", 0)),
                "explanation":   (item.get("explanation") or "").strip(),
                "transcript":    (item.get("transcript") or "").strip(),
                "difficulty": diff, "topic": (item.get("topic") or "general").strip(),
                "set_codes": [set_code], "is_active": True, "source": "zip",
                "created_at": now, "updated_at": now,
            })
        else:  # part 3 / 4
            qs = item.get("questions", [])
            if not qs:
                warnings.append(f"listening[{i}] Part{part}: thiếu questions — bỏ qua"); continue
            for q in qs:
                if not q.get("id"):
                    q["id"] = uuid.uuid4().hex[:12]
            ls_docs.append({
                "part": part, "audio_file": audio_file,
                "transcript": (item.get("transcript") or "").strip(),
                "questions":  qs,
                "difficulty": diff, "topic": (item.get("topic") or "general").strip(),
                "set_codes": [set_code], "is_active": True, "source": "zip",
                "created_at": now, "updated_at": now,
            })

    inserted_ls = []
    if ls_docs:
        res = db.toeic_listening_col().insert_many(ls_docs)
        inserted_ls = res.inserted_ids
        result["listening"] = len(inserted_ls)

    # ── 8. Tạo / cập nhật toeic_sets ─────────────────────────────────────────
    existing = db.toeic_sets_col().find_one({"code": set_code})
    if existing and overwrite:
        # Gỡ mã bộ đề khỏi câu cũ (vẫn giữ trong ngân hàng), nếu không bài luyện sẽ ra gấp đôi
        for col, new_ids in ((db.toeic_questions_col(), inserted_p5),
                             (db.toeic_passages_col(), list(inserted_p6) + list(inserted_p7)),
                             (db.toeic_listening_col(), inserted_ls)):
            col.update_many({"set_codes": set_code, "_id": {"$nin": list(new_ids)}},
                            {"$pull": {"set_codes": set_code}})
        db.toeic_sets_col().update_one({"code": set_code}, {"$set": {
            "part5_ids":     list(inserted_p5),
            "part6_ids":     list(inserted_p6),
            "part7_ids":     list(inserted_p7),
            "listening_ids": list(inserted_ls),
            "updated_at": now,
        }})
        action = "updated"
    elif existing:
        db.toeic_sets_col().update_one({"code": set_code}, {
            "$push": {
                "part5_ids":     {"$each": list(inserted_p5)},
                "part6_ids":     {"$each": list(inserted_p6)},
                "part7_ids":     {"$each": list(inserted_p7)},
                "listening_ids": {"$each": list(inserted_ls)},
            },
            "$set": {"updated_at": now},
        })
        action = "merged"
    else:
        db.toeic_sets_col().insert_one({
            "name":        set_name,
            "code":        set_code,
            "source":      (set_meta.get("source") or "custom"),
            "year":        set_meta.get("year"),
            "difficulty":  max(1, min(3, int(set_meta.get("difficulty", 2)))),
            "description": (set_meta.get("description") or ""),
            "tags":        set_meta.get("tags", []),
            "part5_ids":     list(inserted_p5),
            "part6_ids":     list(inserted_p6),
            "part7_ids":     list(inserted_p7),
            "listening_ids": list(inserted_ls),
            "is_active": True,
            "created_at": now, "updated_at": now,
        })
        action = "created"

    total = sum(result.values())
    return jsonify({
        "msg":      f"Import thành công — {total} mục | Bộ đề '{set_name}' ({action})",
        "set_code": set_code,
        "set_name": set_name,
        "action":   action,
        "inserted": result,
        "files":    file_counts,
        "warnings": warnings[:30],
        "total":    total,
    }), 200


# ── Shared helper: đọc rows từ file upload hoặc JSON body ─────────────────────

def _get_rows_from_request(json_key: str = "items") -> list[dict] | tuple:
    """
    Thử đọc dữ liệu theo thứ tự ưu tiên:
    1. File upload (CSV / Excel)
    2. JSON body với key 'json_key'
    3. JSON array trực tiếp
    Trả về list[dict] hoặc tuple (jsonify_response, status_code).
    """
    # 1. File upload
    if "file" in request.files:
        f = request.files["file"]
        if f and f.filename:
            try:
                return _detect_and_read(f)
            except Exception as e:
                logger.error(f"File read error: {e}")
                return jsonify({"msg": f"Lỗi đọc file: {str(e)}"}), 400

    # 2. JSON body
    data = request.get_json(force=True, silent=True)
    if data is None:
        return jsonify({"msg": "Không có dữ liệu. Upload file CSV/Excel hoặc gửi JSON body."}), 400

    if isinstance(data, list):
        return data
    items = data.get(json_key) or data.get("vocab") or data.get("questions") or []
    if not items:
        return jsonify({"msg": f"JSON phải có trường '{json_key}' là array"}), 400
    return items
