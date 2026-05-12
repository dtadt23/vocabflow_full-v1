"""
import_set.py — VocabFlow | Nhập bộ đề TOEIC từ thư mục

Cách dùng:
  python import_set.py <path-to-folder>
  python import_set.py D:/my_sets/ets2023_test1
  python import_set.py D:/my_sets/ets2023_test1 --dry-run
  python import_set.py D:/my_sets/ets2023_test1 --overwrite

Cấu trúc thư mục:
  ets2023_test1/
    manifest.json       ← bắt buộc
    part1_q01.mp3       ← audio files (nếu có)
    part1_q01.jpg       ← image files (nếu có, dùng cho Part 1)
    part2_q01.mp3
    part3_set01.mp3
    ...

Định dạng manifest.json:
{
  "set": {
    "name": "ETS TOEIC 2023 — Test 1",
    "code": "ets2023-t1",          ← slug unique, tự động tạo nếu không có
    "source": "ETS",               ← "ETS" | "practice" | "custom"
    "year": 2023,                  ← optional
    "difficulty": 2,               ← 1-3
    "description": "..."           ← optional
  },
  "questions": [                   ← Part 5 Grammar Cloze
    {
      "stem": "The company _____ its annual report last week.",
      "options": ["published", "publishing", "to publish", "publication"],
      "correct_index": 0,
      "explanation": "Past simple tense...",
      "grammar_point": "Verb tense",
      "difficulty": 2,
      "topic": "business"
    }
  ],
  "passages": [                    ← Part 6 và Part 7
    {
      "part": 6,
      "type": "single",
      "title": "Office Memo",
      "texts": ["Full passage text here..."],
      "questions": [
        {
          "stem": "What is the memo about?",
          "options": ["A", "B", "C", "D"],
          "correct_index": 1,
          "explanation": "..."
        }
      ],
      "difficulty": 2,
      "topic": "office"
    }
  ],
  "listening": [                   ← Part 1, 2, 3, 4
    {
      "part": 1,
      "audio_file": "part1_q01.mp3",   ← tên file trong cùng thư mục
      "image_file": "part1_q01.jpg",   ← optional
      "options": ["A...", "B...", "C...", "D..."],
      "correct_index": 0,
      "explanation": "...",
      "difficulty": 2,
      "topic": "office"
    },
    {
      "part": 2,
      "audio_file": "part2_q01.mp3",
      "options": ["A...", "B...", "C..."],
      "correct_index": 1,
      "explanation": "...",
      "difficulty": 1,
      "topic": "general"
    },
    {
      "part": 3,
      "audio_file": "part3_set01.mp3",
      "transcript": "Man: ... Woman: ...",
      "questions": [
        {
          "stem": "What are they discussing?",
          "options": ["A", "B", "C", "D"],
          "correct_index": 0,
          "explanation": "..."
        }
      ],
      "difficulty": 2,
      "topic": "office"
    }
  ]
}
"""
import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from uuid import uuid4

from dotenv import load_dotenv

load_dotenv()

# Fix Windows console UTF-8
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR  = os.path.join(BASE_DIR, "static", "toeic_audio")
IMAGE_DIR  = os.path.join(BASE_DIR, "static", "toeic_images")

os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(IMAGE_DIR, exist_ok=True)

ALLOWED_AUDIO = {".mp3", ".wav", ".ogg", ".m4a", ".aac"}
ALLOWED_IMAGE = {".jpg", ".jpeg", ".png", ".webp"}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _slugify(text: str) -> str:
    s = text.lower().strip()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"[\s_]+", "-", s)
    return s


