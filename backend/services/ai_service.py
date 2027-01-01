"""
services/ai_service.py — VocabFlow Backend
Toàn bộ logic gọi Gemini AI được tập trung tại đây.
Route chỉ gọi các hàm của module này, không xử lý AI trực tiếp.
"""
import base64
import json
import logging
import re
from difflib import SequenceMatcher
import threading
from io import BytesIO

import requests
from docx import Document
from pypdf import PdfReader

logger = logging.getLogger(__name__)

# ── Cấu hình mặc định ─────────────────────────────────────────────────────────
_API_VERSION = "v1beta"
_DEFAULT_MODEL = "gemini-2.0-flash"
# Models thử theo thứ tự cho pronunciation (audio inline).
# Admin có thể override model đầu tiên qua DB config "gemini_pronunciation_model".
_AUDIO_MODELS = [
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
]

# ── Key Rotation ──────────────────────────────────────────────────────────────
_key_lock = threading.Lock()
_key_index = 0          # con trỏ xoay vòng cho chat/analyze (thread-safe)
_pronun_key_index = 0   # con trỏ riêng cho pronunciation


def _get_all_keys() -> list:
    """
    Lấy danh sách tất cả API keys.
    Ưu tiên: DB config (gemini_api_keys) → DB config (gemini_api_key) → env var.
    Đọc từ DB mỗi lần gọi để phản ánh thay đổi admin ngay lập tức (không cần restart).
    """
    try:
        from utils import get_config_value
        multi = get_config_value("gemini_api_keys", "").strip()
        if multi:
            keys = [k.strip() for k in multi.split(",") if k.strip()]
            if keys:
                return keys
        single = get_config_value("gemini_api_key", "").strip()
        if single:
            return [single]
    except Exception:
        pass
    # Fallback về env var
    from config import Config
    keys = Config.GEMINI_API_KEYS
    return keys if keys else ([Config.GEMINI_API_KEY] if Config.GEMINI_API_KEY else [])


def _get_next_key() -> str:
    """Lấy key tiếp theo theo vòng tròn (thread-safe)."""
    global _key_index
    keys = _get_all_keys()
    if not keys:
        return ""
    with _key_lock:
        key = keys[_key_index % len(keys)]
        _key_index = (_key_index + 1) % len(keys)
    return key


def _get_pronunciation_keys() -> list:
    """
    Keys riêng cho pronunciation check.
    Ưu tiên: gemini_pronunciation_key (DB config) → fallback về main pool.
    Admin có thể cấu hình key riêng tránh rate-limit chung với chat.
    Hỗ trợ nhiều key cách nhau dấu phẩy: "key1,key2,key3".
    """
    try:
        from utils import get_config_value
        pkey = get_config_value("gemini_pronunciation_key", "").strip()
        if pkey:
            keys = [k.strip() for k in pkey.split(",") if k.strip()]
            if keys:
                return keys
    except Exception:
        pass
    return _get_all_keys()


def _get_next_pronunciation_key() -> str:
    """Key tiếp theo cho pronunciation (thread-safe, pool riêng)."""
    global _pronun_key_index
    keys = _get_pronunciation_keys()
    if not keys:
        return ""
    with _key_lock:
        key = keys[_pronun_key_index % len(keys)]
        _pronun_key_index = (_pronun_key_index + 1) % len(keys)
    return key


# ── Hàm nội bộ ────────────────────────────────────────────────────────────────

def _call_gemini_api(contents: list, api_key: str, model_name: str,
                     timeout: int = 60) -> str:
    """
    Gọi Gemini API và trả về chuỗi text từ response.
    Raises RuntimeError nếu API lỗi hoặc trả về kết quả trống.
    timeout: giây chờ; mặc định 60s (đủ cho PDF/image), tăng lên 90 cho audio payload lớn.
    """
    if not api_key:
        raise ValueError("Lỗi: Chưa có API Key.")

    endpoint = (
        f"https://generativelanguage.googleapis.com/{_API_VERSION}"
        f"/models/{model_name}:generateContent"
    )
    response = requests.post(
        endpoint,
        json={"contents": contents},
        params={"key": api_key},
        timeout=timeout,
    )

    if response.status_code == 429:
        raise RuntimeError("__RATE_LIMITED__")
    if response.status_code == 404:
        raise RuntimeError(f"__MODEL_NOT_FOUND__ '{model_name}'")
    if response.status_code == 400:
        # Bad request — thường do payload sai (mime type, format audio...)
        try:
            err_detail = response.json().get("error", {}).get("message", "")
        except Exception:
            err_detail = response.text[:200]
        raise RuntimeError(f"__BAD_REQUEST__ {err_detail}")
    response.raise_for_status()

    data = response.json()
    if "candidates" in data and data["candidates"]:
        candidate = data["candidates"][0]
        # Kiểm tra finishReason để phát hiện content bị block
        finish_reason = candidate.get("finishReason", "STOP")
        if finish_reason not in ("STOP", "MAX_TOKENS"):
            raise RuntimeError(f"__BLOCKED__ finishReason={finish_reason}")
        return candidate["content"]["parts"][0]["text"]

    raise RuntimeError("AI trả về kết quả trống.")


