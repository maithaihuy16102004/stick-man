"""Deterministic labels for the memekoo visual catalog, from titles
only (no network, no model). Vietnamese + English keyword taxonomy
aligned with the audio catalog categories (comedy, sfx, surprise,
happy, impact, music, scared, laugh, dramatic, animal, sad) plus the
section as a facet. Matching is on diacritic-folded tokens/phrases;
priority order keeps specific categories ahead of generic ones.
Unmatched titles default to comedy (these are meme images).

Writes ~/workspace/agent/assets/memes_visual/catalog.json.
"""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = Path.home() / "workspace/agent/assets/memes_visual"

# (category, tokens, phrases) -- checked in order, first hit wins.
# WARNING: matching is on diacritic-FOLDED text, so a bare token
# must never be a folded homonym of a common unrelated word
# ("voi" = voi/vội/với, "khi" = khỉ/khi, "cua" = cua/của,
# "ma" = ma/mà, "dau" = đau/đâu...). Such words may ONLY appear
# in phrases ("con voi", "con ma"), never as bare tokens.
TAXONOMY = [
    ("animal",
     {"meo", "cat", "kitty", "dog", "chim", "gau", "tho", "ga",
      "vit", "chuot", "heo", "pig", "fish", "ech", "frog",
      "ran", "snake", "oc", "hamster", "penguin", "bird", "duck",
      "bear", "rabbit", "bunny", "panda", "tom", "monkey"},
     {"con meo", "con cho", "chu cho", "con chim", "con ga",
      "con ca", "con cua", "con vit", "meo con", "cho con",
      "con voi", "con khi", "khi con", "dan khi",
      "hanh tinh khi", "con soc", "con tho", "con ran",
      "con chuot", "con heo", "con gau", "con ech"}),
    ("music",
     {"nhac", "music", "nhay", "dance", "rap", "dj", "remix",
      "karaoke", "guitar", "piano", "song", "beat", "edm", "disco",
      "singer", "vocal"},
     {"nhac che", "nhay mua", "ca hat", "hat karaoke"}),
    ("sfx",
     {"bum", "boong", "ting", "reng", "uynh", "ram", "doang",
      "vut", "veo", "xet", "beep", "ding", "boop", "pang",
      "pow", "bam", "keng", "roet", "oang"},
     {"tieng dong", "tieng no"}),
    ("scared",
     {"scared", "scary", "ghost", "horror", "khiep", "scream",
      "creepy", "giat"},
     {"so hai", "so qua", "giat minh", "het hon", "so chet",
      "kinh hai", "kinh di", "hoang mang", "het hoi", "run ray",
      "so ma", "con ma", "ma quai", "gap ma", "rung minh"}),
    ("sad",
     {"buon", "khoc", "sad", "cry", "nuc", "emotional",
      "depressed", "lonely", "crying", "tears", "khoc"},
     {"buon ba", "that tinh", "co don", "dau kho", "nuoc mat",
      "chia tay", "that bai", "chan doi", "buon qua", "tui than",
      "khoc rong", "that vong", "don doc", "dau long",
      "dau tim", "le roi"}),
    ("surprise",
     {"ngac", "shock", "shocked", "wow", "ua", "what", "omg",
      "wtf", "huh", "surprised", "shocking", "amazed",
      "ngacnhien", "soc"},
     {"ngac nhien", "bat ngo", "khong tin", "that khong", "troi oi",
      "oi troi", "oi doi", "that vay", "ha ha", "toang roi",
      "giat ca minh", "soc qua"}),
    ("impact",
     {"dap", "chien", "punch", "kick", "slap", "pha",
      "fight", "war", "attack", "hit", "smash", "crash"},
     {"danh nhau", "dam nhau", "no tung", "tat thang",
      "choang nhau", "quyet chien", "mot phat", "an dam",
      "an tat", "danh manh", "dam manh", "dap pha"}),
    ("dramatic",
     {"drama", "dramatic", "ghen", "khinh", "nguy", "hiem",
      "stress", "angry", "furious", "mad", "rage"},
     {"gian du", "tuc gian", "nghiem trong", "gay gat", "doi dau",
      "cam thu", "han thu", "tuc chet", "gian qua", "cang thang",
      "quay xe", "lat mat", "nong tinh", "gian lam",
      "tuc oi", "dien tiet"}),
    ("laugh",
     {"cuoi", "haha", "hihi", "hehe", "lol", "lmao", "funny",
      "hilari", "cuoixiu", "cuoite", "cuoibung", "cuoibe",
      "kek"},
     {"cuoi ia", "cuoi xi u", "cuoi chet", "buon cuoi", "chet cuoi",
      "cuoi khong ngung", "cuoi be bung", "cuoi ra nuoc mat",
      "cuoi xiu", "cuoi sung", "cuoi nghieng nga", "cuoi tuot",
      "ha ha ha", "hi hi", "he he"}),
    ("happy",
     {"vui", "happy", "yeu", "love", "thich", "yay",
      "yeah", "mung", "sung", "dep", "ngon",
      "excited", "great", "awesome", "perfect", "win"},
     {"vui ve", "hanh phuc", "tuyet voi", "chuc mung", "an mung",
      "sung suong", "phan khich", "yeu doi", "rat vui", "rat thich",
      "thang lon", "thanh cong", "vui qua", "qua vui",
      "thang loi", "rat dep", "ngon qua"}),
]

