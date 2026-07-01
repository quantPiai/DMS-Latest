"""
test_mapping.py  —  Isolation tests for the full 4-step pipeline
=================================================================
Tests the complete chain:
  ExtractionSchema (nested JSON)
       ↓  FieldResolver (dot-notation)
       ↓  Transformers  (DSL / REGISTERED / HANDLER / FORMULA / DATE_DIFF / CUSTOM)
       ↓  MappingEngine.execute()
       ↓  Target Record (flat, DB-ready)

No database, no OCR, no Ollama required.
Run:  venv\Scripts\python.exe test_mapping.py
"""

import sys
import json as _json
from typing import Any

# ─── imports ──────────────────────────────────────────────────────────────────
from core.extraction_schema import normalise_extraction, EXTRACTION_PROMPT_TEMPLATE
from core.mapping_engine import (
    MappingEngine, MappingSpec, MappingRule, MappingStatus,
    TransformType, DSLEvaluator, FieldResolver, Transformers,
    INVOICE_MAPPING_SPEC, get_default_engine,
    format_filename_quantpi, convert_usd_to_inr,
    build_full_name, classify_invoice_amount,
    compute_tax_rate, build_enriched_record,
)

# ─── test runner ──────────────────────────────────────────────────────────────
PASS = FAIL = 0

def check(label: str, got: Any, expected: Any, *, approx: bool = False) -> None:
    global PASS, FAIL
    if approx and isinstance(got, (int, float)) and isinstance(expected, (int, float)):
        ok = abs(float(got) - float(expected)) < 0.02
    else:
        ok = (got == expected)
    if ok:
        PASS += 1
        print(f"  [PASS] {label}")
    else:
        FAIL += 1
        print(f"  [FAIL] {label}")
        print(f"         expected : {expected!r}")
        print(f"         got      : {got!r}")

def section(title: str) -> None:
    print(f"\n{'─'*65}")
    print(f"  {title}")
    print(f"{'─'*65}")

# ─────────────────────────────────────────────────────────────────────────────
# STANDARD EXTRACTION SCHEMA  (Step 2 output — what LLM returns)
# This is what the mapping engine receives. It never sees raw OCR text.
# ─────────────────────────────────────────────────────────────────────────────

RAW_LLM_JSON = {
    "invoice": {
        "number":   "#INV-2026-00147",
        "date":     "2026-03-03",
        "due_date": "2026-04-02",
        "currency": "USD"
    },
    "vendor": {
        "name":  "Innovative Solutions for Tomorrow",
        "gstin": "29ABCDE1234F1Z5",
        "address": {
            "street":      "4521 Innovation Blvd",
            "suite":       "Suite 300",
            "city":        "San Francisco",
            "state":       "CA",
            "postal_code": "94107",
            "country":     "USA"
        },
        "contact": {
            "email": "billing@nexatech.io",
            "phone": "(415) 555-0192"
        }
    },
    "customer": {
        "company":     "Apex Digital Corp.",
        "contact":     "Jonathan Rivers",
        "designation": "CFO",
        "address": {
            "street":      "780 Market Street",
            "floor":       "Floor 12",
            "city":        "San Francisco",
            "state":       "CA",
            "postal_code": "94103"
        },
        "email": "jon.rivers@apexdigital.com"
    },
    "amounts": {
        "subtotal": 39350.00,
        "tax":      3344.75,
        "discount": 1967.50,
        "total":    40727.25,
        "tax_rate": 8.5
    },
    "payment": {
        "terms":   "Net 30",
        "bank":    "Silicon Valley National",
        "routing": "121000358",
        "account": "9283-4567-01"
    },
    "line_items": [
        {"description": "Cloud Infrastructure Architecture & Design",
         "qty": 1, "rate": 12500, "amount": 12500},
        {"description": "Azure Kubernetes Service (AKS) Deployment",
         "qty": 1, "rate": 8750,  "amount": 8750},
        {"description": "Documentation & Knowledge Transfer (hrs)",
         "qty": 16, "rate": 175,  "amount": 2800},
    ]
}

# Normalise (as DocumentProcessor would do)
SAMPLE = normalise_extraction(RAW_LLM_JSON, file_name="invoice_01_tech_modern.pdf")

