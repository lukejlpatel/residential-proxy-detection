# Detecting residential proxies from encrypted traffic

**Luke Patel · Master's thesis · ETH Zurich · September 2025**

[Read the thesis](docs/thesis.pdf) · [Reproduce the results](#reproduce-the-results) · [Explore the data](data/README.md) · [Run experiments](docs/experiments.md)

Can an observer tell whether a machine is browsing the web itself or forwarding someone else's traffic? This study uses two measurements available without decrypting the traffic or reading the requested hostname. One captures the balance of bytes in each direction. The other measures the delay between two stages of a TLS connection.

## Results

The experiment produced **570 captures** across nine cloud regions. Each network condition includes 153 direct captures and 132 proxy captures. Combining all three proxy configurations gives the following results.

| Network condition | Accuracy | Precision | Recall | F1 | False positives | False negatives |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Without traffic control](results/baseline/evaluation.csv) | 96.84% | 97.67% | 95.45% | 96.55% | 3 | 6 |
| [With traffic control](results/traffic_control/evaluation.csv) | 98.95% | 99.24% | 98.48% | 98.86% | 1 | 2 |

![Two scatterplots of incoming to outgoing byte ratio against adjusted delay. Proxy captures tend toward lower ratios and higher delays. Orange rings mark nine errors without traffic control and three with it.](docs/figures/comparison.png)

Each point represents one capture. A direct browser usually downloads far more than it sends. A proxy also sends the downloaded content onward, bringing the two byte counts closer together. When the client and proxy are geographically close, the extra forwarding delay can be small. The byte ratio helps distinguish those cases.

**Scope.** The experiments used data-center VMs. Linux traffic control emulated residential network conditions. The scores describe separation within each experimental dataset. Performance on independent household traffic remains untested.

## Reproduce the results

Use Python 3.10 from the repository root. The bundled CSV is enough to run both evaluations locally, without credentials, cloud infrastructure or raw packet captures.

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-analysis.txt
python src/clustering/reproduce.py
```

The script writes to `reproduced/` and checks every capture's features and cluster assignment, plus both sets of metrics, against [the reference tables](results/). A mismatch exits with an error. The expected final line is `Both runs match the reference features, cluster labels and metrics.`

To regenerate the figure after verification, run

```bash
python -m pip install -r requirements.txt
python src/clustering/plot_comparison.py
```

## Experiment design

![Network diagram from the thesis showing clients, servers, proxies and a gateway connected through an ISP observation point.](docs/latex/res/4.network_model.png)

1. **Collect traffic.** Automated browsers visit a fixed list of websites. Direct runs capture traffic on the client. The other runs capture on a proxy, reached directly, through a gateway with a fixed assignment, or through a gateway that rotates proxies.
2. **Measure each capture.** [Packet analysis](src/packet_analysis/analyse_packets.py) computes incoming bytes divided by outgoing bytes and the mean delay from ServerHello to the first matched incoming TLS application data. The dataset also records IP concentration and timing variation.
3. **Cluster and score.** [KMeans](src/clustering/cluster.py) fits two clusters separately for each network condition using only the two standardized features, ten initializations and seed 42. [Evaluation](src/clustering/evaluate.py) uses the known experiment modes to identify the cluster with the larger share of proxy captures and score it as positive.

For new captures, start with the [deployment and safety guide](docs/experiments.md). It covers the [experiment controller](src/experiment/server/), [infrastructure](infrastructure/) and changes since the thesis, including SSH-based agent access.

## Citation

Luke Patel. *Detecting Residential Proxies Based on their Network Traffic*. Master's thesis, ETH Zurich, 2025. Supervised by Adrian Perrig and Roland Meier.

[Thesis PDF](docs/thesis.pdf) · [LaTeX source and edition notes](docs/latex/) · [Citation metadata](CITATION.cff)