# Tokens that must NOT trigger their category alone (ambiguous).
TOKEN_BLOCKLIST = {
    "animal": set(),
    "scared": set(),
    "sad": set(),
    "surprise": {"ha", "oi"},
    "laugh": {"he", "ha", "chet", "buon"},
    "dramatic": set(),
    "impact": set(),
    "sfx": set(),
}


def fold(text):
    s = (text or "").replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower()


def tokens_of(folded):
    return [t for t in re.split(r"[^a-z0-9]+", folded) if t]


def classify(title):
    folded = fold(title)
    toks = set(tokens_of(folded))
    padded = " " + folded + " "
    # Pass 1: phrases, in priority order. A phrase always beats a
    # bare token ("buon cuoi" is funny, not sad).
    for category, _tokens, phrases in TAXONOMY:
        if any((" " + p + " ") in padded for p in phrases):
            return category
    # Pass 2: bare tokens, in priority order.
    for category, tokens, _phrases in TAXONOMY:
        blocked = TOKEN_BLOCKLIST.get(category, set())
        if toks & (tokens - blocked):
            return category
    return "comedy"


def tags_of(title, category):
    folded = fold(title)
    tags = []
    for t in tokens_of(folded):
        if len(t) >= 2 and t not in tags:
            tags.append(t)
    if category not in tags:
        tags.append(category)
    return tags[:12]


def lang_of(title):
    if any(ord(c) > 127 for c in title):
        return "vi"
    folded = fold(title)
    en_markers = {"the", "cat", "dog", "love", "happy", "sad", "wow",
                  "funny", "meme", "man", "girl", "boy", "lol", "omg"}
    if set(tokens_of(folded)) & en_markers:
        return "en"
    return "vi" if tokens_of(folded) else "unknown"


def main():
    downloads = json.loads(
        (HERE / "downloads.json").read_text(encoding="utf-8"))
    entries = []
    counts = Counter()
    for d in sorted(downloads, key=lambda x: (x["section"], x["id"])):
        key = f"memekoo_{d['section']}_{d['id']}"
        category = classify(d["title"])
        counts[category] += 1
        entries.append({
            "id": key,
            "file": d["file"],
            "title": d["title"],
            "category": category,
            "tags": tags_of(d["title"], category),
            "section": d["section"],
            "provider": d.get("provider"),
            "source_url": d["detail_url"],
            "thumbnail_url": d["thumbnail_url"],
            "full_url": d["full_url"],
            "width": d["width"],
            "height": d["height"],
            "frames": d.get("frames", 1),
            "size_bytes": d["size_bytes"],
            "sha256": d["sha256"],
            "fetched_at": d["fetched_at"],
            "lang": lang_of(d["title"]),
            "path": f"assets/memes_visual/images/{d['file']}",
        })
    by_section = Counter(e["section"] for e in entries)
    catalog = {
        "version": "1.0",
        "source": "https://vn.memekoo.com",
        "total_memes": len(entries),
        "by_section": dict(by_section),
        "by_category": dict(counts),
        "target_dir": "assets/memes_visual",
        "cloned": "2026-11-17",
        "note": ("Visual meme library cloned from vn.memekoo.com "
                 "(meme templates, resource stickers, GIFs). RIGHTS "
                 "WARNING: memekoo robots.txt reserves rights (EU "
                 "Directive 2019/790 Art. 4, Content-Signal "
                 "ai-train=no, use=reference); no licence for the "
                 "images was found and the site's 'free' wording "
                 "covers its creation tools, not the images. Mai "
                 "accepted the rights risk on 2026-11-17 and "
                 "ordered the full clone. Check rights before "
                 "monetized use."),
        "memes": entries,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "catalog.json").write_text(
        json.dumps(catalog, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"catalog: {len(entries)} entries -> {OUT / 'catalog.json'}")
    print("by_section:", dict(by_section))
    print("by_category:", dict(counts))


if __name__ == "__main__":
    main()