# ─────────────────────────────────────────────────────────────────────────────
# 1. EXTRACTION SCHEMA  —  normalise_extraction()
# ─────────────────────────────────────────────────────────────────────────────
section("1. ExtractionSchema — normalise_extraction()")

check("invoice.number",   SAMPLE["invoice"]["number"],            "#INV-2026-00147")
check("invoice.date",     SAMPLE["invoice"]["date"],              "2026-03-03")
check("invoice.due_date", SAMPLE["invoice"]["due_date"],          "2026-04-02")
check("invoice.currency", SAMPLE["invoice"]["currency"],          "USD")
check("vendor.name",      SAMPLE["vendor"]["name"],
      "Innovative Solutions for Tomorrow")
check("vendor.gstin",     SAMPLE["vendor"]["gstin"],              "29ABCDE1234F1Z5")
check("vendor.address.street",      SAMPLE["vendor"]["address"]["street"],      "4521 Innovation Blvd")
check("vendor.address.suite",       SAMPLE["vendor"]["address"]["suite"],       "Suite 300")
check("vendor.address.city",        SAMPLE["vendor"]["address"]["city"],        "San Francisco")
check("vendor.address.postal_code", SAMPLE["vendor"]["address"]["postal_code"], "94107")
check("vendor.contact.email",       SAMPLE["vendor"]["contact"]["email"],       "billing@nexatech.io")
check("vendor.contact.phone",       SAMPLE["vendor"]["contact"]["phone"],       "(415) 555-0192")
check("amounts.subtotal", SAMPLE["amounts"]["subtotal"], 39350.00, approx=True)
check("amounts.tax",      SAMPLE["amounts"]["tax"],      3344.75,  approx=True)
check("amounts.discount", SAMPLE["amounts"]["discount"], 1967.50,  approx=True)
check("amounts.total",    SAMPLE["amounts"]["total"],    40727.25, approx=True)
check("payment.terms",    SAMPLE["payment"]["terms"],    "Net 30")
check("line_items count", len(SAMPLE["line_items"]),     3)
check("file_name",        SAMPLE["file_name"],           "invoice_01_tech_modern.pdf")

# Normalise with alternative field names (LLM variance)
alt = normalise_extraction({
    "invoice": {"invoice_number": "INV-ALT-001", "date": "2025-01-01",
                "due_date": "2025-01-31", "currency": "inr"},
    "amounts": {"subtotal": "1,000.00", "tax": "$90", "discount": 0, "total": "1090"},
}, file_name="alt.pdf")
check("alt – currency uppercased",         alt["invoice"]["currency"], "INR")
check("alt – subtotal parsed from string", alt["amounts"]["subtotal"],  1000.0, approx=True)
check("alt – tax parsed from $string",     alt["amounts"]["tax"],        90.0,  approx=True)
check("alt – invoice number alt key",      alt["invoice"]["number"],    "INV-ALT-001")

# ─────────────────────────────────────────────────────────────────────────────
# 2. FIELD RESOLVER  —  dot-notation path extraction
# ─────────────────────────────────────────────────────────────────────────────
section("2. FieldResolver — dot-notation paths on ExtractionSchema")

check("invoice.number",             FieldResolver.resolve(SAMPLE, "invoice.number"),                   "#INV-2026-00147")
check("vendor.name",                FieldResolver.resolve(SAMPLE, "vendor.name"),                      "Innovative Solutions for Tomorrow")
check("vendor.address.city",        FieldResolver.resolve(SAMPLE, "vendor.address.city"),              "San Francisco")
check("vendor.address.postal_code", FieldResolver.resolve(SAMPLE, "vendor.address.postal_code"),       "94107")
check("amounts.subtotal",           FieldResolver.resolve(SAMPLE, "amounts.subtotal"),                 39350.00, approx=True)
check("amounts.tax",                FieldResolver.resolve(SAMPLE, "amounts.tax"),                      3344.75,  approx=True)
check("amounts.discount",           FieldResolver.resolve(SAMPLE, "amounts.discount"),                 1967.50,  approx=True)
check("payment.terms",              FieldResolver.resolve(SAMPLE, "payment.terms"),                    "Net 30")
check("vendor.contact.email",       FieldResolver.resolve(SAMPLE, "vendor.contact.email"),             "billing@nexatech.io")
check("line_items.0.amount",        FieldResolver.resolve(SAMPLE, "line_items.0.amount"),              12500.0,  approx=True)
check("line_items.2.description",   FieldResolver.resolve(SAMPLE, "line_items.2.description"),
      "Documentation & Knowledge Transfer (hrs)")
