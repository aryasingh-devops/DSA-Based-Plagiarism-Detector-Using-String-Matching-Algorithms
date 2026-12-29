from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable


MIN_EXACT_WINDOW = 50
SHINGLE_SIZE = 5
MINHASH_COUNT = 100
LSH_BANDS = 20
LSH_ROWS = 5


def normalize(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).lower()
    characters = [
        character if character.isalnum() or character.isspace() else " "
        for character in normalized
    ]
    return " ".join("".join(characters).split())


def kmp_search(text: str, pattern: str, max_matches: int = 4096) -> list[int]:
    if not pattern or max_matches <= 0 or len(pattern) > len(text):
        return []

    lps = [0] * len(pattern)
    prefix_length = 0
    for index in range(1, len(pattern)):
        while prefix_length and pattern[index] != pattern[prefix_length]:
            prefix_length = lps[prefix_length - 1]
        if pattern[index] == pattern[prefix_length]:
            prefix_length += 1
            lps[index] = prefix_length

    matches: list[int] = []
    pattern_index = 0
    for text_index, character in enumerate(text):
        while pattern_index and character != pattern[pattern_index]:
            pattern_index = lps[pattern_index - 1]
        if character == pattern[pattern_index]:
            pattern_index += 1
            if pattern_index == len(pattern):
                matches.append(text_index - pattern_index + 1)
                if len(matches) >= max_matches:
                    break
                pattern_index = lps[pattern_index - 1]
    return matches


def rabin_karp_windows(
    text: str,
    reference: str,
    window: int = MIN_EXACT_WINDOW,
    max_matches: int = 4096,
) -> list[tuple[int, int]]:
    if window <= 0 or len(text) < window or len(reference) < window:
        return []

    base = 256
    modulus = 1_000_000_007
    highest_power = pow(base, window - 1, modulus)
    reference_hashes: dict[int, list[int]] = defaultdict(list)

    reference_hash = 0
    for character in reference[:window]:
        reference_hash = (reference_hash * base + ord(character)) % modulus
    reference_hashes[reference_hash].append(0)

    for index in range(window, len(reference)):
        reference_hash = (
            (reference_hash - ord(reference[index - window]) * highest_power)
            * base
            + ord(reference[index])
        ) % modulus
        reference_hashes[reference_hash].append(index - window + 1)

    text_hash = 0
    for character in text[:window]:
        text_hash = (text_hash * base + ord(character)) % modulus

    matches: list[tuple[int, int]] = []

    def add_verified_matches(text_start: int, rolling_hash: int) -> bool:
        for reference_start in reference_hashes.get(rolling_hash, ())[:16]:
            if text[text_start : text_start + window] == reference[
                reference_start : reference_start + window
            ]:
                matches.append((text_start, reference_start))
                if len(matches) >= max_matches:
                    return True
        return False

    if add_verified_matches(0, text_hash):
        return matches

    for index in range(window, len(text)):
        text_hash = (
            (text_hash - ord(text[index - window]) * highest_power) * base
            + ord(text[index])
        ) % modulus
        if add_verified_matches(index - window + 1, text_hash):
            break
    return matches


def token_shingles(tokens: list[str], size: int) -> list[tuple[int, str]]:
    if size <= 0 or len(tokens) < size:
        return []
    return [
        (index, " ".join(tokens[index : index + size]))
        for index in range(len(tokens) - size + 1)
    ]


def _stable_hash(value: str, seed: int = 0) -> int:
    digest = hashlib.blake2b(
        f"{seed}:{value}".encode("utf-8"), digest_size=8
    ).digest()
    return int.from_bytes(digest, "big")


def winnow_fingerprints(
    text: str, shingle_size: int = SHINGLE_SIZE, guarantee_words: int = 9
) -> set[int]:
    shingles = token_shingles(text.split(), shingle_size)
    hashes = [(position, _stable_hash(shingle)) for position, shingle in shingles]
    window_size = max(1, guarantee_words - shingle_size + 1)
    if not hashes:
        return set()

    selected: set[int] = set()
    previous_minimum: tuple[int, int] | None = None
    for start in range(max(1, len(hashes) - window_size + 1)):
        minimum = min(
            hashes[start : start + window_size],
            key=lambda item: (item[1], -item[0]),
        )
        if minimum != previous_minimum:
            selected.add(minimum[1])
            previous_minimum = minimum
    return selected


def minhash_signature(shingles: set[str], count: int = MINHASH_COUNT) -> tuple[int, ...]:
    if not shingles:
        return tuple([2**64 - 1] * count)
    return tuple(
        min(_stable_hash(shingle, seed) for shingle in shingles)
        for seed in range(count)
    )


@dataclass
class LSHIndex:
    bands: int = LSH_BANDS
    rows: int = LSH_ROWS

    def __post_init__(self) -> None:
        if self.bands <= 0 or self.rows <= 0:
            raise ValueError("LSH bands and rows must be positive.")
        self.tables: list[dict[tuple[int, ...], set[str]]] = [
            defaultdict(set) for _ in range(self.bands)
        ]

    def add(self, document_id: str, signature: tuple[int, ...]) -> None:
        if len(signature) != self.bands * self.rows:
            raise ValueError("The signature length must equal bands multiplied by rows.")
        for band in range(self.bands):
            start = band * self.rows
            key = signature[start : start + self.rows]
            self.tables[band][key].add(document_id)

    def query(self, signature: tuple[int, ...]) -> set[str]:
        if len(signature) != self.bands * self.rows:
            raise ValueError("The signature length must equal bands multiplied by rows.")
        candidates: set[str] = set()
        for band in range(self.bands):
            start = band * self.rows
            candidates.update(
                self.tables[band].get(signature[start : start + self.rows], set())
            )
        return candidates


