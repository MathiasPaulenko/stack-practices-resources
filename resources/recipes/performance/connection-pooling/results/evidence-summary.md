| Client | Resource | Direct mean | Pooled/shared mean | Speedup | Direct IDs | Pooled/shared IDs |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| node | postgres | 14.131ms | 1.898ms | 7.45x | 240 | 12 |
| node | mysql | 9.153ms | 1.542ms | 5.94x | 240 | 12 |
| node | redis | 6.055ms | 0.234ms | 25.88x | 240 | 1 |
| node | http | 16.901ms | 1.479ms | 11.43x | 240 | 12 |
| python | postgres | 27.130ms | 12.575ms | 2.16x | 240 | 12 |
| python | mysql | 11.944ms | 7.826ms | 1.53x | 240 | 12 |
| python | redis | 15.730ms | 3.233ms | 4.87x | 240 | 12 |
| python | http | 10.183ms | 7.075ms | 1.44x | 240 | 12 |
