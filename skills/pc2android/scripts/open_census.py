"""Read-only universal open-census ledger parser and single-layer scanner."""

from pathlib import Path

from resource_preprocess import conversion_binding

CATEGORIES = (
    "implemented",
    "unsupported",
    "host-substitute",
    "unreachable",
    "preprocess-substitute",
)
CANONICAL_CATEGORIES = frozenset(CATEGORIES)
MANAGED_ENGINES = (
    "aoi",
    "pasture",
    "srpgstudio",
    "artemis",
    "bishop",
    "willplus",
    "qlie",
    "krkr",
    "reallive",
    "malie",
    "siglus",
)
ENGINE_CRATE_DIRS = {
    "siglus": "crysirror-siglus-integrated",
}
LEDGER_COLUMNS = ("id", "surface", "native_status", "category", "evidence")
LEDGER_FILENAME = "open-ledger.tsv"


def engine_crate_dir(engine):
    """Directory name under crates/ that holds an engine's open ledger."""
    return ENGINE_CRATE_DIRS.get(engine, f"crysirror-{engine}")


def _is_tier_exempt_token(value):
    return str(value or "").strip().lower().replace("-", "_") == "tier_exempt"


def _is_tier_exempt_name(name):
    normalized = name.lower().replace("-", "_")
    stem = Path(normalized).stem
    return stem == "tier_exempt" or normalized.startswith("tier_exempt_")


def _find_tier_exempt_configs(root_path, crate_dir):
    found = []
    if root_path.is_dir():
        for entry in sorted(root_path.iterdir()):
            if entry.is_file() and _is_tier_exempt_name(entry.name):
                found.append(entry)
    if crate_dir.is_dir():
        for entry in sorted(crate_dir.rglob("*")):
            if entry.is_file() and _is_tier_exempt_name(entry.name) and entry not in found:
                found.append(entry)
    return found


def _validate_row(row, location):
    errors = []
    for field in ("id", "surface", "native_status"):
        if not row[field]:
            errors.append(f"{location}: missing required '{field}' in row {row!r}")
        elif _is_tier_exempt_token(row[field]):
            errors.append(f"{location}: tier_exempt {field} rejected in row {row!r}")
    category = row["category"]
    if category not in CANONICAL_CATEGORIES:
        errors.append(
            f"{location}: unknown category {category!r} in row {row!r} "
            f"(expected one of {', '.join(CATEGORIES)})"
        )
    if not row["evidence"]:
        errors.append(f"{location}: missing evidence in row {row!r}")
    elif category == "preprocess-substitute" and conversion_binding(row["evidence"]) is None:
        errors.append(
            f"{location}: preprocess-substitute evidence does not bind a real "
            f"resource_preprocess conversion in row {row!r}"
        )
    return errors


def _is_adjudicated_row(row):
    if not isinstance(row, dict):
        return False
    category = str(row.get("category") or "").strip()
    evidence = str(row.get("evidence") or "").strip()
    if category not in CANONICAL_CATEGORIES or not evidence:
        return False
    for field in ("id", "surface", "native_status"):
        if _is_tier_exempt_token(row.get(field)):
            return False
    return True


