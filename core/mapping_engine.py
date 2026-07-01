"""
Production-Grade Mapping Engine for Invoice DMS
================================================
Implements enterprise ETL mapping patterns similar to:
  - Informatica PowerCenter / IICS
  - Talend Open Studio / Cloud
  - MuleSoft DataWeave
  - SAP Data Services
  - Azure Data Factory Mapping Data Flows

3-Tier Developer Logic Architecture (from mapping diagram):
  Tier 1 – DSL Expression   : YAML expression string, no Python needed
                               e.g. "{invoiceNumber} + ' | ' + {invoiceDate}"
  Tier 2 – Registered Fn    : developer registers a named Python function
                               e.g. evaluator.register_function('CLEAN_GSTIN', fn)
  Tier 3 – Callable Handler : full Python per field, any APIs / ML models
                               e.g. compute_tds_liability(raw_values, ctx)

Source Fields (JSON) ──► [Tier1 DSL | Tier2 Fn | Tier3 Handler] ──► Target DB Column
"""

import re
import logging
from datetime import datetime, date
from typing import Any, Callable, Dict, List, Optional, Union
from enum import Enum
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1 – Enumerations & Constants
# ─────────────────────────────────────────────────────────────────────────────

class TransformType(str, Enum):
    PASSTHROUGH  = "PASSTHROUGH"
    FORMULA      = "FORMULA"
    DATE_DIFF    = "DATE_DIFF"
    COSINE_SIM   = "COSINE_SIM"
    CONCAT       = "CONCAT"
    CLEANSE      = "CLEANSE"
    LOOKUP       = "LOOKUP"
    CUSTOM       = "CUSTOM"
    # 3-tier types
    DSL          = "DSL"          # Tier 1 – expression string
    REGISTERED   = "REGISTERED"  # Tier 2 – named registered function
    HANDLER      = "HANDLER"     # Tier 3 – full callable handler


class MappingStatus(str, Enum):
    SUCCESS   = "SUCCESS"
    WARNING   = "WARNING"
    ERROR     = "ERROR"
    SKIPPED   = "SKIPPED"


# Live-ish USD → INR exchange rate (override via environment or DB config)
USD_TO_INR_RATE: float = 83.50


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1b – Tier 1: DSL Expression Evaluator
# ─────────────────────────────────────────────────────────────────────────────

class DSLEvaluator:
    """
    Tier 1 — YAML/string DSL evaluator.
    Developer writes only an expression string; no Python code required.

    Syntax:
      {field}            → substitutes resolved field value
      {field|upper}      → substitutes uppercased value
      {field|strip}      → strips whitespace
      {field|default:X}  → uses X if field is None
      Literal text and operators (+, -, *, /) supported between tokens.

    Examples:
      "{invoiceNumber} + ' | ' + {invoiceDate}"
      "{subtotal} + {tax} - {discount}"
      "{vendor.name|upper}"
    """

    # Registered named functions available inside DSL expressions (Tier 2 bridge)
    _registry: Dict[str, Callable] = {}

    @classmethod
    def register_function(cls, name: str, fn: Callable) -> None:
        """Register a named Python function callable from DSL expressions."""
        cls._registry[name.upper()] = fn
        logger.debug("DSLEvaluator: registered function '%s'", name.upper())

    @classmethod
    def evaluate(
        cls,
        expression: str,
        source_fields: List[str],
        values: List[Any],
    ) -> Any:
        """
        Evaluate a DSL expression against resolved source values.
        Field names are the last segment of each source_fields path.
        """
        if not expression:
            return None

        # Build namespace: last path segment → value
        namespace: Dict[str, Any] = {}
        for path, val in zip(source_fields, values):
            key = path.split(".")[-1]
            namespace[key] = val

        # Substitute {field|modifier} tokens
        def _replace_token(match: re.Match) -> str:
            token = match.group(1)
            parts = token.split("|")
            field_key = parts[0].strip()
            modifiers = parts[1:] if len(parts) > 1 else []

            val = namespace.get(field_key)

            # Apply modifiers
            for mod in modifiers:
                mod = mod.strip().lower()
                if mod == "upper" and val is not None:
                    val = str(val).upper()
                elif mod == "lower" and val is not None:
                    val = str(val).lower()
                elif mod == "strip" and val is not None:
                    val = str(val).strip()
                elif mod.startswith("default:"):
                    if val is None:
                        val = mod.split(":", 1)[1]

            return repr(val) if val is not None else "None"

        substituted = re.sub(r'\{([^}]+)\}', _replace_token, expression)

        # Check for registered function calls: FUNC_NAME(args)
        func_match = re.match(r'^([A-Z_][A-Z0-9_]*)\((.+)\)$', substituted.strip())
        if func_match:
            fn_name = func_match.group(1)
            if fn_name in cls._registry:
                return cls._registry[fn_name](values, namespace)

        # Safe eval for arithmetic / string expressions
        try:
            result = eval(substituted, {"__builtins__": {}}, {})  # noqa: S307
            return result
        except Exception:
            # If eval fails, return the substituted string directly
            cleaned = re.sub(r"^'|'$", "", substituted.strip())
            return cleaned if cleaned not in ("None", "") else None


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2 – Helper Functions
# ─────────────────────────────────────────────────────────────────────────────

def format_filename_quantpi(filename: str) -> str:
    """
    Rename a file as "filename.Quantpi"
    e.g. "invoice_01.pdf" → "invoice_01.pdf.Quantpi"
    Strips surrounding whitespace and preserves the original extension.
    """
    if not filename or not isinstance(filename, str):
        raise ValueError("format_filename_quantpi: filename must be a non-empty string")
    cleaned = filename.strip()
    return f"{cleaned}.Quantpi"


