#!/usr/bin/env python3
"""Deterministically seed the prompt_techniques SQLite table at data/prompt_techniques.db.

Usage:
    python scripts/seed_techniques_db.py [--out data/prompt_techniques.db]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT / "data" / "prompt_techniques.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS prompt_techniques (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    task_type TEXT NOT NULL,
    lang TEXT NOT NULL,
    template TEXT NOT NULL,
    description TEXT NOT NULL,
    example TEXT NOT NULL,
    tags TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_prompt_techniques_task_lang
    ON prompt_techniques (task_type, lang, id);
"""

SEED_RECORDS: tuple[dict[str, object], ...] = (
    # --- English: coding ---
    {
        "id": "pat-code-001",
        "name": "Spec-First Engineering Prompt",
        "task_type": "coding",
        "lang": "en",
        "template": (
            "Role: Senior Software Engineer. Context: Repo layout & stack. "
            "Task: Implement with explicit interfaces. Constraints: No breaking changes. "
            "Acceptance Criteria: Unit tests pass."
        ),
        "description": "Structures software tasks around interfaces, constraints, and testable outcomes.",
        "example": "Define input/output dataclasses before implementing business logic.",
        "tags": ["coding", "interfaces", "testing"],
    },
    {
        "id": "pat-code-002",
        "name": "Edge-Case & Failure-Mode Checklist",
        "task_type": "coding",
        "lang": "en",
        "template": "Enumerate expected failure modes, invalid inputs, and fallback behaviors explicitly.",
        "description": "Ensures generated code handles external API and permission errors safely.",
        "example": "Return structured error metadata when an upstream repository is private.",
        "tags": ["coding", "reliability", "error-handling"],
    },
    # --- English: analysis ---
    {
        "id": "pat-ana-001",
        "name": "Evidence-Backed Comparison Matrix",
        "task_type": "analysis",
        "lang": "en",
        "template": (
            "Compare options across explicit criteria (accuracy, latency, cost, risk) in a structured "
            "table, citing concrete evidence for each claim."
        ),
        "description": "Prevents vague trade-off summaries by forcing explicit comparison dimensions.",
        "example": "Compare hybrid vs. dense retrieval using Recall@5, MRR@5, and median latency.",
        "tags": ["analysis", "comparison", "rubric"],
    },
    {
        "id": "pat-ana-002",
        "name": "Bounded Scope & Gap Disclosure",
        "task_type": "analysis",
        "lang": "en",
        "template": "State exact data scope, time window, and missing metrics under Assumptions instead of extrapolating.",
        "description": "Keeps analytical prompts grounded in available artifacts without fabrication.",
        "example": "Flag missing validation-loss logs explicitly rather than estimating numbers.",
        "tags": ["analysis", "grounding", "assumptions"],
    },
    # --- English: general ---
    {
        "id": "pat-gen-001",
        "name": "Structured Role-Context-Task-Criteria",
        "task_type": "general",
        "lang": "en",
        "template": (
            "Define Role, Context, Task, Constraints, Output Format, Acceptance Criteria, "
            "and explicit Assumptions for underspecified inputs."
        ),
        "description": "Transforms vague user requests into unambiguous, verifiable prompts.",
        "example": "Turn 'test' into a clearly scoped task with explicit assumptions and rubric.",
        "tags": ["structure", "clarity", "general"],
    },
    {
        "id": "pat-gen-002",
        "name": "Evidence-Grounded Citation Guardrail",
        "task_type": "general",
        "lang": "en",
        "template": "Cite retrieved sources with [D#], [DB#], and [API#]; list gaps under Limitations.",
        "description": "Prevents unsupported claims by linking requirements to concrete evidence.",
        "example": "Reference [D1] for rubric criteria and [API1] for repository conventions.",
        "tags": ["grounding", "citations", "rag"],
    },
    # --- Turkish: coding ---
    {
        "id": "pat-code-tr-001",
        "name": "Arayüz Odaklı Mühendislik İstemi",
        "task_type": "coding",
        "lang": "tr",
        "template": (
            "Rol: Kıdemli Yazılım Mühendisi. Bağlam: Depo yapısı ve teknoloji yığını. "
            "Görev: Açık arayüzlerle uygula. Kısıtlar: Mevcut davranışı bozma. "
            "Kabul Kriterleri: Birim testleri geçer."
        ),
        "description": "Yazılım görevlerini açık arayüzler, kısıtlar ve test edilebilir çıktılar etrafında yapılandırır.",
        "example": "İş mantığını yazmadan önce girdi/çıktı veri sınıflarını tanımla.",
        "tags": ["kodlama", "arayuz", "test"],
    },
    {
        "id": "pat-code-tr-002",
        "name": "Uç Durum ve Hata Kontrol Listesi",
        "task_type": "coding",
        "lang": "tr",
        "template": "Beklenen hata modlarını, geçersiz girdileri ve güvenli geri dönüş davranışlarını açıkça listele.",
        "description": "Üretilen kodun dış API, zaman aşımı ve yetki hatalarını güvenli yönetmesini sağlar.",
        "example": "Depo erişilemez olduğunda yapılandırılmış uyarı döndür.",
        "tags": ["kodlama", "guvenilirlik", "hata-yonetimi"],
    },
    # --- Turkish: analysis ---
    {
        "id": "pat-ana-tr-001",
        "name": "Kanıta Dayalı Karşılaştırma Matrisi",
        "task_type": "analysis",
        "lang": "tr",
        "template": (
            "Seçenekleri açık ölçütlere (doğruluk, gecikme, maliyet, risk) göre tabloda karşılaştır "
            "ve her iddia için somut kanıt belirt."
        ),
        "description": "Belirsiz özetler yerine ölçülebilir karşılaştırma boyutları zorunlu kılar.",
        "example": "Hibrit ve yoğun erişimi Recall@5 ve medyan gecikme ile karşılaştır.",
        "tags": ["analiz", "karsilastirma", "olcut"],
    },
    {
        "id": "pat-ana-tr-002",
        "name": "Kapsam Sınırı ve Eksik Veri Bildirimi",
        "task_type": "analysis",
        "lang": "tr",
        "template": "Veri kapsamını ve eksik metrikleri tahmin etmek yerine Varsayımlar bölümünde açıkça belirt.",
        "description": "Analiz istemlerinin mevcut kayıtlara bağlı kalmasını sağlar.",
        "example": "Eksik doğrulama kaybı kayıtlarını uydurmak yerine bulunamadı olarak işaretle.",
        "tags": ["analiz", "kanit", "varsayimlar"],
    },
    # --- Turkish: general ---
    {
        "id": "pat-gen-tr-001",
        "name": "Yapılandırılmış Rol-Bağlam-Görev-Kriter",
        "task_type": "general",
        "lang": "tr",
        "template": (
            "Rol, Bağlam, Görev, Kısıtlar, Çıktı Formatı, Kabul Kriterleri ve "
            "eksik bilgiler için açık Varsayımlar bölümlerini tanımla."
        ),
        "description": "Belirsiz kullanıcı isteklerini net ve doğrulanabilir istemlere dönüştürür.",
        "example": "Kısa bir isteği açık kapsam, kısıtlar ve kabul kriterleriyle netleştir.",
        "tags": ["yapi", "netlik", "genel"],
    },
    {
        "id": "pat-gen-tr-002",
        "name": "Kanıta Dayalı Atıf Koruması",
        "task_type": "general",
        "lang": "tr",
        "template": "Getirilen kaynaklara [D#], [DB#] ve [API#] ile atıf yap; eksikleri Varsayımlar altında belirt.",
        "description": "Gereksinimleri somut kanıtlara bağlayarak desteksiz iddiaları önler.",
        "example": "Rubrik ölçütleri için [D1], depo kuralları için [API1] kaynağını göster.",
        "tags": ["kanit", "atif", "rag"],
    },
)


def seed_database(db_path: str | Path = DEFAULT_DB_PATH) -> Path:
    """Create or rebuild the prompt_techniques SQLite database deterministically."""
    out = Path(db_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    if tmp.exists():
        tmp.unlink()

    conn = sqlite3.connect(str(tmp))
    try:
        conn.executescript(SCHEMA_SQL)
        conn.executemany(
            """
            INSERT INTO prompt_techniques (
                id, name, task_type, lang, template, description, example, tags
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    str(rec["id"]),
                    str(rec["name"]),
                    str(rec["task_type"]).strip().lower(),
                    str(rec["lang"]).strip().lower(),
                    str(rec["template"]),
                    str(rec["description"]),
                    str(rec["example"]),
                    json.dumps(list(rec["tags"]), ensure_ascii=False),
                )
                for rec in SEED_RECORDS
            ],
        )
        conn.commit()
    finally:
        conn.close()

    tmp.replace(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed data/prompt_techniques.db")
    parser.add_argument("--out", type=Path, default=DEFAULT_DB_PATH, help="Output SQLite DB path")
    args = parser.parse_args()
    out = seed_database(args.out)
    print(f"Seeded {len(SEED_RECORDS)} prompt_techniques rows into {out}")


if __name__ == "__main__":
    main()