def _split_audio(source_path: str, segments: list, dest_dir: str, dry_run: bool) -> dict:
    """
    Cắt file audio thành nhiều đoạn theo timestamps.
    segments: [{name, start_ms, end_ms}, ...]
    Trả về {name: saved_filename} mapping.
    Requires pydub + ffmpeg.
    """
    try:
        from pydub import AudioSegment as _AS
    except ImportError:
        raise RuntimeError("pydub chưa được cài. Chạy: pip install pydub")

    results = {}
    if dry_run:
        for seg in segments:
            results[seg["name"]] = seg["name"]
        return results

    print(f"    Loading: {os.path.basename(source_path)}")
    audio = _AS.from_file(source_path)
    total_ms = len(audio)

    for seg in segments:
        name     = seg["name"]
        start_ms = int(seg.get("start_ms", 0))
        end_ms   = int(seg.get("end_ms", total_ms))
        dest     = os.path.join(dest_dir, name)

        if os.path.exists(dest) and os.path.getsize(dest) > 0:
            print(f"    skip {name} (exists)")
            results[name] = name
            continue

        clip = audio[start_ms:end_ms]
        ext  = os.path.splitext(name)[1].lstrip(".").lower() or "mp3"
        clip.export(dest, format=ext)
        print(f"    cut {name} ({start_ms}ms → {end_ms}ms, {end_ms - start_ms}ms)")
        results[name] = name

    return results


def _copy_media(filename: str, src_folder: str, dest_dir: str, dry_run: bool) -> str:
    """Copy file vào static dir. Trả về tên file đã lưu (có thể đổi tên nếu trùng)."""
    src = os.path.join(src_folder, filename)
    if not os.path.isfile(src):
        raise FileNotFoundError(f"File không tồn tại: {src}")

    dest_name = filename
    dest_path = os.path.join(dest_dir, dest_name)

    if not dry_run:
        if not os.path.exists(dest_path):
            shutil.copy2(src, dest_path)
        # Nếu đã tồn tại → giữ nguyên (idempotent)
    return dest_name


def _gen_qid() -> str:
    return "q-" + uuid4().hex[:8]


# ── Validation ────────────────────────────────────────────────────────────────

def _validate_question(q: dict, idx: int) -> str | None:
    if not q.get("stem"):
        return f"questions[{idx}]: thiếu stem"
    opts = q.get("options", [])
    if len(opts) != 4:
        return f"questions[{idx}]: cần đúng 4 options (có {len(opts)})"
    ci = q.get("correct_index")
    if ci not in (0, 1, 2, 3):
        return f"questions[{idx}]: correct_index phải là 0-3"
    return None


def _validate_passage(p: dict, idx: int) -> str | None:
    if p.get("part") not in (6, 7):
        return f"passages[{idx}]: part phải là 6 hoặc 7"
    if not p.get("texts"):
        return f"passages[{idx}]: thiếu texts"
    qs = p.get("questions", [])
    if not qs:
        return f"passages[{idx}]: thiếu questions"
    for qi, q in enumerate(qs):
        err = _validate_question(q, qi)
        if err:
            return f"passages[{idx}].{err}"
    return None


def _validate_listening(item: dict, idx: int) -> str | None:
    part = item.get("part")
    if part not in (1, 2, 3, 4):
        return f"listening[{idx}]: part phải là 1-4"
    if not item.get("audio_file"):
        return f"listening[{idx}]: thiếu audio_file"
    if part == 1:
        opts = item.get("options", [])
        if len(opts) != 4:
            return f"listening[{idx}] (Part 1): cần 4 options"
    elif part == 2:
        opts = item.get("options", [])
        if len(opts) != 3:
            return f"listening[{idx}] (Part 2): cần 3 options"
    elif part in (3, 4):
        qs = item.get("questions", [])
        if not qs:
            return f"listening[{idx}] (Part {part}): thiếu questions"
        for qi, q in enumerate(qs):
            err = _validate_question(q, qi)
            if err:
                return f"listening[{idx}].{err}"
    return None


# ── Main import logic ─────────────────────────────────────────────────────────

