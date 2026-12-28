# Blood Filters

A noisy reading jumps from zero to ten. Is it a sensor glitch or a real change? This small, stateful filtering library lets you test three answers with **Python and [Blood v0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25)**.

On the test Mac, Blood processed the clipped filter **2.20× faster** in one batch of 65,536 readings. Python handled single readings **4.5× faster** for that filter. The two implementations gave identical results on every timed sample.

![A clipped estimate responds less to an isolated glitch and takes longer to follow a real step](results/glitch.svg)

## Try it in one minute

Run these commands from this folder. Python 3.11 or newer is sufficient for the reference implementation and chart. No packages, credentials or network calls are required.

```sh
python3 demo.py
python3 -m unittest -v
```

```python
from filters import Filter

sensor = Filter("ema", alpha=0.5)
print(sensor.apply([0, 8, 8]))  # [0.0, 4.0, 6.0]
print(sensor.update(0))         # 3.0
sensor.reset()                  # Start an independent stream.
```

Use one instance per sensor and pass readings in time order. Processing a batch or feeding the same samples one by one produces the same trajectory. An empty batch leaves the state alone. Invalid readings reject the entire batch before any update. The first reading initializes the estimate directly, so a bad first reading needs separate validation.

## What the filters do

The current estimate is `x` and the new observation is `y`. Every method uses the difference `y − x`. Every output depends only on the current and earlier measurements.

| Method | Update rule | Practical effect |
|---|---|---|
| `ema` | Move a fixed fraction `alpha` of the difference. | A higher fraction tracks changes faster and retains more noise. |
| `kalman` | Estimate a gain from state and measurement variances. | More process noise relative to measurement noise increases responsiveness. |
| `clipped` | Apply that gain to a difference capped at `±limit`. | A single spike has less influence. Genuine large steps take longer. |

For a scalar random walk measured with independent Gaussian noise, let `p` denote uncertainty in the current level. Initialize it to measurement variance `r`. After the first sample, each Kalman update is

```text
prior variance = p + q
gain           = prior variance / (prior variance + r)
x              = x + gain * (y - x)
p              = gain * r
```

The last line equals `(1 - gain) * prior variance` algebraically. Defaults are `alpha=0.2`, process variance `q=0.04`, measurement variance `r=1` and clipping limit `2` in observation units. Both variances are in squared units per update or measurement, respectively. If the sensor’s error has standard deviation 3, start with `r=9`. Larger `q` allows more change between samples. These defaults are for the demonstration.

Clipping is a heuristic. It reuses the ordinary variance update, so the resulting uncertainty should not be used as a calibrated confidence interval. See [Särkkä and Svensson, *Bayesian Filtering and Smoothing*, Chapter 6](https://users.aalto.fi/~ssarkka/pub/bfs_book_2023_online.pdf#page=126) for the linear Gaussian derivation.

### The cost of ignoring spikes

[The demonstration](demo.py) gives both streams 25 zeros. The next measurement is 10 in both. One returns to zero immediately and the other stays at 10. The glitch has a true level of zero, so a smaller peak error is better. The sustained step has a true level of ten. Its delay counts the first changed sample as one.

| Method | Peak error on glitch | Samples to reach 90% of real step |
|---|---:|---:|
| EMA | 2.000 | 11 |
| Kalman | 1.810 | 12 |
| Clipped Kalman | 0.362 | 26 |

The clipped filter removed 80% of the ordinary Kalman filter’s peak error on this constructed glitch. It took 14 extra samples to reach 90% on the step. The example demonstrates a trade-off and makes no claim about performance on other signals.

## Run the native implementation

Obtain the official [Blood 0.0.25 release](https://github.com/anomalyco/blood/releases/tag/v0.0.25) for your host, check the archive against the published checksum and keep its executable beside its bundled standard library. The compiler requires Clang 16 or newer. These instructions were tested on Apple Silicon. The wrapper also recognizes Linux shared-library names, which remain untested here. Blood is pre-alpha and the build script checks the version.

```sh
python3 build.py --blood /path/to/blood
python3 -m unittest -v
python3 demo.py --backend blood --svg comparison.svg
python3 benchmark.py --out my-run.json
```

Set `backend="blood"` when constructing a filter. The build script runs Blood’s tests, type checker and linter, then emits a release-mode C library and header into the ignored `build/` folder. Python binds the exported function with `ctypes`. An explicit native request fails clearly if no library exists. Without a local build, the Python suite skips one native comparison test.

## End-to-end benchmark

**Apple M5 · macOS 26.6.2 arm64 · Python 3.13.8 · Blood 0.0.25 · Apple Clang 21.0.0.** Two runs on the same host and build. Each row processes an entire 65,536-reading stream. The batch size controls how many readings cross the interface at once.

| Filter | Batch size | Python ms | Blood ms | Python time / Blood time | Second run ratio |
|---|---:|---:|---:|---:|---:|
| EMA | 1 | 20.122 | 105.370 | 0.19× | 0.19× |
| EMA | 64 | 4.632 | 4.916 | 0.94× | 0.94× |
| EMA | 1,024 | 4.287 | 3.304 | 1.29× | 1.27× |
| EMA | 65,536 | 3.909 | 2.971 | 1.31× | 1.31× |
| Kalman | 1 | 22.258 | 105.194 | 0.21× | 0.20× |
| Kalman | 64 | 6.569 | 5.139 | 1.29× | 1.30× |
| Kalman | 1,024 | 6.194 | 3.486 | 1.78× | 1.76× |
| Kalman | 65,536 | 5.921 | 3.210 | 1.84× | 1.88× |
| Clipped | 1 | 23.538 | 105.265 | 0.22× | 0.22× |
| Clipped | 64 | 8.102 | 5.224 | 1.59× | 1.58× |
| Clipped | 1,024 | 7.647 | 3.566 | 2.14× | 2.15× |
| Clipped | 65,536 | 7.560 | 3.318 | 2.20× | 2.27× |

Ratios above one favor Blood. Timings are medians, and the ratio is the median of ten paired Python/Blood time ratios. The benchmark alternates execution order, warms each backend twice and disables cyclic garbage collection while measuring. Inputs mix a sine wave, Gaussian noise and occasional spikes using seed 64719. Every timed call includes Python input conversion, validation and output creation. Native runs also include buffer setup and the C call. Single updates use `update`. Larger batches use `apply`.

Sample generation, compilation, library loading, construction, reset and the output checks are outside the timer. The benchmark rejects modified native sources or a mismatched library. Each output is compared with the Python reference to a relative and absolute tolerance of 1e-12.

**Recommendation.** Keep Python for one-at-a-time readings. Try Blood for an offline replay or a naturally batched stream. If accumulating a batch introduces unacceptable waiting time, an improvement in processing throughput will not help. This test covers a single thread and a pure Python loop. It does not compare NumPy, GPU kernels or other compiled alternatives.

[First run](results/timings.json) · [Second run](results/validation.json) · [Review record](REVIEW.md)

## Boundaries

These filters assume regular sample spacing and a one-dimensional signal. The wrapper accepts finite real readings with magnitude at most 1e100. It rejects missing and nonfinite inputs. Handle gaps explicitly before filtering. The C interface is an internal implementation detail that expects validated parameters and separate buffers. Access each filter from a single thread. All demos and benchmarks use synthetic data.

