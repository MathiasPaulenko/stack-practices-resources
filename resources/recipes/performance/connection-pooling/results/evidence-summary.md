| Client | Resource | Direct mean | Pooled/shared mean | Speedup | Direct IDs | Pooled/shared IDs |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| node | postgres | 13.470ms | 1.448ms | 9.3x | 240 | 12 |
| node | mysql | 7.533ms | 1.576ms | 4.78x | 240 | 12 |
| node | redis | 5.884ms | 0.243ms | 24.21x | 240 | 1 |
| node | http | 13.464ms | 1.504ms | 8.95x | 240 | 12 |
| python | postgres | 24.762ms | 11.877ms | 2.08x | 240 | 12 |
| python | mysql | 10.977ms | 7.170ms | 1.53x | 240 | 12 |
| python | redis | 15.202ms | 3.102ms | 4.9x | 240 | 12 |
| python | http | 9.350ms | 6.844ms | 1.37x | 240 | 12 |