def run_import(folder: str, dry_run: bool = False, overwrite: bool = False):
    manifest_path = os.path.join(folder, "manifest.json")
    if not os.path.isfile(manifest_path):
        print(f"[ERROR] Không tìm thấy manifest.json trong: {folder}")
        sys.exit(1)

    with open(manifest_path, encoding="utf-8-sig") as f:
        manifest = json.load(f)

    # ── Validate set metadata ────────────────────────────────────────────────
    set_meta = manifest.get("set")
    if not set_meta or not set_meta.get("name"):
        print("[ERROR] manifest.json thiếu block 'set' hoặc 'set.name'")
        sys.exit(1)

    name = set_meta["name"].strip()
    code = (set_meta.get("code") or _slugify(name)).strip()
    source     = set_meta.get("source", "custom")
    year       = set_meta.get("year")
    difficulty = max(1, min(3, int(set_meta.get("difficulty", 1))))
    description = set_meta.get("description", "")

    print(f"\n=== Import Bộ đề: {name} (code: {code}) ===")
    print(f"    Source: {source} | Year: {year} | Difficulty: {difficulty}/3")
    if dry_run:
        print("    [DRY RUN — không thay đổi DB hay file]\n")

    # ── Audio split (optional) ───────────────────────────────────────────────
    audio_split = manifest.get("audio_split", [])
    if audio_split:
        print(f"\n  Step 0: Splitting {len(audio_split)} audio source(s)...")
        for split_job in audio_split:
            src_filename = split_job.get("source", "")
            src_path     = os.path.join(folder, src_filename)
            segments     = split_job.get("segments", [])
            if not src_filename or not segments:
                print(f"  [WARN] audio_split entry thiếu source hoặc segments — bỏ qua")
                continue
            if not os.path.isfile(src_path):
                print(f"  [ERROR] Source audio không tồn tại: {src_path}")
                sys.exit(1)
            try:
                _split_audio(src_path, segments, folder, dry_run)
            except RuntimeError as e:
                print(f"  [ERROR] {e}")
                sys.exit(1)
        if not dry_run:
            print(f"  Audio split done.\n")

    # ── Validate nội dung ────────────────────────────────────────────────────
    errors = []
    questions = manifest.get("questions", [])
    passages  = manifest.get("passages", [])
    listening = manifest.get("listening", [])

    for i, q in enumerate(questions):
        err = _validate_question(q, i)
        if err:
            errors.append(err)

    for i, p in enumerate(passages):
        err = _validate_passage(p, i)
        if err:
            errors.append(err)

    for i, item in enumerate(listening):
        err = _validate_listening(item, i)
        if err:
            errors.append(err)
        else:
            af = item.get("audio_file", "")
            if af and not os.path.isfile(os.path.join(folder, af)):
                errors.append(f"listening[{i}]: audio_file '{af}' không tồn tại trong folder")
            img = item.get("image_file", "")
            if img and not os.path.isfile(os.path.join(folder, img)):
                errors.append(f"listening[{i}]: image_file '{img}' không tồn tại trong folder")

    if errors:
        print(f"[ERROR] {len(errors)} lỗi validation:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    print(f"  Validation OK:")
    print(f"    Part 5 questions : {len(questions)}")
    print(f"    Passages (P6/P7) : {len(passages)}")
    print(f"    Listening        : {len(listening)}")

    if dry_run:
        print("\n[DRY RUN] Xong. Không có gì được thay đổi.")
        return

    # ── Connect DB ───────────────────────────────────────────────────────────
    import db as vf_db
    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        print("[ERROR] MONGO_URI chưa set trong .env")
        sys.exit(1)
    vf_db.init_db(mongo_uri)

    # ── Kiểm tra bộ đề đã tồn tại chưa ─────────────────────────────────────
    existing_set = vf_db.toeic_sets_col().find_one({"code": code})
    if existing_set and not overwrite:
        print(f"\n[WARN] Bộ đề '{code}' đã tồn tại.")
        print("  Dùng --overwrite để ghi đè, hoặc đổi code trong manifest.json")
        sys.exit(1)

    now = datetime.now(timezone.utc)
    part5_ids   = []
    part6_ids   = []
    part7_ids   = []
    listen_ids  = []

    # ── Insert Part 5 questions ──────────────────────────────────────────────
    print("\n  Inserting Part 5 questions...")
    q_inserted = q_skipped = 0
    for q in questions:
        stem = q["stem"].strip()
        existing = vf_db.toeic_questions_col().find_one({"stem": stem})
        if existing:
            # Thêm set_code vào record đã có
            vf_db.toeic_questions_col().update_one(
                {"_id": existing["_id"]},
                {"$addToSet": {"set_codes": code}},
            )
            part5_ids.append(existing["_id"])
            q_skipped += 1
        else:
            result = vf_db.toeic_questions_col().insert_one({
                "part":          5,
                "stem":          stem,
                "options":       q["options"],
                "correct_index": int(q["correct_index"]),
                "explanation":   q.get("explanation", ""),
                "grammar_point": q.get("grammar_point", ""),
                "difficulty":    max(1, min(3, int(q.get("difficulty", 1)))),
                "topic":         q.get("topic", "general"),
                "set_codes":     [code],
                "is_active":     True,
                "source":        "imported",
                "created_at":    now,
                "updated_at":    now,
            })
            part5_ids.append(result.inserted_id)
            q_inserted += 1
    print(f"    {q_inserted} inserted, {q_skipped} merged (already exist)")

    # ── Insert Passages (Part 6 & 7) ─────────────────────────────────────────
    print("  Inserting passages (Part 6/7)...")
    p_inserted = p_skipped = 0
    for p in passages:
        title = (p.get("title") or "").strip()
        texts = p.get("texts", [])
        part  = int(p["part"])

        # Tìm passage trùng theo title + part (nếu có title)
        existing = None
        if title:
            existing = vf_db.toeic_passages_col().find_one({"part": part, "title": title})

        # Chuẩn hóa questions — đảm bảo mỗi câu có id
        qs = []
        for q in p.get("questions", []):
            qs.append({
                "id":            q.get("id") or _gen_qid(),
                "stem":          q["stem"],
                "options":       q["options"],
                "correct_index": int(q["correct_index"]),
                "explanation":   q.get("explanation", ""),
            })

        if existing:
            vf_db.toeic_passages_col().update_one(
                {"_id": existing["_id"]},
                {"$addToSet": {"set_codes": code}},
            )
            (part6_ids if part == 6 else part7_ids).append(existing["_id"])
            p_skipped += 1
        else:
            result = vf_db.toeic_passages_col().insert_one({
                "part":       part,
                "type":       p.get("type", "single"),
                "title":      title,
                "texts":      texts,
                "questions":  qs,
                "topic":      p.get("topic", "general"),
                "difficulty": max(1, min(3, int(p.get("difficulty", 1)))),
                "set_codes":  [code],
                "is_active":  True,
                "source":     "imported",
                "created_at": now,
                "updated_at": now,
            })
            (part6_ids if part == 6 else part7_ids).append(result.inserted_id)
            p_inserted += 1
    print(f"    {p_inserted} inserted, {p_skipped} merged (already exist)")

    # ── Copy audio/image + Insert Listening ──────────────────────────────────
    print("  Copying audio/image files and inserting listening records...")
    l_inserted = l_skipped = 0
    for item in listening:
        audio_file = item["audio_file"]
        image_file = item.get("image_file", "")

        # Copy files
        saved_audio = _copy_media(audio_file, folder, AUDIO_DIR, dry_run=False)
        saved_image = ""
        if image_file:
            saved_image = _copy_media(image_file, folder, IMAGE_DIR, dry_run=False)

        # Tìm record trùng theo audio_file
        existing = vf_db.toeic_listening_col().find_one({"audio_file": saved_audio})
        if existing:
            vf_db.toeic_listening_col().update_one(
                {"_id": existing["_id"]},
                {"$addToSet": {"set_codes": code}},
            )
            listen_ids.append(existing["_id"])
            l_skipped += 1
            continue

        part = int(item["part"])
        doc = {
            "part":       part,
            "audio_file": saved_audio,
            "difficulty": max(1, min(3, int(item.get("difficulty", 1)))),
            "topic":      item.get("topic", "general"),
            "set_codes":  [code],
            "is_active":  True,
            "source":     "imported",
            "created_at": now,
            "updated_at": now,
        }

        if part == 1:
            doc["image_file"]    = saved_image
            doc["options"]       = item["options"]
            doc["correct_index"] = int(item["correct_index"])
            doc["explanation"]   = item.get("explanation", "")
        elif part == 2:
            doc["options"]       = item["options"]
            doc["correct_index"] = int(item["correct_index"])
            doc["explanation"]   = item.get("explanation", "")
        else:  # Part 3 / 4
            qs = []
            for q in item.get("questions", []):
                qs.append({
                    "id":            q.get("id") or _gen_qid(),
                    "stem":          q["stem"],
                    "options":       q["options"],
                    "correct_index": int(q["correct_index"]),
                    "explanation":   q.get("explanation", ""),
                })
            doc["transcript"] = item.get("transcript", "")
            doc["questions"]  = qs

        result = vf_db.toeic_listening_col().insert_one(doc)
        listen_ids.append(result.inserted_id)
        l_inserted += 1

    print(f"    {l_inserted} inserted, {l_skipped} merged (already exist)")

    # ── Upsert toeic_sets record ──────────────────────────────────────────────
    print("  Saving toeic_sets record...")
    set_doc = {
        "name":          name,
        "code":          code,
        "source":        source,
        "year":          year,
        "difficulty":    difficulty,
        "description":   description,
        "tags":          set_meta.get("tags", []),
        "part5_ids":     part5_ids,
        "part6_ids":     part6_ids,
        "part7_ids":     part7_ids,
        "listening_ids": listen_ids,
        "is_active":     True,
        "updated_at":    now,
    }
    if existing_set:
        vf_db.toeic_sets_col().update_one({"code": code}, {"$set": set_doc})
        print(f"    Bộ đề '{code}' đã được cập nhật.")
    else:
        set_doc["created_at"] = now
        vf_db.toeic_sets_col().insert_one(set_doc)
        print(f"    Bộ đề '{code}' đã được tạo mới.")

    # ── Summary ──────────────────────────────────────────────────────────────
    print("\n  === Kết quả ===")
    print(f"  Bộ đề  : {name}")
    print(f"  Code   : {code}")
    print(f"  Part 5 : {len(part5_ids)} câu")
    print(f"  Part 6 : {len(part6_ids)} passages")
    print(f"  Part 7 : {len(part7_ids)} passages")
    print(f"  Listen : {len(listen_ids)} items (P1-P4)")
    total = len(part5_ids) + len(part6_ids) + len(part7_ids) + len(listen_ids)
    print(f"  Tổng   : {total} items")
    print("\nHoan thanh!\n")


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Import bộ đề TOEIC từ thư mục chứa manifest.json và audio/image files."
    )
    parser.add_argument("folder", help="Đường dẫn thư mục chứa manifest.json")
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Validate mà không thay đổi DB hay copy file"
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Ghi đè bộ đề nếu code đã tồn tại (cập nhật IDs)"
    )
    args = parser.parse_args()

    if not os.path.isdir(args.folder):
        print(f"[ERROR] Không tìm thấy thư mục: {args.folder}")
        sys.exit(1)

    run_import(
        folder=os.path.abspath(args.folder),
        dry_run=args.dry_run,
        overwrite=args.overwrite,
    )
