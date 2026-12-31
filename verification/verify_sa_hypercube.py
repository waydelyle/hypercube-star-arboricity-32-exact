#!/usr/bin/env python3
"""
Standalone verifier for Hypercube Star Arboricity witnesses via Cayley quotient
lifting Cay(F_2^m, S) -> Q_n and explicit full-hypercube Q_n expansion.

Also hosts the single shared strict UTF-8 LF-only reader, strict JSON parser,
closed-schema Zenodo metadata validator (with ISO 7064 MOD 11-2 ORCID check),
and immutable release inventory validators used across all verification scripts.
"""

import argparse
import copy
import hashlib
import json
import math
import os
import re
import sys
import tempfile
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_TEXT_CHARS = frozenset(
    {
        "\x00",
        "\r",
        "\x0b",
        "\x0c",
        "\x1c",
        "\x1d",
        "\x1e",
        "\x85",
        "\u2028",
        "\u2029",
    }
)

ORCID_RE = re.compile(r"[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X]")
SHA256_LINE_RE = re.compile(r"([0-9a-f]{64})  ([^\n]+)")

EXPECTED_WITNESS_TOP_KEYS = frozenset({"n", "m", "k", "generators", "edges"})
EXPECTED_EDGE_KEYS = frozenset({"u", "v", "coord", "gen", "color"})

EXPECTED_ZENODO_TOP_KEYS = frozenset(
    {
        "title",
        "upload_type",
        "description",
        "creators",
        "license",
        "version",
        "keywords",
        "related_identifiers",
    }
)
EXPECTED_ZENODO_CREATOR_KEYS = frozenset({"name", "affiliation", "orcid"})
EXPECTED_ZENODO_REL_KEYS = frozenset({"identifier", "relation", "resource_type"})

EXPECTED_ZENODO_TITLE = (
    "Thirty-Two Exact Hypercube Star Arboricity Values (sa(Q_11) = 7 Through Q_59), "
    "Settling Karisani-Mahmoodian-Sobhani Conjecture 1 for All 2 <= n <= 66"
)
EXPECTED_ZENODO_UPLOAD_TYPE = "dataset"
EXPECTED_ZENODO_DESCRIPTION = (
    "Machine-verified Cayley-quotient star-forest decomposition witnesses establishing "
    "32 exact star arboricity values sa(Q_n) of n-dimensional hypercubes Q_n beyond "
    "the Karisani, Mahmoodian, and Sobhani (2014) product baseline, comprising 19 "
    "independent odd dimensions (n = 11 and n = 19, 21, 23, 25, 27, 35, 37, 39, 41, "
    "43, 45, 47, 49, 51, 53, 55, 57, 59) plus 13 even-dimensional corollaries "
    "(n = 22, 24, 26, 38, 40, 42, 46, 48, 50, 52, 54, 56, 58) following from KMS "
    "(2014) Theorem 1 and explicitly projected from Q_{n+1}. Together with sa(Q_1) = 1 "
    "handled separately and prior exact families, these results settle "
    "Karisani-Mahmoodian-Sobhani (2014) Conjecture 1 for all 2 <= n <= 66 (expanding "
    "verified coverage from n <= 10 to 2 <= n <= 66). As an explicit finite-range "
    "corollary, sa(Q_n) <= n/2 + floor(log_2 n) - 3 for all even n >= 64 (improving "
    "KMS 2014 Corollary 4 by 2, improving KMS 2014 Theorem 3 at 123 of 2,017 even n "
    "in [64, 4096], while recomputing the Cartesian-product bound directly from the "
    "new frontier improves KMS 2014 Theorem 3 at 819 of 2,017 even n in [64, 4096]; "
    "Wu and Peng (2026, DOI: 10.5281/zenodo.25697006) give an asymptotically stronger "
    "unrefereed bound for sufficiently large n around 6 billion+). Includes dual "
    "standalone verifiers (Python and C++20), full explicit graph expansions on Q_5, "
    "Q_6, Q_9, and Q_11, an archived RUP/DRAT UNSAT refutation control for Q_4 at "
    "k = 3, and hostile negative-control tests."
)
EXPECTED_ZENODO_CREATOR = {
    "name": "Lyle, Wayde",
    "affiliation": "Independent (Isle of Man)",
    "orcid": "0009-0002-3379-4540",
}
EXPECTED_ZENODO_LICENSE = "MIT"
EXPECTED_ZENODO_VERSION = "v1.0.1"
EXPECTED_ZENODO_KEYWORDS = [
    "star arboricity",
    "hypercube",
    "graph decomposition",
    "Karisani-Mahmoodian-Sobhani conjecture",
    "quotient lifting",
    "machine-verified witnesses",
]
EXPECTED_ZENODO_RELATED_IDENTIFIERS = [
    {
        "identifier": "10.5281/zenodo.25780300",
        "relation": "references",
        "resource_type": "dataset",
    }
]

