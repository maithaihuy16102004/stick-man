"""Bound render memory while retaining every native source pixel."""
from __future__ import annotations

import os
import threading
import weakref
from collections import OrderedDict
from collections.abc import Mapping
from PIL import Image
Image.MAX_IMAGE_PIXELS = None


def available_memory_bytes() -> int:
    if os.name == "nt":
        import ctypes
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong),
                        *[(name, ctypes.c_ulonglong) for name in
                          ("total_phys", "avail_phys", "total_page", "avail_page", "total_virtual", "avail_virtual", "extended")]]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return int(min(status.avail_phys, status.avail_page))
    try:
        return int(os.sysconf("SC_AVPHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    except (AttributeError, OSError, ValueError):
        return 1024**3


def render_worker_budget(width: int, height: int, *, available_bytes: int | None = None,
                         cpu_count: int | None = None) -> tuple[int, int]:
    available = available_memory_bytes() if available_bytes is None else available_bytes
    # Perspective globe, supersampling and compositing hold float buffers; keep desktop headroom.
    per_frame = max(256*1024**2, width*height*256)
    slots = max(1, int(max(0, available - 768*1024**2) // per_frame))
    cap = 2 if width*height >= 1920*1080 else 4
    workers = min(cap, max(1, cpu_count or os.cpu_count() or 1), slots)
    return workers, workers+1


class LazyMosaics(Mapping):
    """Thread-safe byte-bounded LRU. Membership/iteration never decode a JPEG.

    Eviction only releases our reference; an active frame retains a usable image.
    Source dimensions and pixel data are unchanged, regardless of cache budget.
    """
    def __init__(self, metadata: dict, *, max_bytes: int | None = None):
        self.metadata = metadata
        if max_bytes is None:
            max_bytes = min(1024*1024**2, max(512*1024**2, available_memory_bytes() // 3))
        self.max_bytes = max(1, int(max_bytes))
        self._cache = OrderedDict()
        # Evicted images can still be owned by concurrent frames. Reuse those
        # live images instead of decoding another full-size copy per worker.
        self._live = weakref.WeakValueDictionary()
        self.cached_bytes = 0
        self._lock = threading.RLock()

    def __iter__(self):
        return iter(self.metadata)

    def __len__(self):
        return len(self.metadata)

    def __contains__(self, key):
        return key in self.metadata

    def __getitem__(self, key):
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
            im = self._live.get(key)
            if im is None:
                path = self.metadata[key]["abs_path"]
                with Image.open(path) as source:
                    im = source.convert("RGB")
                self._live[key] = im
            # Pillow stores RGB pixels in four-byte storage internally.
            cost = im.width*im.height*4
            while self._cache and self.cached_bytes+cost > self.max_bytes:
                _, old = self._cache.popitem(last=False)
                self.cached_bytes -= old.width*old.height*4
            if cost <= self.max_bytes:
                self._cache[key] = im
                self.cached_bytes += cost
            return im
