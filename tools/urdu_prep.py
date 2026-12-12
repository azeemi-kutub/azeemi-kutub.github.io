"""Turn clean Urdu book text into speakable units for TTS."""
import re
import unicodedata
from pathlib import Path

# Honorific ligatures and symbols -> spoken words
HONORIFICS = {
    "ﷺ": " صلی اللہ علیہ وسلم",
    "ؐ": " صلی اللہ علیہ وسلم",
    "ؑ": " علیہ السلام",
    "ؒ": " رحمۃ اللہ علیہ",
    "ؓ": " رضی اللہ عنہ",
    "ؓ": " رضی اللہ عنہ",
    "ؔ": "",  # takhallus mark, not spoken
}

ONES = ["صفر", "ایک", "دو", "تین", "چار", "پانچ", "چھ", "سات", "آٹھ", "نو", "دس",
        "گیارہ", "بارہ", "تیرہ", "چودہ", "پندرہ", "سولہ", "سترہ", "اٹھارہ", "انیس", "بیس",
        "اکیس", "بائیس", "تئیس", "چوبیس", "پچیس", "چھبیس", "ستائیس", "اٹھائیس", "انتیس", "تیس",
        "اکتیس", "بتیس", "تینتیس", "چونتیس", "پینتیس", "چھتیس", "سینتیس", "اڑتیس", "انتالیس", "چالیس",
        "اکتالیس", "بیالیس", "تینتالیس", "چوالیس", "پینتالیس", "چھیالیس", "سینتالیس", "اڑتالیس", "انچاس", "پچاس",
        "اکیاون", "باون", "ترپن", "چون", "پچپن", "چھپن", "ستاون", "اٹھاون", "انسٹھ", "ساٹھ",
        "اکسٹھ", "باسٹھ", "تریسٹھ", "چونسٹھ", "پینسٹھ", "چھیاسٹھ", "سڑسٹھ", "اڑسٹھ", "انہتر", "ستر",
        "اکہتر", "بہتر", "تہتر", "چوہتر", "پچہتر", "چھہتر", "ستتر", "اٹھہتر", "اناسی", "اسی",
        "اکیاسی", "بیاسی", "تراسی", "چوراسی", "پچاسی", "چھیاسی", "ستاسی", "اٹھاسی", "نواسی", "نوے",
        "اکانوے", "بانوے", "ترانوے", "چورانوے", "پچانوے", "چھیانوے", "ستانوے", "اٹھانوے", "ننانوے"]


def num_to_urdu(n: int) -> str:
    if n < 100:
        return ONES[n]
    parts = []
    for size, word in ((10_000_000, "کروڑ"), (100_000, "لاکھ"), (1000, "ہزار"), (100, "سو")):
        if n >= size:
            parts.append(f"{num_to_urdu(n // size)} {word}")
            n %= size
    if n:
        parts.append(ONES[n])
    return " ".join(parts)


def speak_numbers(text: str) -> str:
    text = text.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    # Years like 1960ء -> انیس سو ساٹھ عیسوی
    def year(m):
        y = int(m.group(1))
        if 1100 <= y <= 1999:
            words = f"{num_to_urdu(y // 100)} سو" + (f" {num_to_urdu(y % 100)}" if y % 100 else "")
        else:
            words = num_to_urdu(y)
        return words + " عیسوی"
    text = re.sub(r"(\d{3,4})\s*ء", year, text)
    text = re.sub(r"(\d{3,4})\s*ھ", lambda m: num_to_urdu(int(m.group(1))) + " ہجری", text)
    text = re.sub(r"\d{1,9}", lambda m: num_to_urdu(int(m.group(0))), text)
    return text


KYA = "کْیا"  # spelling that makes the voice say "kya" (question word); chosen by ear