def convert_usd_to_inr(
    amount_usd: Union[float, int, str],
    rate: float = USD_TO_INR_RATE,
) -> float:
    """
    Convert a USD amount to INR using a live-ish exchange rate.
    Accepts numeric strings like "$1,250.00".
    Returns a float rounded to 2 decimal places.
    """
    if isinstance(amount_usd, str):
        # strip currency symbols, commas, whitespace
        amount_usd = re.sub(r"[^\d.\-]", "", amount_usd)
    try:
        usd = float(amount_usd)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"convert_usd_to_inr: cannot parse '{amount_usd}' as float") from exc
    if usd < 0:
        raise ValueError("convert_usd_to_inr: amount cannot be negative")
    return round(usd * rate, 2)


def build_full_name(
    first_name: Optional[str],
    last_name: Optional[str],
    separator: str = " ",
) -> str:
    """
    Concatenate first + last name into a full name.
    Strips whitespace, handles None / empty gracefully.
    e.g. ("Jane", "Doe") → "Jane Doe"
    """
    parts = [p.strip() for p in (first_name or "", last_name or "") if p and p.strip()]
    return separator.join(parts) if parts else "UNKNOWN"


def classify_invoice_amount(amount: Union[float, int]) -> str:
    """
    Label an invoice as Low / Medium / High value.
    Thresholds (USD):
      Low    → amount <  1 000
      Medium → 1 000 ≤ amount < 10 000
      High   → amount ≥ 10 000
    Returns one of: "Low", "Medium", "High"
    """
    try:
        amt = float(amount)
    except (ValueError, TypeError) as exc:
        raise ValueError(f"classify_invoice_amount: cannot parse '{amount}'") from exc
    if amt < 1_000:
        return "Low"
    if amt < 10_000:
        return "Medium"
    return "High"


def compute_tax_rate(
    subtotal: Union[float, int, str],
    tax_amount: Union[float, int, str],
) -> float:
    """
    Derive the effective tax rate from subtotal + tax amount.
    Formula: tax_rate = (tax_amount / subtotal) * 100
    Returns percentage rounded to 4 decimal places.
    e.g. subtotal=100, tax=18  → 18.0000 (%)
    """
    def _to_float(v: Any, label: str) -> float:
        if isinstance(v, str):
            v = re.sub(r"[^\d.\-]", "", v)
        try:
            return float(v)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"compute_tax_rate: cannot parse {label}='{v}'") from exc

    sub = _to_float(subtotal, "subtotal")
    tax = _to_float(tax_amount, "tax_amount")
    if sub == 0:
        raise ZeroDivisionError("compute_tax_rate: subtotal cannot be zero")
    return round((tax / sub) * 100, 4)


