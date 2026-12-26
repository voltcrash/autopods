#!/usr/bin/env python3
"""Writes app/src/words.blood, the words osk knows, and app/src/next.blood, those that often follow
others: ./wordlists.py eng_sentences.tsv.bz2

The sentences come from Tatoeba (https://tatoeba.org), under CC BY 2.0 France:
https://downloads.tatoeba.org/exports/per_language/eng/eng_sentences.tsv.bz2
Only the counts are used. Names are left out: the sentences keep coming back to the same few.
What nobody typed can turn up in next.blood, so that leaves out more words than words.blood.
"""
import bz2
import collections
import pathlib
import re
import sys
import textwrap

FOLLOWERS = 6  # as many as the keyboard shows
PAIRS, WORDS = 3500, 1500  # how many contexts of two words and of one
RUDE = re.compile(r"(fuck|shit|bitch|cunt|whore|slut|nigg|fag|rape|dick|cock|puss|ass$|asses|asshole|bastard|porn|sex|naked|nude|suicid|kill|murder|damn)")

# For the words that osk knows.
SEEN = 12  # how often a word has to be there
SWEARING = re.compile(r"(fuck|shit|bitch|cunt|whore|slut|nigg|fag|rape|raping|rapist|dicks?$|cocks?$|puss(y|ies)|ass$|asses$|asshole|bastard|porn|sex|motherf)")
# Of the short ones, most are bits of something else.
SHORT = """a i ad ah am an as at ax be by cm do eh go ha he hi if in is it kg km me mm my no of oh on or ox pm so to uh um
up us we""".split()
# These start a sentence or have a capital, so they look like names.
NAMELIKE = """yes oh okay earth north south east west Linux Monday Tuesday Wednesday Thursday Friday Saturday Sunday
January February March April June July August September October November December"""

token = re.compile(r"[A-Za-z']+|[.!?]+|[^\sA-Za-z']+")
with bz2.open(sys.argv[1], "rt", encoding="utf-8") as file:
    sentences = {line.rstrip("\n").split("\t")[2].replace("’", "'") for line in file}
split = [token.findall(s) for s in sentences]

# A name is mostly written with a capital inside a sentence too.
upper, lower = collections.Counter(), collections.Counter()
for words in split:
    for w in words[1:]:
        (lower if w[0].islower() else upper)[w.lower()] += 1
special = {"i": "I", "i'm": "I'm", "i'll": "I'll", "i've": "I've", "i'd": "I'd"}


def known(w):
    return w in special or (lower[w] >= 100 and lower[w] > upper[w] and w[0].isalpha() and w[-1].isalpha() and not RUDE.search(w))


follow = collections.defaultdict(collections.Counter)
for words in split:
    past = ["^"]
    for w in words:
        w = w.lower()
        if re.match(r"[.!?]", w):
            past = ["^"]
            continue
        if not known(w):
            past = []
            continue
        for context in {" ".join(past[-2:]), " ".join(past[-1:])} - {""}:
            follow[context][w] += 1
        past.append(w)

pairs = sorted((c for c in follow if " " in c), key=lambda c: (-follow[c].total(), c))[:PAIRS]
words = sorted((c for c in follow if " " not in c), key=lambda c: (-follow[c].total(), c))[:WORDS]
lines = []
for context in sorted(pairs + words):
    total = follow[context].total()
    best = sorted(follow[context].items(), key=lambda x: (-x[1], x[0]))[:FOLLOWERS]
    best = [special.get(w, w) for w, n in best if n >= 5 and n * 200 >= total]
    if best:
        lines.append(f"{context}:{' '.join(best)}")

source = pathlib.Path(__file__).parent / "app/src"
out = source / "next.blood"
out.write_text(
    "/// Which words often follow others, most frequent first. `^` is the start of a sentence.\n"
    "///\n"
    "/// Counted by wordlists.py in the English sentences of Tatoeba (https://tatoeba.org), CC BY 2.0 France.\n"
    "namespace next\n\n"
    # The empty line lets every line be found by the end of the one before.
    'pub const LIST: str = """\n\n' + "".join(f"    {line}\n" for line in lines) + '    """\n',
    encoding="utf-8",
)
print(f"{len(lines)} contexts, {out.stat().st_size} bytes")

# Whole words this time: next.blood does without those that have an accent somewhere.
upper, lower, total = collections.Counter(), collections.Counter(), collections.Counter()
for sentence in sentences:
    for i, w in enumerate(re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*", sentence)):
        total[w.lower()] += 1
        if i and w.isascii():
            (lower if w[0].islower() else upper)[w.lower()] += 1
written = special | {w.lower(): w for w in NAMELIKE.split()}
count = {w: total[w] for w, n in lower.items() if n >= SEEN and n > upper[w] and (len(w) > 2 or w in SHORT) and not SWEARING.match(w)}
count |= {w: total[w] for w in written}
known_words = [written.get(w, w) for w in sorted(count, key=lambda w: (-count[w], w))]
out = source / "words.blood"
out.write_text(
    "/// The words osk knows, most frequent first.\n"
    "///\n"
    "/// Counted by wordlists.py in the English sentences of Tatoeba (https://tatoeba.org), CC BY 2.0 France.\n"
    "namespace words\n\n"
    'pub const LIST: str = """\n' + textwrap.indent(textwrap.fill(" ".join(known_words), 116, break_on_hyphens=False), "    ") + '\n    """\n',
    encoding="utf-8",
)
print(f"{len(known_words)} words, {out.stat().st_size} bytes")
