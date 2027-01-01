"""Cửa để bot nhập từ mới vào VocabFlow và hỏi còn bao nhiêu từ cần học.

Biến môi trường:
  BOT_API_KEY    chuỗi bí mật, trùng KHOA_WEB trong Script Properties của bot
  BOT_USER_EMAIL email tài khoản VocabFlow nhận từ

POST /api/bot/nhap-tu  {"tu": [{"tu", "nghia", "bo", "day"}]}
Gửi lại cả danh sách bao nhiêu lần cũng được: từ đã nhập một lần thì không nhập nữa
(kể cả khi đã sửa hay xoá trên web).
"""
import hashlib
import hmac
import os
import re
from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request

import db
from extensions import limiter

bot_nhap_bp = Blueprint("bot_nhap", __name__)
TOI_DA_TU = 3000
_LOAI = re.compile(r"\s*\((n|v|adj|adv|phr|prep|conj|pron)[^)]*\)\s*$", re.I)
_PHIEN_AM = re.compile(r"\s*/([^/]+)/\s*$")


def _tach(chu):
    """'borrow (v) /ˈbɒrəʊ/' -> ('borrow', '/ˈbɒrəʊ/')."""
    chu = " ".join(str(chu or "").split())
    ipa = ""
    khop = _PHIEN_AM.search(chu)
    if khop:
        ipa, chu = f"/{khop.group(1)}/", chu[:khop.start()]
    return _LOAI.sub("", chu).strip(), ipa


def _ten_bo(m):
    bo = str(m.get("bo") or "").strip()[:60] or "Từ của bot"
    day = str(m.get("day") or "").strip()[:6]
    return f"{bo} · Day {day}" if day and day != "0" else bo


@bot_nhap_bp.post("/api/bot/nhap-tu")
@limiter.limit("30 per minute; 300 per hour")  # cửa mở ra mạng, chặn dò khoá
def nhap_tu():
    khoa = os.getenv("BOT_API_KEY", "")
    if not khoa or not hmac.compare_digest(request.headers.get("X-Bot-Key", "").encode(), khoa.encode()):
        return jsonify(ok=False, loi="Sai khoá."), 403
    nguoi = db.users_col().find_one({"username": os.getenv("BOT_USER_EMAIL", ""), "login_type": "email"})
    if not nguoi:
        return jsonify(ok=False, loi="Web chưa cài đúng BOT_USER_EMAIL."), 503
    ds = (request.get_json(silent=True) or {}).get("tu")
    if not isinstance(ds, list) or len(ds) > TOI_DA_TU:
        return jsonify(ok=False, loi="Danh sách từ không đúng."), 400

    uid = nguoi["_id"]
    so_da_nhap = db.get_db().bot_da_nhap
    da_nhap = {r["khoa"] for r in so_da_nhap.find({"user_id": uid})}
    theo_bo, khoa_moi, trong_lan = {}, [], {}
    for m in ds:
        if not isinstance(m, dict):
            continue
        tu, ipa = _tach(m.get("tu"))
        nghia = " ".join(str(m.get("nghia") or "").split())
        k = tu.lower()
        loai = _LOAI.search(_PHIEN_AM.sub("", " ".join(str(m.get("tu") or "").split())))
        ghi_loai = f"{loai.group(0).strip()} {nghia}" if loai and not nghia.startswith("(") else nghia
        if k in trong_lan:  # cùng một từ ở hai dòng (danh từ, động từ): gộp nghĩa, đừng bỏ
            the, nghia_co_loai = trong_lan[k]
            if nghia and nghia not in the["meaning"]:
                the["meaning"] = f"{nghia_co_loai}; {ghi_loai}"[:300]
                trong_lan[k] = (the, the["meaning"])
            continue
        if not tu or not nghia or k in da_nhap:
            continue
        da_nhap.add(k)
        khoa_moi.append(k)
        the = {
            "id": "bot-" + hashlib.sha1(f"{uid}|{k}".encode()).hexdigest()[:16],
            "word": tu[:100], "ipa": ipa[:100], "meaning": nghia[:300],
            "example": {"en": "", "vi": ""},
        }
        theo_bo.setdefault(_ten_bo(m), []).append(the)
        trong_lan[k] = (the, ghi_loai)

    for ten, tu_moi in theo_bo.items():
        cu = db.decks_col().find_one({"user_id": uid, "name": ten, "tu_bot": True})
        if cu:
            db.decks_col().update_one({"_id": cu["_id"]}, {"$set": {
                "words": cu.get("words", []) + tu_moi, "updated_at": datetime.utcnow()}})
        else:
            db.decks_col().insert_one({
                "user_id": uid, "name": ten, "words": tu_moi, "tu_bot": True,
                "is_public": False, "downloads": 0, "share_status": "private", "update_history": [],
                "created_at": datetime.utcnow(), "updated_at": datetime.utcnow()})
    # Ghi sổ sau khi đã lưu bộ từ: lỗi giữa chừng thì lần sau gửi lại, không mất từ.
    for k in khoa_moi:
        so_da_nhap.insert_one({"user_id": uid, "khoa": k})

    return jsonify(ok=True, moi=len(khoa_moi), bo=sorted(theo_bo), **_tinh_hinh(uid))


def _tinh_hinh(uid):
    """den_han: từ đến hạn ôn. chua_hoc: từ bot nhập mà chưa bấm học lần nào."""
    hom_nay = (datetime.utcnow() + timedelta(hours=7)).strftime("%Y-%m-%d")
    lich = {r["word_id"]: r for r in db.get_db().srs_progress.find({"user_id": uid})}
    chua_hoc = sum(1 for bo in db.decks_col().find({"user_id": uid, "tu_bot": True})
                   for w in bo.get("words", []) if w.get("id") not in lich)
    den_han = sum(1 for r in lich.values() if r.get("nextReview") and r["nextReview"] <= hom_nay)
    return {"den_han": den_han, "chua_hoc": chua_hoc}
