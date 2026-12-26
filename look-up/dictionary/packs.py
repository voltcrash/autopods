#!/usr/bin/env python3
"""Compile optional reference works into a sorted offline dictionary."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import re
import tarfile
import tempfile
import urllib.request
import xml.etree.ElementTree as ET

from build import fold

# FreeDict source releases. Keep the original archives with their notices.
LANGUAGES = {
    "eng-hin": ("English → Hindi", "1.6",
                "3e2d30fa5b7bdb67f076362113491f87c119ca6b1542f455aec69411dafe3003"
                "e80ab1775a9df188ecaae3373a8ec61a61e93c05eace31844493c467b6f22ec4"),
    "fra-eng": ("French → English", "0.4.1",
                "bf234cfc9aedea3e322ee9bc518f6b1addfcc4a96c6b9c42d2bd1de765ae2011"
                "b057888134c9c4361422d4632e289455c92c6c429fcfab566a95cdc49ac2a2fb"),
    "spa-eng": ("Spanish → English", "0.3.1",
                "bc8dc9c09b0d4584d1cbaa9c3e75183431ad5cd9a42b31685f0392413a675550"
                "4909c35c5ccae3bb8eb66e3b8623df93982c8d5a331dcf516c08bfa5028ce67c"),
}


def replace(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        try:
            out.write(data)
            out.close()
            os.replace(out.name, path)
        finally:
            Path(out.name).unlink(missing_ok=True)


def source(folder, url, digest):
    path = folder / url.split("/")[-1]
    cached = path.exists()
    if cached:
        data = path.read_bytes()
    else:
        print("Downloading", url)
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read(40 << 20)
    if hashlib.sha512(data).hexdigest() != digest:
        raise SystemExit(f"Unexpected contents for {path.name}. No packs changed.")
    if not cached:
        replace(path, data)
    return data


def translations(folder, pair):
    label, version, digest = LANGUAGES[pair]
    url = (f"https://download.freedict.org/dictionaries/{pair}/{version}/"
           f"freedict-{pair}-{version}.src.tar.xz")
    data = source(folder, url, digest)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:xz") as archive:
        xml = archive.extractfile(f"{pair}/{pair}.tei")
        for _, entry in ET.iterparse(xml):
            if entry.tag.split("}")[-1] != "entry":
                continue
            words = entry.findall("./{*}form/{*}orth")
            quotes = entry.findall(".//{*}cit[@type='trans']/{*}quote")
            for word in words:
                for quote in quotes:
                    yield "".join(word.itertext()), label, "".join(quote.itertext())
            entry.clear()


def origins(folder):
    data = source(folder, "https://www.gutenberg.org/cache/epub/29765/pg29765.txt",
                  "bdc5153882ac2bd27c4af77548b031fdd5ea2158314f0d1c7ce3368aec4e5a5e"
                  "47231ef2380ce0d7d76aef15b7ece5dfe0d7b7911e31261cea45c91afcdd5da1")
    # Only trust bracketed etymologies in the headword paragraph. Later
    # paragraphs can contain examples or introduce unrelated compounds.
    for paragraph in data.decode().replace("\r\n", "\n").split("\n\n"):
        word, _, body = paragraph.strip().partition("\n")
        if re.fullmatch("[A-Z][A-Z'-]*", word):
            match = re.search(r"Etym:\s*\[([^\[\]]+)\]", body)
            if match:
                yield word, "Origin · Webster’s", match[1]


def main():
    parser = argparse.ArgumentParser(description="Replace the active set of offline packs.")
    parser.add_argument("packs", nargs="+", choices=[*LANGUAGES, "origins", "clear"])
    args = parser.parse_args()
    if "clear" in args.packs and args.packs != ["clear"]:
        parser.error("Use clear by itself")
    folder = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share") / "look-up"
    folder.mkdir(parents=True, exist_ok=True)
    index = folder / "packs.txt"
    if args.packs == ["clear"]:
        index.unlink(missing_ok=True)
        return
    records = {}
    for name in dict.fromkeys(args.packs):
        before = len(records)
        rows = origins(folder) if name == "origins" else translations(folder, name)
        for word, label, text in rows:
            key = fold(" ".join(word.split()))
            value = " ".join(text.split())
            if key and value:
                records.setdefault((key, label), {})[value] = None
        if len(records) == before:
            raise SystemExit(f"No entries in {name}. No packs changed.")
        print(name, len(records) - before, "headwords")
    lines = [f"{key}\t{label}\t{', '.join(values)}\n".encode()
             for (key, label), values in records.items()]
    replace(index, b"".join(sorted(lines)))


if __name__ == "__main__":
    main()
