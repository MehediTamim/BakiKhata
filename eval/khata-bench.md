# Khata load: file against memory

Median of 5 runs per cell, in ms. Built by `make khata-bench`.
A turn that ends in a write loads the khata twice: once for the message, once at yes.

| lines | read from file | read from memory | append one line (fsync) |
|---|---|---|---|
| 1000 | 33.554 | 0.004 | 0.819 |
| 10000 | 342.514 | 0.004 | 0.817 |
| 50000 | 1748.211 | 0.004 | 0.968 |
