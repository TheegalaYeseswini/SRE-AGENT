# ANOM-005: Repeated rolling-window scans in detector

- Severity: LOW (measured optimization)
- Steps to reproduce: run `python -m tests.performance.profile_detector` before and after the detector change.
- Evidence: before, 20 x 2,000-sample median 20.920 ms, p95 27.507 ms, max 29.225 ms; one profiled workload 65,780 calls / 0.089 s. After, median 19.253 ms, p95 27.057 ms, max 28.503 ms; 19,998 calls / 0.047 s. Raw logs are runs 008 and 009.
- Root cause: baseline mean and variance calculation traversed the rolling samples separately on each detector observation.
- Fix commit: recorded with implementation and regression test.
- Regression test ID: detector population z-score test in `tests/unit/test_detector.py`.
- Status: FIXED; the timing delta is a local microbenchmark and is not an SRE end-to-end NFR result.

## Final detector signal follow-up (run 012)

After wiring the EWMA score into the breach decision, the final detector microbenchmark measured median 14.742 ms, p95 17.628 ms, max 17.911 ms over 20 runs of 2,000 samples. The profiled workload took 0.047 s and 23,994 calls. Compared with pre-optimization run 008, the observed median decreased 29.5%, cProfile time decreased 47.2%, and call count decreased 63.5%. Hardware, interpreter, and microbenchmark scope are recorded in raw logs; these values are not end-to-end NFR evidence.
