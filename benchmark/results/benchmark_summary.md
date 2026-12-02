# Tuition integration benchmark

Load uses 50 requests per mode, up to 20 workers, and a 300 ms Finance delay.
Outage, when enabled, uses 5 requests per mode. Invoice polling is bounded to 90 s.

| Experiment | Mode | Total Requests | Success Rate % | Data Loss % | Avg Academic Response ms | P95 Academic Response ms | Max Academic Response ms | Avg Queue Wait ms | Avg End-to-End ms |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Load | SYNC | 50 | 100.00 | 0.00 | 638.92 | 959.00 | 962.00 | 114.44 | 553.74 |
| Load | ASYNC | 50 | 100.00 | 0.00 | 174.96 | 356.00 | 356.00 | 6707.06 | 7012.70 |
| Outage | SYNC | 5 | 0.00 | 100.00 | 24.20 | 26.00 | 26.00 | — | — |
| Outage | ASYNC | 5 | 100.00 | 0.00 | 38.00 | 44.00 | 44.00 | 29431.20 | 29487.20 |

- Success rate counts Academic responses of SYNC completed or ASYNC queued.
- Data loss counts request IDs without a processed Finance invoice at the end of polling.
- Academic timings use the service's recorded response duration. P95 uses the nearest rank.
- Finance averages use processed invoices. Blank CSV cells and dashes indicate unavailable values.