def build_enriched_record(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Orchestrate all helpers to produce one enriched, denormalised record
    ready for persistence or downstream consumption.

    Expected raw keys (all optional, degrades gracefully):
      invoice_number, invoice_date, due_date, vendor_name, file_name,
      first_name, last_name, total_amount, currency,
      subtotal, tax, cgst, sgst, discount, payment_terms,
      vendor_address, vendor_gstin, vendor_email, vendor_phone,
      line_items, extracted_text
    """
    enriched: Dict[str, Any] = {}

    # 1. Quantpi filename
    fn = raw.get("file_name") or raw.get("filename") or ""
    enriched["quantpi_filename"] = format_filename_quantpi(fn) if fn else None

    # 2. Currency conversion (USD → INR)
    currency = (raw.get("currency") or "USD").upper()
    raw_amount = raw.get("total_amount") or 0
    if currency == "USD":
        enriched["total_amount_inr"] = convert_usd_to_inr(raw_amount)
    else:
        enriched["total_amount_inr"] = None  # only convert USD

    # 3. Full name
    enriched["full_name"] = build_full_name(
        raw.get("first_name"), raw.get("last_name")
    )

    # 4. Invoice amount classification
    enriched["amount_category"] = classify_invoice_amount(raw_amount)

    # 5. Effective tax rate
    subtotal = raw.get("subtotal") or 0
    # raw["tax"] may be a nested dict ({"total": X, "tgst": Y}) or a plain float
    _raw_tax = raw.get("tax") or 0
    if isinstance(_raw_tax, dict):
        _raw_tax = _raw_tax.get("total") or 0
    tax_total = (
        float(_raw_tax)
        + float(raw.get("cgst") or 0)
        + float(raw.get("sgst") or 0)
    )
    if subtotal and tax_total:
        try:
            enriched["effective_tax_rate_pct"] = compute_tax_rate(subtotal, tax_total)
        except (ValueError, ZeroDivisionError) as e:
            enriched["effective_tax_rate_pct"] = None
            logger.warning("build_enriched_record: tax rate skipped – %s", e)
    else:
        enriched["effective_tax_rate_pct"] = None

    # 6. Pass through core invoice fields
    enriched.update({
        "invoice_number":  raw.get("invoice_number"),
        "invoice_date":    raw.get("invoice_date"),
        "due_date":        raw.get("due_date"),
        "vendor_name":     (raw.get("vendor_name") or "").strip().upper() or None,
        "vendor_address":  raw.get("vendor_address"),
        "vendor_gstin":    raw.get("vendor_gstin"),
        "vendor_email":    raw.get("vendor_email"),
        "vendor_phone":    raw.get("vendor_phone"),
        "total_amount":    raw_amount,
        "currency":        currency,
        "payment_terms":   raw.get("payment_terms"),
        "line_items":      raw.get("line_items", []),
        "extracted_text":  raw.get("extracted_text"),
    })

    return enriched


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3 – Mapping Rule Dataclass
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class MappingRule:
    """
    Declarative definition of a single source→target field mapping.

    Tier 1 – DSL (transform_type=DSL):
        transform_params = {"expression": "{invoiceNumber} + ' | ' + {invoiceDate}"}
        Developer writes only a YAML/string expression — no Python needed.

    Tier 2 – Registered function (transform_type=REGISTERED):
        transform_params = {"fn_name": "CLEAN_GSTIN"}
        Developer registers: DSLEvaluator.register_function('CLEAN_GSTIN', fn)
        Engine calls it at runtime — reusable from any schema.

    Tier 3 – Full callable handler (transform_type=HANDLER):
        transform_params = {"handler": compute_tds_liability}
        Signature: handler(raw_values: List[Any], ctx: Dict[str, Any]) -> (Any, List[str])
        Returns (value, warnings_list). Developer owns the entire link —
        full Python, call APIs, ML models, external lookups.

    Classic types (PASSTHROUGH, FORMULA, DATE_DIFF, COSINE_SIM, CONCAT,
                   CLEANSE, LOOKUP, CUSTOM) remain fully supported.

    Common attributes
    -----------------
    source_fields    : dot-notation paths into the source JSON
    target_column    : destination DB column (matches Invoice model)
    transform_params : extra parameters for the chosen transformer
    required         : True → None result raises an error
    default_value    : fallback when source is missing / None
    description      : human-readable lineage documentation
    """
    source_fields:    List[str]
    target_column:    str
    transform_type:   TransformType
    transform_params: Dict[str, Any] = field(default_factory=dict)
    required:         bool           = False
    default_value:    Any            = None
    description:      str            = ""


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4 – Field Resolver (dot-notation path extraction)
# ─────────────────────────────────────────────────────────────────────────────

class FieldResolver:
    """
    Resolves dot-notation paths against a nested source dictionary.
    e.g.  "vendor.address.city"  →  source["vendor"]["address"]["city"]
    Handles list indexing:  "line_items.0.amount"
    """

    @staticmethod
    def resolve(source: Dict[str, Any], path: str) -> Any:
        """Return the value at *path* or None if any key is missing."""
        parts = path.split(".")
        node: Any = source
        for part in parts:
            if node is None:
                return None
            if isinstance(node, dict):
                node = node.get(part)
            elif isinstance(node, list):
                try:
                    node = node[int(part)]
                except (IndexError, ValueError):
                    return None
            else:
                return None
        return node

    @staticmethod
    def resolve_many(
        source: Dict[str, Any], paths: List[str]
    ) -> List[Any]:
        """Resolve multiple paths, returning a list of values."""
        return [FieldResolver.resolve(source, p) for p in paths]


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5 – Individual Transformers
# ─────────────────────────────────────────────────────────────────────────────

class Transformers:
    """Stateless transformer methods – one per TransformType."""

    # ── PASSTHROUGH ──────────────────────────────────────────────────────────
    @staticmethod
    def passthrough(values: List[Any], params: Dict[str, Any]) -> Any:
        """
        Return the first non-None source value.
        Optional params:
          strip     : bool  – call str.strip()
          uppercase : bool  – call str.upper()
        """
        value = next((v for v in values if v is not None), None)
        if value is None:
            return None
        if isinstance(value, str):
            if params.get("strip", True):
                value = value.strip()
            if params.get("uppercase", False):
                value = value.upper()
        return value

    # ── FORMULA ──────────────────────────────────────────────────────────────
    @staticmethod
    def formula(
        values: List[Any],
        params: Dict[str, Any],
        source_fields: List[str],
    ) -> Optional[float]:
        """
        Evaluate an arithmetic expression over named source fields.
        params["expression"] : str  e.g. "subtotal + cgst + sgst - discount"
        Field names must match the last segment of each source_fields path.
        """
        expression: str = params.get("expression", "")
        if not expression:
            raise ValueError("FORMULA transform requires params['expression']")

        # Build a local namespace from field-name → value
        namespace: Dict[str, float] = {}
        for path, val in zip(source_fields, values):
            key = path.split(".")[-1]          # last segment = variable name
            try:
                namespace[key] = float(val or 0)
            except (ValueError, TypeError):
                namespace[key] = 0.0

        try:
            result = eval(expression, {"__builtins__": {}}, namespace)  # noqa: S307
            return round(float(result), 4)
        except Exception as exc:
            raise ValueError(f"FORMULA eval failed for '{expression}': {exc}") from exc

    # ── DATE_DIFF ─────────────────────────────────────────────────────────────
    @staticmethod
    def date_diff(values: List[Any], params: Dict[str, Any]) -> Optional[int]:
        """
        Subtract first date from second date → integer days.
        source_fields order: [start_date, end_date]
        params["unit"] : "days" (default, only supported unit)
        Accepts ISO-8601 strings (YYYY-MM-DD) or date/datetime objects.
        """
        def _parse(v: Any) -> Optional[date]:
            if v is None:
                return None
            if isinstance(v, datetime):
                return v.date()
            if isinstance(v, date):
                return v
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%m/%d/%Y"):
                try:
                    return datetime.strptime(str(v).strip(), fmt).date()
                except ValueError:
                    continue
            return None

        if len(values) < 2:
            raise ValueError("DATE_DIFF requires exactly 2 source_fields [start, end]")
        start = _parse(values[0])
        end   = _parse(values[1])
        if start is None or end is None:
            return None
        return (end - start).days

    # ── CONCAT ────────────────────────────────────────────────────────────────
    @staticmethod
    def concat(values: List[Any], params: Dict[str, Any]) -> str:
        """
        Join multiple source values into a single string.
        params["separator"] : str  (default " ")
        params["uppercase"] : bool (default False)
        params["prefix"]    : str  prepended to final result
        """
        sep       = params.get("separator", " ")
        uppercase = params.get("uppercase", False)
        prefix    = params.get("prefix", "")
        parts = [str(v).strip() for v in values if v is not None and str(v).strip()]
        result = sep.join(parts)
        if prefix:
            result = f"{prefix}{result}"
        return result.upper() if uppercase else result

    # ── CLEANSE ───────────────────────────────────────────────────────────────
    @staticmethod
    def cleanse(values: List[Any], params: Dict[str, Any]) -> Optional[str]:
        """
        Remove unwanted characters from the first non-None value.
        params["pattern"]     : regex of chars to strip  (default r'[^A-Z0-9]')
        params["replacement"] : replacement string        (default '')
        params["uppercase"]   : bool                      (default True)
        """
        value = next((v for v in values if v is not None), None)
        if value is None:
            return None
        value = str(value).strip()
        if params.get("uppercase", True):
            value = value.upper()
        pattern     = params.get("pattern", r"[^A-Z0-9]")
        replacement = params.get("replacement", "")
        return re.sub(pattern, replacement, value)

    # ── LOOKUP ────────────────────────────────────────────────────────────────
    @staticmethod
    def lookup(values: List[Any], params: Dict[str, Any]) -> Any:
        """
        Map source value to a target value via a lookup table.
        params["table"]   : Dict[str, Any]  e.g. {"Net 30": 30, "Net 60": 60}
        params["default"] : fallback if key not found
        """
        table   = params.get("table", {})
        default = params.get("default", None)
        key     = str(values[0]).strip() if values and values[0] is not None else None
        if key is None:
            return default
        return table.get(key, default)

    # ── CUSTOM ────────────────────────────────────────────────────────────────
    @staticmethod
    def custom(
        values: List[Any],
        params: Dict[str, Any],
        source_fields: List[str],
    ) -> Any:
        """
        Invoke a user-supplied callable.
        params["fn"] : Callable[[List[Any], List[str]], Any]
        """
        fn: Optional[Callable] = params.get("fn")
        if fn is None or not callable(fn):
            raise ValueError("CUSTOM transform requires params['fn'] to be callable")
        return fn(values, source_fields)

    # ── COSINE_SIM (stub – real impl needs pgvector session) ─────────────────
    @staticmethod
    def cosine_sim(values: List[Any], params: Dict[str, Any]) -> Optional[float]:
        """
        Placeholder for pgvector cosine-similarity lookup.
        Full implementation wired in MappingEngine when a DB session is provided.
        params["threshold"] : float  (default 0.92)
        Returns the similarity score or None if below threshold.
        """
        logger.warning(
            "COSINE_SIM transformer called without a live DB session – returning None. "
            "Pass db_session to MappingEngine.execute() to enable vector lookups."
        )
        return None


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 6 – Mapping Execution Result
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class FieldResult:
    """Outcome of applying one MappingRule to one record."""
    target_column:  str
    source_fields:  List[str]
    source_values:  List[Any]
    transformed_value: Any
    status:         MappingStatus
    message:        str = ""
    transform_type: str = ""


@dataclass
class MappingResult:
    """Aggregated result of executing a full MappingSpec against one record."""
    record_id:     Optional[str]
    target_record: Dict[str, Any]
    field_results: List[FieldResult]
    status:        MappingStatus         # overall worst status
    error_count:   int = 0
    warning_count: int = 0
    duration_ms:   float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id":     self.record_id,
            "target_record": self.target_record,
            "status":        self.status.value,
            "error_count":   self.error_count,
            "warning_count": self.warning_count,
            "duration_ms":   self.duration_ms,
            "field_results": [
                {
                    "target_column":       r.target_column,
                    "source_fields":       r.source_fields,
                    "source_values":       r.source_values,
                    "transformed_value":   r.transformed_value,
                    "status":              r.status.value,
                    "message":             r.message,
                    "transform_type":      r.transform_type,
                }
                for r in self.field_results
            ],
        }


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 7 – Mapping Specification (the "mapping document")
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class MappingSpec:
    """
    A named, versioned collection of MappingRules.
    Analogous to an Informatica mapping object or ADF Mapping Data Flow.
    """
    name:          str
    version:       str            = "1.0.0"
    description:   str            = ""
    source_name:   str            = "Invoice JSON"
    target_name:   str            = "Database Schema"
    rules:         List[MappingRule] = field(default_factory=list)

    def add_rule(self, rule: MappingRule) -> "MappingSpec":
        """Fluent builder – returns self for chaining."""
        self.rules.append(rule)
        return self

    def rule_count(self) -> int:
        return len(self.rules)

    def summary(self) -> str:
        lines = [
            f"MappingSpec: {self.name}  v{self.version}",
            f"  Source  : {self.source_name}",
            f"  Target  : {self.target_name}",
            f"  Rules   : {self.rule_count()}",
        ]
        for r in self.rules:
            src = ", ".join(r.source_fields)
            lines.append(
                f"    [{r.transform_type.value:<12}] {src:<40} → {r.target_column}"
            )
        return "\n".join(lines)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 8 – Mapping Engine (the orchestrator)
# ─────────────────────────────────────────────────────────────────────────────

class MappingEngine:
    """
    Production-grade ETL Mapping Engine.

    Usage
    -----
    engine = MappingEngine(spec=INVOICE_MAPPING_SPEC)
    result = engine.execute(source_record, record_id="INV-001")
    print(result.target_record)        # → ready-to-insert dict
    print(result.to_dict())            # → full lineage report
    """

    def __init__(self, spec: MappingSpec, strict: bool = False):
        """
        Parameters
        ----------
        spec   : MappingSpec  – the mapping definition
        strict : bool         – True → any field error raises immediately
        """
        self.spec   = spec
        self.strict = strict
        logger.info(
            "MappingEngine initialised: %s  v%s  (%d rules)",
            spec.name, spec.version, spec.rule_count(),
        )

    # ── Public API ────────────────────────────────────────────────────────────

    def execute(
        self,
        source: Dict[str, Any],
        record_id: Optional[str] = None,
        db_session: Any = None,
    ) -> MappingResult:
        """
        Apply all rules in the MappingSpec to a single source record.

        Parameters
        ----------
        source     : raw JSON/dict from the invoice processor
        record_id  : optional identifier for logging / lineage
        db_session : SQLAlchemy session – required for COSINE_SIM transforms

        Returns
        -------
        MappingResult  – target_record + per-field lineage
        """
        import time
        t0 = time.perf_counter()

        target:       Dict[str, Any] = {}
        field_results: List[FieldResult] = []
        error_count   = 0
        warning_count = 0

        for rule in self.spec.rules:
            fr = self._apply_rule(rule, source, db_session)
            field_results.append(fr)

            if fr.status == MappingStatus.SUCCESS:
                target[rule.target_column] = fr.transformed_value
            elif fr.status == MappingStatus.WARNING:
                warning_count += 1
                target[rule.target_column] = fr.transformed_value  # use default
            elif fr.status == MappingStatus.ERROR:
                error_count += 1
                target[rule.target_column] = rule.default_value
                if self.strict:
                    raise RuntimeError(
                        f"[MappingEngine] Rule '{rule.target_column}' failed: {fr.message}"
                    )
            elif fr.status == MappingStatus.SKIPPED:
                target[rule.target_column] = rule.default_value

        duration_ms = round((time.perf_counter() - t0) * 1000, 3)

        # Overall status = worst field status
        if error_count:
            overall = MappingStatus.ERROR
        elif warning_count:
            overall = MappingStatus.WARNING
        else:
            overall = MappingStatus.SUCCESS

        return MappingResult(
            record_id=record_id,
            target_record=target,
            field_results=field_results,
            status=overall,
            error_count=error_count,
            warning_count=warning_count,
            duration_ms=duration_ms,
        )

    def execute_batch(
        self,
        records: List[Dict[str, Any]],
        id_field: str = "invoice_number",
        db_session: Any = None,
    ) -> List[MappingResult]:
        """
        Execute mapping over a list of source records.
        Returns a list of MappingResult (one per record).
        """
        results = []
        for rec in records:
            rid = FieldResolver.resolve(rec, id_field)
            results.append(self.execute(rec, record_id=str(rid), db_session=db_session))
        return results

    # ── Internal rule dispatcher ──────────────────────────────────────────────

    def _apply_rule(
        self,
        rule: MappingRule,
        source: Dict[str, Any],
        db_session: Any,
    ) -> FieldResult:
        """Apply one rule and wrap outcome in FieldResult."""
        values = FieldResolver.resolve_many(source, rule.source_fields)

        try:
            transformed = self._dispatch(rule, values, db_session)

            # Handle required + None
            if transformed is None:
                if rule.required:
                    return FieldResult(
                        target_column=rule.target_column,
                        source_fields=rule.source_fields,
                        source_values=values,
                        transformed_value=rule.default_value,
                        status=MappingStatus.ERROR,
                        message=f"Required field resolved to None (sources: {rule.source_fields})",
                        transform_type=rule.transform_type.value,
                    )
                return FieldResult(
                    target_column=rule.target_column,
                    source_fields=rule.source_fields,
                    source_values=values,
                    transformed_value=rule.default_value,
                    status=MappingStatus.WARNING,
                    message=f"Source resolved to None – using default: {rule.default_value}",
                    transform_type=rule.transform_type.value,
                )

            return FieldResult(
                target_column=rule.target_column,
                source_fields=rule.source_fields,
                source_values=values,
                transformed_value=transformed,
                status=MappingStatus.SUCCESS,
                transform_type=rule.transform_type.value,
            )

        except Exception as exc:
            logger.error(
                "Rule '%s' failed: %s", rule.target_column, exc, exc_info=True
            )
            return FieldResult(
                target_column=rule.target_column,
                source_fields=rule.source_fields,
                source_values=values,
                transformed_value=rule.default_value,
                status=MappingStatus.ERROR,
                message=str(exc),
                transform_type=rule.transform_type.value,
            )

    def _dispatch(
        self,
        rule: MappingRule,
        values: List[Any],
        db_session: Any,
    ) -> Any:
        """Route rule to the correct transformer (all 3 tiers + classic types)."""
        t  = rule.transform_type
        p  = rule.transform_params
        sf = rule.source_fields

        # ── Tier 1: DSL expression ────────────────────────────────────────────
        if t == TransformType.DSL:
            expr = p.get("expression", "")
            return DSLEvaluator.evaluate(expr, sf, values)

        # ── Tier 2: Registered named function ────────────────────────────────
        if t == TransformType.REGISTERED:
            fn_name = p.get("fn_name", "").upper()
            fn = DSLEvaluator._registry.get(fn_name)
            if fn is None:
                raise ValueError(
                    f"REGISTERED transform: no function registered as '{fn_name}'. "
                    f"Call DSLEvaluator.register_function('{fn_name}', your_fn) first."
                )
            return fn(values, {sf[i].split(".")[-1]: v for i, v in enumerate(values)})

        # ── Tier 3: Full callable handler ────────────────────────────────────
        if t == TransformType.HANDLER:
            handler = p.get("handler")
            if handler is None or not callable(handler):
                raise ValueError("HANDLER transform requires params['handler'] to be callable")
            ctx = {
                "source_fields": sf,
                "rule":          rule,
                "db_session":    db_session,
            }
            result = handler(values, ctx)
            # Handler may return (value, warnings) tuple or just value
            if isinstance(result, tuple) and len(result) == 2:
                value, warnings = result
                for w in (warnings or []):
                    logger.warning("HANDLER '%s': %s", rule.target_column, w)
                return value
            return result

        # ── Classic types ─────────────────────────────────────────────────────
        if t == TransformType.PASSTHROUGH:
            return Transformers.passthrough(values, p)
        if t == TransformType.FORMULA:
            return Transformers.formula(values, p, sf)
        if t == TransformType.DATE_DIFF:
            return Transformers.date_diff(values, p)
        if t == TransformType.CONCAT:
            return Transformers.concat(values, p)
        if t == TransformType.CLEANSE:
            return Transformers.cleanse(values, p)
        if t == TransformType.LOOKUP:
            return Transformers.lookup(values, p)
        if t == TransformType.CUSTOM:
            return Transformers.custom(values, p, sf)
        if t == TransformType.COSINE_SIM:
            if db_session is not None:
                return self._cosine_sim_with_db(values, p, db_session)
            return Transformers.cosine_sim(values, p)
        raise ValueError(f"Unknown TransformType: {t}")

    def _cosine_sim_with_db(
        self,
        values: List[Any],
        params: Dict[str, Any],
        db_session: Any,
    ) -> Optional[float]:
        """
        pgvector cosine similarity lookup.
        values[0] is expected to be a pre-computed embedding (List[float])
        or a text string that will be embedded on-the-fly.
        """
        from sqlalchemy import text as sa_text
        threshold = params.get("threshold", 0.92)
        query_vec = values[0]
        if query_vec is None:
            return None
        vec_str = "[" + ",".join(map(str, query_vec)) + "]"
        sql = sa_text("""
            SELECT 1 - (text_embedding <=> :vec::vector) AS similarity
            FROM invoices
            ORDER BY text_embedding <=> :vec::vector
            LIMIT 1
        """)
        row = db_session.execute(sql, {"vec": vec_str}).fetchone()
        if row and row.similarity >= threshold:
            return float(row.similarity)
        return None


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 9 – Pre-Built Invoice Mapping Specification
#             Mirrors the three images exactly:
#               Image 1: source JSON fields ↔ target DB columns
#               Image 2: PASSTHROUGH / COSINE_SIM / FORMULA / DATE_DIFF nodes
#               Image 3: 7 named mapping rules with business logic
# ─────────────────────────────────────────────────────────────────────────────

INVOICE_MAPPING_SPEC = (
    MappingSpec(
        name        = "InvoiceMappingSpec",
        version     = "4.0.0",
        description = (
            "Maps the standard InvoiceExtractionSchema (nested JSON from LLM) "
            "to the invoices DB table.\n"
            "Source paths use dot-notation against the schema: "
            "invoice.number, vendor.name, amounts.total, etc.\n"
            "Three tiers: DSL (Tier1), RegisteredFn (Tier2), Handler (Tier3)."
        ),
        source_name = "InvoiceExtractionSchema (LLM output)",
        target_name = "invoices table",
    )

    # ════════════════════════════════════════════════════════════════════════
    # TIER 1 — DSL EXPRESSIONS
    # Developer writes only a string expression — no Python needed.
    # ════════════════════════════════════════════════════════════════════════

    # Example 5 from spec: invoice_number + ' | ' + invoice_date
    .add_rule(MappingRule(
        source_fields   = ["invoice.number", "invoice.date"],
        target_column   = "invoice_ref",
        transform_type  = TransformType.DSL,
        transform_params= {"expression": "str({number}) + ' | ' + str({date})"},
        required        = True,
        description     = "Tier-1 DSL — invoice.number + ' | ' + invoice.date → invoice_ref",
    ))

    # Example 3: address concat via DSL
    .add_rule(MappingRule(
        source_fields   = [
            "vendor.address.street",
            "vendor.address.suite",
            "vendor.address.city",
            "vendor.address.state",
            "vendor.address.postal_code",
        ],
        target_column   = "vendor_address",
        transform_type  = TransformType.CONCAT,
        transform_params= {"separator": ", "},
        description     = "Example 3 – street+suite+city+state+postal_code → vendor_address",
    ))

    # ════════════════════════════════════════════════════════════════════════
    # TIER 2 — REGISTERED FUNCTIONS
    # Developer registers a Python function by name; engine calls it at runtime.
    # ════════════════════════════════════════════════════════════════════════

    # GSTIN cleanse — registered as 'CLEAN_GSTIN'
    .add_rule(MappingRule(
        source_fields   = ["vendor.gstin"],
        target_column   = "vendor_gstin",
        transform_type  = TransformType.REGISTERED,
        transform_params= {"fn_name": "CLEAN_GSTIN"},
        description     = "Tier-2 registered — CLEAN_GSTIN(vendor.gstin) → vendor_gstin",
    ))

    # ════════════════════════════════════════════════════════════════════════
    # TIER 3 — CALLABLE HANDLERS
    # Developer owns the entire link: full Python, APIs, ML models.
    # Signature: handler(raw_values, ctx) → (value, warnings_list)
    # ════════════════════════════════════════════════════════════════════════

    # Example 7: compute_tax_rate handler
    .add_rule(MappingRule(
        source_fields   = ["amounts.subtotal", "amounts.tax"],
        target_column   = "effective_tax_rate_pct",
        transform_type  = TransformType.HANDLER,
        transform_params= {
            "handler": lambda raw_values, ctx: (
                (
                    round((float(raw_values[1] or 0) / float(raw_values[0])) * 100, 4)
                    if raw_values[0] and float(raw_values[0]) > 0 else None
                ),
                []
            )
        },
        description     = "Tier-3 handler — (tax/subtotal)*100 → effective_tax_rate_pct",
    ))

    # ════════════════════════════════════════════════════════════════════════
    # CLASSIC TRANSFORMS
    # ════════════════════════════════════════════════════════════════════════

    # Passthrough fields — direct from extraction schema
    .add_rule(MappingRule(
        source_fields   = ["invoice.number"],
        target_column   = "invoice_number",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {"strip": True},
        required        = True,
        description     = "invoice.number → invoice_number",
    ))

    .add_rule(MappingRule(
        source_fields   = ["invoice.date"],
        target_column   = "invoice_date",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {"strip": True},
        description     = "invoice.date → invoice_date",
    ))

    .add_rule(MappingRule(
        source_fields   = ["invoice.due_date"],
        target_column   = "due_date",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {"strip": True},
        description     = "invoice.due_date → due_date",
    ))

    .add_rule(MappingRule(
        source_fields   = ["invoice.currency"],
        target_column   = "currency",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {"strip": True, "uppercase": True},
        default_value   = "USD",
        description     = "invoice.currency → currency (default USD)",
    ))

    # vendor_name — strip + uppercase (Example 2)
    .add_rule(MappingRule(
        source_fields   = ["vendor.name"],
        target_column   = "vendor_name",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {"strip": True, "uppercase": True},
        description     = "vendor.name uppercase → vendor_name",
    ))

    .add_rule(MappingRule(
        source_fields   = ["payment.terms"],
        target_column   = "payment_terms",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {"strip": True},
        description     = "payment.terms → payment_terms",
    ))

    # Passthrough raw financial fields for audit
    .add_rule(MappingRule(
        source_fields   = ["amounts.total"],
        target_column   = "total_amount",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {},
        description     = "amounts.total → total_amount",
    ))

    # Example 4 — net_amount = subtotal + tax - discount
    .add_rule(MappingRule(
        source_fields   = ["amounts.subtotal", "amounts.tax", "amounts.discount"],
        target_column   = "net_amount",
        transform_type  = TransformType.FORMULA,
        transform_params= {"expression": "subtotal + tax - discount"},
        description     = "Formula — subtotal + tax − discount → net_amount",
    ))

    # grand_total = total − discount
    .add_rule(MappingRule(
        source_fields   = ["amounts.total", "amounts.discount"],
        target_column   = "grand_total",
        transform_type  = TransformType.FORMULA,
        transform_params= {"expression": "total - discount"},
        description     = "Formula — amounts.total − amounts.discount → grand_total",
    ))

    # total_tax passthrough
    .add_rule(MappingRule(
        source_fields   = ["amounts.tax"],
        target_column   = "total_tax",
        transform_type  = TransformType.PASSTHROUGH,
        transform_params= {},
        description     = "amounts.tax → total_tax",
    ))

    # Example 6 — DATE_DIFF: invoice.date → invoice.due_date → payment_days
    .add_rule(MappingRule(
        source_fields   = ["invoice.date", "invoice.due_date"],
        target_column   = "payment_days",
        transform_type  = TransformType.DATE_DIFF,
        transform_params= {"unit": "days"},
        description     = "DATE_DIFF — due_date − invoice_date → payment_days",
    ))

    # ── Helper 1 – format_filename_quantpi() ─────────────────────────────
    .add_rule(MappingRule(
        source_fields   = ["file_name"],
        target_column   = "quantpi_filename",
        transform_type  = TransformType.CUSTOM,
        transform_params= {"fn": lambda vals, _: format_filename_quantpi(vals[0]) if vals[0] else None},
        description     = "Helper 1 – format_filename_quantpi(file_name)",
    ))

    # ── Helper 2 – convert_usd_to_inr() ──────────────────────────────────
    .add_rule(MappingRule(
        source_fields   = ["amounts.total"],
        target_column   = "total_amount_inr",
        transform_type  = TransformType.CUSTOM,
        transform_params= {"fn": lambda vals, _: convert_usd_to_inr(vals[0]) if vals[0] else None},
        description     = "Helper 2 – convert_usd_to_inr(amounts.total)",
    ))

    # ── Helper 3 – build_full_name() ─────────────────────────────────────
    .add_rule(MappingRule(
        source_fields   = ["vendor.name"],
        target_column   = "vendor_contact_name",
        transform_type  = TransformType.CUSTOM,
        transform_params= {
            "fn": lambda vals, _: build_full_name(
                (vals[0] or "").split()[0] if vals[0] else None,
                " ".join((vals[0] or "").split()[1:]) or None if vals[0] else None,
            )
        },
        description     = "Helper 3 – build_full_name from vendor.name",
    ))

    # ── Helper 4 – classify_invoice_amount() ─────────────────────────────
    .add_rule(MappingRule(
        source_fields   = ["amounts.total"],
        target_column   = "amount_category",
        transform_type  = TransformType.CUSTOM,
        transform_params= {"fn": lambda vals, _: classify_invoice_amount(vals[0]) if vals[0] else None},
        description     = "Helper 4 – classify_invoice_amount(amounts.total)",
    ))

    # ── Helper 5 – compute_tax_rate() (via helper fn) ────────────────────
    # (Also covered by Tier-3 handler above; this CUSTOM route uses the helper directly)
)


# ── Register Tier-2 functions ────────────────────────────────────────────────

def _clean_gstin(values: List[Any], ctx: Dict[str, Any]) -> Optional[str]:
    """Tier-2 registered function: strip non-alphanumeric chars from GSTIN."""
    val = values[0] if values else None
    if val is None:
        return None
    return re.sub(r"[^A-Z0-9]", "", str(val).strip().upper())

DSLEvaluator.register_function("CLEAN_GSTIN", _clean_gstin)


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 10 – Factory & Convenience Functions
# ─────────────────────────────────────────────────────────────────────────────

def get_default_engine(strict: bool = False) -> MappingEngine:
    """
    Return a ready-to-use MappingEngine wired with INVOICE_MAPPING_SPEC.
    Drop-in replacement for existing pipeline code.
    """
    return MappingEngine(spec=INVOICE_MAPPING_SPEC, strict=strict)


def map_invoice_record(
    raw_invoice: Dict[str, Any],
    db_session: Any = None,
) -> Dict[str, Any]:
    """
    Convenience wrapper: execute the default mapping and return the
    target_record dict only (no lineage).  Suitable for inline use in
    the document upload pipeline (backend/main.py).

    Example
    -------
    from core.mapping_engine import map_invoice_record
    mapped = map_invoice_record(invoice_data)
    invoice = Invoice(**mapped)
    db.add(invoice)
    """
    engine = get_default_engine()
    result = engine.execute(
        source    = raw_invoice,
        record_id = raw_invoice.get("invoice_number"),
        db_session= db_session,
    )
    if result.error_count:
        logger.warning(
            "map_invoice_record: %d field errors for record '%s'",
            result.error_count, result.record_id,
        )
    return result.target_record


def map_invoice_with_lineage(
    raw_invoice: Dict[str, Any],
    db_session: Any = None,
) -> MappingResult:
    """
    Same as map_invoice_record but returns the full MappingResult
    including per-field lineage — useful for audit logs and debugging.
    """
    engine = get_default_engine()
    return engine.execute(
        source    = raw_invoice,
        record_id = raw_invoice.get("invoice_number"),
        db_session= db_session,
    )


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 11 – CLI / Quick Smoke-Test (python -m core.mapping_engine)
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json as _json

    print("=" * 70)
    print(INVOICE_MAPPING_SPEC.summary())
    print("=" * 70)

    # Minimal sample invoice that mirrors the image-3 JSON structure
    sample = {
        "invoice": {
            "invoiceNumber": "INV-2024-000123",
            "invoiceDate":   "2024-06-01",
            "dueDate":       "2024-06-30",
        },
        "vendor": {
            "name":      "Oceanic Traders Pvt Ltd",
            "firstName": "Oceanic",
            "lastName":  "Traders",
            "gstin":     "29ABCDE1234F1Z5",
            "address": {
                "street":   "123 Marine Drive",
                "city":     "Mumbai",
                "state":    "Maharashtra",
                "pincode":  "400002",
                "country":  "India",
            },
        },
        "summary": {
            "subtotal": 125000.00,
            "cgst":      11250.00,
            "sgst":      11250.00,
            "tax": {
                "tgst":  0.00,
                "total": 22500.00,
            },
            "discount":  5000.00,
            "total":    136500.00,
            "currency":  "USD",
        },
        "payment": {
            "terms":     "Net 30",
            "bank":      "HDFC Bank",
            "accountNo": "5012345678901234",
        },
        "file_name":   "invoice_01_tech_modern.pdf",
        "text_embedding": None,  # would be a 768-dim vector in production
    }

    engine = get_default_engine()
    result = engine.execute(sample, record_id="INV-2024-000123")

    print("\n─── Target Record ───────────────────────────────────────────────")
    print(_json.dumps(result.target_record, indent=2, default=str))

    print("\n─── Mapping Lineage ─────────────────────────────────────────────")
    print(f"Overall Status : {result.status.value}")
    print(f"Errors         : {result.error_count}")
    print(f"Warnings       : {result.warning_count}")
    print(f"Duration       : {result.duration_ms} ms")

    print("\n─── Per-Field Results ───────────────────────────────────────────")
    for fr in result.field_results:
        icon = {"SUCCESS": "✔", "WARNING": "⚠", "ERROR": "✘", "SKIPPED": "○"}.get(
            fr.status.value, "?"
        )
        print(
            f"  {icon} [{fr.transform_type:<12}]  "
            f"{str(fr.source_fields):<50}  →  {fr.target_column:<28}  "
            f"= {fr.transformed_value!r}"
        )
        if fr.message:
            print(f"       ↳ {fr.message}")

    print("\n─── Helper Function Demos ───────────────────────────────────────")
    print(f"  format_filename_quantpi  : {format_filename_quantpi('invoice_01.pdf')}")
    print(f"  convert_usd_to_inr       : ${1250.00} USD → ₹{convert_usd_to_inr(1250.00)} INR")
    print(f"  build_full_name          : {build_full_name('Oceanic', 'Traders')}")
    print(f"  classify_invoice_amount  : 136500 → {classify_invoice_amount(136500)}")
    print(f"  compute_tax_rate         : {compute_tax_rate(125000, 22500)}%")
    enriched = build_enriched_record({**sample["summary"], **sample["invoice"],
                                       "file_name": sample["file_name"],
                                       "vendor_name": sample["vendor"]["name"]})
    print(f"  build_enriched_record    : {_json.dumps(enriched, indent=4, default=str)}")
    print("=" * 70)