# After these, کیا is the verb "kiya" (did): passive/perfect helpers
_KIYA_NEXT = r"(?:جا|جاتا|جاتی|جاتے|جائے|جائیں|جاسکتا|جاسکتی|جاسکتے|جانا|جانے|گیا|گئی|گئے|کرو|تھا|تھی|تھے)"
# Before these, کیا is the question/exclamation "kya"
_KYA_NEXT = (r"(?:خوب|بات|چیز|چیزیں|حال|ہوتا|ہوتی|ہوتے|کوئی|کسی|کبھی|کہیں|کچھ|"
             r"معلوم|مطلب|مراد|وجہ|ضرورت|حیثیت|حقیقت|اہمیت|فرق|کہنا|کہتے|کہا|کرنا|کیا)")
# Pronouns after کیا mean "kya" only in a question ("کیا تم دیکھتے نہیں؟"); otherwise "وعدہ کیا ہم نے"
_PRONOUNS = {"ہم", "آپ", "تم", "میں", "یہ", "وہ", "تو", "اس", "ان", "اسے", "انہیں"}


def _pronunciations():
    f = Path(__file__).with_name("pronunciation.tsv")
    pairs = []
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#") and "\t" in line:
                a, b = line.split("\t", 1)
                pairs.append((a.strip(), b.strip()))
    return pairs


def disambiguate_kya(sentence: str) -> str:
    """Respell question-word کیا (kya) so it is not read as the verb کیا (kiya)."""
    def repl(m):
        before, nxt = sentence[:m.start()], sentence[m.end():].lstrip()
        nxt_word = re.match(r"[^\s،۔؟!]*", nxt).group(0)
        if re.fullmatch(_KIYA_NEXT, nxt_word):
            return m.group(0)
        prev = before.split()
        if "نے" in prev[-3:]:  # ergative: "اس نے کیا" -> kiya
            return m.group(0)
        at_start = not prev or prev[-1] in {"کہ", "اور", "تو", "پھر", "لیکن", "مگر", "آخر", "بھلا"} or before.rstrip().endswith(("،", ":", '"'))
        if at_start or re.fullmatch(_KYA_NEXT, nxt_word):
            return KYA
        if nxt_word in _PRONOUNS and sentence.rstrip().rstrip('"\'’‘').endswith("؟"):
            return KYA
        # "X کیا ہے/ہیں" is kya in questions or after کہ ("پوچھا کہ کتاب کیا ہے")
        if nxt_word in {"ہے", "ہیں"} and (sentence.rstrip().endswith("؟") or "کہ" in prev[-5:]):
            return KYA
        if nxt.startswith("؟") and len(prev) <= 2:
            return KYA
        return m.group(0)
    return re.sub(r"(?<![\w])کیا(?![\w])", repl, sentence)


