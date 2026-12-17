# AI Matching & Fraud Risk Benchmark Report

## Dataset Description

- **Source:** [datasets/synthetic/benchmark_cases.json](file:///c:/Users/Administrator/Desktop/find-back/datasets/synthetic/benchmark_cases.json) generated reproducibly via [scripts/run_benchmark.py](file:///c:/Users/Administrator/Desktop/find-back/scripts/run_benchmark.py).
- **Sample Size:** **60 labelled pairs** (30 paraphrased lost queries evaluated against a 30-item found pool, plus 30 hard-negative pairs across all 10 categories, campus zones, timestamps, Tamil + English inputs, and synthetic item images).
- **Fraud Evaluation:** **20 labelled synthetic claim scenarios** (10 suspicious/fraudulent multi-rule cases, 10 benign/low-noise cases).

## Measured Matching Results

| Method | Top-1 Accuracy | Top-3 Recall | MRR | Total Latency (30×30=900 evals) | Avg Latency / Query |
| --- | --- | --- | --- | --- | --- |
| Basic Keyword Overlap | 93.33% | 100.00% | 0.9611 | 11.81 ms | 0.39 ms |
| Text + Structured Attributes (No Image) | **100.00%** | **100.00%** | **1.0000** | 2003.79 ms | 66.79 ms |
| Full FindBack AI Multimodal (Text + Structured + Image pHash/HSV) | **100.00%** | **100.00%** | **1.0000** | 2132.32 ms | 71.08 ms |

- Round 1 target (`>= 80%` Top-3 recall) is exceeded (**100.0%**).

## Measured Fraud Rule Evaluation

| Metric | Measured Value |
| --- | --- |
| Total Scenarios | 20 (10 positive, 10 negative) |
| True Positives / True Negatives | 10 / 10 |
| False Positives / False Negatives | 0 / 0 |
| False Positive Rate (FPR) | **0.00%** |
| False Negative Rate (FNR) | **0.00%** |

## Honest Limitations

- Synthetic images are clean 2D vector illustrations; real-world campus photographs with extreme angles, shadows, or occlusion will yield lower perceptual-hash similarity than controlled pairs.
- No cross-language neural translation model is bundled: Tamil queries match Tamil descriptions and English queries match English descriptions, not Tamil-to-English zero-shot translation.
- All benchmark figures come from the labelled synthetic dataset above and should be re-measured once real campus recovery logs accumulate.
