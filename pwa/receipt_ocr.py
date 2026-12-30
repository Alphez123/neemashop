"""Modular AI-powered Receipt OCR & Product Matching for Neema Shop."""

import base64
import difflib
import io
import json
import os
import urllib.error
import urllib.request

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


def validate_and_optimize_image(image_bytes: bytes, filename: str) -> tuple[bytes, str, str | None]:
    """Validate image format/size and optimize (resize/compress) if Pillow is available."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return b"", "", "Unsupported image format. Please upload a JPG, JPEG, or PNG image."
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        return b"", "", "Image is empty or exceeds the 10 MB size limit."

    mime_type = "image/png" if ext == ".png" else "image/jpeg"
    try:
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "P"):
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


def extract_receipt_with_ai(image_bytes: bytes, mime_type: str) -> tuple[dict | None, str | None]:
    """Call Gemini Vision API using backend-only GEMINI_API_KEY to extract structured receipt data."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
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

    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inline_data": {"mime_type": mime_type, "data": b64_data}},
            ]
        }],
        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
    }

    preferred_models = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
        "gemini-1.5-flash",
    ]
    models_to_try = list(preferred_models)
    try:
        list_req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}")
        with urllib.request.urlopen(list_req, timeout=15) as lr:
            mdata = json.loads(lr.read().decode("utf-8"))
        avail = {
            m["name"].replace("models/", "")
            for m in mdata.get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m.get("name", "").lower()
        }
        if avail:
            filtered = [m for m in preferred_models if m in avail]
            if filtered:
                models_to_try = filtered
    except Exception:
        pass

    last_err = None
    for model_name in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            text = body["candidates"][0]["content"]["parts"][0]["text"].strip()
            if text.startswith("```"):
                text = text.strip("`").lstrip("json").strip()
            parsed = json.loads(text)
            if not isinstance(parsed, dict) or "items" not in parsed:
                return None, "Could not interpret receipt structure from the image."
            return parsed, None
        except urllib.error.HTTPError as e:
            last_err = f"AI service error (HTTP {e.code}) on {model_name}."
            if e.code in (400, 404, 429, 500, 503):
                continue
            return None, f"AI service error (HTTP {e.code}). Please try again."
        except Exception as e:
            last_err = f"Failed to process receipt: {e}"
            continue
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