IMMUTABLE_RELEASE_SHA256 = {
    ".gitignore": "deca209b49ac682c989eb81f0d6888a696e04f9da4db96fb9168afc1f2557f7f",
    "LICENSE": "87139eeaa93ec7b45b301588027b7eac36bbdf2a43389ce15e93724649624c5b",
    "README.md": "2829cb62df58ad7b1e1caeee58e5761c4f63fc0d74512f81d339e586648de2d3",
    "certificates/q4_k3.cnf": "1da1ef9a3570bfe4f806e94f5aa8da00a64f13405110624b120d3e67be05612e",
    "certificates/q4_k3.drat": "a26f8e0b9ee567dd66c912905cdacad4863f69dc72d88df3ac5f29f4241eecfd",
    "certificates/q4_k3_drat_trim.log": "572db3d02875f6c705a0dbfef1e7e5539087bb24659693ced4a7f3222fddfa91",
    "data/dead_end_ledger.csv": "7d9117bb44f805782a9b010edc3ff1bbe63cc5ae10b87fe2fdfb1e7fd184525a",
    "data/records.csv": "c2c8bc0f3ace0e8721ab2b357a802abcc9568a857b946fdb4b648767bf63ddf6",
    "data/sources.md": "dbf9be9549a0f65ff6b6b850904bce1451316d70b05d35bf918a81f387855660",
    "figures/hypercube_star_arboricity.png": "9542b98cc2346bfcd9f7627420de125d15e4b91207812cd4323434ba4bb262e1",
    "paper/MANUSCRIPT.md": "a3642844394acc366b2b39951004c120ca5db5de4ed628cb75699cd27cd90ff0",
    "solvers/sa_flow_manifold.cpp": "7f7999cce1d07063ce6f8d74f3d8cd1b0621b036f55ca88a67c6d527950df0ec",
    "solvers/sa_quotient_solver.cpp": "cdb9201755de0575be6667c685ce14d64476966663bfbc4bb2289d5205426f34",
    "verification/calibration_q5_k04.json": "1bae00832fe85220502056b1b6eacf276ba1a48e2de9b3307b7c8b7f05da1f7c",
    "verification/calibration_q6_k04.json": "4ad94af547d1a2072a70a9f48683c1dffdc7c36bb98add9b0f103913d78ff1c6",
    "verification/calibration_q9_k06.json": "cdc80b209502ea01dbaad8afbc988ded43c6445d658085171de2a3b80f80f0c4",
    "verification/verify_sa_independent.cpp": "b770ecd417a2f9c666ec7d6fdd4f7b48c0344a0dfd3a5831ccec3944b25879ef",
    "witnesses/q11_k07.json": "9e83b7572b340845cfa59e87733be18c672ff4a1ac2cfaa37dc733f59525ee5c",
    "witnesses/q19_k11.json": "929544f25d2fccc9b18dba53a307337d897a321cdeafe4973353f02f1c90bce2",
    "witnesses/q21_k12.json": "ce8e872e38ed7af76efb24932190d1ed55838892bb8531324006346c0d41475d",
    "witnesses/q22_k13.json": "e8bd28c27d4d097851c64bab1a8bd9de2c684345f7863ef9af3818051a021b6f",
    "witnesses/q23_k13.json": "3cf21ccef1e3a8df27a0ddbc9767c7af613ae58d93bc87d7c80d4a2d372605ef",
    "witnesses/q24_k14.json": "968ca3b22b1a5c94a45048aa88a06986e91e6c4c64d0bafed51bd081566808ff",
    "witnesses/q25_k14.json": "395d0641758ead9fcbea986ca9559a6114629783a17d3c6aa090f8086b527445",
    "witnesses/q26_k15.json": "e35c476403bb03da14018585ae0f74f75085a174557316d8d17583c25777e15e",
    "witnesses/q27_k15.json": "0ac8a15c6647cbd209fe66c13fa2372032b91d4aa57ce89d5c9030f893c59bad",
    "witnesses/q35_k19.json": "35db98b287edada353b651e953726d84019affb6895acfff078e7f3c5b38348f",
    "witnesses/q37_k20.json": "b18ef0bfb2e1ed2794e6e0da94775ee497f087ff2b2489d1abc5450f7288b086",
    "witnesses/q38_k21.json": "d4076237737bcbdce33c5313316304c17e7df66a0eaf78d89cef608d37b073aa",
    "witnesses/q39_k21.json": "950ebacb676a73987c6bf01fd7c5a80599e4dcef9bcd7a4ad0b4beadd4edc634",
    "witnesses/q40_k22.json": "69bcc02d07928294a49cc3e62b26252b4786829a365ca4e8d5b36998f4cfd116",
    "witnesses/q41_k22.json": "27d2c24d987858b21f6c6e6ddff776e78dd1f23a6e4368a4c47a09539d1bd293",
    "witnesses/q42_k23.json": "514b89b4bf04381be3f9c7ba893aa49b3e4bdcfc41b292a5020e9be778540c18",
    "witnesses/q43_k23.json": "127875ae2a34b8ead050e2b3275d5716dda30eef0fed4d5e342668f9abc44782",
    "witnesses/q45_k24.json": "dc9d5bac346c0475238307c569f3f804cbcb189eddb3dedb6ea766fe33078514",
    "witnesses/q46_k25.json": "bdd533f71e6c75d9b06ebe41f5e1a2a9e951ee65ecf7f6d311fae422ae985eb4",
    "witnesses/q47_k25.json": "1491d64c0a795df36bb48f8cdac0d29f9db079ca3cf01f6e8c233670b2fa29c7",
    "witnesses/q48_k26.json": "09c57fb48e888d008a18575e5ef289a76c213779e434dd66e97de7c54c76cf74",
    "witnesses/q49_k26.json": "a2867cbed730b1652e40b8d0a019615686d650da75be7e055defcc3ae252507f",
    "witnesses/q50_k27.json": "a4f44cd738303007710f52231dbe76b4e8298644c5f27aff595d6a5a2eee0149",
    "witnesses/q51_k27.json": "242c259e05622f7d352cbbd5ea971173fc71b2a62f469838ca36db66e320f667",
    "witnesses/q52_k28.json": "4721e32448f62a6956238151d6d0b0ce093628ca0fa1e8082820b7fbd4afe9ce",
    "witnesses/q53_k28.json": "2a183fd85c0d56f2c45db3fa8932e3666adce94f6dfea0ec3a5917dd7ca574dc",
    "witnesses/q54_k29.json": "7938725b5d07031afc77575557cdf0467ee427d47e90c38ac7ed6566bca7c03a",
    "witnesses/q55_k29.json": "373a5c6be50d6d5022c865f0d5f5f89bc0857aa1cab605b0979620d4bc4e9df4",
    "witnesses/q56_k30.json": "ed40378f8af0450f13a733aa9ccbb47139aa9f24a49e4ff6c6276726b2b351fe",
    "witnesses/q57_k30.json": "4c157709b7ee87b1f12ab8e1630fd3a7c9a0d60931e1d877e1202c71710ee55c",
    "witnesses/q58_k31.json": "442c19a85f09b30e5ce27899cd0415111c9f2306b68cece9a46143ad2757ab89",
    "witnesses/q59_k31.json": "8d40fcaa7d5a2d00adac8623cf668bbbdf64866d1d01f46c41aea8230593cfa6",
}

MUTABLE_RELEASE_FILES = frozenset(
    {
        ".zenodo.json",
        "figures/generate_figure.py",
        "verification/run_all_checks.py",
        "verification/verify_bounds.py",
        "verification/verify_drat_rup.py",
        "verification/verify_sa_hypercube.py",
    }
)

