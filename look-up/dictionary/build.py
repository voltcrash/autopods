#!/usr/bin/env python3
"""Build the dictionary: build.py [output file] [folder for downloads]

It is made of
  Open English WordNet 2026 (CC BY 4.0): the words, meanings, examples and synonyms,
  the CMU Pronouncing Dictionary (BSD): how the words are said, where WordNet doesn't tell,
  Moby Hyphenator II (public domain): the syllables,
  small.txt: "the", "because" and so on, which WordNet leaves out.

The output is one line per word, sorted by its bytes, for look-up to search in. Its fields, separated
by tabs, are the word in lower case, the word as it is written, its syllables, and what it means:
one block per part of speech, separated by \\x1d. A block is a list separated by \\x1e: the part of
speech, how it is said in the US and in the UK, its irregular forms, its opposites, and then the
senses. A sense is a list separated by \\x1f: the meaning, the examples and the synonyms. The items
of all other lists are separated by \\x1c. A line with ">" as its second field says that the word is
a form of the words in its third.
"""
import collections, hashlib, io, json, os, re, sys, time, urllib.error, urllib.request, zipfile

SOURCES = {
    "wordnet.zip": ("https://github.com/globalwordnet/english-wordnet/releases/download/2026-edition/english-wordnet-2026-plus-json.zip",
                    "28c4e69e6efa1754a4cf38e48520548cdd70a67371dbe82d83f9df0a9b5feae5"),
    "cmudict.dict": ("https://raw.githubusercontent.com/cmusphinx/cmudict/74790861f652b15e4ac49015a90074ad62a27690/cmudict.dict",
                     "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22"),
    "moby.zip": ("https://www.gutenberg.org/files/3204/files.zip",
                 "fc7e5ddc173e3150eb3f611f2ad91df63845ac9f2d9d1bc86562e57c1463c6f2"),
}
HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = {"n": "noun", "v": "verb", "a": "adjective", "r": "adverb"}


def source(name, folder):
    """The bytes of a source, downloaded once and checked."""
    url, wanted = SOURCES[name]
    path = os.path.join(folder, name)
    if not os.path.exists(path):
        print("Downloading", url, file=sys.stderr)
        request = urllib.request.Request(url, headers={"User-Agent": "look-up"})
        for wait in (2, 8, None):
            try:
                with urllib.request.urlopen(request, timeout=60) as answer:
                    data = answer.read()
                break
            except urllib.error.HTTPError as e:
                # The server is busy, which passes.
                if e.code < 500 or wait is None:
                    raise
                time.sleep(wait)
        with open(path + ".new", "wb") as f:
            f.write(data)
        os.replace(path + ".new", path)
    with open(path, "rb") as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != wanted:
        sys.exit(f"{path} isn't the expected file. Delete it to download it again.")
    return data


def fold(word):
    """As look-up folds what it looks up: lower case where that is one letter, plain ' and -."""
    out = "".join(chr(ord(c) + 32) if "A" <= c <= "Z" or "\u00c0" <= c <= "\u00de" and c != "\u00d7" else c for c in word)
    return out.replace("\u2018", "'").replace("\u2019", "'").replace("\u2010", "-").replace("\u2011", "-")


# ── How words are said ──────────────────────────────────────────────────────

VOWELS = {"AA": "ɑ", "AE": "æ", "AH": "ʌ", "AO": "ɔ", "AW": "aʊ", "AY": "aɪ", "EH": "ɛ", "ER": "ər", "EY": "eɪ",
          "IH": "ɪ", "IY": "i", "OW": "oʊ", "OY": "ɔɪ", "UH": "ʊ", "UW": "u"}
CONSONANTS = {"B": "b", "CH": "tʃ", "D": "d", "DH": "ð", "F": "f", "G": "ɡ", "HH": "h", "JH": "dʒ", "K": "k", "L": "l",
              "M": "m", "N": "n", "NG": "ŋ", "P": "p", "R": "r", "S": "s", "SH": "ʃ", "T": "t", "TH": "θ", "V": "v",
              "W": "w", "Y": "j", "Z": "z", "ZH": "ʒ"}
# What a syllable can start with besides a single consonant.
ONSETS = {tuple(o.split()) for o in (
    "P R,P L,P Y,B R,B L,B Y,T R,T W,D R,D W,K R,K L,K W,K Y,G R,G L,G W,F R,F L,F Y,TH R,SH R,HH Y,M Y,V Y,"
    "S P,S T,S K,S M,S N,S L,S W,S F,S P R,S P L,S T R,S K R,S K W,S P Y,S K Y").split(",")}


def ipa(phones):
    """CMUdict's phones as IPA, with the stress before the syllable that has it."""
    vowels = [i for i, p in enumerate(phones) if p[-1].isdigit()]
    marks = {}
    for n, i in enumerate(vowels):
        stress = {"1": "ˈ", "2": "ˌ"}.get(phones[i][-1])
        if not stress or len(vowels) == 1:
            continue
        start, first = i, vowels[n - 1] + 1 if n else 0
        if n == 0:
            start = 0
        else:
            while start > first and (start == i or tuple(phones[start - 1:i]) in ONSETS) and phones[start - 1] != "NG":
                start -= 1
        marks[start] = stress
    out = ""
    for i, p in enumerate(phones):
        out += marks.get(i, "")
        if p[-1].isdigit():
            out += "ə" if p == "AH0" else "ɜr" if p[:2] == "ER" and p[-1] != "0" else VOWELS[p[:-1]]
        else:
            out += CONSONANTS[p]
    return out


