"""The systems the bench tests, one package each (`rene/`), and the plug that names the one this app benches
(`plug.py`). The bench core (`app/bench/`, minus this package) reads a target only through the port
(`app/bench/target.py`) and imports nothing here but the plug: another project copies the core and writes its
own target (`tests/bench/test_boundary.py` keeps the seam honest)."""
