"""Private ctypes adapter for the pinned Blood compiler's C ABI."""
from ctypes import POINTER, PyDLL, c_int32, c_size_t, c_uint8, c_uint64, c_double
from functools import lru_cache
from pathlib import Path
import sys


_SUFFIX = ".dylib" if sys.platform == "darwin" else ".so"
LIBRARY = Path(__file__).resolve().parent / "build" / ("libfilters" + _SUFFIX)
_METHODS = {"ema": 0, "kalman": 1, "clipped": 2}


@lru_cache(maxsize=1)
def load_kernel():
    """Load explicitly and fail loudly if the native option is missing."""
    if not LIBRARY.is_file():
        raise FileNotFoundError("Run python3 build.py --blood /path/to/blood first")
    library = PyDLL(str(LIBRARY))
    kernel = library.filter_batch
    kernel.argtypes = [POINTER(c_double), c_size_t] * 3 + [c_uint8] + [c_double] * 4
    kernel.restype = c_uint64
    last_trap = library.blood_last_trap_code
    last_trap.argtypes = []
    last_trap.restype = c_int32

    def batch(data, x, p, params):
        n = len(data)
        if n == 0:
            return [], x, p
        # The C contract requires three distinct, live buffers until return.
        src = (c_double * n).from_buffer(data)
        dst = (c_double * n)()
        state = (c_double * 2)(x, p)
        written = kernel(src, n, dst, n, state, 2, _METHODS[params.method],
                         params.alpha, params.q, params.r, params.limit)
        trap = last_trap()
        if trap or written != n:
            raise RuntimeError(f"Blood trap {trap}, wrote {written} of {n}")
        return dst[:], state[0], state[1]

    return batch

