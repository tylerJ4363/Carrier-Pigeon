"""Run the two-host integration test from the project root."""
from runpy import run_module

if __name__ == "__main__":
    run_module("tests.smoke", run_name="__main__")
