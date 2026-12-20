# Benchmarking

Run `python benchmarks/run_benchmark.py --iterations 1000 --output benchmarks/results/local.json`. The script measures prompt rendering plus local assertion evaluation using the deterministic mock provider. It writes the Python version, OS, machine string, processor field, iteration count, and measured p50/p95 to the output JSON.

This benchmark does not measure network model latency, provider cost, or production CI performance. Results are machine specific; do not compare them without matching hardware, Python version, and command parameters. No performance claim is made by this repository.