def clean(text: str, respell: bool = False) -> str:
    """respell: apply pronunciation.tsv and the kya respelling (only useful for voices that obey them)."""
    if respell:
        for a, b in _pronunciations():
            text = re.sub(rf"(?<![\w]){re.escape(a)}(?![\w])", b, text)
        text = "".join(disambiguate_kya(s) for s in re.split(r"(?<=[۔؟!])", text))
    for k, v in HONORIFICS.items():
        text = text.replace(k, v)
    text = speak_numbers(text)
    text = re.sub(r"[’‘“”]|''|’’|‘‘", '"', text)
    text = text.replace("ـ", "")  # tatweel
    text = re.sub(r"\s+([،۔؟!:])", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


_TAG = re.compile(r"</?[A-Za-z][^<>]*>")                  # leftover web page code
_DECOR_LINE = re.compile(r"^[ \t]*([^\W\d_\u0600-\u06ff])\1{2,}[ \t]*$", re.M)  # "óóóóó" as a divider
_CIRCLED = re.compile("[①-⑳]")


def strip_junk(raw: str) -> str:
    """Remove what no voice can say: HTML tags and divider lines. Circled numbers become words."""
    raw = _DECOR_LINE.sub("", _TAG.sub("", raw))
    return _CIRCLED.sub(lambda m: f"{ONES[ord(m.group()) - ord('①') + 1]}، ", raw)


def units(raw: str, respell: bool = False):
    """Yield (kind, text): kind is 'title', 'heading' or 'para'."""
    blocks = [b.strip() for b in strip_junk(raw).split("\n\n") if b.strip()]
    for b in blocks:
        if b.startswith("# "):
            # title lines may carry a section number on its own line: drop it
            t = " ".join(x for x in b[2:].split("\n") if not re.fullmatch(r"[\d.\s]+", x))
            yield "title", clean(t, respell)
        elif b.startswith("## "):
            yield "heading", clean(b[3:], respell)
        else:
            yield "para", clean(b.replace("\n", " "), respell)


def sentences(text: str, max_chars: int = 220):
    """Split a paragraph into sentence-sized pieces for local models that dislike long inputs."""
    parts = [p.strip() for p in re.split(r"(?<=[۔؟!])\s+", text) if p.strip()]
    out = []
    for p in parts:
        while len(p) > max_chars:
            cut = p.rfind("،", 0, max_chars)
            if cut < max_chars // 3:
                cut = p.rfind(" ", 0, max_chars)
            out.append(p[:cut + 1].strip())
            p = p[cut + 1:].strip()
        if p:
            out.append(p)
    return out


# ---------- Arabic passages (Quran verses, duas) inside Urdu text ----------
_HARAKAT = re.compile("[\u064B-\u0655\u0670]")          # vowel marks, shadda, sukun, maddah, dagger alif
_TANWEEN = re.compile("[\u064B-\u064D]")
_QURAN_MARKS = re.compile("[ۖ-ۭ]")           # waqf / pause marks ۖ ۗ ۚ ...
_ARABIC_ONLY = re.compile("[ةيكىٱإ]")                 # letters Urdu writes differently
_URDU_ONLY = re.compile("[پچژگٹڈڑںےۓھیکہ]")           # letters Arabic does not use
_URDU_STRONG = re.compile("[پچژگٹڈڑںےۓ]")          # never in Arabic, even in Urdu script (ھ is: لَھَا)
_LETTER = re.compile("[ء-يٱ-ۓ]")
_PRESENTATION = re.compile("[\uFB50-\uFDEF\uFE70-\uFEFF]")
_SURAH_WORDS = {"سورۃ", "سورة", "سورہ", "سورۂ", "سورت"}
_NEUTRAL_WORDS = {"اللہ", "اللّٰہ", "الله"}
_TO_ARABIC = str.maketrans({"ی": "ي", "ک": "ك", "ہ": "ه", "ۃ": "ة", "ھ": "ه"})
_KNOWN_AR = {"بسم", "الرحمن", "الرحمان", "الرحيم"}  # Bismillah, however lightly vocalized
_SEP = re.compile(r"[\s۔—–-]+")


_VERSE_NO = re.compile(r"[(\[﴿]?[0-9٠-٩۰-۹]{1,3}[)\]﴾]?")


def _word_class(w: str) -> str:
    """'A' surely Arabic, 'U' surely Urdu, 'N' either, 'V' a verse number."""
    if _VERSE_NO.fullmatch(w):
        return "V"
    if _HARAKAT.sub("", w).strip("()[]﴾﴿") in _SURAH_WORDS:  # a reference like (سورة محمد – 19) is read in Urdu
        return "U"
    bare = _HARAKAT.sub("", w)
    if bare.translate(_TO_ARABIC) in _KNOWN_AR:
        return "A"
    if bare in _NEUTRAL_WORDS or _QURAN_MARKS.fullmatch(w):
        return "N"
    letters = len(_LETTER.findall(w))
    if not letters:
        return "N"
    # tanween alone is not a sign: Urdu writes مثلاً، فوراً، تقریباً
    h = len(_HARAKAT.findall(_TANWEEN.sub("", w)))
    arabic_sign = bool(_ARABIC_ONLY.search(w) or _QURAN_MARKS.search(w))
    vocalized = h >= 2 and h >= 0.5 * letters
    if _URDU_STRONG.search(w):
        return "U"
    # ی ک ہ are also how Urdu script spells Arabic (اللہِ، الرَّحِیْمِ):
    # a fully vocalized word with them is still Arabic
    if _URDU_ONLY.search(w) and not (h >= 2 and h >= 0.6 * letters):
        return "U"
    if arabic_sign or vocalized:
        return "A"
    return "N"


# Honorifics and set phrases spoken in Arabic with full vowel marks, however the book spells
# them (with or without shadda, ۃ/ة/ہ, ی/ي/ى, spaces, dagger alif). Longest phrases first.
ARABIC_PHRASES = [
    (["علیہم الصلوۃ و السلام", "علیہم الصلاۃ و السلام"], "عَلَيْهِمُ الصَّلَاةُ وَالسَّلَام"),
    (["علیہ الصلوۃ و السلام", "علیہ الصلاۃ و السلام"], "عَلَيْهِ الصَّلَاةُ وَالسَّلَام"),
    (["صلی اللہ علیہ و آلہ و سلم"], "صَلَّى اللهُ عَلَيْهِ وَآلِهِ وَسَلَّم"),
    (["صلی اللہ علیہ و سلم"], "صَلَّى اللهُ عَلَيْهِ وَسَلَّم"),
    (["علیہم السلام"], "عَلَيْهِمُ السَّلَام"),
    (["علیہا السلام"], "عَلَيْهَا السَّلَام"),
    (["علیہ السلام"], "عَلَيْهِ السَّلَام"),
    (["رضی اللہ تعالی عنہا"], "رَضِيَ اللهُ تَعَالَى عَنْهَا"),
    (["رضی اللہ عنہا"], "رَضِيَ اللهُ عَنْهَا"),
    (["رضی اللہ تعالی عنہم"], "رَضِيَ اللهُ تَعَالَى عَنْهُم"),
    (["رضی اللہ عنہم"], "رَضِيَ اللهُ عَنْهُم"),
    (["رضی اللہ تعالی عنہ"], "رَضِيَ اللهُ تَعَالَى عَنْهُ"),
    (["رضی اللہ عنہ"], "رَضِيَ اللهُ عَنْهُ"),
    (["رحمۃ اللہ علیہم", "رحمتہ اللہ علیہم"], "رَحْمَةُ اللهِ عَلَيْهِم"),
    (["رحمۃ اللہ علیہا", "رحمتہ اللہ علیہا"], "رَحْمَةُ اللهِ عَلَيْهَا"),
    (["رحمۃ اللہ علیہ", "رحمتہ اللہ علیہ"], "رَحْمَةُ اللهِ عَلَيْه"),
    (["سبحانہ و تعالی"], "سُبْحَانَهُ وَتَعَالَى"),
    (["جل جلالہ"], "جَلَّ جَلَالُه"),
    (["عز و جل"], "عَزَّ وَجَلّ"),
    (["انا للہ و انا الیہ راجعون"], "إِنَّا لِلَّهِ وَإِنَّا إِلَيْهِ رَاجِعُون"),
    (["لا الہ الا اللہ"], "لَا إِلَهَ إِلَّا الله"),
    (["وحدہ لا شریک لہ"], "وَحْدَهُ لَا شَرِيكَ لَه"),
    (["وحدہ لا شریک"], "وَحْدَهُ لَا شَرِيك"),
    (["السلام علیکم و رحمۃ اللہ و برکاتہ", "السلام علیکم و رحمتہ اللہ و برکاتہ"],
     "اَلسَّلَامُ عَلَيْكُمْ وَرَحْمَةُ اللهِ وَبَرَكَاتُه"),
    (["السلام علیکم"], "اَلسَّلَامُ عَلَيْكُم"),
    (["بسم اللہ الرحمن الرحیم", "بسم اللہ الرحمان الرحیم"], "بِسْمِ اللهِ الرَّحْمٰنِ الرَّحِيم"),
    (["ان شاء اللہ تعالی", "انشاء اللہ تعالی"], "إِنْ شَاءَ اللهُ تَعَالَى"),
    (["ان شاء اللہ", "انشاء اللہ"], "إِنْ شَاءَ الله"),
    (["ما شاء اللہ"], "مَا شَاءَ الله"),
    (["سبحان اللہ"], "سُبْحَانَ الله"),
    (["الحمد للہ"], "اَلْحَمْدُ لِلّٰه"),
    (["استغفر اللہ"], "أَسْتَغْفِرُ الله"),
    (["اللہ اکبر"], "اَللهُ أَكْبَر"),
    (["رب العالمین"], "رَبُّ الْعَالَمِين"),
    (["رحمۃ للعالمین", "رحمتہ للعالمین", "رحمت للعالمین", "رحمت اللعالمین", "رحمت العالمین"],
     "رَحْمَةٌ لِلْعَالَمِين"),
]
# a mark on its own; a mark right before its written phrase (سلیمانؑ علیہ السلام) is dropped
HONORIFIC_MARKS = {"ﷺ": "صَلَّى اللهُ عَلَيْهِ وَسَلَّم", "ؐ": "صَلَّى اللهُ عَلَيْهِ وَسَلَّم",
                   "ؑ": "عَلَيْهِ السَّلَام", "ؒ": "رَحْمَةُ اللهِ عَلَيْه", "ؓ": "رَضِيَ اللهُ عَنْهُ"}
_VARIANTS = {"ی": "یيى", "ي": "یيى", "ى": "یيى", "ہ": "ہهۃة", "ۃ": "ۃةہه", "ة": "ۃةہه",
             "ک": "کك", "ا": "اآأإٱ", "و": "وؤ"}
_H = r"[ً-ٰٟ]*"   # optional vowel marks after any letter


def _flex(phrase: str) -> str:
    return "".join(r"\s*" if ch == " " else
                   (f"[{_VARIANTS[ch]}]" if ch in _VARIANTS else re.escape(ch)) + _H
                   for ch in phrase)


_MARK_CLASS = "[" + "".join(HONORIFIC_MARKS) + "]"
_PHRASE_RE = re.compile("|".join(
    [rf"(?P<p{i}>(?:{_MARK_CLASS}\s*|(?<!\w))(?:{'|'.join(map(_flex, forms))})(?!\w))"
     for i, (forms, _) in enumerate(ARABIC_PHRASES)]
    + [rf"(?P<m{i}>{re.escape(m)}(?:\s*{_MARK_CLASS})*)" for i, m in enumerate(HONORIFIC_MARKS)]))  # ﷺؐ once
_MARK_SPOKEN = list(HONORIFIC_MARKS.values())


def split_lang(text: str):
    """Split text into [('ur'|'ar', segment)]: honorifics and set phrases become 'ar' with full
    vowel marks; otherwise runs of 2+ Arabic words become 'ar'."""
    text = text.replace("ﷲ", "اللہ").replace("واال", "وال")  # واالسّلام typo
    text = re.sub("([ﷺؐؑؒؓ])ء", r"ء\1", text)                 # اولیاؒء typo -> اولیاءؒ
    # old PDF "presentation form" letters (ﻏَﯾْرِ) -> normal Arabic letters; ﷺ etc. kept
    text = _PRESENTATION.sub(lambda m: unicodedata.normalize("NFKC", m.group()).replace(" ", ""), text)
    out, pos = [], 0
    for m in _PHRASE_RE.finditer(text):
        out += _split_plain(text[pos:m.start()])
        g = m.lastgroup
        out.append(("ar", ARABIC_PHRASES[int(g[1:])][1] if g[0] == "p" else _MARK_SPOKEN[int(g[1:])]))
        pos = m.end()
    out += _split_plain(text[pos:])
    merged = []
    for lang, seg in out:
        if merged and merged[-1][0] == lang:
            merged[-1] = (lang, merged[-1][1] + " " + seg)
        else:
            merged.append((lang, seg))
    return merged


def _split_plain(text: str):
    """Runs of 2+ Arabic words become 'ar', the rest 'ur'."""
    # split at spaces and also at ۔ and dashes, which often join words without a space
    tokens = re.findall(r"[^\s۔—–-]+|[\s۔—–-]+", text)
    words = [(i, t) for i, t in enumerate(tokens) if not _SEP.fullmatch(t)]
    cls = [_word_class(t.strip("{}«»\"'.,،:؛…") or t) for _, t in words]
    marks = ["ur"] * len(tokens)
    k = 0
    while k < len(words):
        if cls[k] != "A":
            k += 1
            continue
        j = k
        while k > 0 and cls[k - 1] == "V":  # a verse number just before the passage
            k -= 1
        while j + 1 < len(words) and cls[j + 1] in "ANV":
            j += 1
        while j > k and cls[j] == "N" and not _QURAN_MARKS.search(words[j][1]):  # trim trailing neutrals
            j -= 1
        if sum(c == "A" for c in cls[k:j + 1]) >= 2 or sum(c in "AN" for c in cls[k:j + 1]) >= 3:
            # a real passage also takes vocalized words just before it, like اَللہُ
            while k > 0 and cls[k - 1] == "N" and _HARAKAT.search(words[k - 1][1]):
                k -= 1
            for idx in range(words[k][0], words[j][0] + 1):
                marks[idx] = "ar"
        k = j + 1
    out = []
    for t, m in zip(tokens, marks):
        if out and (out[-1][0] == m or _SEP.fullmatch(t)):
            out[-1] = (out[-1][0], out[-1][1] + t)
        else:
            out.append((m, t))
    return [(m, s.strip()) for m, s in out if s.strip()]


def arabic_for_voice(s: str) -> str:
    """Normalise an Arabic passage for the Arabic voice: Arabic letter forms, pause marks as commas."""
    s = s.translate(str.maketrans({"ی": "ي", "ک": "ك", "ہ": "ه", "ۃ": "ة", "ھ": "ه"}))
    s = re.sub(r"﴿[^﴾]*﴾", "،", s)  # verse numbers ﴿١﴾, (1), ١
    s = re.sub(r"[(\[]?[0-9٠-٩۰-۹]+[)\]]?", "،", s)
    s = _QURAN_MARKS.sub("،", s)
    s = re.sub(r"[«»“”\"]", "", s)
    s = re.sub(r"(،\s*)+", "، ", s)
    return s.strip(" ،")


def units_mixed(raw: str):
    """Like units(), but each unit is a list of (lang, text) segments: 'ur' cleaned for the
    Urdu voice, 'ar' normalised for the Arabic voice. Language is split before cleaning so
    Urdu number-reading never touches Arabic verse numbers."""
    blocks = [b.strip() for b in strip_junk(raw).split("\n\n") if b.strip()]
    for b in blocks:
        if b.startswith("# "):
            kind, body = "title", " ".join(x for x in b[2:].split("\n") if not re.fullmatch(r"[\d.\s]+", x))
        elif b.startswith("## "):
            kind, body = "heading", b[3:]
        else:
            kind, body = "para", b.replace("\n", " ")
        segs = []
        for lang, seg in split_lang(body):
            seg = arabic_for_voice(seg) if lang == "ar" else clean(seg)
            if re.search(r"\w", seg):
                segs.append((lang, seg))
        if segs:
            yield kind, segs


def plan_signature(raw: str) -> str:
    """Fingerprint of exactly what the voices are asked to say for one chapter: after any
    change to this module, chapters whose fingerprint differs need their audio remade."""
    import hashlib
    import json
    return hashlib.sha1(json.dumps(list(units_mixed(raw)), ensure_ascii=False).encode()).hexdigest()[:12]