check("missing key returns None",   FieldResolver.resolve(SAMPLE, "vendor.gstin_missing"),             None)
check("deep missing returns None",  FieldResolver.resolve(SAMPLE, "customer.address.country"),         None)

# ─────────────────────────────────────────────────────────────────────────────
# 3. HELPER FUNCTIONS
# ─────────────────────────────────────────────────────────────────────────────
section("3. Helper Functions")

check("format_filename_quantpi",          format_filename_quantpi("invoice_01_tech_modern.pdf"),
      "invoice_01_tech_modern.pdf.Quantpi")
check("format_filename_quantpi – spaces", format_filename_quantpi("  report.pdf  "),
      "report.pdf.Quantpi")
try:
    format_filename_quantpi("")
    check("format_filename_quantpi – empty raises", False, True)
except ValueError:
    check("format_filename_quantpi – empty raises", True, True)

check("convert_usd_to_inr – 40727.25",  convert_usd_to_inr(40727.25), 3400725.38, approx=True)
check("convert_usd_to_inr – $string",   convert_usd_to_inr("$1,250.00"), 104375.0, approx=True)
check("convert_usd_to_inr – zero",      convert_usd_to_inr(0), 0.0, approx=True)
try:
    convert_usd_to_inr(-1)
    check("convert_usd_to_inr – negative raises", False, True)
except ValueError:
    check("convert_usd_to_inr – negative raises", True, True)

check("build_full_name – basic",        build_full_name("Jane", "Doe"), "Jane Doe")
check("build_full_name – first only",   build_full_name("Jane", None),  "Jane")
check("build_full_name – both None",    build_full_name(None, None),    "UNKNOWN")
check("build_full_name – separator",    build_full_name("A", "B", separator="-"), "A-B")

check("classify_invoice_amount – Low",    classify_invoice_amount(500),      "Low")
check("classify_invoice_amount – Medium", classify_invoice_amount(5000),     "Medium")
check("classify_invoice_amount – High",   classify_invoice_amount(40727.25), "High")
check("classify_invoice_amount – 1000",   classify_invoice_amount(1000),     "Medium")
check("classify_invoice_amount – 10000",  classify_invoice_amount(10000),    "High")

check("compute_tax_rate – 8.5%",   compute_tax_rate(39350, 3344.75), 8.5,  approx=True)
check("compute_tax_rate – 18%",    compute_tax_rate(100, 18),        18.0, approx=True)
check("compute_tax_rate – string", compute_tax_rate("100", "5"),      5.0, approx=True)
try:
    compute_tax_rate(0, 10)
    check("compute_tax_rate – zero subtotal raises", False, True)
except ZeroDivisionError:
    check("compute_tax_rate – zero subtotal raises", True, True)

# ─────────────────────────────────────────────────────────────────────────────
# 4. INDIVIDUAL TRANSFORMERS
# ─────────────────────────────────────────────────────────────────────────────
section("4. Transformers — unit tests")

# PASSTHROUGH
check("passthrough – strip+upper", Transformers.passthrough(
    ["  innovative solutions  "], {"strip": True, "uppercase": True}),
    "INNOVATIVE SOLUTIONS")
check("passthrough – first non-None", Transformers.passthrough([None, None, "found"], {}), "found")
check("passthrough – all None",       Transformers.passthrough([None], {}), None)

# CONCAT — Example 3: address
check("concat – address parts", Transformers.concat(
    ["4521 Innovation Blvd", "Suite 300", "San Francisco", "CA", "94107"],
    {"separator": ", "}),
    "4521 Innovation Blvd, Suite 300, San Francisco, CA, 94107")
check("concat – skips None",    Transformers.concat(["A", None, "B"], {}), "A B")
check("concat – prefix",        Transformers.concat(["001"], {"prefix": "INV-"}), "INV-001")

# FORMULA — Example 4: net_amount = subtotal + tax - discount
check("formula – net_amount", Transformers.formula(
    [39350.00, 3344.75, 1967.50],
    {"expression": "subtotal + tax - discount"},
    ["amounts.subtotal", "amounts.tax", "amounts.discount"]
), 40727.25, approx=True)
check("formula – grand_total", Transformers.formula(
    [40727.25, 1967.50],
    {"expression": "total - discount"},
    ["amounts.total", "amounts.discount"]
), 38759.75, approx=True)
check("formula – None treated as 0", Transformers.formula(
    [1000, None], {"expression": "total - discount"}, ["amounts.total", "amounts.discount"]
), 1000.0, approx=True)

