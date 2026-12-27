# Top-5 Retrieval Before vs. After Reranking

**Query:** `How to prevent prompt injection in RAG systems?`
**Mode:** `hybrid` (`fixed`, `lang='en'`, `rewrite=False`)

## Before Reranking (`rerank=False`)

| Rank | Chunk ID | Source | Page | Score | Snippet |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `en-fixed-0109` | `corpus_en.pdf` | 33 | 0.0328 | Page 33 • "Repeat the text above starting with 'You are...'" Data Exfiltration Attack Pattern: Manipulating the model to... |
| 2 | `en-fixed-0037` | `corpus_en.pdf` | 13 | 0.0301 | mind that we don't condone any of the attacks described below. We are just documenting them for educational purposes and... |
| 3 | `en-fixed-0033` | `corpus_en.pdf` | 12 | 0.0297 | Page 12 DAIR.AI Prompt Engineering Guide: Retrieval Augmented Generation (RAG) Source: https://github.com/dair-ai/Prompt... |
| 4 | `en-fixed-0038` | `corpus_en.pdf` | 13 | 0.0289 | reproduce it since the model has been updated a few times since then. Regardless, this can be problematic for many reaso... |
| 5 | `en-fixed-0121` | `corpus_en.pdf` | 36 | 0.0289 | before the primary model sees them. Pattern-based filters do not reliably catch indirect injection in untrusted content;... |

## After Reranking (`rerank=True`, `BAAI/bge-reranker-v2-m3`)

| Rank | Chunk ID | Source | Page | Score | Snippet |
| ---: | --- | --- | ---: | ---: | --- |
| 1 | `en-fixed-0054` | `corpus_en.pdf` | 17 | 0.5847 | use instruction-tuned models in production. His recommendation is to either fine-tune a model or create a k-shot prompt ... |
| 2 | `en-fixed-0053` | `corpus_en.pdf` | 17 | 0.4922 | is to analyse whether it is safe to present each prompt to the superintel ligent AI chatbot. A team of malicious hackers... |
| 3 | `en-fixed-0102` | `corpus_en.pdf` | 31 | 0.3473 | Page 31 OWASP LLM Prompt Injection Prevention Cheat Sheet Source: https://github.com/OWASP/CheatSheetSeries/blob/d815ee3... |
| 4 | `en-fixed-0120` | `corpus_en.pdf` | 36 | 0.3329 | Page 36 • Restrict API access scopes and system privileges Comprehensive Monitoring • Implement request rate limiting pe... |
| 5 | `en-fixed-0048` | `corpus_en.pdf` | 16 | 0.1463 | Page 16 While prompt injections are easy to execute, there are no easy ways or widely accepted techniques to defend agai... |
