"""Modular AI-powered Receipt OCR & Product Matching for Neema Shop."""

import base64
import difflib
import io
import json
import os
import urllib.error
import urllib.request

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


def _sniff_mime_type(image_bytes: bytes, fallback: str) -> str:
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if image_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(image_bytes) >= 12 and image_bytes[:4] == b"RIFF" and image_bytes[8:12] == b"WEBP":
        return "image/webp"
    return fallback


def validate_and_optimize_image(image_bytes: bytes, filename: str) -> tuple[bytes, str, str | None]:
    """Validate image format/size and optimize (resize/compress) if Pillow is available."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext and ext not in ALLOWED_EXTENSIONS:
        return b"", "", "Unsupported image format. Please upload a JPG, JPEG, PNG, or WEBP image."
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        return b"", "", "Image is empty or exceeds the 10 MB size limit."

    fallback_mime = "image/png" if ext == ".png" else ("image/webp" if ext == ".webp" else "image/jpeg")
    mime_type = _sniff_mime_type(image_bytes, fallback_mime)
    try:
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        max_dim = 1600
        if max(img.size) > max_dim:
            img.thumbnail((max_dim, max_dim))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85, optimize=True)
        return out.getvalue(), "image/jpeg", None
    except ImportError:
        return image_bytes, mime_type, None
    except Exception as exc:
        return b"", "", f"Invalid or corrupted image file: {exc}"


def _get_gemini_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rel_path in (os.path.join("data", "sync_settings.json"), "config.json"):
        cfg_path = os.path.join(base_dir, rel_path)
        if os.path.exists(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8") as f:
                    key = str(json.load(f).get("gemini_api_key", "")).strip()
                    if key:
                        return key
            except Exception:
                pass
    return ""


def extract_receipt_with_ai(image_bytes: bytes, mime_type: str) -> tuple[dict | None, str | None]:
    """Call Gemini Vision API using backend-only GEMINI_API_KEY to extract structured receipt data."""
    api_key = _get_gemini_api_key()
    if not api_key:
        return None, "Receipt AI is not configured on the server (missing GEMINI_API_KEY)."

    b64_data = base64.b64encode(image_bytes).decode("utf-8")
    prompt = (
        "You are a retail receipt/invoice parser. Extract structured purchase data from this image "
        "(printed or handwritten). Return ONLY valid JSON with no markdown fences, matching this schema:\n"
        "{\n"
        '  "supplier": "string or empty",\n'
        '  "purchase_date": "YYYY-MM-DD or empty",\n'
        '  "receipt_total": 0.0,\n'
        '  "items": [\n'
        '    {"name": "Product Name", "qty": 1.0, "unit_price": 0.0, "total": 0.0}\n'
        "  ]\n"
        "}\n"
        "If a field is unreadable, use empty string or 0. Ensure qty * unit_price ≈ total where possible."
    )

    def _build_payload(use_json_mime: bool) -> dict:
        gen_cfg = {"temperature": 0.1}
        if use_json_mime:
            gen_cfg["responseMimeType"] = "application/json"
        return {
            "contents": [{
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": b64_data}},
                ]
            }],
            "generationConfig": gen_cfg,
        }

    preferred_models = [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
        "gemini-3.6-flash",
        "gemini-3.1-flash-lite",
        "gemini-3-flash-preview",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
    ]
    models_to_try = list(preferred_models)
    try:
        list_req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}")
        with urllib.request.urlopen(list_req, timeout=15) as lr:
            mdata = json.loads(lr.read().decode("utf-8"))
        avail = [
            m["name"].replace("models/", "")
            for m in mdata.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m.get("name", "").lower()
        ]
        avail_set = set(avail)
        if avail_set:
            filtered = [m for m in preferred_models if m in avail_set]
            # Append other general text/vision flash models (excluding tts, image-gen, transcribe, computer-use)
            extras = [
                m for m in avail
                if m not in filtered
                and "flash" in m
                and not any(bad in m for bad in ("tts", "image", "transcribe", "computer-use", "banana"))
            ]
            combined = filtered + extras
            if combined:
                models_to_try = combined
    except urllib.error.HTTPError as e:
        try:
            err_msg = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
        except Exception:
            err_msg = ""
        if "api key" in err_msg.lower():
            return None, f"Gemini API key error: {err_msg}"
    except Exception:
        pass

    last_err = None
    for model_name in models_to_try:
        for use_json_mime in (True, False):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
            req = urllib.request.Request(
                url,
                data=json.dumps(_build_payload(use_json_mime)).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                candidates = body.get("candidates") or []
                if not candidates:
                    last_err = "AI returned no candidates for this image."
                    break
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts).strip()
                if text.startswith("```"):
                    lines = text.splitlines()
                    if lines and lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].strip() == "```":
                        lines = lines[:-1]
                    text = "\n".join(lines).strip()
                parsed = json.loads(text)
                if not isinstance(parsed, dict) or "items" not in parsed:
                    return None, "Could not interpret receipt structure from the image."
                return parsed, None
            except urllib.error.HTTPError as e:
                detail = ""
                try:
                    detail = json.loads(e.read().decode("utf-8")).get("error", {}).get("message", "")
                except Exception:
                    pass
                if "api key" in detail.lower() or e.code in (401, 403):
                    return None, f"Gemini API auth error: {detail or f'HTTP {e.code}'}"
                last_err = f"AI service error (HTTP {e.code}) on {model_name}: {detail}" if detail else f"AI service error (HTTP {e.code}) on {model_name}."
                if e.code == 400 and use_json_mime:
                    continue  # Retry same model without responseMimeType
                if e.code in (400, 404, 429, 500, 503):
                    break  # Try next model
                return None, last_err
            except Exception as e:
                last_err = f"Failed to process receipt: {e}"
                break
    return None, last_err or "AI service error. Please try again."


def match_products(items: list[dict], db_products: list[dict]) -> list[dict]:
    """Match extracted item names against existing inventory products without creating duplicates."""
    matched = []
    for item in items or []:
        raw_name = str(item.get("name", "")).strip()
        qty = float(item.get("qty") or 0)
        unit_price = float(item.get("unit_price") or 0)
        total = float(item.get("total") or round(qty * unit_price, 2))

        best_prod = None
        best_score = 0.0
        low_raw = raw_name.lower()

        for prod in db_products:
            p_name = str(prod.get("name", "")).strip()
            low_p = p_name.lower()
            if not low_p:
                continue
            if low_raw == low_p:
                best_prod, best_score = prod, 1.0
                break
            score = difflib.SequenceMatcher(None, low_raw, low_p).ratio()
            if low_raw in low_p or low_p in low_raw:
                score = max(score, 0.82)
            if score > best_score:
                best_score = score
                best_prod = prod

        is_matched = best_prod is not None and best_score >= 0.65
        matched.append({
            "extracted_name": raw_name,
            "matched_product_id": best_prod["id"] if is_matched else None,
            "matched_product_name": best_prod["name"] if is_matched else "",
            "match_confidence": round(best_score, 2),
            "is_matched": is_matched,
            "qty": qty,
            "unit_price": unit_price,
            "total": total,
        })
    return matched
