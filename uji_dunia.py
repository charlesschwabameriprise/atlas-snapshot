import time, atlas_snapshot_updater as core, atlas_dunia as ad
def block(n, s, j, f):
    t = time.time()
    try: print("OK", n, f(), f"{time.time()-t:.0f}s", flush=True)
    except Exception as e: print("GAGAL", n, type(e).__name__, e, flush=True)
ad.pasang(vars(core), core.yf, block)