def cmudict(folder):
    said = {}
    for line in source("cmudict.dict", folder).decode().splitlines():
        word, *phones = line.split("#")[0].split()
        if "(" not in word:
            said[word] = ipa(phones)
    return said


def syllables(folder):
    """The words Moby splits, with dots between the syllables."""
    data = zipfile.ZipFile(io.BytesIO(source("moby.zip", folder)))
    name = next(n for n in data.namelist() if n.endswith("mhyph.txt"))
    out = {}
    for line in data.read(name).split(b"\r\n"):
        if b"\xa5" in line and b" " not in line:
            try:
                parts = line.replace(b"\xa5", b"|").decode("ascii")
            except UnicodeDecodeError:
                continue
            # Compounds keep their hyphens, which already show where they part.
            out[parts.replace("|", "")] = parts.replace("|", "·").replace("-·", "-").replace("·-", "-")
    return out


# ── What they mean ──────────────────────────────────────────────────────────

def clean(text):
    return re.sub(r"\s+", " ", text).strip()


def wordnet(folder):
    entries, meanings = {}, {}
    data = zipfile.ZipFile(io.BytesIO(source("wordnet.zip", folder)))
    for name in data.namelist():
        leaf = name.rsplit("/", 1)[-1]
        if not leaf.endswith(".json") or leaf == "frames.json":
            continue
        (entries if leaf.startswith("entries-") else meanings).update(json.loads(data.read(name)))
    return entries, meanings


def example(e):
    text = clean(e if isinstance(e, str) else e["text"]).strip('"').strip()
    return text


def block(word, pos, entry, meanings, owners, mostly):
    """One part of speech of a word: its fields, joined."""
    said = {"US": "", "GB": ""}
    for p in entry.get("pronunciation", []):
        value = p["value"].replace("ɹ", "r").replace(".", "")
        for variety in [p["variety"]] if "variety" in p else ["US", "GB"]:
            if variety in said and not said[variety]:
                said[variety] = value
    opposites, senses = [], []
    names = 0
    for s in entry["sense"]:
        m = meanings[s["synset"]]
        opposites += [owners[a] for a in s.get("antonym", []) if a in owners]
        synonyms = [w for w in m["members"] if w != word]
        for other in m.get("similar", []):
            synonyms += [w for w in meanings[other]["members"] if w != word]
        # "Crisp" says more about "fresh" than "caller", which is hardly ever an adjective.
        synonyms.sort(key=lambda w: mostly.get(w, pos[0]) != pos[0])
        names += "instance_hypernym" in m
        definition = clean("; ".join(m["definition"]))
        examples = [example(e) for e in m.get("example", [])]
        senses.append("\x1f".join([definition, "\x1c".join(examples[:3]), "\x1c".join(dict.fromkeys(synonyms[:16]))]))
    name = NAMES[pos[0]]
    if pos[0] == "n" and names == len(senses):
        name = "proper noun"
    forms = "\x1c".join(entry.get("form", []))
    return len(senses), "\x1e".join([name, said["US"], said["GB"], forms, "\x1c".join(dict.fromkeys(opposites)), *senses])


def small_words():
    words = collections.OrderedDict()
    with open(os.path.join(HERE, "small.txt"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            word, pos, meaning, sentence = (part.strip() for part in line.split("|"))
            words.setdefault(word, collections.OrderedDict()).setdefault(pos, []).append(f"{meaning}\x1f{sentence}\x1f")
    return {w: ["\x1e".join([pos, "", "", "", "", *senses]) for pos, senses in blocks.items()] for w, blocks in words.items()}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "dictionary.txt")
    folder = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "cache")
    os.makedirs(folder, exist_ok=True)
    entries, meanings = wordnet(folder)
    said, split, small = cmudict(folder), syllables(folder), small_words()
    owners = {s["id"]: w for w, e in entries.items() for part in e.values() for s in part["sense"]}
    # The part of speech with the most meanings.
    mostly = {w: max(e, key=lambda pos: len(e[pos]["sense"]))[0] for w, e in entries.items()}
    lines, forms = [], collections.defaultdict(list)
    for word in sorted(set(entries) | set(small)):
        blocks = [block(word, pos, e, meanings, owners, mostly) for pos, e in entries.get(word, {}).items()]
        # What a word mostly is comes first. Two nouns that only look the same stay apart, in order.
        blocks = small.get(word, []) + [text for _, text in sorted(blocks, key=lambda b: -b[0])]
        for e in entries.get(word, {}).values():
            for form in e.get("form", []):
                if word not in forms[fold(form)]:
                    forms[fold(form)].append(word)
        key = fold(word)
        # The other dictionary doesn't know one part of speech from another, nor names from words.
        if key in said:
            blocks = [with_sound(b, said[key]) for b in blocks]
        dots = split.get(word, split.get(key, ""))
        lines.append("\t".join([key, word, dots if dots.replace("·", "") == word else "", "\x1d".join(blocks)]))
    for form, words in forms.items():
        lines.append("\t".join([form, ">", "\x1c".join(words)]))
    data = b"".join(sorted(line.encode() + b"\n" for line in lines))
    with open(out + ".new", "wb") as f:
        f.write(data)
    os.replace(out + ".new", out)
    print(f"{len(lines)} entries, {len(data) / 1e6:.1f} MB", file=sys.stderr)


def with_sound(text, sound):
    fields = text.split("\x1e")
    if not fields[1] and not fields[2]:
        fields[1] = sound
    return "\x1e".join(fields)


if __name__ == "__main__":
    main()
