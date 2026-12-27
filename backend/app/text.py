"""Text handling for English and Urdu: normalising, language detection, chunking."""

import re
import unicodedata

# The same Urdu word is often typed with Arabic letters that look identical but are different
# characters. Without this mapping, a search for "کی" misses "كي".
LETTERS = str.maketrans({"ي": "ی", "ى": "ی", "ك": "ک", "ه": "ہ", "ة": "ۃ", "٬": ",", "٫": "."})
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad\x00]")
DIACRITICS = re.compile("[\u064b-\u0652\u0670\u0640]")
ARABIC_LETTER = re.compile("[\u0620-\u064a\u066e-\u06d3\ufb50-\ufdff\ufe70-\ufefc]")
WORD = re.compile(r"[^\W_]+(?:\.\d+)?")

STOPWORDS = set(
    """a an and are as at be by can could do does for from has have how i if in is it many may me
    much must my of on or should that the their there they this to was what when where which who
    will with would you your
    کا کی کے کو سے میں پر ہے ہیں ہو ہوگا ہوگی ہوں تھا تھی تھے اور یا یہ وہ کہ جو تو بھی نے اس ان
    کیا کون کب کہاں کیسے کیوں کتنا کتنی کتنے کس لیے تک کر کرنا کرنے کرے سکتا سکتی سکتے جا گا گی گے
    ایک اگر ہوتا ہوتی ہوتے جائے جاتا جاتی""".split()
)


def clean(text: str) -> str:
    """Tidy text for display without changing any letters."""
    text = INVISIBLE.sub("", unicodedata.normalize("NFC", text))
    text = re.sub(r"[ \t\r\f\v]*\n[ \t\r\f\v]*", "\n", text)
    paragraphs = [re.sub(r"\s+", " ", p).strip() for p in re.split(r"\n{2,}", text)]
    return "\n\n".join(p for p in paragraphs if p)


def normalise(text: str) -> str:
    """One spelling per word and one form per number, for matching only."""
    text = INVISIBLE.sub("", unicodedata.normalize("NFKC", text))
    text = DIACRITICS.sub("", text).translate(LETTERS).translate(DIGITS)
    text = re.sub(r"(?<=\d),(?=\d{2,3}\b)", "", text)  # 120,000 and 1,20,000 -> 120000
    return re.sub(r"\s+", " ", text).strip().lower()


def keywords(text: str) -> list[str]:
    """Meaningful words, in order, without repeats."""
    words = (w for w in WORD.findall(normalise(text)) if w not in STOPWORDS)
    return list(dict.fromkeys(words))


def urdu_share(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    return len(ARABIC_LETTER.findall(text)) / len(letters) if letters else 0.0


def language(text: str) -> str:
    return "ur" if urdu_share(text) > 0.3 else "en"


SENTENCE_END = re.compile(r"(?<=[۔؟!?])\s+|(?<=\.)\s+(?=[A-Z])|\n{2,}")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_END.split(text) if s.strip()]


def chunk_page(text: str, max_chars: int = 700) -> list[str]:
    """Pack whole sentences into chunks; the last sentence of one also starts the next.

    Chunks never cross a page, so every chunk has exactly one page to cite.
    """
    pieces: list[str] = []
    for sentence in sentences(clean(text)):
        while len(sentence) > max_chars:  # tables and text without punctuation
            cut = sentence.rfind(" ", 0, max_chars)
            cut = cut if cut > 0 else max_chars
            pieces.append(sentence[:cut])
            sentence = sentence[cut:].strip()
        if sentence:
            pieces.append(sentence)

    chunks: list[str] = []
    current: list[str] = []
    for piece in pieces:
        if current and len(" ".join([*current, piece])) > max_chars:
            chunks.append(" ".join(current))
            overlap = current[-1]
            current = [overlap] if len(overlap) + len(piece) < max_chars else []
        current.append(piece)
    if current:
        chunks.append(" ".join(current))
    return chunks