def _call_with_rotation(contents: list, model_name: str, timeout: int = 120) -> str:
    """
    Gọi Gemini API với xoay vòng key tự động khi bị rate-limit (429).
    Thử tất cả keys trước khi báo lỗi.
    timeout: mặc định 120s để đủ thời gian cho phân tích văn bản dài.
    """
    import requests as _req

    keys = _get_all_keys()
    if not keys:
        raise ValueError("Chưa cấu hình Gemini API Key.")

    last_timeout = False
    for attempt in range(len(keys)):
        key = _get_next_key()
        try:
            return _call_gemini_api(contents, key, model_name, timeout=timeout)
        except (_req.exceptions.Timeout, _req.exceptions.ReadTimeout,
                _req.exceptions.ConnectTimeout) as e:
            # Timeout — thử key tiếp (có thể key khác qua datacenter khác nhanh hơn)
            logger.warning(f"Key #{attempt+1} timeout ({timeout}s), thử key tiếp...")
            last_timeout = True
            continue
        except RuntimeError as e:
            if "__RATE_LIMITED__" in str(e):
                logger.warning(f"Key #{attempt+1} bị rate-limit, thử key tiếp theo...")
                continue
            raise

    if last_timeout:
        raise RuntimeError(
            f"__TIMEOUT__ Gemini API không phản hồi trong {timeout}s. "
            "Thử lại với văn bản ngắn hơn hoặc kiểm tra kết nối mạng."
        )
    raise RuntimeError(f"Tất cả {len(keys)} API key đều bị rate-limit. Thử lại sau ít phút.")


def _resolve_model() -> str:
    """Lấy model từ DB config, fallback về _DEFAULT_MODEL."""
    from utils import get_config_value
    return get_config_value("gemini_model", _DEFAULT_MODEL).strip() or _DEFAULT_MODEL


def _resolve_audio_models() -> list:
    """
    Danh sách model thử cho pronunciation, theo thứ tự ưu tiên.
    Admin có thể đặt model ưu tiên qua DB config "gemini_pronunciation_model".
    """
    models = list(_AUDIO_MODELS)  # copy default list
    try:
        from utils import get_config_value
        custom = get_config_value("gemini_pronunciation_model", "").strip()
        if custom and custom not in models:
            models.insert(0, custom)  # đưa custom model lên đầu
        elif custom and custom in models:
            models.remove(custom)
            models.insert(0, custom)
    except Exception:
        pass
    return models


def _resolve_config(api_key: str, model_name: str) -> tuple[str, str]:
    """
    Đọc api_key và model_name từ DB config.
    Giữ lại để tương thích với code cũ — nội bộ mới dùng _call_with_rotation.
    """
    from utils import get_config_value
    resolved_key = get_config_value("gemini_api_key", api_key).strip() or api_key
    resolved_model = get_config_value("gemini_model", model_name).strip() or model_name
    return resolved_key, resolved_model


# ── Public API ─────────────────────────────────────────────────────────────────

def generate_chat_response(history: list, new_message: str) -> str:
    """Sinh phản hồi chat từ AI dựa trên lịch sử trò chuyện."""
    system_instruction = (
        "Bạn là một AI Coach chuyên nghiệp về tiếng Anh, tên là VocabFlow Coach. "
        "Hãy trả lời ngắn gọn, thân thiện và sử dụng tiếng Việt. "
        "Tập trung vào việc giải thích ngữ pháp, từ vựng và khuyến khích người dùng luyện tập."
    )

    model_name = _resolve_model()

    gemini_history = []
    for msg in history:
        role = "user" if msg["role"] == "user" else "model"
        if msg["content"] and msg["content"].startswith("Xin chào"):
            continue
        gemini_history.append({"role": role, "parts": [{"text": msg["content"]}]})

    gemini_history.append({"role": "user", "parts": [{"text": new_message}]})

    if gemini_history:
        first_text = gemini_history[0]["parts"][0]["text"]
        gemini_history[0]["parts"][0]["text"] = (
            f"[SYSTEM INSTRUCTION: {system_instruction}] {first_text}"
        )

    return _call_with_rotation(gemini_history, model_name)


