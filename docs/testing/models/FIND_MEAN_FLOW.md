# FindMean logic flow graph (Software_Testing.pdf, pp. 22–24)

The graph uses the original lecture node labels. Node 1 initializes and reads the first value; node 2 tests EOF; node 3 tests whether a score is positive; nodes 4 and 5 represent positive and nonpositive branches; node 6 reads the next value; node 7 checks whether any positive score was found; nodes 8 and 9 produce the mean or `No scores found in file` result.

```mermaid
flowchart TD
  S([Start]) --> N1[1 Initialize sum/count; read first score]
  N1 --> N2{2 Not EOF?}
  N2 -- F --> N7{7 Positive count > 0?}
  N2 -- T --> N3{3 Score > 0?}
  N3 -- T --> N4[4 Add score; increment count]
  N3 -- F --> N5[5 Skip nonpositive score]
  N4 --> N6[6 Read next score]
  N5 --> N6
  N6 --> N2
  N7 -- T --> N8[8 Compute and print mean]
  N7 -- F --> N9[9 Print No scores found in file]
  N8 --> E([Exit])
  N9 --> E
```

Representative paths, matching lecture numbering:

- Empty file: `S-1-2(F)-7(F)-9-E`.
- One positive score: `S-1-2(T)-3(T)-4-6-2(F)-7(T)-8-E`.
- One negative score: `S-1-2(T)-3(F)-5-6-2(F)-7(F)-9-E`.
- Mixed scores: repeat `2-3-4/5-6` for each item, then `2(F)-7(T)-8-E`.

The tests cover empty set, positive-only, negative-only, and mixed values. `None` represents an unavailable input file in the Python adapter and raises `FileNotFoundError`; the slide itself reads a file stream and reports no positive values at node 9.