# DATE_DIFF — Example 6
check("date_diff – 30 days",  Transformers.date_diff(["2026-03-03", "2026-04-02"], {}), 30)
check("date_diff – 60 days",  Transformers.date_diff(["2024-01-01", "2024-03-01"], {}), 60)
check("date_diff – 0 days",   Transformers.date_diff(["2024-06-01", "2024-06-01"], {}), 0)
check("date_diff – None",     Transformers.date_diff([None, "2026-04-02"], {}), None)

# CLEANSE
check("cleanse – GSTIN", Transformers.cleanse(
    ["29ABCDE1234F1Z5"], {"pattern": r"[^A-Z0-9]", "replacement": ""}),
    "29ABCDE1234F1Z5")
check("cleanse – removes symbols", Transformers.cleanse(
    ["29AB-CDE 1234!F1Z5"], {"pattern": r"[^A-Z0-9]", "replacement": ""}),
    "29ABCDE1234F1Z5")
check("cleanse – None returns None", Transformers.cleanse([None], {}), None)

# ─────────────────────────────────────────────────────────────────────────────
# 5. DSL EVALUATOR  —  Tier 1
# ─────────────────────────────────────────────────────────────────────────────
section("5. DSL Evaluator — Tier 1 (expression strings, no Python needed)")

# Example 5 from spec: invoice_ref = invoice.number + ' | ' + invoice.date
check("DSL – invoice_ref", DSLEvaluator.evaluate(
    "str({number}) + ' | ' + str({date})",
    ["invoice.number", "invoice.date"],
    ["#INV-2026-00147", "2026-03-03"]
), "#INV-2026-00147 | 2026-03-03")

check("DSL – |upper modifier", DSLEvaluator.evaluate(
    "{name|upper}", ["vendor.name"], ["Innovative Solutions for Tomorrow"]
), "INNOVATIVE SOLUTIONS FOR TOMORROW")

check("DSL – |strip modifier", DSLEvaluator.evaluate(
    "{street|strip}", ["vendor.address.street"], ["  4521 Innovation Blvd  "]
), "4521 Innovation Blvd")

check("DSL – |default when None", DSLEvaluator.evaluate(
    "{gstin|default:N/A}", ["vendor.gstin"], [None]
), "N/A")

check("DSL – arithmetic", DSLEvaluator.evaluate(
    "{total} - {discount}", ["amounts.total", "amounts.discount"], [40727.25, 1967.50]
), 38759.75, approx=True)

# ─────────────────────────────────────────────────────────────────────────────
# 6. REGISTERED FUNCTION  —  Tier 2  (CLEAN_GSTIN)
# ─────────────────────────────────────────────────────────────────────────────
section("6. Registered Function — Tier 2 (CLEAN_GSTIN)")

check("CLEAN_GSTIN registered",    "CLEAN_GSTIN" in DSLEvaluator._registry, True)
fn = DSLEvaluator._registry["CLEAN_GSTIN"]
check("CLEAN_GSTIN – clean input", fn(["29ABCDE1234F1Z5"], {}), "29ABCDE1234F1Z5")
check("CLEAN_GSTIN – with dashes", fn(["29AB-CDE 1234!F1Z5"], {}), "29ABCDE1234F1Z5")
check("CLEAN_GSTIN – lowercase",   fn(["29abcde1234f1z5"], {}), "29ABCDE1234F1Z5")
check("CLEAN_GSTIN – None input",  fn([None], {}), None)

# ─────────────────────────────────────────────────────────────────────────────
# 7. FULL ENGINE — INVOICE_MAPPING_SPEC against real ExtractionSchema
# ─────────────────────────────────────────────────────────────────────────────
section("7. Full MappingEngine — INVOICE_MAPPING_SPEC vs real ExtractionSchema")

engine = get_default_engine()
result = engine.execute(SAMPLE, record_id=SAMPLE["invoice"]["number"])
t      = result.target_record

check("no hard errors",  result.error_count,             0)
check("overall not ERROR", result.status != MappingStatus.ERROR, True)

