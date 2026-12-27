# Query Rewriting Before vs. After

- **Original query:** `make my prompt safer against untrusted retrieved docs`
- **Rewritten query (`piai-v2`):** `Restrict retrieval to trusted sources and validate all extracted content before processing.`
- **Index:** `data/indexes/fixed/en` (BM25 lexical scoring)

## Before (`rewrite=False`)
| Rank | Chunk ID | BM25 Score |
| ---: | --- | ---: |
| 1 | `en-fixed-0120` | 9.4534 |
| 2 | `en-fixed-0125` | 9.1875 |
| 3 | `en-fixed-0050` | 8.0073 |
| 4 | `en-fixed-0121` | 7.0204 |
| 5 | `en-fixed-0133` | 6.8407 |

## After (`rewrite=True`)
| Rank | Chunk ID | BM25 Score |
| ---: | --- | ---: |
| 1 | `en-fixed-0116` | 22.3898 |
| 2 | `en-fixed-0035` | 12.9091 |
| 3 | `en-fixed-0033` | 12.8168 |
| 4 | `en-fixed-0133` | 12.4172 |
| 5 | `en-fixed-0125` | 11.6374 |
