# RV32I Core Architecture

The core is organized around cohesive **functional units** integrated in `core/src/core.sv`. `core.sv` owns the four typed inter-stage pipeline register banks (`if_id_q`, `id_ex_q`, `ex_mem_q`, `mem_wb_q`), while stateful units (`ifu`, `lsu`, `regfile`) own only architectural or bus-protocol state.

## Datapath & Pipeline Overview

```mermaid
flowchart LR
    IMEM[("imem\n(vld/rdy)")]
    DMEM[("dmem\n(vld/rdy)")]

    IFU["ifu.sv\nPC, hold buf\ndiscard_rsp_q"]
    IFID[["if_id_q"]]

    DEC["decoder.sv\ndecode + imm"]
    RF["regfile.sv\n2R1W GPRs"]
    BYP["WB->ID\nbypass"]
    IDEX[["id_ex_q"]]

    FWD["EX Fwd\nMuxes"]
    EXU["exu.sv\nalu.sv + bru.sv"]
    LSU_EX["lsu.sv (EX)\ndmem_req"]
    EXMEM[["ex_mem_q"]]

    LSU_MEM["lsu.sv (MEM)\nsub-word ext"]
    WBMUX["WB Mux\nEXU vs LSU"]
    MEMWB[["mem_wb_q"]]

    WBU["wbu.sv\nrf_wr + retire_*"]

    IMEM <-->|"imem"| IFU
    IFU --> IFID
    IFID --> DEC
    DEC -->|"rs1/2"| RF
    DEC -->|"ctrl"| IDEX
    RF --> BYP
    BYP --> IDEX

    IDEX --> FWD
    FWD --> EXU
    EXU -->|"addr"| LSU_EX
    FWD -->|"st_d"| LSU_EX
    EXU -->|"exu_result"| EXMEM
    EXU -.->|"redirect"| IFU

    LSU_EX -->|"dmem_req"| DMEM
    DMEM -->|"dmem_rsp"| LSU_MEM
    EXMEM -->|"ld meta"| LSU_MEM
    EXMEM --> WBMUX
    LSU_MEM -->|"load_data"| WBMUX
    WBMUX --> MEMWB
    MEMWB --> WBU

    EXMEM -.->|"FWD_MEM"| FWD
    WBU -.->|"FWD_WB"| FWD
    WBU -.->|"rf_wr"| RF
    WBU -.->|"bypass"| BYP
```

## Pipeline Control & Hazard Matrix

```mermaid
flowchart LR
    subgraph IN["Inputs"]
        ID_IN["ID\nvld, rs1/2, rs1/2_vld"]
        EX_IN["EX\nvld, rs1/2, rd\nis_load, redirect"]
        MEM_IN["MEM\nvld, rd, wr_en, is_load"]
        WB_IN["WB\nvld, rd, wr_en"]
        UNIT_IN["Units\nifu_stall\nlsu_mem/ex_stall"]
    end

    CTRL["pipeline_ctrl.sv\nhazards, fwd\nstall / flush"]

    subgraph OUT["Outputs"]
        FWD_OUT["EX Fwd\nfwd_a_sel, fwd_b_sel\n(MEM > WB, no x0)"]
        REDIR_OUT["IFU\nifu_redirect_vld\n(&& !stall_id_ex)"]
        STALL_OUT["Stalls\nif, if_id\nid_ex, ex_mem"]
        FLUSH_OUT["Flushes\nif_id, id_ex\nex_mem, mem_wb"]
    end

    ID_IN --> CTRL
    EX_IN --> CTRL
    MEM_IN --> CTRL
    WB_IN --> CTRL
    UNIT_IN --> CTRL

    CTRL --> FWD_OUT
    CTRL --> REDIR_OUT
    CTRL --> STALL_OUT
    CTRL --> FLUSH_OUT
```

### Stall / Flush Behavior Summary

| Condition | `stall_if` | `stall_if_id` | `stall_id_ex` | `stall_ex_mem` | `flush_if_id` | `flush_id_ex` | `flush_ex_mem` | `flush_mem_wb` | `ifu_redirect_vld` |
|---|---|---|---|---|---|---|---|---|---|
| `lsu_mem_stall` (MEM load waiting on `dmem_rsp_vld`) | 1 | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 |
| `lsu_ex_stall && !lsu_mem_stall` (EX mem op waiting on `dmem_req_rdy`) | 1 | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |
| `ex_redirect_vld && !stall_id_ex` (taken branch / JAL / JALR) | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 1 |
| `load_use_stall && !ex_redirect_vld && !stall_id_ex` | 1 | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `ifu_stall` only | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

> **Forwarding invariant:** Whenever `stall_id_ex` is asserted, `core.sv` captures active `ex_fwd_rs1`/`ex_fwd_rs2` into `id_ex_q` so forwarded values from `mem_wb_q` are preserved before WB drains.