EXPECTED_SHA256SUMS_ENTRIES = frozenset(IMMUTABLE_RELEASE_SHA256.keys()) | MUTABLE_RELEASE_FILES
EXPECTED_REPO_FILES = EXPECTED_SHA256SUMS_ENTRIES | {"SHA256SUMS"}


def _require(cond, msg: str) -> None:
    if not cond:
        raise ValueError(msg)


def python_subprocess_prefix() -> list[str]:
    cmd = [sys.executable]
    if sys.dont_write_bytecode:
        cmd.append("-B")
    if sys.flags.optimize >= 2:
        cmd.append("-OO")
    elif sys.flags.optimize == 1:
        cmd.append("-O")
    return cmd


def validate_strict_text(text: str, label: str = "<text>") -> str:
    _require(isinstance(text, str), f"{label}: expected str")
    if text.startswith("\ufeff"):
        raise ValueError(f"{label}: forbidden UTF-8 BOM")
    for ch in text:
        if ch in FORBIDDEN_TEXT_CHARS:
            raise ValueError(f"{label}: forbidden control or line-separator character U+{ord(ch):04X}")
        code = ord(ch)
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"{label}: unpaired UTF-16 surrogate U+{code:04X}")
    return text


def decode_strict_utf8_lf(raw: bytes, label: str = "<bytes>") -> str:
    _require(isinstance(raw, (bytes, bytearray)), f"{label}: expected bytes")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"{label}: forbidden UTF-8 BOM")
    if b"\x00" in raw:
        raise ValueError(f"{label}: forbidden NUL byte")
    if b"\r" in raw:
        raise ValueError(f"{label}: forbidden carriage return CR")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label}: invalid UTF-8: {exc}") from exc
    return validate_strict_text(text, label)


def read_strict_utf8_lf(path: Path) -> str:
    p = Path(path)
    _require(p.exists() and p.is_file(), f"file not found or not regular file: {p}")
    return decode_strict_utf8_lf(p.read_bytes(), label=str(p))


def split_lf_lines(text: str) -> list[str]:
    if not text:
        return []
    if text.endswith("\n"):
        return text[:-1].split("\n")
    return text.split("\n")


def sha256_file(path: Path) -> str:
    p = Path(path)
    _require(p.exists() and p.is_file(), f"file not found or not regular file: {p}")
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _strict_parse_constant(token: str):
    raise ValueError(f"forbidden JSON constant: {token!r}")


def _strict_parse_int(token: str) -> int:
    if token == "-0":
        raise ValueError("forbidden negative zero JSON integer: '-0'")
    return int(token)


def _strict_parse_float(token: str) -> float:
    val = float(token)
    if not math.isfinite(val):
        raise ValueError(f"JSON float overflow or non-finite value: {token!r}")
    if val == 0.0 and (token.startswith("-") or math.copysign(1.0, val) < 0.0):
        raise ValueError(f"forbidden negative zero JSON float: {token!r}")
    mantissa = token.lstrip("+-").split("e", 1)[0].split("E", 1)[0]
    if val == 0.0 and any(ch in "123456789" for ch in mantissa):
        raise ValueError(f"JSON float underflow to zero: {token!r}")
    return val


def _validate_json_string(text: str, context: str) -> None:
    if "\x00" in text:
        raise ValueError(f"{context}: contains decoded NUL byte")
    for ch in text:
        code = ord(ch)
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"{context}: contains unpaired UTF-16 surrogate U+{code:04X}")


def _strict_object_pairs_hook(pairs):
    obj = {}
    for k, v in pairs:
        _validate_json_string(k, "JSON object key")
        if k in obj:
            raise ValueError(f"duplicate JSON key: {k!r}")
        obj[k] = v
    return obj


def _validate_json_tree(obj, ctx: str = "$") -> None:
    if isinstance(obj, str):
        _validate_json_string(obj, ctx)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _validate_json_tree(item, f"{ctx}[{idx}]")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _require(isinstance(k, str), f"{ctx}: non-string JSON key {k!r}")
            _validate_json_string(k, f"{ctx}.{k!r}")
            _validate_json_tree(v, f"{ctx}.{k}")
    elif isinstance(obj, float):
        _require(math.isfinite(obj), f"{ctx}: non-finite float {obj!r}")
        _require(not (obj == 0.0 and math.copysign(1.0, obj) < 0.0), f"{ctx}: negative zero float")
    elif obj is None or isinstance(obj, (bool, int)):
        return
    else:
        raise ValueError(f"{ctx}: unsupported JSON value type {type(obj).__name__}")


def parse_strict_json(text: str, label: str = "<json>"):
    validate_strict_text(text, label)
    data = json.loads(
        text,
        parse_constant=_strict_parse_constant,
        parse_float=_strict_parse_float,
        parse_int=_strict_parse_int,
        object_pairs_hook=_strict_object_pairs_hook,
    )
    _validate_json_tree(data)
    return data


def load_strict_json(path: Path):
    text = read_strict_utf8_lf(path)
    return parse_strict_json(text, label=str(path))


def dump_strict_json(obj, **kwargs) -> str:
    kwargs["allow_nan"] = False
    return json.dumps(obj, **kwargs)


def validate_orcid_checksum(orcid: str) -> None:
    _require(isinstance(orcid, str) and bool(ORCID_RE.fullmatch(orcid)), f"invalid ORCID format: {orcid!r}")
    digits = orcid.replace("-", "")
    total = 0
    for ch in digits[:15]:
        total = (total + int(ch)) * 2
    remainder = total % 11
    result = (12 - remainder) % 11
    expected_check = "X" if result == 10 else str(result)
    _require(
        digits[15] == expected_check,
        f"ORCID ISO 7064 MOD 11-2 checksum mismatch for {orcid!r}: got {digits[15]!r}, expected {expected_check!r}",
    )