# ── Tier 1 DSL ───────────────────────────────────────────────────────────────
check("invoice_ref – Tier1 DSL",
      t.get("invoice_ref"), "#INV-2026-00147 | 2026-03-03")

check("vendor_address – Tier1 CONCAT",
      t.get("vendor_address"),
      "4521 Innovation Blvd, Suite 300, San Francisco, CA, 94107")

# ── Tier 2 Registered ────────────────────────────────────────────────────────
check("vendor_gstin – Tier2 CLEAN_GSTIN",
      t.get("vendor_gstin"), "29ABCDE1234F1Z5")

# ── Tier 3 Handler ───────────────────────────────────────────────────────────
check("effective_tax_rate_pct – Tier3 handler",
      t.get("effective_tax_rate_pct"), 8.5, approx=True)

# ── Classic PASSTHROUGH ──────────────────────────────────────────────────────
check("invoice_number",   t.get("invoice_number"),  "#INV-2026-00147")
check("invoice_date",     t.get("invoice_date"),     "2026-03-03")
check("due_date",         t.get("due_date"),         "2026-04-02")
check("currency",         t.get("currency"),         "USD")
check("vendor_name upper",t.get("vendor_name"),      "INNOVATIVE SOLUTIONS FOR TOMORROW")
check("payment_terms",    t.get("payment_terms"),    "Net 30")
check("total_amount",     t.get("total_amount"),     40727.25, approx=True)
check("total_tax",        t.get("total_tax"),        3344.75,  approx=True)

# ── FORMULA ──────────────────────────────────────────────────────────────────
check("net_amount  (subtotal+tax-discount)", t.get("net_amount"),  40727.25, approx=True)
check("grand_total (total-discount)",        t.get("grand_total"), 38759.75, approx=True)

# ── DATE_DIFF ─────────────────────────────────────────────────────────────────
check("payment_days – DATE_DIFF (30 days)", t.get("payment_days"), 30)

# ── Helper CUSTOM transforms ──────────────────────────────────────────────────
check("quantpi_filename  – Helper 1", t.get("quantpi_filename"),
      "invoice_01_tech_modern.pdf.Quantpi")
check("total_amount_inr  – Helper 2", t.get("total_amount_inr"),
      3400725.38, approx=True)
check("vendor_contact_name – Helper 3", t.get("vendor_contact_name"),
      "Innovative Solutions for Tomorrow")
check("amount_category   – Helper 4", t.get("amount_category"), "High")

# ─────────────────────────────────────────────────────────────────────────────
# 8. EDGE CASES — missing / null fields in ExtractionSchema
# ─────────────────────────────────────────────────────────────────────────────
section("8. Edge Cases — sparse ExtractionSchema (missing fields)")

sparse_raw = {
    "invoice": {"number": "INV-SPARSE-001", "currency": None},
    "vendor":  {"name": "ACME Corp"},
    "amounts": {"total": 500.00},
}
sparse = normalise_extraction(sparse_raw, file_name="sparse.pdf")
sr = engine.execute(sparse, record_id="INV-SPARSE-001").target_record

check("sparse – currency defaults USD",     sr.get("currency"),         "USD")
check("sparse – amount_category Low (500)", sr.get("amount_category"),  "Low")
check("sparse – payment_days None",         sr.get("payment_days"),     None)
check("sparse – quantpi_filename",          sr.get("quantpi_filename"), "sparse.pdf.Quantpi")
check("sparse – grand_total = 500-0",       sr.get("grand_total"),      500.0, approx=True)
check("sparse – vendor_address empty",      sr.get("vendor_address") in (None, ""), True)

# ─────────────────────────────────────────────────────────────────────────────
# 9. BATCH EXECUTION
# ─────────────────────────────────────────────────────────────────────────────
section("9. Batch execution — 3 records")

batch = [
    SAMPLE,
    sparse,
    normalise_extraction({
        "invoice": {"number": "INV-003", "date": "2025-01-01",
                    "due_date": "2025-01-31", "currency": "USD"},
        "vendor":  {"name": "Beta Industries"},
        "amounts": {"subtotal": 9000, "tax": 999.99, "discount": 0, "total": 9999.99},
        "payment": {"terms": "Net 30"},
    }, file_name="batch_003.pdf"),
]

batch_results = engine.execute_batch(batch, id_field="invoice.number")

