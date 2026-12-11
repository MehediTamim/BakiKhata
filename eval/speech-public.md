# Speech scorer: BanSpeech public clips

- Scope: real voices, general Bangla (13 domains), no shop sentences; contamination with the fine-tune's training data not verified.
- Run: 2026-12-11T18:17:56+00:00, model `whisper-bangla-ct2`, 6 threads, int8, filters `highpass=f=100,loudnorm`.
- Decode: `{"beam_size": 5, "condition_on_previous_text": false, "language": "bn", "temperature": 0.0, "without_timestamps": true}`.
- Pipelines: raw (no filters, no VAD); filtered (filters + VAD).
- Timing: p50/p95/max cover every clip that was decoded; the realtime factor covers heard clips only.

| pipeline | heard | no-speech | WER | CER | exact (Wilson 95%) | rejected right | false rejects | p50 s | p95 s | max s | realtime |
|---|---|---|---|---|---|---|---|---|---|---|---|
| raw | 63/63 | 0 | 21.7% | 7.0% | 25/63 (28.5-52.0%) | 5/5 | 0/63 | 5.05 | 7.04 | 9.02 | 2.11 |
| filtered | 62/63 | 1 | 23.3% | 8.8% | 25/63 (28.5-52.0%) | 5/5 | 0/63 | 5.11 | 7.20 | 8.47 | 2.12 |

## raw (no filters, no VAD) vs filtered (filters + VAD)

Exact match. Raw only exact b=1, filtered only exact c=1, exact McNemar p=1.0000.

## CER per domain

| domain | raw | filtered |
|---|---|---|
| audio_books | 0.7% | 0.7% |
| biography | 1.8% | 1.8% |
| celebrity_interview | 3.4% | 3.4% |
| class_lecture | 9.2% | 9.2% |
| documentary | 3.0% | 4.7% |
| drama_series | 2.2% | 29.2% |
| kid_cartoon | 15.2% | 15.2% |
| kid_voice | 10.3% | 19.2% |
| medicine | 9.6% | 9.6% |
| parliament_speech | 20.0% | 17.4% |
| political_talkshow | 4.6% | 4.6% |
| sports | 9.1% | 9.1% |
| television_news | 7.2% | 6.5% |

## Numeral form

- raw: 0 heard clips with digits.
- filtered: 0 heard clips with digits.

| clip (filtered) | numeral form | CER |
|---|---|---|
| audio_books_000 | no_digits | 0.0% |
| biography_003 | no_digits | 0.0% |
| class_lecture_000 | no_digits | 6.0% |
| sports_002 | no_digits | 4.6% |
| sports_004 | no_digits | 10.0% |
| television_news_002 | no_digits | 1.6% |
| television_news_004 | no_digits | 17.9% |

## Confidence (filtered)

Informative only: the threshold is set on shop clips (part B).

- exact (25): mean 0.986, min 0.861, max 1.000
- not exact (37): mean 0.962, min 0.815, max 1.000