def validate_zenodo_metadata(path: Path) -> dict:
    data = load_strict_json(path)
    _require(isinstance(data, dict), ".zenodo.json top-level must be an object")
    actual_keys = frozenset(data.keys())
    _require(
        actual_keys == EXPECTED_ZENODO_TOP_KEYS,
        f".zenodo.json schema mismatch: extra={sorted(actual_keys - EXPECTED_ZENODO_TOP_KEYS)}, "
        f"missing={sorted(EXPECTED_ZENODO_TOP_KEYS - actual_keys)}",
    )
    _require(data["title"] == EXPECTED_ZENODO_TITLE, ".zenodo.json title mismatch")
    _require(data["upload_type"] == EXPECTED_ZENODO_UPLOAD_TYPE, ".zenodo.json upload_type mismatch")
    _require(data["description"] == EXPECTED_ZENODO_DESCRIPTION, ".zenodo.json description mismatch")
    _require(data["license"] == EXPECTED_ZENODO_LICENSE, ".zenodo.json license mismatch")
    _require(data["version"] == EXPECTED_ZENODO_VERSION, ".zenodo.json version mismatch")
    _require(
        isinstance(data["keywords"], list) and data["keywords"] == EXPECTED_ZENODO_KEYWORDS,
        ".zenodo.json keywords mismatch",
    )

    creators = data["creators"]
    _require(isinstance(creators, list) and len(creators) == 1, ".zenodo.json must have exactly one creator")
    creator = creators[0]
    _require(isinstance(creator, dict), ".zenodo.json creator entry must be an object")
    _require(
        frozenset(creator.keys()) == EXPECTED_ZENODO_CREATOR_KEYS,
        f".zenodo.json creator schema mismatch: {sorted(creator.keys())}",
    )
    validate_orcid_checksum(creator["orcid"])
    _require(creator == EXPECTED_ZENODO_CREATOR, ".zenodo.json creator details mismatch")

    related = data["related_identifiers"]
    _require(isinstance(related, list) and len(related) == 1, ".zenodo.json must have exactly one related_identifier")
    rel0 = related[0]
    _require(isinstance(rel0, dict), ".zenodo.json related_identifiers[0] must be an object")
    _require(
        frozenset(rel0.keys()) == EXPECTED_ZENODO_REL_KEYS,
        f".zenodo.json related_identifiers schema mismatch: {sorted(rel0.keys())}",
    )
    _require(related == EXPECTED_ZENODO_RELATED_IDENTIFIERS, ".zenodo.json related_identifiers mismatch")
    return data


def validate_prose_files(root: Path) -> None:
    root_dir = Path(root).resolve()
    checks = [
        (
            "README.md",
            [
                "Thirty-Two Exact Hypercube Star Arboricity Values",
                "sa(Q_11) = 7",
                "2 <= n <= 66",
                "0009-0002-3379-4540",
            ],
        ),
        (
            "paper/MANUSCRIPT.md",
            [
                "Thirty-Two Exact Hypercube Star Arboricity Values",
                "Conjecture 1",
                "Cay(F_2^m, S)",
                "0009-0002-3379-4540",
            ],
        ),
        (
            "data/sources.md",
            [
                "Karisani, E. S. Mahmoodian, and N. K. Sobhani (2014)",
                "10.5281/zenodo.25780300",
                "10.5281/zenodo.25697006",
            ],
        ),
        (
            "LICENSE",
            [
                "MIT License",
                "Copyright (c) 2026 Wayde Lyle",
            ],
        ),
    ]
    for rel, anchors in checks:
        text = read_strict_utf8_lf(root_dir / rel)
        _require(len(text) > 0, f"{rel}: empty file")
        for anchor in anchors:
            _require(anchor in text, f"{rel}: missing required content anchor {anchor!r}")


def validate_immutable_inventory(root: Path, relpaths=None, skip_relpaths=()) -> None:
    root_dir = Path(root).resolve()
    skip_set = set(skip_relpaths)
    targets = IMMUTABLE_RELEASE_SHA256.keys() if relpaths is None else relpaths
    for rel in sorted(targets):
        if rel in skip_set:
            continue
        _require(rel in IMMUTABLE_RELEASE_SHA256, f"unknown immutable release path: {rel}")
        expected_hash = IMMUTABLE_RELEASE_SHA256[rel]
        actual_hash = sha256_file(root_dir / rel)
        _require(
            actual_hash == expected_hash,
            f"immutable release SHA-256 mismatch for {rel}: got {actual_hash}, expected {expected_hash}",
        )


def _is_valid_git_ref_name(ref_name: str) -> bool:
    if not ref_name.startswith("refs/") or ref_name.endswith("/") or ref_name.endswith("."):
        return False
    parts = ref_name.split("/")
    if len(parts) < 3:
        return False
    for seg in parts[1:]:
        if (
            not seg
            or seg in (".", "..")
            or ".." in seg
            or seg.startswith(".")
            or seg.endswith(".")
            or seg.endswith(".lock")
        ):
            return False
        if not re.fullmatch(r"[A-Za-z0-9._-]+", seg):
            return False
    return True


