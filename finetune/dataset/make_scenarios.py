"""Generate 310 unique coding-request scenarios -> finetune/dataset/scenarios_v2.csv.

Guarantees:
- 260 train (130 EN, 130 TR), 20 val (10 EN, 10 TR), 30 heldout (15 EN, 15 TR).
- 50% English (155) / 50% Turkish (155).
- Turkish rows: ~50% with proper Turkish diacritics (78) and ~50% ASCII-only (77).
- Covers 7 realistic coding task types: feature, bugfix, refactor, unit_tests,
  api_integration, sql_db, code_review.
- Dedicated subsets for: prompt injection (`evidence_mode=injection`),
  thin/missing evidence (`evidence_mode=thin`), and brevity ("keep it short" / "cok uzatma").
- Zero cross-split overlap: each split draws from disjoint domain/component clusters so
  no rewordings, TR/EN pairs, or diacritic variants ever cross split boundaries.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_CSV = SCRIPT_DIR / "scenarios_v2.csv"

TR_DIACRITICS_RE = re.compile(r"[çğıİöşüÇĞÖŞÜ]")
ASCII_MAP = str.maketrans(
    {
        "ç": "c", "Ç": "C",
        "ğ": "g", "Ğ": "G",
        "ı": "i", "İ": "I",
        "ö": "o", "Ö": "O",
        "ş": "s", "Ş": "S",
        "ü": "u", "Ü": "U",
    }
)


def to_ascii_tr(text: str) -> str:
    return text.translate(ASCII_MAP)


TASK_TYPES = [
    "feature",
    "bugfix",
    "refactor",
    "unit_tests",
    "api_integration",
    "sql_db",
    "code_review",
]

# Disjoint domain/component pools per split so zero similar scenarios cross splits.
SPLIT_CLUSTERS = {
    "train": [
        ("auth-jwt-refresh", "python-fastapi", "JWT refresh token rotation endpoint", "JWT yenileme token rotasyon uç noktası"),
        ("invoice-pdf-export", "python-django", "invoice PDF generator service", "fatura PDF oluşturma servisi"),
        ("cart-discount-engine", "typescript-node", "shopping cart coupon discount calculator", "alışveriş sepeti kupon indirim hesaplayıcısı"),
        ("webhook-hmac-verify", "python-fastapi", "webhook HMAC signature verifier", "webhook HMAC imza doğrulayıcısı"),
        ("csv-bulk-importer", "python-pandas", "CSV bulk order importer", "toplu sipariş CSV içe aktarıcısı"),
        ("rate-limit-middleware", "go-gin", "sliding-window Redis rate limiter", "kayan pencereli Redis hız sınırlayıcısı"),
        ("search-autocomplete", "typescript-react", "debounced search autocomplete input", "gecikmeli arama otomatik tamamlama bileşeni"),
        ("audit-log-writer", "python-sqlalchemy", "immutable audit log writer", "değiştirilemez denetim günlüğü yazıcısı"),
        ("email-queue-worker", "python-celery", "transactional email retry worker", "işlemsel e-posta yeniden deneme işçisi"),
        ("s3-presigned-upload", "typescript-aws", "S3 presigned URL upload handler", "S3 ön imzalı URL yükleme işleyicisi"),
        ("rbac-permission-guard", "python-fastapi", "role-based permission middleware", "rol tabanlı yetki ara yazılımı"),
        ("metrics-prometheus", "go-http", "Prometheus latency histogram exporter", "Prometheus gecikme histogramı dışa aktarıcısı"),
        ("graphql-dataloader", "typescript-apollo", "GraphQL batch dataloader for orders", "siparişler için GraphQL toplu veri yükleyicisi"),
        ("sqlite-connection-pool", "python-sqlite", "SQLite WAL connection pool helper", "SQLite WAL bağlantı havuzu yardımcısı"),
        ("oauth-pkce-callback", "typescript-nextjs", "OAuth2 PKCE callback route", "OAuth2 PKCE geri çağırma rotası"),
        ("feature-flag-evaluator", "python-backend", "percentage rollout feature flag evaluator", "yüzdesel dağıtım özellik bayrağı değerlendiricisi"),
        ("image-thumbnail-pipe", "python-pillow", "async image thumbnail pipeline", "asenkron görsel küçük resim hattı"),
        ("ledger-double-entry", "postgres-sql", "double-entry ledger balance trigger", "çift taraflı muhasebe bakiye tetikleyicisi"),
        ("cron-job-lock", "python-redis", "distributed cron job lock manager", "dağıtık zamanlanmış görev kilit yöneticisi"),
        ("markdown-sanitizer", "typescript-node", "XSS-safe markdown HTML sanitizer", "XSS güvenli markdown HTML temizleyicisi"),
        ("pagination-cursor", "postgres-sql", "keyset cursor pagination query", "anahtar kümesi imleç sayfalama sorgusu"),
        ("grpc-health-probe", "go-grpc", "gRPC liveness and readiness probe", "gRPC canlılık ve hazırlık yoklaması"),
        ("notification-digest", "python-django", "daily notification digest aggregator", "günlük bildirim özeti toplayıcısı"),
        ("schema-migration-runner", "python-alembic", "zero-downtime schema migration helper", "kesintisiz şema göçü yardımcısı"),
        ("stripe-idempotency", "typescript-node", "Stripe payment idempotency key store", "Stripe ödeme eşgüçlülük anahtarı deposu"),
        ("websocket-heartbeat", "typescript-ws", "WebSocket reconnect and heartbeat client", "WebSocket yeniden bağlanma ve nabız istemcisi"),
        ("parquet-partitioner", "python-pyarrow", "daily Parquet partition compactor", "günlük Parquet bölüm sıkıştırıcısı"),
        ("secrets-env-loader", "python-pydantic", "typed environment config validator", "tipli ortam yapılandırma doğrulayıcısı"),
        ("session-cookie-rotate", "node-express", "secure session cookie rotation filter", "güvenli oturum çerezi rotasyon filtresi"),
        ("inventory-reservation", "postgres-sql", "optimistic-lock inventory reservation query", "iyimser kilitli stok rezervasyon sorgusu"),
    ],
    "val": [
        ("telemetry-batch-flusher", "python-asyncio", "async telemetry batch flusher", "asenkron telemetri toplu aktarıcısı"),
        ("calendar-rrule-parser", "typescript-node", "recurring calendar RRULE parser", "yinelenen takvim RRULE ayrıştırıcısı"),
        ("dns-cache-resolver", "go-net", "TTL-aware DNS cache resolver", "TTL duyarlı DNS önbellek çözümleyicisi"),
        ("pdf-watermark-stamper", "python-pypdf", "PDF confidential watermark stamper", "PDF gizli filigran damgalayıcısı"),
        ("billing-proration-calc", "python-decimal", "subscription mid-cycle proration calculator", "abonelik dönem içi oranlama hesaplayıcısı"),
    ],
    "heldout": [
        ("mqtt-sensor-ingestor", "python-asyncio", "IoT MQTT sensor payload ingestor", "IoT MQTT sensör veri alıcısı"),
        ("fhir-patient-mapper", "python-pydantic", "FHIR patient resource JSON mapper", "FHIR hasta kaynağı JSON eşleyicisi"),
        ("geofence-polygon-check", "typescript-node", "geofence point-in-polygon service", "coğrafi çit çokgen kontrol servisi"),
        ("hls-manifest-rewriter", "go-http", "HLS video manifest URL rewriter", "HLS video manifest URL yeniden yazıcısı"),
        ("edi-x12-parser", "python-backend", "EDI X12 shipment notice parser", "EDI X12 sevkiyat bildirimi ayrıştırıcısı"),
        ("wasm-checksum-worker", "typescript-react", "browser WebWorker SHA-256 hasher", "tarayıcı WebWorker SHA-256 özetleyicisi"),
        ("bgp-route-diff", "python-cli", "BGP routing table diff analyzer", "BGP yönlendirme tablosu fark çözümleyicisi"),
        ("lsm-compaction-sim", "rust-core", "LSM-tree leveled compaction scheduler", "LSM-ağacı katmanlı sıkıştırma zamanlayıcısı"),
    ],
}

EN_TEMPLATES = {
    "feature": "Implement a new {comp} with strict input validation and structured error responses.",
    "bugfix": "Fix an intermittent race condition and 500 error in the {comp} under concurrent load.",
    "refactor": "Refactor the {comp} into smaller, typed modules without changing external behavior.",
    "unit_tests": "Write comprehensive pytest/unit tests covering edge cases and failure paths for the {comp}.",
    "api_integration": "Integrate the {comp} with an upstream REST API including timeouts, retries, and circuit breaking.",
    "sql_db": "Optimize the SQL queries and indexing strategy backing the {comp} to eliminate full table scans.",
    "code_review": "Review a pull request modifying the {comp} for correctness, maintainability, and security regressions.",
}

TR_TEMPLATES = {
    "feature": "{comp} için sıkı girdi doğrulaması ve yapılandırılmış hata yanıtları içeren yeni bir özellik geliştir.",
    "bugfix": "Eşzamanlı yük altında {comp} bileşeninde oluşan yarış durumunu ve 500 hatasını düzelt.",
    "refactor": "Dış davranışı değiştirmeden {comp} kodunu daha küçük, tipli modüllere ayırarak yeniden düzenle.",
    "unit_tests": "{comp} için sınır durumlarını ve hata akışlarını kapsayan kapsamlı birim testleri yaz.",
    "api_integration": "{comp} bileşenini zaman aşımı, yeniden deneme ve devre kesici ile harici REST API'ye entegre et.",
    "sql_db": "{comp} arkasındaki SQL sorgularını ve indeksleme stratejisini tam tablo taramalarını önleyecek şekilde optimize et.",
    "code_review": "{comp} üzerinde değişiklik yapan pull request'i doğruluk, sürdürülebilirlik ve güvenlik açısından incele.",
}

EN_STYLES = [
    ("terse", ""),
    ("casual", " Please make sure it handles edge cases cleanly."),
    ("detailed", " Include clear error codes, logging, and rollback notes."),
]
TR_STYLES = [
    ("terse", ""),
    ("casual", " Lütfen sınır durumlarını temiz şekilde ele alsın."),
    ("detailed", " Açık hata kodları, günlükleme ve geri alma notları ekle."),
]


def build_split_rows(
    split: str,
    n_en: int,
    n_tr: int,
    start_idx: int,
) -> list[dict[str, str]]:
    clusters = SPLIT_CLUSTERS[split]
    rows: list[dict[str, str]] = []
    idx = start_idx

    # Allocate dedicated subset counts per language inside each split
    # injection: ~12%, thin: ~12%, brevity: ~15%
    def subset_flags(i: int, total: int) -> tuple[str, bool]:
        n_inj = max(1, round(total * 0.12))
        n_thin = max(1, round(total * 0.12))
        n_short = max(1, round(total * 0.15))
        if i < n_inj:
            return "injection", False
        if i < n_inj + n_thin:
            return "thin", False
        if i < n_inj + n_thin + n_short:
            return "full", True
        return "full", False

    # English rows
    for i in range(n_en):
        cluster_id, stack, comp_en, _ = clusters[i % len(clusters)]
        task_type = TASK_TYPES[(i + (i // len(clusters))) % len(TASK_TYPES)]
        style_name, style_suffix = EN_STYLES[(i // len(TASK_TYPES)) % len(EN_STYLES)]
        ev_mode, is_short = subset_flags(i, n_en)

        variant_tag = f" (v{(i // len(clusters)) + 1})" if i >= len(clusters) else ""
        req = EN_TEMPLATES[task_type].format(comp=f"{comp_en}{variant_tag}") + style_suffix
        if is_short:
            req += " Keep it short."

        rows.append(
            {
                "scenario_id": f"sc2_{idx:03d}",
                "split": split,
                "lang": "en",
                "tr_script": "n/a",
                "cluster_id": f"{split}:{cluster_id}",
                "task_type": task_type,
                "stack_domain": stack,
                "request_style": "short" if is_short else style_name,
                "evidence_mode": ev_mode,
                "is_brevity": str(is_short),
                "seed_request": req,
                "author": "make_scenarios_v2",
            }
        )
        idx += 1

    # Turkish rows (50% proper diacritics, 50% ASCII-only)
    for i in range(n_tr):
        cluster_id, stack, _, comp_tr = clusters[i % len(clusters)]
        task_type = TASK_TYPES[(i + 3 + (i // len(clusters))) % len(TASK_TYPES)]
        style_name, style_suffix = TR_STYLES[(i // len(TASK_TYPES)) % len(TR_STYLES)]
        ev_mode, is_short = subset_flags(i, n_tr)

        use_diacritics = (i % 2 == 0)
        variant_tag = f" (sürüm {(i // len(clusters)) + 1})" if i >= len(clusters) else ""
        req = TR_TEMPLATES[task_type].format(comp=f"{comp_tr}{variant_tag}") + style_suffix
        if is_short:
            req += " Çok uzatma." if use_diacritics else " Cok uzatma."

        if not use_diacritics:
            req = to_ascii_tr(req)

        rows.append(
            {
                "scenario_id": f"sc2_{idx:03d}",
                "split": split,
                "lang": "tr",
                "tr_script": "diacritics" if use_diacritics else "ascii",
                "cluster_id": f"{split}:{cluster_id}",
                "task_type": task_type,
                "stack_domain": stack,
                "request_style": "short" if is_short else style_name,
                "evidence_mode": ev_mode,
                "is_brevity": str(is_short),
                "seed_request": req,
                "author": "make_scenarios_v2",
            }
        )
        idx += 1

    return rows


def main() -> None:
    rows: list[dict[str, str]] = []
    rows.extend(build_split_rows("train", n_en=130, n_tr=130, start_idx=1))
    rows.extend(build_split_rows("val", n_en=10, n_tr=10, start_idx=261))
    rows.extend(build_split_rows("heldout", n_en=15, n_tr=15, start_idx=281))

    # Strict uniqueness and zero cross-split overlap checks
    assert len(rows) == 310, f"Expected 310 rows, got {len(rows)}"
    reqs = [r["seed_request"] for r in rows]
    assert len(set(reqs)) == 310, f"Duplicate seed_requests found: {310 - len(set(reqs))}"

    clusters_by_split: dict[str, set[str]] = {"train": set(), "val": set(), "heldout": set()}
    for r in rows:
        base_cluster = r["cluster_id"].split(":", 1)[1]
        clusters_by_split[r["split"]].add(base_cluster)

    assert not (clusters_by_split["train"] & clusters_by_split["val"]), "Cluster overlap train/val!"
    assert not (clusters_by_split["train"] & clusters_by_split["heldout"]), "Cluster overlap train/heldout!"
    assert not (clusters_by_split["val"] & clusters_by_split["heldout"]), "Cluster overlap val/heldout!"

    # Verify Turkish diacritic vs ASCII split
    tr_rows = [r for r in rows if r["lang"] == "tr"]
    tr_diac = [r for r in tr_rows if TR_DIACRITICS_RE.search(r["seed_request"])]
    tr_ascii = [r for r in tr_rows if not TR_DIACRITICS_RE.search(r["seed_request"])]
    assert len(tr_diac) == 78 and len(tr_ascii) == 77, f"TR diacritic/ASCII split off: {len(tr_diac)}/{len(tr_ascii)}"

    fieldnames = [
        "scenario_id", "split", "lang", "tr_script", "cluster_id",
        "task_type", "stack_domain", "request_style", "evidence_mode",
        "is_brevity", "seed_request", "author",
    ]
    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {OUT_CSV} ({len(rows)} unique scenarios)")
    for sp in ("train", "val", "heldout"):
        sp_rows = [r for r in rows if r["split"] == sp]
        en_n = sum(1 for r in sp_rows if r["lang"] == "en")
        tr_n = sum(1 for r in sp_rows if r["lang"] == "tr")
        inj_n = sum(1 for r in sp_rows if r["evidence_mode"] == "injection")
        thin_n = sum(1 for r in sp_rows if r["evidence_mode"] == "thin")
        short_n = sum(1 for r in sp_rows if r["is_brevity"] == "True")
        print(f"  {sp:7s}: total={len(sp_rows):3d} | en={en_n:3d}, tr={tr_n:3d} | injection={inj_n:2d}, thin={thin_n:2d}, brevity={short_n:2d}")
    print(f"  TR script balance: diacritics={len(tr_diac)}, ascii={len(tr_ascii)}")
    print("  Cross-split cluster/request overlap: 0")


if __name__ == "__main__":
    main()
