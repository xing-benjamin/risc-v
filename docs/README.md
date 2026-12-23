# RV32I Core Architecture

The core is organized around cohesive **functional units** integrated in `core/src/core.sv`. `core.sv` owns the four typed inter-stage pipeline register banks (`if_id_q`, `id_ex_q`, `ex_mem_q`, `mem_wb_q`), while stateful units (`ifu`, `lsu`, `regfile`) own only architectural or bus-protocol state.

## Block Diagram

![RV32I Core Block Diagram](figures/rv32i_block_diagram.svg)

To regenerate the SVG after architecture changes (Python 3 stdlib only):

```bash
python3 scripts/gen_block_diagram.py
```

## Stall / Flush Behavior Summary

| Condition | `stall_if` | `stall_if_id` | `stall_id_ex` | `stall_ex_mem` | `flush_if_id` | `flush_id_ex` | `flush_ex_mem` | `flush_mem_wb` | `ifu_redirect_vld` |
|---|---|---|---|---|---|---|---|---|---|
| `lsu_mem_stall` (MEM load waiting on `dmem_rsp_vld`) | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 |
| `lsu_ex_stall && !lsu_mem_stall` (EX mem op waiting on `dmem_req_rdy`) | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |
| `ex_redirect_vld && !stall_id_ex` (taken branch / JAL / JALR) | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 1 |
| `load_use_stall && !ex_redirect_vld && !stall_id_ex` | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `ifu_stall` only | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

> **Forwarding invariant:** Whenever `stall_id_ex` is asserted, `core.sv` captures active `ex_fwd_rs1`/`ex_fwd_rs2` into `id_ex_q` so forwarded values from `mem_wb_q` are preserved before WB drains.