def _is_genuine_root_git_dir(dpath: Path) -> bool:
    """Confirm top-level .git is real Git repository metadata with valid HEAD, config, objects, and refs."""
    if os.path.islink(dpath) or not dpath.is_dir():
        return False
    head_p = dpath / "HEAD"
    cfg_p = dpath / "config"
    if os.path.islink(head_p) or not head_p.is_file():
        return False
    if os.path.islink(cfg_p) or not cfg_p.is_file():
        return False
    for sub in ("objects", "refs"):
        sp = dpath / sub
        if os.path.islink(sp) or not sp.is_dir():
            return False
    try:
        head_txt = head_p.read_bytes().decode("ascii")
        cfg_txt = cfg_p.read_bytes().decode("utf-8", errors="strict")
    except Exception:
        return False
    if "[core]" not in cfg_txt:
        return False
    if head_txt.startswith("ref: ") and head_txt.endswith("\n"):
        if not _is_valid_git_ref_name(head_txt[5:-1]):
            return False
    elif not re.fullmatch(r"[0-9a-f]{40}\n", head_txt):
        return False

    allowed_git_entries = frozenset({
        "HEAD", "config", "description", "index", "packed-refs", "FETCH_HEAD",
        "ORIG_HEAD", "COMMIT_EDITMSG", "MERGE_HEAD", "MERGE_MSG", "shallow",
        "objects", "refs", "logs", "info", "hooks", "branches", "rr-cache",
    })
    try:
        top_entries = os.listdir(dpath)
    except OSError:
        return False
    for entry in top_entries:
        ep = dpath / entry
        if os.path.islink(ep) or entry not in allowed_git_entries:
            return False

    # Validate .git/objects strictly (only 2-hex fanout dirs with 38-hex loose objects, info/, pack/)
    obj_dir = dpath / "objects"
    try:
        for oe in os.listdir(obj_dir):
            op = obj_dir / oe
            if os.path.islink(op) or not op.is_dir():
                return False
            if oe in ("info", "pack"):
                for sub_e in os.listdir(op):
                    sp = op / sub_e
                    if os.path.islink(sp) or not sp.is_file():
                        return False
                    if oe == "pack" and not re.fullmatch(
                        r"(?:pack-[0-9a-f]{40}\.(?:pack|idx|rev|bitmap|mtimes)|multi-pack-index)",
                        sub_e,
                    ):
                        return False
                    if oe == "info" and sub_e not in ("packs", "alternates", "commit-graph", "commit-graphs"):
                        return False
            elif re.fullmatch(r"[0-9a-f]{2}", oe):
                for sub_e in os.listdir(op):
                    sp = op / sub_e
                    if os.path.islink(sp) or not sp.is_file() or not re.fullmatch(r"[0-9a-f]{38}", sub_e):
                        return False
            else:
                return False

        # Validate .git/refs strictly (only heads/tags/remotes dirs and valid 40-hex or symref files)
        refs_dir = dpath / "refs"
        allowed_ref_roots = frozenset({"heads", "tags", "remotes"})
        for re_entry in os.listdir(refs_dir):
            rp = refs_dir / re_entry
            if os.path.islink(rp) or not rp.is_dir() or re_entry not in allowed_ref_roots:
                return False
            for rdp, rdns, rfns in os.walk(rp, followlinks=False):
                rcp = Path(rdp)
                for rdn in rdns:
                    if os.path.islink(rcp / rdn):
                        return False
                for rfn in rfns:
                    rfp = rcp / rfn
                    if os.path.islink(rfp) or not rfp.is_file():
                        return False
                    rtxt = rfp.read_bytes().decode("ascii")
                    if not (
                        re.fullmatch(r"[0-9a-f]{40}\n", rtxt)
                        or (rtxt.startswith("ref: ") and rtxt.endswith("\n") and _is_valid_git_ref_name(rtxt[5:-1]))
                    ):
                        return False

        # Reject any symlink or unreadable directory anywhere inside .git/
        walk_failed = [False]
        def _mark_err(_err: OSError) -> None:
            walk_failed[0] = True
        for dp, dns, fns in os.walk(dpath, followlinks=False, onerror=_mark_err):
            if walk_failed[0]:
                return False
            cur_p = Path(dp)
            for dn in dns:
                if os.path.islink(cur_p / dn):
                    return False
            for fn in fns:
                if os.path.islink(cur_p / fn):
                    return False
        if walk_failed[0]:
            return False
    except OSError:
        return False
    return True


def validate_repo_directory_inventory(root: Path, allow_missing=()) -> None:
    root_dir = Path(root).resolve()
    _require(root_dir.exists() and root_dir.is_dir(), f"repository root not found: {root}")
    allow_missing_set = set(allow_missing)

    allowed_dirs: set[str] = set()
    for rel in EXPECTED_REPO_FILES:
        cur = Path(rel).parent
        while str(cur) not in ("", "."):
            allowed_dirs.add(cur.as_posix())
            cur = cur.parent

    def _raise_walk_error(err: OSError) -> None:
        raise ValueError(f"unreadable directory during repository inventory scan: {err}")

    found = set()
    for dirpath, dirnames, filenames in os.walk(root_dir, followlinks=False, onerror=_raise_walk_error):
        cur_dir = Path(dirpath)
        rel_dir = cur_dir.relative_to(root_dir)
        parts = rel_dir.parts
        is_root = len(parts) == 0

        kept_dirs: list[str] = []
        for dname in dirnames:
            dpath = cur_dir / dname
            drel = (rel_dir / dname).as_posix() if not is_root else dname
            _require(not os.path.islink(dpath), f"symlink directory forbidden inside repository: {drel}")
            if is_root and dname == ".git" and _is_genuine_root_git_dir(dpath):
                continue
            if (
                not sys.dont_write_bytecode
                and len(parts) == 1
                and parts[0] in ("verification", "figures")
                and dname == "__pycache__"
            ):
                kept_dirs.append(dname)
                continue
            _require(drel in allowed_dirs, f"unexpected directory inside repository: {drel}")
            kept_dirs.append(dname)
        dirnames[:] = kept_dirs

        if (
            not sys.dont_write_bytecode
            and len(parts) == 2
            and parts[0] in ("verification", "figures")
            and parts[1] == "__pycache__"
        ):
            for fn in filenames:
                fpath = cur_dir / fn
                _require(not os.path.islink(fpath), f"symlink forbidden in __pycache__: {rel_dir / fn}")
                _require(fn.endswith(".pyc") or fn.endswith(".pyo"), f"surplus file in __pycache__: {rel_dir / fn}")
            continue

        for fn in filenames:
            fpath = cur_dir / fn
            rel_path = (rel_dir / fn).as_posix() if parts else fn
            _require(not os.path.islink(fpath), f"symlink file forbidden inside repository: {rel_path}")
            found.add(rel_path)

    surplus = sorted(found - EXPECTED_REPO_FILES)
    _require(not surplus, f"surplus unexpected repository files detected: {surplus}")
    missing = sorted((EXPECTED_REPO_FILES - allow_missing_set) - found)
    _require(not missing, f"missing expected repository files: {missing}")


