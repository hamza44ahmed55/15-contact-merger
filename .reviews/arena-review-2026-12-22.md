Arena (arena-auto) was asked twice on 2026-12-22 and both answers were cut off by
the completion limit before the numbered list finished: the first call spent all
4000 tokens on reasoning and returned no text, the second spent all 12000 on
reasoning and returned one line. Costs: 0.000172 probe, 0.004256, 0.00796. What it
did return is below, and the first item was real and is fixed in the code.

---

1. What is still wrong:
1) `contactmerge/csvio.py` — `write_csv` never sanitizes headers, and `formula_safe` checks only the raw first character, so leading whitespace/L
