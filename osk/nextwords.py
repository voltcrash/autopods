#!/usr/bin/env python3
"""Writes app/src/next.blood, the words that often follow others: ./nextwords.py eng_sentences.tsv.bz2

The sentences come from Tatoeba (https://tatoeba.org), under CC BY 2.0 France:
https://downloads.tatoeba.org/exports/per_language/eng/eng_sentences.tsv.bz2
Only the counts are used. Names are left out: the sentences keep coming back to the same few.
"""
import bz2
import collections
import pathlib
import re
import sys

FOLLOWERS = 6  # as many as the keyboard shows
PAIRS, WORDS = 3500, 1500  # how many contexts of two words and of one
RUDE = re.compile(r"(fuck|shit|bitch|cunt|whore|slut|nigg|fag|rape|dick|cock|puss|ass$|asses|asshole|bastard|porn|sex|naked|nude|suicid|kill|murder|damn)")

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

out = pathlib.Path(__file__).parent / "app/src/next.blood"
out.write_text(
    "/// Which words often follow others, most frequent first. `^` is the start of a sentence.\n"
    "///\n"
    "/// Counted by nextwords.py in the English sentences of Tatoeba (https://tatoeba.org), CC BY 2.0 France.\n"
    "namespace next\n\n"
    # The empty line lets every line be found by the end of the one before.
    'pub const LIST: str = """\n\n' + "".join(f"    {line}\n" for line in lines) + '    """\n',
    encoding="utf-8",
)
print(f"{len(lines)} contexts, {out.stat().st_size} bytes")