def validate_sha256sums(root: Path, skip_relpaths=()) -> dict[str, str]:
    root_dir = Path(root).resolve()
    skip_set = set(skip_relpaths)
    sums_path = root_dir / "SHA256SUMS"
    text = read_strict_utf8_lf(sums_path)
    _require(text.endswith("\n"), "SHA256SUMS must end with a single LF newline")
    lines = split_lf_lines(text)
    _require(len(lines) == len(EXPECTED_SHA256SUMS_ENTRIES), f"SHA256SUMS line count mismatch: {len(lines)}")

    entries: dict[str, str] = {}
    ordered_paths: list[str] = []
    for lineno, line in enumerate(lines, 1):
        m = SHA256_LINE_RE.fullmatch(line)
        _require(m is not None, f"SHA256SUMS line {lineno} has invalid format: {line!r}")
        digest, rel = m.group(1), m.group(2)
        _require(not rel.startswith("./") and not rel.startswith("/"), f"SHA256SUMS line {lineno} invalid path: {rel!r}")
        _require(rel not in entries, f"SHA256SUMS duplicate path on line {lineno}: {rel!r}")
        entries[rel] = digest
        ordered_paths.append(rel)

    _require(ordered_paths == sorted(ordered_paths), "SHA256SUMS paths must be in sorted order")
    actual_paths = frozenset(entries.keys())
    _require(
        actual_paths == EXPECTED_SHA256SUMS_ENTRIES,
        f"SHA256SUMS inventory mismatch: extra={sorted(actual_paths - EXPECTED_SHA256SUMS_ENTRIES)}, "
        f"missing={sorted(EXPECTED_SHA256SUMS_ENTRIES - actual_paths)}",
    )

    for rel, expected_digest in entries.items():
        if rel in IMMUTABLE_RELEASE_SHA256:
            pinned = IMMUTABLE_RELEASE_SHA256[rel]
            _require(
                expected_digest == pinned,
                f"SHA256SUMS diverges from immutable release digest for {rel}: manifest={expected_digest}, pinned={pinned}",
            )
        if rel in skip_set:
            continue
        actual_digest = sha256_file(root_dir / rel)
        _require(
            actual_digest == expected_digest,
            f"SHA256SUMS mismatch for {rel}: disk={actual_digest}, manifest={expected_digest}",
        )
    return entries


def _is_strict_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def check_star_forest_from_edges(num_vertices, edge_list):
    """
    Elementary check that (num_vertices, edge_list) is a simple star forest:
    - No self-loops
    - No parallel edges
    - No edge joining two vertices of degree >= 2
    - Every connected component is a tree with at most one vertex of degree >= 2
    """
    adj = [[] for _ in range(num_vertices)]
    seen_pairs = set()
    for u, v in edge_list:
        if not (0 <= u < num_vertices and 0 <= v < num_vertices):
            return False, f"vertex out of range: ({u}, {v})", {}
        if u == v:
            return False, f"self-loop at vertex {u}", {}
        a, b = (u, v) if u < v else (v, u)
        if (a, b) in seen_pairs:
            return False, f"parallel edge ({a}, {b}) inside single forest", {}
        seen_pairs.add((a, b))
        adj[u].append(v)
        adj[v].append(u)

    for u, v in edge_list:
        if len(adj[u]) >= 2 and len(adj[v]) >= 2:
            return (
                False,
                f"non-star edge ({u},{v}) with deg({u})={len(adj[u])}, deg({v})={len(adj[v])}",
                {},
            )

    visited = [False] * num_vertices
    num_stars = 0
    max_star_deg = 0
    for s in range(num_vertices):
        if visited[s] or not adj[s]:
            continue
        q = deque([s])
        visited[s] = True
        comp_nodes = []
        comp_deg_sum = 0
        while q:
            u = q.popleft()
            comp_nodes.append(u)
            comp_deg_sum += len(adj[u])
            for w in adj[u]:
                if not visited[w]:
                    visited[w] = True
                    q.append(w)
        comp_edges = comp_deg_sum // 2
        if comp_edges != len(comp_nodes) - 1:
            return (
                False,
                f"component containing {s} has cycle (|V|={len(comp_nodes)}, |E|={comp_edges})",
                {},
            )
        high_deg = [u for u in comp_nodes if len(adj[u]) >= 2]
        if len(high_deg) > 1:
            return (
                False,
                f"component containing {s} has {len(high_deg)} vertices of degree >= 2",
                {},
            )
        num_stars += 1
        dmax = max(len(adj[u]) for u in comp_nodes)
        if dmax > max_star_deg:
            max_star_deg = dmax

    return (
        True,
        "OK",
        {"edges": len(edge_list), "non_trivial_stars": num_stars, "max_star_deg": max_star_deg},
    )