def generate_word_list(raw_text_or_image_data, is_image: bool = False, mime_type: str = None) -> list:
    """Trích xuất danh sách từ vựng từ văn bản hoặc hình ảnh.
    Tự retry với text ngắn hơn nếu bị timeout lần đầu.
    """
    system_instruction = (
        "Bạn là một công cụ trích xuất từ vựng chuyên nghiệp. "
        "Nhiệm vụ: Phân tích nội dung được cung cấp và trích xuất các từ vựng tiếng Anh quan trọng. "
        "Yêu cầu: Với mỗi từ BẮT BUỘC cung cấp phiên âm IPA chuẩn VÀ từ loại. "
        "Định dạng đầu ra: Mảng JSON (JSON Array) thuần túy, không có markdown. "
        "Từ loại (type) dùng viết tắt: n. v. adj. adv. prep. conj. phr. "
        'Cấu trúc mỗi từ: {"word":"...","type":"n.","ipa":"/.../","meaning":"...","example_en":"...","example_vi":"..."}'
    )

    model_name = _resolve_model()

    def _build_contents(text_data):
        parts = []
        if is_image:
            parts.append({
                "text": f"[SYSTEM INSTRUCTION: {system_instruction}]\n\n"
                        "Hãy nhìn vào hình ảnh này và trích xuất từ vựng tiếng Anh xuất hiện trong đó."
            })
            parts.append({"inline_data": {"mime_type": mime_type, "data": text_data}})
        else:
            parts.append({
                "text": (
                    f"[SYSTEM INSTRUCTION: {system_instruction}]\n\n"
                    f"Trích xuất từ văn bản sau:\n---\n{text_data}\n---"
                )
            })
        return [{"role": "user", "parts": parts}]

    # Thử lần 1 với full text, lần 2 với text rút gọn nếu timeout
    text_limits = [None] if is_image else [None, 10000, 4000]
    last_error = None

    for limit in text_limits:
        data = raw_text_or_image_data
        if limit and not is_image and len(data) > limit:
            data = data[:limit]
            logger.warning(f"generate_word_list: retry với text rút gọn {limit} ký tự do timeout trước đó")

        contents = _build_contents(data)
        try:
            json_response_text = _call_with_rotation(contents, model_name)
        except RuntimeError as e:
            last_error = e
            if "__TIMEOUT__" in str(e) and not is_image and limit != text_limits[-1]:
                logger.warning(f"Timeout với {len(data)} chars, thử lại với text ngắn hơn...")
                continue  # thử lại với text ngắn hơn
            raise

        try:
            match = re.search(r"\[.*\]", json_response_text, re.DOTALL)
            if match:
                return json.loads(match.group(0))
            return json.loads(json_response_text)
        except json.JSONDecodeError as e:
            logger.error(f"Lỗi JSON parse: {e}. Raw response: {json_response_text[:300]}")
            raise RuntimeError("AI trả về định dạng không đúng chuẩn JSON.")

    raise last_error or RuntimeError("Không thể phân tích văn bản.")


def _chan_diem_khi_sai_tu(ket_qua: dict, word: str) -> dict:
    """AI được cho biết trước từ mục tiêu nên hay khen cả khi đọc sai từ: so lại với từ nó nghe được."""
    if "heard" not in ket_qua:
        return ket_qua
    gon = lambda s: re.sub(r"[^a-z0-9]", "", str(s or "").lower())
    nghe, dich = gon(ket_qua["heard"]), gon(word)
    # 0.6: lệch một hai âm vẫn để AI tự chấm, từ khác hẳn thì chặn
    if dich and SequenceMatcher(None, nghe, dich).ratio() < 0.6:
        ket_qua["score"] = min(int(ket_qua.get("score") or 0), 30)
        ket_qua["overall"] = "Cần cải thiện"
        ket_qua["correct"] = ""
        ket_qua["errors"] = (f'Nghe như bạn đọc "{ket_qua["heard"]}", chưa phải "{word}".'
                             if nghe else "Chưa nghe rõ từ nào. Đọc to và gần micro hơn.")
    return ket_qua


