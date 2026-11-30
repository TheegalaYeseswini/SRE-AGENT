# FindMean logic flow graph

The lecture's original numbered-node image has not been extracted from the course PDF on this machine. This implementation records the control-flow graph for the matching positive-score logic; node numbering should be checked against the slide before claiming exact slide parity.

```mermaid
flowchart TD
  N1([1 Start]) --> N2{2 File found?}
  N2 -- No --> N3[3 Raise No scores found in file]
  N2 -- Yes --> N4[4 Initialize sum and count]
  N4 --> N5{5 More scores?}
  N5 -- No --> N9{9 Positive count is zero?}
  N5 -- Yes --> N6[6 Read score]
  N6 --> N7{7 Score positive?}
  N7 -- Yes --> N8[8 Add score and increment count]
  N7 -- No --> N5
  N8 --> N5
  N9 -- Yes --> N10[10 Return no positive scores]
  N9 -- No --> N11[11 Return sum divided by count]
  N3 --> N12([12 End])
  N10 --> N12
  N11 --> N12
```

Representative paths: 1-2-3-12; 1-2-4-5-9-10-12; 1-2-4-5-6-7-5-9-10-12 (nonpositive); 1-2-4-5-6-7-8-5-9-11-12 (positive).