def verify_witness_dict(data, materialize_full_qn=True, require_all_colors=True, require_full_span=True):
    if not isinstance(data, dict):
        return False, "top-level JSON must be an object", {}

    actual_top_keys = frozenset(data.keys())
    if actual_top_keys != EXPECTED_WITNESS_TOP_KEYS:
        missing = sorted(EXPECTED_WITNESS_TOP_KEYS - actual_top_keys)
        extra = sorted(actual_top_keys - EXPECTED_WITNESS_TOP_KEYS)
        return False, f"witness schema mismatch: missing={missing}, extra={extra}", {}

    n, m, k = data["n"], data["m"], data["k"]
    gens = data["generators"]
    edges = data["edges"]

    if not (_is_strict_int(n) and _is_strict_int(m) and _is_strict_int(k)):
        return False, "n, m, k must be strict integers", {}
    if not (1 <= n <= 10000 and 1 <= m <= 20 and 1 <= k <= 10000):
        return False, f"invalid dimensions n={n}, m={m}, k={k}", {}
    if not isinstance(gens, list) or len(gens) != n:
        return False, f"expected {n} generators, got {len(gens) if isinstance(gens, list) else type(gens)}", {}
    if not isinstance(edges, list):
        return False, "edges must be a list", {}

    N = 1 << m
    for r, g in enumerate(gens):
        if not _is_strict_int(g) or not (1 <= g < N):
            return False, f"invalid generator g[{r}]={g} for F_2^{m}", {}

    # Check linear span over F_2^m
    span = {0}
    for g in gens:
        span |= {x ^ g for x in span}
    if require_full_span and len(span) != N:
        return False, f"generators do not span F_2^{m} (span size {len(span)} != {N})", {}

    expected_edges = set()
    for r, g in enumerate(gens):
        for a in range(N):
            b = a ^ g
            if a < b:
                expected_edges.add((a, b, r))

    seen_edges = set()
    color_edges = [[] for _ in range(k)]
    coord_inc = [[set() for _ in range(k)] for _ in range(N)]
    edge_rows = []
    lift_color = {}

    for idx, rec in enumerate(edges):
        if not isinstance(rec, dict):
            return False, f"edge row {idx} is not an object", {}
        rec_keys = frozenset(rec.keys())
        if rec_keys != EXPECTED_EDGE_KEYS:
            missing = sorted(EXPECTED_EDGE_KEYS - rec_keys)
            extra = sorted(rec_keys - EXPECTED_EDGE_KEYS)
            return False, f"edge row {idx} schema mismatch: missing={missing}, extra={extra}", {}
        for fld in ("u", "v", "coord", "gen", "color"):
            if not _is_strict_int(rec[fld]):
                return False, f"edge row {idx} has invalid or non-integer field '{fld}'", {}
        u, v, r, gen, c = rec["u"], rec["v"], rec["coord"], rec["gen"], rec["color"]
        if not (0 <= u < N and 0 <= v < N):
            return False, f"edge row {idx} endpoint out of range: ({u}, {v})", {}
        if u == v:
            return False, f"edge row {idx} self-loop at vertex {u}", {}
        if not (0 <= r < n):
            return False, f"edge row {idx} invalid coord {r}", {}
        if not (0 <= c < k):
            return False, f"edge row {idx} invalid color {c}", {}
        if gen != gens[r]:
            return False, f"edge row {idx} gen={gen} != generators[{r}]={gens[r]}", {}
        if (u ^ v) != gens[r]:
            return False, f"edge row {idx} ({u},{v}) coord {r} has u^v={u^v} != gen={gens[r]}", {}
        a, b = (u, v) if u < v else (v, u)
        key = (a, b, r)
        if key in seen_edges:
            return False, f"duplicate edge {key} in witness", {}
        seen_edges.add(key)
        color_edges[c].append((a, b))
        coord_inc[a][c].add(r)
        coord_inc[b][c].add(r)
        edge_rows.append((a, b, r, c))
        lift_color[(a, r)] = c
        lift_color[(b, r)] = c

    if seen_edges != expected_edges:
        missing = len(expected_edges - seen_edges)
        extra = len(seen_edges - expected_edges)
        return False, f"edge mismatch in quotient: missing={missing}, extra={extra}", {}

    if require_all_colors:
        empty_cols = [c for c in range(k) if not color_edges[c]]
        if empty_cols:
            return False, f"unused color classes: {empty_cols}", {}

    # Independent check A: exact local coordinate-incidence lifting criterion
    for a, b, r, c in edge_rows:
        if coord_inc[a][c] != {r} and coord_inc[b][c] != {r}:
            return (
                False,
                f"local star criterion failed on ({a},{b},coord={r},color={c}): "
                f"D(a,c)={sorted(coord_inc[a][c])}, D(b,c)={sorted(coord_inc[b][c])}",
                {},
            )

    # Independent check B: explicit BFS simple star-forest check per color class
    quotient_color_counts = []
    for c in range(k):
        ok, reason, stats = check_star_forest_from_edges(N, color_edges[c])
        if not ok:
            return False, f"quotient color {c} failed star-forest check: {reason}", {}
        quotient_color_counts.append(stats["edges"])

    summary = {
        "n": n,
        "m": m,
        "k": k,
        "quotient_vertices": N,
        "quotient_edges": len(expected_edges),
        "quotient_color_counts": quotient_color_counts,
        "full_expanded": False,
    }

    # Explicit full Q_n expansion for small dimensions (n <= 14)
    if materialize_full_qn and n <= 14:
        V_qn = 1 << n
        E_qn_expected = n * (1 << (n - 1))
        phi = [0] * V_qn
        for x in range(1, V_qn):
            lsb = x & -x
            bit = lsb.bit_length() - 1
            phi[x] = phi[x ^ lsb] ^ gens[bit]

        qn_color_edges = [[] for _ in range(k)]
        total_edges = 0
        for x in range(V_qn):
            px = phi[x]
            for r in range(n):
                y = x ^ (1 << r)
                if x < y:
                    if (px ^ phi[y]) != gens[r]:
                        return False, f"homomorphism violation at ({x}, {y}, r={r})", {}
                    c = lift_color[(px, r)]
                    qn_color_edges[c].append((x, y))
                    total_edges += 1

        if total_edges != E_qn_expected:
            return False, f"full Q_{n} edge count mismatch: {total_edges} != {E_qn_expected}", {}

        full_counts = []
        full_stars = []
        for c in range(k):
            ok, reason, stats = check_star_forest_from_edges(V_qn, qn_color_edges[c])
            if not ok:
                return False, f"full Q_{n} color {c} failed star-forest check: {reason}", {}
            full_counts.append(stats["edges"])
            full_stars.append(stats["non_trivial_stars"])

        summary.update(
            {
                "full_expanded": True,
                "full_vertices": V_qn,
                "full_edges": total_edges,
                "full_color_counts": full_counts,
                "full_star_counts": full_stars,
            }
        )

    return True, "ALL CHECKS PASSED", summary


def verify_quotient_witness(witness_path, materialize_full_qn=True):
    try:
        data = load_strict_json(Path(witness_path))
    except Exception as exc:
        return False, f"JSON parse error: {exc}", {}
    return verify_witness_dict(data, materialize_full_qn=materialize_full_qn)


