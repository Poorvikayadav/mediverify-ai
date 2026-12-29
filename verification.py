"""Rules that compare the AI result with the prescribed medicine."""
import re

DISCLAIMER = ("An image cannot confirm that a medicine is safe or genuine. "
              "Always check the label and ask your pharmacist or doctor.")


def _clean(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def split_name(name, strength=""):
    """'Demoxin 5 mg' -> ('demoxin', '5'). A separate strength field wins."""
    match = re.search(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g)?\s*$", name.strip(), re.I)
    number = match.group(1) if match else ""
    base = name.strip()[:match.start()] if match else name
    given = re.search(r"\d+(?:\.\d+)?", strength or "")
    return _clean(base), given.group(0) if given else number


def compare(prediction, prescribed_name, prescribed_strength=""):
    """Return (result, message). result is match, mismatch or unreliable."""
    if not prediction["reliable"]:
        return "unreliable", ("I cannot identify this tablet reliably. " + prediction["reason"] +
                              " Do not rely on this scan.")
    found_base, found_strength = split_name(prediction["name"])
    want_base, want_strength = split_name(prescribed_name, prescribed_strength)
    if found_base != want_base:
        return "mismatch", (f"WARNING: this looks like {prediction['name']}, not {prescribed_name}. "
                            "Do not take it until a pharmacist or doctor has checked it.")
    if want_strength and found_strength and float(want_strength) != float(found_strength):
        return "mismatch", (f"WARNING: strength differs. Prescribed {want_strength}, "
                            f"scan looks like {found_strength}. Check before taking.")
    return "match", f"The tablet's appearance matches {prescribed_name}."
