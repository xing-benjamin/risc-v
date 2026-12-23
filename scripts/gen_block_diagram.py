#!/usr/bin/env python3
"""Generate a clean orthogonal SVG block diagram of the RV32I core."""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path
import xml.etree.ElementTree as ET

OUT_PATH = (
    Path(__file__).resolve().parents[1]
    / "docs"
    / "figures"
    / "rv32i_block_diagram.svg"
)

W, H = 1496, 868


class SvgBuilder:
    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.defs: list[str] = []
        self.layers: dict[str, list[str]] = {
            "bg": [],
            "wires": [],
            "blocks": [],
            "labels": [],
        }

    def add_marker(self, mid: str, color: str) -> None:
        self.defs.append(
            f'<marker id="{mid}" viewBox="0 0 10 8" refX="8.5" refY="4" '
            f'markerWidth="7" markerHeight="6" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 4 L 0 8 z" fill="{color}"/></marker>'
        )

    def rect(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        *,
        fill: str = "#ffffff",
        stroke: str = "#334155",
        sw: float = 1.5,
        rx: float = 8,
        dash: str | None = None,
        layer: str = "blocks",
        opacity: float = 1.0,
    ) -> None:
        attrs = [
            f'x="{x}"', f'y="{y}"', f'width="{w}"', f'height="{h}"',
            f'rx="{rx}"', f'fill="{fill}"', f'stroke="{stroke}"',
            f'stroke-width="{sw}"',
        ]
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        if opacity < 1.0:
            attrs.append(f'opacity="{opacity}"')
        self.layers[layer].append(f'<rect {" ".join(attrs)}/>')

    def text(
        self,
        x: float,
        y: float,
        s: str,
        *,
        size: float = 12,
        fill: str = "#0f172a",
        weight: str = "normal",
        anchor: str = "middle",
        family: str = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
        layer: str = "labels",
        baseline: str = "middle",
    ) -> None:
        self.layers[layer].append(
            f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" '
            f'dominant-baseline="{baseline}">{escape(s)}</text>'
        )

    def mono(self, x: float, y: float, s: str, **kwargs) -> None:
        kwargs.setdefault("family", "'SF Mono', Menlo, Consolas, monospace")
        self.text(x, y, s, **kwargs)

    def wire(
        self,
        pts: list[tuple[float, float]],
        *,
        color: str = "#334155",
        sw: float = 1.8,
        dash: str | None = None,
        marker: str | None = None,
        start_marker: str | None = None,
        layer: str = "wires",
    ) -> None:
        d = " ".join(
            (f"M {x} {y}" if i == 0 else f"L {x} {y}") for i, (x, y) in enumerate(pts)
        )
        attrs = [
            f'd="{d}"', 'fill="none"', f'stroke="{color}"',
            f'stroke-width="{sw}"', 'stroke-linejoin="round"', 'stroke-linecap="round"',
        ]
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        if marker:
            attrs.append(f'marker-end="url(#{marker})"')
        if start_marker:
            attrs.append(f'marker-start="url(#{start_marker})"')
        self.layers[layer].append(f'<path {" ".join(attrs)}/>')

    def dot(self, x: float, y: float, color: str = "#334155", r: float = 3.2) -> None:
        self.layers["wires"].append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')

    def pill_label(
        self,
        x: float,
        y: float,
        s: str,
        *,
        color: str = "#334155",
        bg: str = "#ffffff",
        border: str | None = None,
        size: float = 10,
        weight: str = "600",
        pad_x: float = 5,
        h: float = 16,
    ) -> None:
        w = max(24.0, len(s) * size * 0.62 + pad_x * 2)
        self.rect(
            x - w / 2, y - h / 2, w, h,
            fill=bg, stroke=border or "none", sw=0.8 if border else 0, rx=4,
            layer="labels",
        )
        self.mono(x, y + 0.5, s, size=size, fill=color, weight=weight, layer="labels")

    def box_card(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        lines: list[str],
        *,
        fill: str,
        stroke: str,
        title_bg: str,
        title_color: str = "#0f172a",
        body_color: str = "#334155",
        sw: float = 1.6,
        title_h: float = 26,
    ) -> None:
        self.rect(x, y, w, h, fill=fill, stroke=stroke, sw=sw, rx=8, layer="blocks")
        # Header band clipped by rounded overlay + straight bottom separator
        self.rect(x + 0.8, y + 0.8, w - 1.6, title_h, fill=title_bg, stroke="none", rx=7, layer="blocks")
        self.rect(x + 0.8, y + title_h - 6, w - 1.6, 6.8, fill=title_bg, stroke="none", rx=0, layer="blocks")
        self.wire([(x, y + title_h), (x + w, y + title_h)], color=stroke, sw=1.0, layer="blocks")
        self.mono(x + w / 2, y + title_h / 2 + 0.5, title, size=11.5, fill=title_color, weight="700")
        if lines:
            avail = h - title_h
            step = min(17, avail / (len(lines) + 0.6))
            start_y = y + title_h + avail / 2 - step * (len(lines) - 1) / 2
            for i, line in enumerate(lines):
                self.text(x + w / 2, start_y + i * step, line, size=10.5, fill=body_color)

    def mux_trap(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str,
        *,
        fill: str = "#fff7ed",
        stroke: str = "#ea580c",
    ) -> None:
        inset = 9
        pts = f"{x},{y} {x+w},{y+inset} {x+w},{y+h-inset} {x},{y+h}"
        self.layers["blocks"].append(
            f'<polygon points="{pts}" fill="{fill}" stroke="{stroke}" stroke-width="1.5" stroke-linejoin="round"/>'
        )
        self.text(x + w / 2, y + h / 2, label, size=9.2, fill="#9a3412", weight="700")

    def pipe_reg(self, x: float, y: float, w: float, h: float, name: str, fields: list[str]) -> None:
        self.rect(x, y, w, h, fill="#e2e8f0", stroke="#475569", sw=1.8, rx=6, layer="blocks")
        self.rect(x + 1, y + 1, w - 2, 24, fill="#475569", stroke="none", rx=5, layer="blocks")
        self.rect(x + 1, y + 19, w - 2, 6, fill="#475569", stroke="none", rx=0, layer="blocks")
        # Clock triangle at bottom
        cx = x + w / 2
        self.layers["blocks"].append(
            f'<polygon points="{cx-7},{y+h} {cx+7},{y+h} {cx},{y+h-11}" fill="#ffffff" stroke="#475569" stroke-width="1.3"/>'
        )
        self.mono(cx, y + 13.5, name, size=9.2, fill="#ffffff", weight="700")
        step = 18
        sy = y + 48
        for i, f in enumerate(fields):
            self.mono(cx, sy + i * step, f, size=8.4, fill="#334155")

    def render(self) -> str:
        out = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
            f'width="{self.width}" height="{self.height}">',
            "<defs>",
            *self.defs,
            "</defs>",
            *self.layers["bg"],
            *self.layers["wires"],
            *self.layers["blocks"],
            *self.layers["labels"],
            "</svg>",
        ]
        return "\n".join(out) + "\n"