def run_selftest(root: Path = ROOT) -> None:
    root_dir = Path(root).resolve()

    # 1. Pre-validate all shipped baselines before running hostile negative controls
    validate_zenodo_metadata(root_dir / ".zenodo.json")
    witness_files = sorted((root_dir / "witnesses").glob("q*_k*.json"))
    _require(len(witness_files) == 32, f"expected 32 shipped witnesses, found {len(witness_files)}")
    for wf in witness_files:
        ok, msg, _ = verify_quotient_witness(wf, materialize_full_qn=True)
        _require(ok, f"baseline witness failed ({wf.name}): {msg}")
    for cal_name in ("calibration_q5_k04.json", "calibration_q6_k04.json", "calibration_q9_k06.json"):
        ok, msg, info = verify_quotient_witness(root_dir / "verification" / cal_name, materialize_full_qn=True)
        _require(ok and info.get("full_expanded"), f"baseline calibration failed ({cal_name}): {msg}")

    # 2. Strict raw-byte UTF-8 LF-only negative controls
    bad_byte_cases = [
        ("utf8_bom", b"\xef\xbb\xbf{}\n"),
        ("raw_nul", b"{\x00}\n"),
        ("crlf", b"{}\r\n"),
        ("vertical_tab", b"{\x0b}\n"),
        ("form_feed", b"{\x0c}\n"),
        ("fs_1c", b"{\x1c}\n"),
        ("gs_1d", b"{\x1d}\n"),
        ("rs_1e", b"{\x1e}\n"),
        ("nel_85", "{\x85}\n".encode("utf-8")),
        ("line_sep_2028", "{\u2028}\n".encode("utf-8")),
        ("para_sep_2029", "{\u2029}\n".encode("utf-8")),
        ("invalid_utf8", b"\xff\xfe\n"),
    ]
    for name, raw in bad_byte_cases:
        try:
            decode_strict_utf8_lf(raw, label=name)
        except ValueError:
            pass
        else:
            raise ValueError(f"selftest failed: {name} was unexpectedly accepted")

    # 3. Strict JSON parser negative controls
    bad_json_cases = [
        ("nan", '{"a": NaN}'),
        ("pos_inf", '{"a": Infinity}'),
        ("neg_inf", '{"a": -Infinity}'),
        ("neg_zero_int", '{"a": -0}'),
        ("neg_zero_float", '{"a": -0.0}'),
        ("float_overflow", '{"a": 1e400}'),
        ("float_underflow", '{"a": 1e-400}'),
        ("duplicate_key", '{"a": 1, "a": 2}'),
        ("duplicate_decoded_key", '{"a": 1, "\\u0061": 2}'),
        ("decoded_nul", '{"a": "\\u0000"}'),
        ("unpaired_surrogate_val", '{"a": "\\ud800"}'),
        ("unpaired_surrogate_key", '{"\\udfff": 1}'),
    ]
    for name, payload in bad_json_cases:
        try:
            parse_strict_json(payload, label=name)
        except ValueError:
            pass
        else:
            raise ValueError(f"selftest failed: JSON case {name} was unexpectedly accepted")

    # Verify allow_nan=False on dump_strict_json
    try:
        dump_strict_json({"x": float("nan")})
    except ValueError:
        pass
    else:
        raise ValueError("selftest failed: dump_strict_json allowed NaN")

    # 4. Closed-schema witness and ORCID/Zenodo negative controls
    base_q11 = load_strict_json(root_dir / "witnesses" / "q11_k07.json")
    extra_top = copy.deepcopy(base_q11)
    extra_top["surplus"] = 1
    ok, _, _ = verify_witness_dict(extra_top, materialize_full_qn=False)
    _require(not ok, "selftest failed: extra top-level witness key accepted")

    extra_edge = copy.deepcopy(base_q11)
    extra_edge["edges"][0]["surplus"] = 0
    ok, _, _ = verify_witness_dict(extra_edge, materialize_full_qn=False)
    _require(not ok, "selftest failed: extra edge key accepted")

    bad_orcids = ["0009-0002-3379-4541", "0009-0002-3379-454X", "0009000233794540", "bad"]
    for bad_o in bad_orcids:
        try:
            validate_orcid_checksum(bad_o)
        except ValueError:
            pass
        else:
            raise ValueError(f"selftest failed: invalid ORCID {bad_o!r} accepted")

    base_zenodo = load_strict_json(root_dir / ".zenodo.json")
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        # Tampered Zenodo extra key
        z_extra = copy.deepcopy(base_zenodo)
        z_extra["extra"] = "bad"
        z_path = td_path / "zenodo_extra.json"
        z_path.write_bytes((dump_strict_json(z_extra) + "\n").encode("utf-8"))
        try:
            validate_zenodo_metadata(z_path)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: extra .zenodo.json key accepted")

        # Tampered Zenodo ORCID
        z_orcid = copy.deepcopy(base_zenodo)
        z_orcid["creators"][0]["orcid"] = "0009-0002-3379-4541"
        z_orcid_path = td_path / "zenodo_orcid.json"
        z_orcid_path.write_bytes((dump_strict_json(z_orcid) + "\n").encode("utf-8"))
        try:
            validate_zenodo_metadata(z_orcid_path)
        except ValueError:
            pass
        else:
            raise ValueError("selftest failed: invalid .zenodo.json ORCID accepted")

        # Symlinked witness file and directory
        sym_dir = td_path / "linked_witnesses"
        sym_dir.symlink_to(root_dir / "witnesses")
        sym_file = td_path / "q11_link.json"
        sym_file.symlink_to(root_dir / "witnesses" / "q11_k07.json")
        ok1, msg1, _ = verify_quotient_witness(sym_dir / "q11_k07.json", materialize_full_qn=False)
        _require(ok1, f"selftest failed on symlinked directory: {msg1}")
        ok2, msg2, _ = verify_quotient_witness(sym_file, materialize_full_qn=False)
        _require(ok2, f"selftest failed on symlinked witness file: {msg2}")

    print("[PASS] verify_sa_hypercube.py selftest: baselines verified and all hostile controls rejected")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify Hypercube Star Arboricity Cayley-quotient JSON witnesses."
    )
    parser.add_argument("witnesses", nargs="*", type=Path, help="Path(s) to witness JSON file(s).")
    parser.add_argument("--no-full", action="store_true", help="Skip explicit full Q_n expansion for n <= 14.")
    parser.add_argument("--selftest", action="store_true", help="Run baseline pre-validation and hostile self-tests.")
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root directory for --selftest.")
    args = parser.parse_args()

    if args.selftest:
        run_selftest(root=args.root)
        if not args.witnesses:
            return 0

    if not args.witnesses:
        parser.error("provide at least one witness JSON path or --selftest")

    full = not args.no_full
    for wp in args.witnesses:
        ok, msg, info = verify_quotient_witness(wp, materialize_full_qn=full)
        if not ok:
            print(f"[FAIL] {wp}: {msg}", file=sys.stderr)
            return 1
        print(
            f"[PASS] Q_{info['n']} quotient Cay(F_2^{info['m']}, S) "
            f"(|V|={info['quotient_vertices']}, |E|={info['quotient_edges']}) -> k={info['k']} simple star forests"
        )
        if info.get("full_expanded"):
            print(
                f"[PASS] Explicit full Q_{info['n']} (|V|={info['full_vertices']}, |E|={info['full_edges']}) "
                f"verified: edge counts={info['full_color_counts']}"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