def _jaccard(left: set[str] | set[int], right: set[str] | set[int]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def _tfidf_cosine(query: str, reference: str) -> float:
    documents = [query.split(), reference.split()]
    if not documents[0] or not documents[1]:
        return 0.0

    features: list[Counter[str]] = []
    for tokens in documents:
        terms = tokens[:]
        terms.extend(
            f"{tokens[index]} {tokens[index + 1]}"
            for index in range(len(tokens) - 1)
        )
        features.append(Counter(terms))

    document_frequency: Counter[str] = Counter()
    for terms in features:
        document_frequency.update(terms.keys())
    vocabulary = set(features[0]) | set(features[1])
    inverse_document_frequency = {
        term: math.log(3 / (document_frequency[term] + 1)) + 1
        for term in vocabulary
    }

    vectors = [
        {
            term: (frequency / max(1, sum(terms.values())))
            * inverse_document_frequency[term]
            for term, frequency in terms.items()
        }
        for terms in features
    ]
    dot_product = sum(
        weight * vectors[1].get(term, 0.0) for term, weight in vectors[0].items()
    )
    left_norm = math.sqrt(sum(weight * weight for weight in vectors[0].values()))
    right_norm = math.sqrt(sum(weight * weight for weight in vectors[1].values()))
    if not left_norm or not right_norm:
        return 0.0
    return dot_product / (left_norm * right_norm)


def _matched_ranges(query: str, reference: str) -> list[tuple[int, int]]:
    if len(query) < MIN_EXACT_WINDOW or len(reference) < MIN_EXACT_WINDOW:
        return []

    ranges = [(start, start + MIN_EXACT_WINDOW) for start, _ in rabin_karp_windows(query, reference)]
    token_offsets = [
        (match.start(), match.end()) for match in re.finditer(r"\S+", query)
    ]
    chunk_words = 8
    for token_start in range(0, len(token_offsets) - chunk_words + 1, chunk_words):
        start = token_offsets[token_start][0]
        end = token_offsets[token_start + chunk_words - 1][1]
        phrase = query[start:end]
        if len(phrase) < MIN_EXACT_WINDOW:
            continue
        if kmp_search(reference, phrase, max_matches=16):
            ranges.append((start, end))
    return _merge_ranges(ranges)


def _merge_ranges(ranges: Iterable[tuple[int, int]]) -> list[tuple[int, int]]:
    merged: list[list[int]] = []
    for start, end in sorted(ranges):
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)
    return [(start, end) for start, end in merged]


def analyze(
    text: str,
    documents: dict[str, dict[str, str]],
    top_k: int = 5,
) -> dict[str, object]:
    normalized_query = normalize(text)
    if not normalized_query:
        raise ValueError("Enter some text to analyze.")
    if not documents:
        return {"overall": 0, "candidates": [], "lsh_candidate_count": 0}
    if top_k < 1:
        raise ValueError("top_k must be at least 1.")

    query_tokens = normalized_query.split()
    query_five_shingles = {
        shingle for _, shingle in token_shingles(query_tokens, SHINGLE_SIZE)
    }
    query_signature = minhash_signature(query_five_shingles)
    query_fingerprints = winnow_fingerprints(normalized_query)
    query_four_shingles = {
        shingle for _, shingle in token_shingles(query_tokens, 4)
    }
    lsh_index = LSHIndex()
    normalized_documents: dict[str, str] = {}
    for document_id, document in documents.items():
        normalized_reference = normalize(document["text"])
        normalized_documents[document_id] = normalized_reference
        reference_shingles = {
            shingle
            for _, shingle in token_shingles(
                normalized_reference.split(), SHINGLE_SIZE
            )
        }
        lsh_index.add(document_id, minhash_signature(reference_shingles))
    lsh_candidates = lsh_index.query(query_signature)

    candidates: list[dict[str, object]] = []
    for document_id, document in documents.items():
        reference = normalized_documents[document_id]
        exact_ranges = _matched_ranges(normalized_query, reference)
        exact_coverage = (
            sum(end - start for start, end in exact_ranges)
            / max(1, len(normalized_query))
        )
        reference_fingerprints = winnow_fingerprints(reference)
        winnow_overlap = _jaccard(query_fingerprints, reference_fingerprints)
        reference_four_shingles = {
            shingle for _, shingle in token_shingles(reference.split(), 4)
        }
        jaccard = _jaccard(query_four_shingles, reference_four_shingles)
        tfidf = _tfidf_cosine(normalized_query, reference)
        score = round(
            100
            * (
                0.4 * exact_coverage
                + 0.25 * winnow_overlap
                + 0.2 * tfidf
                + 0.15 * jaccard
            )
        )
        evidence = [
            normalized_query[start : min(end, start + 500)]
            for start, end in exact_ranges[:3]
        ]
        candidates.append(
            {
                "doc_id": document_id,
                "title": document["title"],
                "score": min(100, score),
                "exact_coverage": round(exact_coverage, 3),
                "winnow_overlap": round(winnow_overlap, 3),
                "tfidf": round(tfidf, 3),
                "jaccard": round(jaccard, 3),
                "lsh_candidate": document_id in lsh_candidates,
                "evidence": evidence,
            }
        )

    candidates.sort(key=lambda result: (-int(result["score"]), str(result["title"])))
    return {
        "overall": int(candidates[0]["score"]) if candidates else 0,
        "candidates": candidates[:top_k],
        "lsh_candidate_count": len(lsh_candidates),
    }
