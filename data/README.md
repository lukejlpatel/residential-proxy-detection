# Capture features

[aggregated.csv](aggregated.csv) contains one row per capture. The two conditions have the same counts. Each has 153 direct captures, 44 direct-to-proxy captures, 44 sticky gateway captures and 44 round-robin gateway captures.

| Column | Meaning | Used by KMeans |
| --- | --- | --- |
| `filename` | Region, experiment ID, mode and optional traffic control suffix | No |
| `volume_ratio` | Incoming bytes divided by outgoing bytes at the capture host | Yes |
| `average_rtt` | Mean adjusted TLS delay in seconds | Yes |
| `std_rtt` | Sample standard deviation of adjusted delay in seconds | No |
| `common_ip_1` | Percentage of captured packets associated with the most frequent remote IP | No |

For example, `blr-2-direct-tc.pcap` identifies a direct capture from Bangalore in experiment 2 with traffic control. The proxy modes are `proxy`, `gsticky` and `groundrobin`. The `-tc` suffix selects the traffic-controlled condition. The filename is used to evaluate the clusters after fitting.

The timing feature subtracts the ClientHello-to-ServerHello interval from the ClientHello-to-first-application-data interval for the matched server IP. It is an adjusted delay, despite the historical column name. Raw captures and visit logs are excluded.

## Reference outputs

- [Baseline](../results/baseline/) was regenerated from the unshaped rows and checked against the combined confusion matrix in section 6 of the thesis.
- [Traffic control](../results/traffic_control/) contains the original saved assignments and evaluation.
- [Summary tables](../results/summary/) describe the eight mode and condition combinations.

In each evaluation, `tn` counts correctly identified direct captures and `tp` counts correctly identified proxy captures. The reference checks cover the two combined runs. The thesis also reports separate comparisons using smaller direct subsets.