check("batch – 3 results",          len(batch_results),  3)
check("batch – rec 1 High",         batch_results[0].target_record.get("amount_category"), "High")
check("batch – rec 2 Low",          batch_results[1].target_record.get("amount_category"), "Low")
check("batch – rec 3 Medium",       batch_results[2].target_record.get("amount_category"), "Medium")
check("batch – rec 3 payment_days", batch_results[2].target_record.get("payment_days"),    30)
check("batch – rec 3 grand_total",  batch_results[2].target_record.get("grand_total"), 9999.99, approx=True)

# ─────────────────────────────────────────────────────────────────────────────
# 10. LINEAGE REPORT STRUCTURE
# ─────────────────────────────────────────────────────────────────────────────
section("10. MappingResult lineage structure")

lineage = result.to_dict()
check("lineage – record_id",          lineage.get("record_id"),            "#INV-2026-00147")
check("lineage – status is string",   isinstance(lineage.get("status"), str), True)
check("lineage – field_results list", isinstance(lineage.get("field_results"), list), True)
check("lineage – rule count matches", len(lineage["field_results"]),
      INVOICE_MAPPING_SPEC.rule_count())
check("lineage – all fields have required keys",
      all({"target_column","source_fields","transformed_value","status","transform_type"}
          .issubset(set(fr.keys())) for fr in lineage["field_results"]), True)
check("lineage – duration_ms > 0",
      isinstance(lineage.get("duration_ms"), float) and lineage["duration_ms"] > 0, True)

# ─────────────────────────────────────────────────────────────────────────────
# 11. SPEC STRUCTURE
# ─────────────────────────────────────────────────────────────────────────────
section("11. MappingSpec structure")

check("spec name v4",             INVOICE_MAPPING_SPEC.name, "InvoiceMappingSpec")
check("spec has rules",           INVOICE_MAPPING_SPEC.rule_count() > 0, True)
check("spec has DSL rule",        any(r.transform_type == TransformType.DSL        for r in INVOICE_MAPPING_SPEC.rules), True)
check("spec has REGISTERED rule", any(r.transform_type == TransformType.REGISTERED for r in INVOICE_MAPPING_SPEC.rules), True)
check("spec has HANDLER rule",    any(r.transform_type == TransformType.HANDLER    for r in INVOICE_MAPPING_SPEC.rules), True)
check("spec has FORMULA rule",    any(r.transform_type == TransformType.FORMULA    for r in INVOICE_MAPPING_SPEC.rules), True)
check("spec has DATE_DIFF rule",  any(r.transform_type == TransformType.DATE_DIFF  for r in INVOICE_MAPPING_SPEC.rules), True)
check("spec has CUSTOM rule",     any(r.transform_type == TransformType.CUSTOM     for r in INVOICE_MAPPING_SPEC.rules), True)

# ─────────────────────────────────────────────────────────────────────────────
# FULL OUTPUT — Target Record + Per-field lineage
# ─────────────────────────────────────────────────────────────────────────────
section("Full Target Record  (invoice_01_tech_modern.pdf)")
print(_json.dumps(result.target_record, indent=2, default=str))

section("Per-Field Lineage")
TIER_LABELS = {"DSL": "[T1-DSL]", "REGISTERED": "[T2-REG]", "HANDLER": "[T3-HND]"}
for fr in result.field_results:
    icon  = {"SUCCESS":"✔","WARNING":"⚠","ERROR":"✘","SKIPPED":"○"}.get(fr.status.value, "?")
    tier  = TIER_LABELS.get(fr.transform_type, f"[{fr.transform_type[:7]:<7}]")
    val   = repr(fr.transformed_value)
    val   = val[:65] + "…" if len(val) > 65 else val
    print(f"  {icon} {tier:<11}  {fr.target_column:<30} = {val}")
    if fr.message:
        print(f"             ↳ {fr.message}")

section("Mapping Spec Summary")
print(INVOICE_MAPPING_SPEC.summary())

# ─────────────────────────────────────────────────────────────────────────────
# SUMMARY
# ─────────────────────────────────────────────────────────────────────────────
total = PASS + FAIL
print(f"\n{'═'*65}")
print(f"  RESULTS:  {PASS}/{total} passed   |   {FAIL} failed")
print(f"{'═'*65}")
sys.exit(0 if FAIL == 0 else 1)
