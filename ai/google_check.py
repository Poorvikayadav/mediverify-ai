"""Wrapper mode: OCR text vs expected medicine name."""
import difflib
import json
import os
import re
import urllib.parse
import urllib.request

STOP = {"TABLET","TABLETS","CAPSULE","CAPSULES","MG","MCG","ML","IP","BP","USP",
        "BATCH","EXP","MFG","MRP","FOR","AND","THE","USE","ONLY","KEEP","AWAY",
        "FROM","CHILDREN","STORE","COOL","DRY","PLACE","PHARMA","LABORATORIES",
        "LIMITED","LTD","PVT","INDIA","EACH","CONTAINS","WRAPPER","LOOSE",
        "CADILA","CIPLA","SUN","MANKIND","ALKEM","TORRENT","LUPIN","ZYDUS",
        "INTAS","MACLEODS","ARISTO","GLENMARK","ABBOTT","PFIZER","GSK"}

def google_url(name):
    q = urllib.parse.quote_plus(f"{name} tablet medicine")
    return f"https://www.google.com/search?q={q}"

def _ai_clean(text):
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key or not text:
        return ""
    prompt = ("From this OCR text of a medicine strip, reply ONLY the "
              "medicine name with strength, example: Dolo 650. "
              "Ignore company names. If none, reply NONE.\nOCR: " + text)
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    url = ("https://generativelanguage.googleapis.com/v1beta/models/"
           f"gemini-2.0-flash:generateContent?key={key}")
    try:
        req = urllib.request.Request(url, data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.load(r)
        ans = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        return "" if ans.upper().startswith("NONE") else ans
    except Exception:
        return ""

def _guess(text):
    text = text or ""
    # Brand with number like Dolo-650 is best clue
    m = re.search(r"\b([A-Za-z][A-Za-z]{2,})[- ](\d{2,4})\b", text)
    if m and m.group(1).upper() not in STOP:
        return f"{m.group(1).title()} {m.group(2)}"
    m = re.search(r"\b([A-Za-z][A-Za-z\-]{2,})\s+(?:TABLETS?|CAPSULES?)\b", text, re.I)
    if m and m.group(1).upper() not in STOP:
        return m.group(1).title()
    words = re.findall(r"[A-Za-z][A-Za-z\-]{2,}|\d+(?:\.\d+)?", text)
    seen = {}
    for w in words:
        if w.upper() not in STOP and len(w) >= 4:
            seen[w.upper()] = seen.get(w.upper(), 0) + 1
    return max(seen, key=seen.get).title() if seen else ""

def _matches_typed(typed, text):
    ocr_words = [w.upper() for w in re.findall(r"[A-Za-z]{3,}", text or "")]
    # Also joined text: DOLO650 contains DOLO
    joined = re.sub(r"[^A-Z]", "", (text or "").upper())
    for word in re.findall(r"[A-Za-z]{3,}", typed or ""):
        w = word.upper()
        if w in STOP:
            continue
        if w in ocr_words or w in joined:
            return True
        if difflib.get_close_matches(w, ocr_words, n=1, cutoff=0.82):
            return True
        return False
    return False

def identify(wrapper_text, typed=""):
    if typed and _matches_typed(typed, wrapper_text):
        name = typed.title()
    else:
        name = _ai_clean(wrapper_text) or _guess(wrapper_text)
    if not name:
        return {"name": "", "confidence": 0, "imprint": wrapper_text,
                "reliable": False, "google_url": "",
                "reason": "I could not read a medicine name on the wrapper."}
    return {"name": name, "confidence": 0.9, "imprint": wrapper_text,
            "reliable": True, "reason": "", "google_url": google_url(name)}