def build_diagram() -> str:
    s = SvgBuilder(W, H)

    # Palette
    C_DATA = "#334155"   # dark slate: main datapath
    C_CTRL = "#4f46e5"   # indigo: pipeline_ctrl stall/flush/fwd_sel
    C_REDIR = "#dc2626"  # red: branch/jump redirect
    C_FWD = "#0284c7"    # sky blue: EX forwarding buses
    C_WB = "#7c3aed"     # violet: regfile writeback & WB->ID bypass
    C_MEM = "#0f766e"    # teal: imem / dmem bus

    for mid, col in [
        ("arr_data", C_DATA),
        ("arr_ctrl", C_CTRL),
        ("arr_redir", C_REDIR),
        ("arr_fwd", C_FWD),
        ("arr_wb", C_WB),
        ("arr_mem", C_MEM),
    ]:
        s.add_marker(mid, col)

    # White theme-safe canvas
    s.rect(0, 0, W, H, fill="#ffffff", stroke="#cbd5e1", sw=1.5, rx=14, layer="bg")

    # Header
    s.text(32, 34, "RV32I Core — Functional-Unit Architecture", size=19, weight="700", anchor="start", fill="#0f172a")
    s.text(
        32, 55,
        "core.sv owns the 4 typed pipeline register banks; stateful units (ifu, lsu, regfile) own only architectural / bus state.",
        size=11.5, anchor="start", fill="#64748b",
    )

    # Stage background bands (IF, ID, EX, MEM, WB)
    bands = [
        (134, 178, "IF — FETCH", "#f8fafc"),
        (378, 224, "ID — DECODE & RF", "#f8fafc"),
        (668, 306, "EX — EXECUTE & LSU REQ", "#f8fafc"),
        (1040, 158, "MEM — LSU RSP", "#f8fafc"),
        (1264, 184, "WB — COMMIT", "#f8fafc"),
    ]
    for bx, bw, label, bg in bands:
        s.rect(bx, 198, bw, 398, fill=bg, stroke="#e2e8f0", sw=1.0, rx=10, layer="bg")
        s.text(bx + bw / 2, 214, label, size=10, weight="700", fill="#64748b", layer="bg")

    # Top control block: pipeline_ctrl.sv
    s.box_card(
        180, 76, 1140, 56,
        "pipeline_ctrl.sv — Centralized Hazard Detection, EX Forwarding & Stall / Flush",
        ["load-use hazard  ·  vld-qualified forwarding (MEM > WB, x0 blocked)  ·  split LSU stalls  ·  redirect gating (!stall_id_ex)"],
        fill="#eef2ff", stroke=C_CTRL, title_bg="#c7d2fe", title_color="#312e81", body_color="#3730a3", title_h=24,
    )

    # Pipeline register vertical bars
    s.pipe_reg(322, 214, 46, 370, "if_id_q", ["vld", "pc", "pc+4", "instr"])
    s.pipe_reg(612, 214, 46, 370, "id_ex_q", [
        "vld", "pc", "pc+4", "rs1_d", "rs2_d", "imm", "rs1/2", "rd",
        "alu_op", "op_sel", "br/j", "ld/st", "size", "wb_src",
    ])
    s.pipe_reg(984, 214, 46, 370, "ex_mem_q", [
        "vld", "pc", "exu_r", "rd", "wr_en", "is_ld", "size", "ld_u", "wb_src",
    ])
    s.pipe_reg(1208, 214, 46, 370, "mem_wb_q", ["vld", "pc", "data", "rd", "wr_en"])

    # External imem port (left)
    s.box_card(
        22, 294, 88, 92,
        "imem",
        ["vld / rdy", "mem_pkt_t", "var latency"],
        fill="#f0fdfa", stroke=C_MEM, title_bg="#99f6e4", title_color="#134e4a", body_color="#115e59", title_h=24,
    )

    # IFU
    s.box_card(
        148, 260, 150, 160,
        "ifu.sv",
        [
            "PC register (pc_q)",
            "Next-PC / redirect mux",
            "1-entry hold buffer",
            "req_pending_q",
            "discard_rsp_q",
        ],
        fill="#ecfeff", stroke=C_MEM, title_bg="#a5f3fc", title_color="#164e63", body_color="#155e75",
    )

    # Decoder
    s.box_card(
        394, 240, 184, 126,
        "decoder.sv",
        [
            "Pure combinational RV32I",
            "Opcode / funct3 / format",
            "Immediate gen (I/S/B/U/J)",
            "rs1/rs2/rd + valid flags",
            "ALU / BRU / LSU ctrl",
        ],
        fill="#fefce8", stroke="#ca8a04", title_bg="#fef08a", title_color="#713f12", body_color="#854d0e",
    )

    # Regfile
    s.box_card(
        394, 412, 138, 124,
        "regfile.sv",
        ["2R1W GPRs", "x1 – x31", "(x0 = 0)", "comb read", "sync write"],
        fill="#f5f3ff", stroke=C_WB, title_bg="#ddd6fe", title_color="#4c1d95", body_color="#5b21b6",
    )

    # WB->ID Bypass muxes
    s.mux_trap(552, 424, 34, 44, "Byp", fill="#f5f3ff", stroke=C_WB)
    s.mux_trap(552, 480, 34, 44, "Byp", fill="#f5f3ff", stroke=C_WB)
    s.text(569, 540, "WB→ID", size=8.8, fill=C_WB, weight="700")

    # EX Forwarding muxes
    s.mux_trap(688, 256, 40, 58, "Fwd A", fill="#f0f9ff", stroke=C_FWD)
    s.mux_trap(688, 336, 40, 58, "Fwd B", fill="#f0f9ff", stroke=C_FWD)

    # EXU wrapper containing ALU + BRU
    s.rect(752, 236, 206, 210, fill="#fff7ed", stroke="#ea580c", sw=1.8, rx=10, layer="blocks")
    s.rect(753, 237, 204, 24, fill="#fed7aa", stroke="none", rx=9, layer="blocks")
    s.rect(753, 254, 204, 7, fill="#fed7aa", stroke="none", rx=0, layer="blocks")
    s.wire([(752, 261), (958, 261)], color="#ea580c", sw=1.0, layer="blocks")
    s.mono(855, 249.5, "exu.sv", size=11.5, fill="#7c2d12", weight="700")

    # op1/op2 mux note inside exu
    s.rect(764, 272, 182, 24, fill="#ffedd5", stroke="#fb923c", sw=1.0, rx=5, layer="blocks")
    s.text(855, 284.5, "op1_sel (rs1/pc/0) · op2_sel (rs2/imm)", size=8.9, fill="#9a3412")

    # ALU sub-block
    s.box_card(
        764, 306, 182, 60,
        "alu.sv",
        ["33-bit add/sub · shifts · logic"],
        fill="#ffffff", stroke="#ea580c", title_bg="#ffedd5", title_color="#9a3412", title_h=22, sw=1.3,
    )

    # BRU sub-block
    s.box_card(
        764, 376, 182, 60,
        "bru.sv",
        ["BEQ–BGEU · JAL / JALR (& ~1)"],
        fill="#ffffff", stroke="#dc2626", title_bg="#fee2e2", title_color="#991b1b", title_h=22, sw=1.3,
    )

    # LSU spanning EX (request) and MEM (response)
    # Dashed enclosure behind ex_mem_q shows lsu.sv spans EX and MEM.
    s.rect(728, 466, 452, 118, fill="#f0fdfa", stroke=C_MEM, sw=1.4, rx=10, dash="6,4", opacity=0.75, layer="bg")
    s.mono(742, 479, "lsu.sv", size=10.5, fill=C_MEM, weight="700", anchor="start")

    s.box_card(
        752, 492, 210, 78,
        "EX: Request Launch",
        ["dmem_req_vld (!lsu_mem_stall)", "len: B=1, H=2, W=0", "lsu_ex_stall if !req_rdy"],
        fill="#ffffff", stroke=C_MEM, title_bg="#ccfbf1", title_color="#115e59", title_h=22, sw=1.4,
    )
    s.box_card(
        1048, 492, 122, 78,
        "MEM: Rsp Ext",
        ["LB/LBU/LH/LHU", "LW passthrough", "lsu_mem_stall"],
        fill="#ffffff", stroke=C_MEM, title_bg="#ccfbf1", title_color="#115e59", title_h=22, sw=1.4,
    )

    # WB Mux in MEM
    s.mux_trap(1100, 316, 42, 86, "WB\nMux", fill="#fff7ed", stroke="#ea580c")
    # Override single-line label nicely
    s.layers["labels"].pop()
    s.text(1121, 351, "WB", size=9.5, fill="#9a3412", weight="700")
    s.text(1121, 365, "Mux", size=9.5, fill="#9a3412", weight="700")

    # WBU in WB
    s.box_card(
        1282, 294, 150, 122,
        "wbu.sv",
        [
            "Gate rf_wr_en",
            "(vld & wr_en & rd≠0)",
            "retire_vld / pc",
            "retire_rd / data",
        ],
        fill="#f5f3ff", stroke=C_WB, title_bg="#ddd6fe", title_color="#4c1d95", body_color="#5b21b6",
    )

    # External dmem port centered below LSU
    s.box_card(
        844, 608, 328, 50,
        "dmem (vld / rdy · var latency)",
        ["mem_pkt_t — READ / WRITE"],
        fill="#f0fdfa", stroke=C_MEM, title_bg="#99f6e4", title_color="#134e4a", body_color="#115e59", title_h=22,
    )

    # ====================
    #  ORTHOGONAL WIRING
    # ====================

    # imem <-> ifu
    s.wire([(110, 326), (148, 326)], color=C_MEM, sw=2.0, marker="arr_mem")
    s.wire([(148, 358), (110, 358)], color=C_MEM, sw=2.0, marker="arr_mem")
    s.pill_label(129, 314, "rsp", color=C_MEM, size=8.5, h=14)
    s.pill_label(129, 372, "req", color=C_MEM, size=8.5, h=14)

    # IFU -> if_id_q
    s.wire([(298, 340), (322, 340)], color=C_DATA, sw=2.0, marker="arr_data")

    # if_id_q -> decoder & regfile
    s.wire([(368, 304), (394, 304)], color=C_DATA, sw=1.8, marker="arr_data")
    s.pill_label(381, 291, "ins", color=C_DATA, size=8.2, h=13)
    # rs1 / rs2 from decoder down to regfile
    s.wire([(462, 366), (462, 412)], color=C_DATA, sw=1.6, marker="arr_data")
    s.pill_label(462, 389, "rs1/rs2", color=C_DATA, size=8.5, h=14)

    # decoder -> id_ex_q (ctrl + imm)
    s.wire([(578, 304), (612, 304)], color=C_DATA, sw=1.8, marker="arr_data")
    s.pill_label(595, 291, "ctrl", color=C_DATA, size=8.2, h=13)

    # regfile -> WB->ID bypass -> id_ex_q
    s.wire([(532, 438), (552, 438)], color=C_DATA, sw=1.6, marker="arr_data")
    s.wire([(532, 494), (552, 494)], color=C_DATA, sw=1.6, marker="arr_data")
    s.wire([(586, 446), (612, 446)], color=C_DATA, sw=1.6, marker="arr_data")
    s.wire([(586, 502), (612, 502)], color=C_DATA, sw=1.6, marker="arr_data")

    # id_ex_q -> Fwd A & Fwd B
    s.wire([(658, 270), (688, 270)], color=C_DATA, sw=1.8, marker="arr_data")
    s.wire([(658, 350), (688, 350)], color=C_DATA, sw=1.8, marker="arr_data")

    # Fwd A / B -> exu
    s.wire([(728, 285), (752, 285)], color=C_DATA, sw=1.9, marker="arr_data")
    s.wire([(728, 365), (752, 365)], color=C_DATA, sw=1.9, marker="arr_data")
    # Fwd B -> lsu store data
    s.dot(738, 365, C_DATA)
    s.wire([(738, 365), (738, 538), (752, 538)], color=C_DATA, sw=1.6, marker="arr_data")
    s.pill_label(738, 456, "st_d", color=C_DATA, size=8.0, h=13)

    # exu alu_out -> lsu EX addr & ex_mem_q
    s.wire([(946, 336), (968, 336)], color=C_DATA, sw=1.8)
    s.dot(968, 336, C_DATA)
    s.wire([(968, 336), (984, 336)], color=C_DATA, sw=2.0, marker="arr_data")
    s.wire([(968, 336), (968, 508), (962, 508)], color=C_DATA, sw=1.6, marker="arr_data")
    s.pill_label(968, 456, "addr", color=C_DATA, size=8.0, h=13)

    # ex_mem_q -> WB Mux (exu_result)
    s.wire([(1030, 336), (1100, 336)], color=C_DATA, sw=2.0, marker="arr_data")

    # ex_mem_q -> LSU MEM load meta
    s.wire([(1030, 530), (1048, 530)], color=C_MEM, sw=1.5, marker="arr_mem")

    # LSU <-> dmem
    s.wire([(912, 570), (912, 608)], color=C_MEM, sw=2.0, marker="arr_mem")
    s.pill_label(882, 589, "dmem_req", color=C_MEM, size=8.3, h=14)
    s.wire([(1108, 608), (1108, 570)], color=C_MEM, sw=2.0, marker="arr_mem")
    s.pill_label(1140, 589, "dmem_rsp", color=C_MEM, size=8.3, h=14)

    # LSU MEM -> WB Mux (load_data)
    s.wire([(1086, 492), (1086, 382), (1100, 382)], color=C_MEM, sw=1.8, marker="arr_mem")
    s.pill_label(1086, 424, "load_data", color=C_MEM, size=8.3, h=14)

    # WB Mux -> mem_wb_q -> wbu
    s.wire([(1142, 358), (1208, 358)], color=C_DATA, sw=2.0, marker="arr_data")
    s.wire([(1254, 358), (1282, 358)], color=C_DATA, sw=2.0, marker="arr_data")

    # ====================
    #  REDIRECT RAIL (TOP)
    # ====================
    # ex_redirect_vld: bru/exu up to pipeline_ctrl (dashed red)
    s.wire([(894, 236), (894, 132)], color=C_REDIR, sw=1.6, dash="5,3", marker="arr_redir")
    s.pill_label(894, 182, "ex_redirect_vld", color=C_REDIR, size=8.4, h=14)

    # ifu_redirect_vld: pipeline_ctrl down to ifu (dashed red)
    s.wire([(168, 132), (168, 260)], color=C_REDIR, sw=1.6, dash="5,3", marker="arr_redir")
    s.pill_label(168, 182, "ifu_redirect_vld", color=C_REDIR, size=8.4, h=14)

    # redirect_pc: exu top -> y=162 -> ifu top (solid red)
    s.wire([(816, 236), (816, 162), (242, 162), (242, 260)], color=C_REDIR, sw=1.9, marker="arr_redir")
    s.pill_label(530, 162, "redirect_pc (JAL / JALR / taken branch)", color=C_REDIR, size=9.0, h=16, border="#fecaca")

    # ====================
    #  CONTROL BUS (INDIGO)
    # ====================
    ctrl_drops = [
        (280, 260, "stall_if"),
        (345, 214, "stall/flush"),
        (635, 214, "stall/flush"),
        (708, 256, "fwd_a/b"),
        (1007, 214, "stall/flush"),
        (1231, 214, "flush_wb"),
    ]
    for cx, cy, lbl in ctrl_drops:
        s.wire([(cx, 132), (cx, cy)], color=C_CTRL, sw=1.3, dash="4,3", marker="arr_ctrl")
        s.pill_label(cx, 147 if cy > 180 else cy - 10, lbl, color=C_CTRL, size=7.9, h=13)

    # LSU stalls back to pipeline_ctrl along right outer lane
    s.wire([(1170, 520), (1186, 520), (1186, 132)], color=C_CTRL, sw=1.2, dash="3,3", marker="arr_ctrl")
    s.pill_label(1186, 184, "lsu_stalls", color=C_CTRL, size=8.0, h=13)

    # ========================
    #  FORWARDING & WB RAILS
    # ========================
    # Rail 1 (y=684): FWD_MEM from ex_mem_q/exu_result tap (x=1054) -> Fwd A & B
    s.dot(1054, 336, C_FWD)
    s.wire([(1054, 336), (1054, 456), (1192, 456), (1192, 684), (674, 684), (674, 290), (688, 290)], color=C_FWD, sw=1.8, marker="arr_fwd")
    s.dot(674, 370, C_FWD)
    s.wire([(674, 370), (688, 370)], color=C_FWD, sw=1.8, marker="arr_fwd")
    s.pill_label(850, 684, "FWD_MEM  (ex_mem_q.exu_result)", color=C_FWD, size=9.0, h=16, border="#bae6fd")

    # Rail 2 (y=716): FWD_WB from wbu.rf_wr_data -> Fwd A & B
    s.wire([(1336, 416), (1336, 716), (664, 716), (664, 304), (688, 304)], color=C_FWD, sw=1.8, dash="6,3", marker="arr_fwd")
    s.dot(664, 384, C_FWD)
    s.wire([(664, 384), (688, 384)], color=C_FWD, sw=1.8, dash="6,3", marker="arr_fwd")
    s.pill_label(1000, 716, "FWD_WB  (wbu.rf_wr_data)", color=C_FWD, size=9.0, h=16, border="#bae6fd")

    # Rail 3 (y=748): rf_wr (en, idx, data) from wbu -> regfile & WB->ID bypass
    s.wire([(1382, 416), (1382, 748), (462, 748), (462, 536)], color=C_WB, sw=1.9, marker="arr_wb")
    s.dot(544, 748, C_WB)
    s.wire([(544, 748), (544, 456), (552, 456)], color=C_WB, sw=1.6, marker="arr_wb")
    s.dot(544, 512, C_WB)
    s.wire([(544, 512), (552, 512)], color=C_WB, sw=1.6, marker="arr_wb")
    s.pill_label(880, 748, "rf_wr_en · rf_wr_idx · rf_wr_data  (writeback & WB→ID bypass)", color=C_WB, size=9.0, h=16, border="#ddd6fe")

    # Retire trace arrow off right of wbu
    s.wire([(1432, 355), (1476, 355)], color=C_WB, sw=1.6, dash="4,2", marker="arr_wb")
    s.pill_label(1456, 338, "retire_*", color=C_WB, size=8.3, h=13)

    # Legend bar (clean 2-line layout: color key + note)
    s.rect(24, 780, 1448, 62, fill="#f8fafc", stroke="#e2e8f0", sw=1.0, rx=8, layer="bg")
    items = [
        (C_DATA, None, "Datapath"),
        (C_MEM, None, "Memory bus / LSU (vld/rdy)"),
        (C_REDIR, None, "Redirect PC / vld"),
        (C_FWD, None, "EX Forwarding (MEM / WB)"),
        (C_WB, None, "Regfile Writeback & Bypass"),
        (C_CTRL, "4,3", "Control (stall / flush / sel)"),
    ]
    cx = 48
    ly = 801
    for col, dash, name in items:
        s.wire([(cx, ly), (cx + 28, ly)], color=col, sw=2.2, dash=dash)
        s.text(cx + 36, ly + 0.5, name, size=10.8, fill="#334155", anchor="start")
        cx += 44 + len(name) * 6.9 + 46

    s.text(
        748, 827,
        "Note: On stall_id_ex, core.sv captures active EX forwarding (ex_fwd_rs1/rs2) into id_ex_q so values are preserved when mem_wb_q drains.  ·  External memory ports match core/memory/memory_types_pkg.sv (mem_pkt_t).",
        size=10, fill="#64748b", anchor="middle",
    )

    return s.render()


def main() -> None:
    out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT_PATH
    svg = build_diagram()
    ET.fromstring(svg)  # Validate well-formed XML
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    print(f"Wrote {out_path} ({len(svg.splitlines())} lines, {len(svg)} bytes)")


if __name__ == "__main__":
    main()