def check_pronunciation(word: str, audio_bytes: bytes, ipa: str = "") -> dict:
    """
    Phân tích phát âm từ audio bytes bằng Gemini multimodal.
    Tự động thử nhiều model theo thứ tự ưu tiên (xem _AUDIO_MODELS).
    Ưu tiên key pool riêng (gemini_pronunciation_key) trước khi fallback về main pool.
    """
    # Xác định MIME type từ magic bytes
    if audio_bytes[:4] == b"OggS":
        mime = "audio/ogg"
    elif audio_bytes[:4] in (b"RIFF", b"riff"):
        mime = "audio/wav"
    elif audio_bytes[4:8] == b"ftyp":
        mime = "audio/mp4"  # iPhone
    else:
        mime = "audio/webm"  # default (webm starts with EBML \x1aE\xdf\xa3)

    ipa_hint = f" (IPA chuẩn: {ipa})" if ipa else ""
    prompt = (
        'Bạn là giáo viên phát âm tiếng Anh. Hãy nghe audio.\n'
        'Bước 1: ghi vào "heard" đúng từ tiếng Anh bạn thực sự nghe được. Không đoán theo từ mục tiêu; '
        'không nghe rõ thì để rỗng.\n'
        f'Bước 2: so với từ mục tiêu "{word}"{ipa_hint}. Nếu nghe ra từ khác thì score không quá 30.\n'
        'Trả về JSON thuần (không markdown, không giải thích), nhận xét viết tiếng Việt có dấu:\n'
        '{"heard":"<từ nghe được>","score":<0-100>,"overall":"<Xuất sắc|Tốt|Khá|Cần cải thiện>",'
        '"correct":"<điểm đúng>","errors":"<lỗi cụ thể hoặc rỗng>",'
        '"tip":"<1 mẹo ngắn>","phonetic_feedback":"<phân tích âm tiết>"}'
    )

    contents = [{
        "role": "user",
        "parts": [
            {"inline_data": {"mime_type": mime, "data": base64.b64encode(audio_bytes).decode("utf-8")}},
            {"text": prompt},
        ],
    }]

    keys = _get_pronunciation_keys()
    if not keys:
        raise ValueError("Chưa cấu hình Gemini API Key.")

    models_to_try = _resolve_audio_models()
    result_text = None
    last_error = "Không xác định"

    for model_attempt, audio_model in enumerate(models_to_try):
        model_failed = False
        for attempt in range(len(keys)):
            key = _get_next_pronunciation_key()
            try:
                result_text = _call_gemini_api(contents, key, audio_model, timeout=12)
                if model_attempt > 0:
                    logger.info(f"Pronunciation thành công với model '{audio_model}' (attempt #{model_attempt+1})")
                break
            except Exception as e:
                err_str = str(e)
                last_error = err_str

                if "__RATE_LIMITED__" in err_str:
                    logger.warning(f"[Pronun] Model '{audio_model}' key #{attempt+1}/{len(keys)} rate-limit, thử key tiếp...")
                    continue  # thử key tiếp trong cùng model

                # Mọi lỗi khác (404 model not found, 400 bad request, network, ...):
                # bỏ model này, thử model tiếp theo
                logger.warning(
                    f"[Pronun] Model '{audio_model}' key #{attempt+1} lỗi [{type(e).__name__}]: "
                    f"{err_str[:120]} → thử model tiếp theo"
                )
                model_failed = True
                break

        if result_text is not None:
            break
        if model_failed:
            continue  # model lỗi hẳn, thử model tiếp ngay

    if result_text is None:
        raise RuntimeError(
            f"Không có model/key pronunciation nào khả dụng sau {len(models_to_try)} models × {len(keys)} keys. "
            f"Lỗi cuối: {last_error[:120]}. "
            "Kiểm tra Admin → API Keys và thử cấu hình 'gemini_pronunciation_model'."
        )

    # Trích xuất JSON robust — xử lý cả khi Gemini wrap trong markdown code block
    clean = re.sub(r"```(?:json)?\s*", "", result_text).replace("```", "").strip()
    match = re.search(r"\{.*\}", clean, re.DOTALL)
    if match:
        clean = match.group(0)

    try:
        return _chan_diem_khi_sai_tu(json.loads(clean), word)
    except json.JSONDecodeError:
        logger.error(f"check_pronunciation JSON parse thất bại. Raw: {result_text[:300]}")
        return {
            "score": 0,
            "overall": "Không phân tích được",
            "correct": "",
            "errors": "AI không trả về kết quả hợp lệ. Vui lòng thử lại.",
            "tip": "Đảm bảo micro hoạt động và phát âm rõ ràng.",
            "phonetic_feedback": "",
        }


def extract_text_from_file(file_storage) -> str | None:
    """Trích xuất text từ file PDF, DOCX, hoặc TXT."""
    filename = file_storage.filename
    data = file_storage.read()

    if filename.lower().endswith(".pdf"):
        try:
            reader = PdfReader(BytesIO(data))
            text = ""
            for page in reader.pages:
                text += page.extract_text() or ""
            return text.strip()
        except Exception as e:
            logger.error(f"Lỗi trích xuất PDF: {e}")
            return None

    elif filename.lower().endswith(".docx"):
        try:
            document = Document(BytesIO(data))
            text = "\n".join([p.text for p in document.paragraphs])
            return text.strip()
        except Exception as e:
            logger.error(f"Lỗi trích xuất DOCX: {e}")
            return None

    elif filename.lower().endswith(".txt"):
        try:
            return data.decode("utf-8").strip()
        except Exception as e:
            logger.error(f"Lỗi đọc TXT: {e}")
            return None

    return None