def _parse_ledger(ledger_path, *, strict):
    if not ledger_path.is_file():
        return None, [], 0, set()

    text = ledger_path.read_text(encoding="utf-8-sig")
    header = None
    rows = []
    errors = []
    bad_rows = 0
    seen_ids = {}
    bad_indices = set()

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        cells = [cell.strip() for cell in raw_line.rstrip("\r\n").split("\t")]
        location = f"{ledger_path}:{lineno}"
        if header is None:
            if tuple(cells) != LEDGER_COLUMNS:
                msg = (
                    f"{location}: invalid ledger header {cells!r} "
                    f"(expected {list(LEDGER_COLUMNS)})"
                )
                if strict:
                    raise ValueError(msg)
                return [], [msg], 1, set()
            header = tuple(cells)
            continue

        if len(cells) != len(header):
            msg = (
                f"{location}: invalid column count {len(cells)} "
                f"(expected {len(header)}) in line {raw_line!r}"
            )
            if strict:
                raise ValueError(msg)
            errors.append(msg)
            bad_rows += 1
            continue

        row = dict(zip(header, cells))
        row_errors = _validate_row(row, location)
        row_id = row["id"]
        if row_id:
            first_lineno = seen_ids.get(row_id)
            if first_lineno is not None:
                row_errors.append(
                    f"{location}: duplicate id {row_id!r} (first seen at line {first_lineno})"
                )
            else:
                seen_ids[row_id] = lineno
        if row_errors:
            if strict:
                raise ValueError(row_errors[0])
            errors.extend(row_errors)
            bad_rows += 1
            bad_indices.add(len(rows))
        rows.append(row)

    if header is None:
        msg = (
            f"{ledger_path}:1: empty open-ledger.tsv "
            f"(missing header {list(LEDGER_COLUMNS)})"
        )
        if strict:
            raise ValueError(msg)
        return [], [msg], 1, set()

    return rows, errors, bad_rows, bad_indices


def load_ledger(ledger):
    """Parse an engine open-ledger.tsv into row dicts; return None if missing."""
    if ledger is None:
        return None
    rows, _, _, _ = _parse_ledger(Path(ledger), strict=True)
    return rows


def scan_engine(root, engine, *, require_non_empty=False):
    """Read-only scan of an engine's open-ledger.tsv and tier-exemption status."""
    engine_name = str(engine).strip() if engine is not None else ""
    if not engine_name or "/" in engine_name or "\\" in engine_name or ".." in engine_name:
        raise ValueError(f"invalid engine identifier: {engine!r}")

    root_path = Path(root)
    crate_dir = root_path / "crates" / engine_crate_dir(engine_name)
    ledger_path = crate_dir / LEDGER_FILENAME

    rows, errors, bad_rows, bad_indices = _parse_ledger(ledger_path, strict=False)
    exists = rows is not None
    if rows is None:
        rows = []
        errors.insert(0, f"missing open-ledger.tsv for {engine_name}: {ledger_path}")
        bad_rows = max(bad_rows, 1)
    elif require_non_empty and not rows:
        errors.append(
            f"empty open-ledger.tsv for {engine_name}: {ledger_path} (expected adjudicated rows)"
        )
        bad_rows = max(bad_rows, 1)

    exempt_configs = _find_tier_exempt_configs(root_path, crate_dir)
    for cfg in exempt_configs:
        errors.append(f"forbidden tier_exempt config for {engine_name}: {cfg}")
    if exempt_configs:
        bad_rows = max(bad_rows, 1)

    counts = {category: 0 for category in CATEGORIES}
    for index, row in enumerate(rows):
        if index not in bad_indices:
            counts[row["category"]] += 1

    return {
        "engine": engine_name,
        "ledger": str(ledger_path),
        "exists": exists,
        "counts": counts,
        "rows": rows,
        "errors": errors,
        "unadjudicated": bad_rows,
        "total": len(rows),
    }


def unadjudicated(report):
    """Count unadjudicated or errored rows in a scan report dict."""
    if not isinstance(report, dict):
        raise ValueError(f"census report must be a dict, got {type(report).__name__}")

    rows = report.get("rows")
    errors = report.get("errors") or []
    reported = report.get("unadjudicated")
    explicit = (
        reported
        if isinstance(reported, int) and not isinstance(reported, bool) and reported >= 0
        else 0
    )

    if rows is None:
        if "unadjudicated" in report:
            return max(explicit, 1 if errors else 0)
        return len(errors) if errors else 1

    row_bad = 0
    seen_ids = set()
    for row in rows:
        duplicate_id = False
        if isinstance(row, dict):
            row_id = str(row.get("id") or "").strip()
            if row_id:
                if row_id in seen_ids:
                    duplicate_id = True
                else:
                    seen_ids.add(row_id)
        if duplicate_id or not _is_adjudicated_row(row):
            row_bad += 1
    if row_bad > 0:
        return max(row_bad, explicit)
    if explicit > 0:
        return explicit
    return len(errors) if errors else 0
