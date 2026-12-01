# Figures

Run `python make_figures.py` from this directory after installing the requirements.

The script generates:
- `p5_blocking_erlang_b.png`: simulation blocking compared with Erlang-B under the stated M/G/c/c loss-model assumptions.
- `p5_qualified_throughput.png`: replication-mean qualified throughput and between-replication standard deviation.
- `p6_allocation_policy_comparison.png`: validated policy comparison with the supplied 95% batch-based intervals.
- `system_architecture_conceptual.png`: conceptual three-link topology. This is an explanatory diagram, not a simulator screenshot or physical device layout.

All plots are generated from the committed CSVs. Do not interpret the conceptual diagram as a completed three-link SeQUeNCe validation.
