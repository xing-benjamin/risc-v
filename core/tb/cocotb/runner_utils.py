"""Shared cocotb pytest runner helper supporting Verilator and Icarus."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Mapping, Sequence

from cocotb_tools.runner import get_runner

REPO_ROOT = Path(__file__).resolve().parents[3]
CORE_SRC_DIR = REPO_ROOT / "core" / "src"
CORE_MEM_DIR = REPO_ROOT / "core" / "memory"
DESIGN_LIB_DIR = REPO_ROOT / "design_lib" / "lib"
BUILD_ROOT = REPO_ROOT / "core" / "build" / "cocotb"


def get_sim_name() -> str:
    return os.environ.get("SIM", "verilator").lower()


def run_cocotb_test(
    sources: Sequence[Path],
    toplevel: str,
    test_module: str,
    build_name: str,
    includes: Sequence[Path] = (),
    parameters: Mapping[str, object] | None = None,
    use_design_lib: bool = False,
) -> None:
    sim = get_sim_name()
    waves = os.environ.get("WAVES", "0") == "1"
    build_dir = BUILD_ROOT / sim / build_name

    build_args: list[str] = []
    if sim == "icarus":
        if use_design_lib:
            build_args.extend(["-Y", ".sv", "-Y", ".v"])
            for sub in sorted(DESIGN_LIB_DIR.iterdir()):
                if sub.is_dir():
                    build_args.extend(["-y", str(sub)])
    elif sim == "verilator":
        build_args.extend(["-Wno-fatal", "--timing"])
        if use_design_lib:
            build_args.append("+libext+.v+.sv")
            for sub in sorted(DESIGN_LIB_DIR.iterdir()):
                if sub.is_dir():
                    build_args.extend(["-y", str(sub)])

    runner = get_runner(sim)
    runner.build(
        sources=[str(s) for s in sources],
        includes=[str(p) for p in includes],
        hdl_toplevel=toplevel,
        build_dir=build_dir,
        build_args=build_args,
        parameters=parameters or {},
        timescale=("1ns", "1ps"),
        waves=waves,
        always=True,
    )
    tb_dir = str(Path(__file__).resolve().parent)
    existing_pp = os.environ.get("PYTHONPATH", "")
    pythonpath = f"{tb_dir}:{existing_pp}" if existing_pp else tb_dir

    runner.test(
        hdl_toplevel=toplevel,
        test_module=test_module,
        build_dir=build_dir,
        test_dir=build_dir,
        extra_env={"PYTHONPATH": pythonpath},
        waves=waves,
        results_xml=str(build_dir / "results.xml"),
    )
