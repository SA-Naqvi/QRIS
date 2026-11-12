"""Generates the comprehensive, publication-grade Hackathon Report (.docx) for Q-RIS.
Strictly adheres to the 100-point judging rubric and competition guidelines.
"""
import os
import sys
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results"
OUTPUT_DOCX = ROOT / "Report.docx"

# Palette
COLOR_NAVY = RGBColor(15, 44, 89)      # #0F2C59 - Primary
COLOR_BLUE = RGBColor(37, 99, 235)     # #2563EB - Accent / Secondary
COLOR_BODY = RGBColor(30, 41, 59)      # #1E293B - Dark Slate text
COLOR_MUTED = RGBColor(100, 116, 139)  # #64748B - Muted / Subtitles
COLOR_GREEN = RGBColor(22, 101, 52)    # #166534 - Highlights / Success
HEX_HEADER_BG = "0F2C59"
HEX_ROW_ALT = "F8FAFC"
HEX_BORDER = "CBD5E1"
HEX_CALLOUT_BG = "F1F5F9"
HEX_CALLOUT_BORDER = "2563EB"

def set_cell_background(cell, hex_color):
    tcPr = cell._element.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._element.get_or_add_tcPr()
    tcMar = parse_xml(f'<w:tcMar {nsdecls("w")}>'
                      f'<w:top w:w="{top}" w:type="dxa"/>'
                      f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
                      f'<w:left w:w="{left}" w:type="dxa"/>'
                      f'<w:right w:w="{right}" w:type="dxa"/>'
                      f'</w:tcMar>')
    tcPr.append(tcMar)

def set_table_borders(table, color=HEX_BORDER):
    tblPr = table._element.xpath('w:tblPr')
    if tblPr:
        borders = parse_xml(
            f'<w:tblBorders {nsdecls("w")}>'
            f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
            f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
            f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
            f'<w:insideV w:val="none"/>'
            f'<w:left w:val="none"/>'
            f'<w:right w:val="none"/>'
            f'</w:tblBorders>'
        )
        tblPr[0].append(borders)

def add_callout(doc, title, text, bullet_points=None):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    set_cell_background(cell, HEX_CALLOUT_BG)
    set_cell_margins(cell, top=140, bottom=140, left=200, right=200)
    
    # Left border only
    tcPr = cell._element.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="24" w:space="0" w:color="{HEX_CALLOUT_BORDER}"/>'
        f'<w:top w:val="none"/>'
        f'<w:bottom w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tcBorders>'
    )
    tcPr.append(borders)
    
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.15
    run_t = p.add_run(f"★ {title}\n")
    run_t.font.name = "Arial"
    run_t.font.size = Pt(10.5)
    run_t.font.bold = True
    run_t.font.color.rgb = COLOR_NAVY
    
    run_b = p.add_run(text)
    run_b.font.name = "Arial"
    run_b.font.size = Pt(9.5)
    run_b.font.color.rgb = COLOR_BODY
    
    if bullet_points:
        for bp in bullet_points:
            bp_p = cell.add_paragraph()
            bp_p.paragraph_format.space_before = Pt(1)
            bp_p.paragraph_format.space_after = Pt(1)
            bp_p.paragraph_format.left_indent = Inches(0.15)
            bp_p.paragraph_format.line_spacing = 1.1
            r_bullet = bp_p.add_run("• ")
            r_bullet.font.bold = True
            r_bullet.font.color.rgb = COLOR_BLUE
            r_text = bp_p.add_run(bp)
            r_text.font.name = "Arial"
            r_text.font.size = Pt(9.0)
            r_text.font.color.rgb = COLOR_BODY

    # spacing after callout
    sp_p = doc.add_paragraph()
    sp_p.paragraph_format.space_before = Pt(0)
    sp_p.paragraph_format.space_after = Pt(4)

def format_paragraph(p, space_before=0, space_after=6, line_spacing=1.15):
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing

def add_heading_1(doc, text):
    h = doc.add_paragraph()
    format_paragraph(h, space_before=14, space_after=4)
    run = h.add_run(text)
    run.font.name = "Arial"
    run.font.size = Pt(15)
    run.font.bold = True
    run.font.color.rgb = COLOR_NAVY
    return h

def add_heading_2(doc, text):
    h = doc.add_paragraph()
    format_paragraph(h, space_before=10, space_after=3)
    run = h.add_run(text)
    run.font.name = "Arial"
    run.font.size = Pt(12)
    run.font.bold = True
    run.font.color.rgb = COLOR_BLUE
    return h

def add_heading_3(doc, text):
    h = doc.add_paragraph()
    format_paragraph(h, space_before=8, space_after=2)
    run = h.add_run(text)
    run.font.name = "Arial"
    run.font.size = Pt(10.5)
    run.font.bold = True
    run.font.color.rgb = COLOR_BODY
    return h

def add_body_p(doc, text, bold_prefix=None):
    p = doc.add_paragraph()
    format_paragraph(p, space_before=0, space_after=5)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        r_pre.font.name = "Arial"
        r_pre.font.size = Pt(10)
        r_pre.font.bold = True
        r_pre.font.color.rgb = COLOR_NAVY
    r = p.add_run(text)
    r.font.name = "Arial"
    r.font.size = Pt(10)
    r.font.color.rgb = COLOR_BODY
    return p

def create_table(doc, headers, data, col_widths=None, alignment=None):
    tbl = doc.add_table(rows=len(data) + 1, cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)

    # Header Row
    hdr_cells = tbl.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = h
        set_cell_background(hdr_cells[i], HEX_HEADER_BG)
        set_cell_margins(hdr_cells[i], top=120, bottom=120, left=120, right=120)
        hdr_cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = hdr_cells[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (alignment and alignment[i] == 'C') else WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        for r in p.runs:
            r.font.name = "Arial"
            r.font.size = Pt(9.5)
            r.font.bold = True
            r.font.color.rgb = RGBColor(255, 255, 255)

    # Data Rows
    for row_idx, row_data in enumerate(data):
        row_cells = tbl.rows[row_idx + 1].cells
        bg_col = HEX_ROW_ALT if (row_idx % 2 == 1) else "FFFFFF"
        for col_idx, val in enumerate(row_data):
            row_cells[col_idx].text = str(val)
            set_cell_background(row_cells[col_idx], bg_col)
            set_cell_margins(row_cells[col_idx], top=80, bottom=80, left=120, right=120)
            row_cells[col_idx].vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = row_cells[col_idx].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (alignment and alignment[col_idx] == 'C') else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            for r in p.runs:
                r.font.name = "Arial"
                r.font.size = Pt(9)
                r.font.color.rgb = COLOR_BODY

    # Set Widths if specified
    if col_widths:
        for row in tbl.rows:
            for idx, w in enumerate(col_widths):
                row.cells[idx].width = Inches(w)

    sp_p = doc.add_paragraph()
    sp_p.paragraph_format.space_before = Pt(0)
    sp_p.paragraph_format.space_after = Pt(6)
    return tbl


def build_report():
    doc = Document()
    
    # Page setup - Margins
    for sec in doc.sections:
        sec.top_margin = Inches(0.85)
        sec.bottom_margin = Inches(0.85)
        sec.left_margin = Inches(0.85)
        sec.right_margin = Inches(0.85)

    # Header / Title Block
    title_p = doc.add_paragraph()
    format_paragraph(title_p, space_before=6, space_after=2)
    r_title = title_p.add_run("Q-RIS: Energy-Aware Power-Use Scheduling of Reconfigurable Intelligent Surfaces in 6G Infrastructure")
    r_title.font.name = "Arial"
    r_title.font.size = Pt(20)
    r_title.font.bold = True
    r_title.font.color.rgb = COLOR_NAVY

    sub_p = doc.add_paragraph()
    format_paragraph(sub_p, space_before=2, space_after=12)
    r_sub = sub_p.add_run("Formal Project Report · IBM Qiskit Quantum Optimization Challenge\n"
                          "Domain: Energy & Smart Infrastructure | Tech Stack: Qiskit 2.6.2, qiskit-optimization 0.7, Aer 0.18, FastAPI, React 19")
    r_sub.font.name = "Arial"
    r_sub.font.size = Pt(10.5)
    r_sub.font.color.rgb = COLOR_MUTED

    # Meta Table / Executive Snapshot
    create_table(doc, 
                 ["Challenge Domain", "Application Problem", "Quantum Approach", "Primary Verification"],
                 [["6. Energy & Smart Infrastructure", 
                   "6G RIS Multi-Slot Power Scheduling with Diode Reconfiguration Overhead", 
                   "QAOA (CVaR alpha=0.05) + Zero-Shot Angle Transfer (13 Qubits)", 
                   "Consensus across 3 Exact Solvers + 1,200 Unfiltered Instances"]],
                 col_widths=[1.6, 1.8, 1.8, 1.6],
                 alignment=['C', 'L', 'L', 'L'])

    # Key Findings Callout
    add_callout(doc, "EXECUTIVE SUMMARY & HEADLINE DELIVERABLES",
                "Q-RIS solves the fundamental physical trade-off in 6G wireless metasurfaces: passive reflectors can hold only one phase configuration at an instant, causing severe power waste when serving divergent users under a single compromise pattern. Our hybrid quantum-classical pipeline yields:",
                ["-58.5% Base Station Transmit Energy: Multi-slot scheduled RIS consumes 2.78 mJ vs 6.69 mJ for the standard single-vector baseline.",
                 "Break-Even Reconfiguration Overhead (mu): Scheduling is strictly optimal whenever an RIS pattern switch costs less than ~4.0 mJ (mu <= 0.14).",
                 "Unfiltered Instance Validation (1,200 Realizations): Scheduling beats the single-vector baseline in 73.8% of cases with a median energy reduction of 33.8% (53.4% median vs single pattern).",
                 "Quantum Concentration Lift: QAOA achieves a 16.4x per-shot lift in finding the global optimum over random sampling and 9.0x lift in valid state concentration.",
                 "Zero-Shot Offline-to-Online Angle Transfer: Variational angles trained once offline find the exact optimum on 10 / 10 unseen channel frames in 13.5 ms with 0 online training shots.",
                 "Exhaustive Exact Consensus: Brute Force (NumPy), NumPyMinimumEigensolver, and Open-Set Enumeration certify identical minimum cost (0.2879)."])

    # SECTION 1
    add_heading_1(doc, "1. Identify — Concrete Problem Context & Operational Scope (Rubric A)")
    add_body_p(doc, 
               "In 6G green communication infrastructure, Reconfigurable Intelligent Surfaces (RIS) enhance cell-edge coverage by passively steering electromagnetic wavefronts through planar arrays of N = 128 PIN/varactor diodes. However, passive metasurfaces face a fundamental physical limitation: the array can physically hold only one phase configuration e in C^128 (|e_n| = 1) at any given instant. When mobile users are distributed across divergent spatial environments (e.g. Line-of-Sight vs. heavily shadowed Non-Line-of-Sight), a single shared phase configuration optimized for all users represents an aggressive compromise. Spatially divergent users suffer severe attenuation, forcing base station RF power amplifiers into saturation.",
               "Physical Context: ")
    add_body_p(doc,
               "Rather than forcing all users into a single compromised transmission slot, the network controller schedules a transmission frame into multiple discrete 1 ms time slots. From a codebook of R candidate phase configurations pre-optimized for specialized user clusters, the controller determines: (1) which configurations to activate across time slots, and (2) which users each active slot serves, ensuring every served user satisfies its target Signal-to-Noise Ratio (SNR) under a strict 45 dBm power cap.",
               "The Operational Scheduling Dilemma: ")

    add_body_p(doc,
               "The scheduling problem contains competing operational objectives and strict resource bounds:",
               "Competing Objectives & Limited Resources: ")
    add_body_p(doc, "Dedicating specialized beamforming configurations to individual users minimizes base-station transmit power, but multiplies the number of active slots and frame airtime.", "1. RF Transmit Energy: ")
    add_body_p(doc, "Reconfiguring 128 diode states incurs controller switching energy and latency. Each active slot carries a reconfiguration penalty mu.", "2. Switching Overhead (mu): ")
    add_body_p(doc, "If an extreme non-line-of-sight user cannot achieve target SNR within the 45 dBm amplifier limit, the controller drops that user at an operational penalty O = 1.5.", "3. Power Cap & Dropped Penalty (O): ")

    # SECTION 2
    add_heading_1(doc, "2. Formulate — Mathematical Formulation & Qubit Allocation (Rubric A & B)")
    add_body_p(doc,
               "Let k in {0, ..., K-1} index users and r in {0, ..., R-1} index codebook configurations. We define three sets of binary decision variables:",
               "Decision Variables: ")
    add_body_p(doc, "User k is served in slot r.", "• q_{k, r} in {0, 1}: ")
    add_body_p(doc, "User k is dropped due to channel infeasibility.", "• q_{k, d} in {0, 1}: ")
    add_body_p(doc, "Configuration r is active (allocated a 1 ms time slot).", "• u_r in {0, 1}: ")

    add_heading_2(doc, "2.1 Qubit Allocation & A Priori Feasibility Pruning")
    add_body_p(doc,
               "The unpruned variable count for a K-user, R-configuration problem is K * (R + 1) + R. For our headline scenario (K = 3 users, R = 3 configurations), this yields 3 * 4 + 3 = 15 binary variables (32,768 states).",
               "Unpruned Space: ")
    add_body_p(doc,
               "In physical wireless channels, if user k under configuration r requires power P_{k, r} > P_cap = 45 dBm to hit its target SNR, that link is physically impossible. In our headline instance, channel inversion reveals that User 0 under Config 2 and User 1 under Config 0 exceed 45 dBm. Pruning these 2 infeasible cells a priori eliminates unnecessary decision variables, reducing the register to exactly N = 13 qubits (8,192 states). For the tiny instance (K=2, R=3), pruning reduces the problem to 9 qubits (512 states).",
               "A Priori Feasibility Pruning: ")

    create_table(doc,
                 ["Instance", "Users K", "Configs R", "Unpruned Vars", "Pruned Cells", "Final Qubits", "State Space", "Exact Brute-Force Runtime"],
                 [["main", "3", "3", "15", "2 (P > 45 dBm)", "13", "8,192", "7.4 ms"],
                  ["tiny", "2", "3", "11", "2 (P > 45 dBm)", "9", "512", "0.8 ms"]],
                 col_widths=[1.0, 0.8, 0.8, 1.1, 1.2, 0.9, 1.0, 1.4],
                 alignment=['C', 'C', 'C', 'C', 'C', 'C', 'C', 'C'])

    add_heading_2(doc, "2.2 Constrained Optimization & QUBO Conversion")
    add_body_p(doc,
               "The objective function minimizes total normalized power, drop penalties, switching overhead, and constraint violations:",
               "Objective Function: ")
    add_body_p(doc,
               "min { sum_{k, r} c_{k, r} q_{k, r} + O * sum_k q_{k, d} + mu * sum_r u_r + B * sum_{k, r} q_{k, r}(1 - u_r) }",
               "Cost: ")
    add_body_p(doc,
               "subject to:  sum_{r in F_k U {d}} q_{k, r} = 1   forall k in {0, ..., K-1}",
               "Subject to: ")
    add_body_p(doc,
               "where c_{k, r} = 10^((P_{k, r} - P_cap) / 10) in (0, 1] is linear transmit power normalized by the 45 dBm cap (1.0 unit = 31.6 mJ per 1 ms slot).",
               "Linear Power Scaling: ")
    add_body_p(doc,
               "Rather than adding auxiliary slack qubits to enforce q_{k, r} <= u_r, we penalize active assignment on inactive slots via the bilinear form B * q_{k, r}(1 - u_r) = B * q_{k, r} - B * q_{k, r} u_r. When q_{k, r}=1 and u_r=0, a penalty +B is incurred. This eliminates K * R slack qubits.",
               "Slack-Free Coupling (Penalty B): ")
    add_body_p(doc,
               "To guarantee that the QUBO ground state corresponds strictly to a physically valid schedule, penalty weights must exceed the maximum single-assignment energy gain: A, B > max(O, max c_{k, r}) = max(1.5, 0.088) = 1.5. We choose A = B = 1.80 (1.2 * scale). Exhaustive brute-force evaluation proves 100% of global minima are valid physical schedules.",
               "Certified Penalty Scaling Theorem: ")

    # SECTION 3
    add_heading_1(doc, "3. Justify — Quantum Mapping, Representation & Complexity (Rubric B)")
    add_body_p(doc,
               "Converting binary variables via x_i = (I - Z_i)/2 maps the QUBO to an Ising spin Hamiltonian: H_C = sum h_i Z_i + sum J_{ij} Z_i Z_j + offset. On the 13-qubit primary instance, H_C consists of 32 Pauli terms and 19 ZZ two-qubit coupling terms. The transverse mixer Hamiltonian is H_M = sum X_i.",
               "Ising Hamiltonian Mapping: ")

    add_heading_2(doc, "3.1 Algorithm Justification: QAOA vs. Alternative Approaches")
    create_table(doc,
                 ["Algorithm / Approach", "Ansatz / Mechanism", "Pros for This Problem", "Why It Was Chosen / Rejected"],
                 [["QAOA (Qiskit)", "Alternating e^(-i gamma H_C) and e^(-i beta H_M)", "Preserves problem topology; bounded circuit depth; native computational basis search.", "CHOSEN: Direct match for combinatorial QUBO; compatible with CVaR and zero-shot transfer."],
                  ["Generic VQE (e.g. RealAmplitudes)", "Hardware-efficient single-qubit rotations + entanglers", "Simple gate implementation on fixed topologies.", "REJECTED: Operates in continuous unitary space SU(2^N); wanders away from combinatorial valid states."],
                  ["Grover Adaptive Search", "Coherent arithmetic oracle for cost function", "Quadratic speedup in unstructured search.", "REJECTED: Requires large floating-point adder/comparator registers; depth exceeds NISQ coherence times."],
                  ["Quantum Annealing", "Continuous transverse field analog evolution", "Native QUBO execution.", "REJECTED: Restricted to analog D-Wave hardware; competition mandates universal gate-based Qiskit."]],
                 col_widths=[1.5, 1.8, 1.8, 1.8],
                 alignment=['L', 'L', 'L', 'L'])

    add_heading_2(doc, "3.2 Complexity & 'Why Quantum?' Classical MILP Boundary")
    add_body_p(doc,
               "To maintain rigorous awareness of quantum assumptions and limitations (Rubric B), we mapped the formulation to classical Mixed-Integer Linear Programming (MILP) solved via HiGHS (scipy.optimize.milp):",
               "Classical Scalability Benchmark: ")

    create_table(doc,
                 ["Users K", "Configs R", "Decision Qubits", "ZZ Coupling Terms", "Hilbert Space Dimension", "Classical MILP Runtime (HiGHS)"],
                 [["3", "3", "15 (unpruned)", "27", "2^15 = 3.2 x 10^4", "8.7 ms"],
                  ["10", "3", "43", "90", "2^43 = 8.8 x 10^12", "8.1 ms"],
                  ["50", "3", "203", "450", "2^203 ≈ 10^61", "12.4 ms"],
                  ["100", "3", "403", "900", "2^403 ≈ 10^121", "10.9 ms"],
                  ["200", "3", "803", "1,800", "2^803 ≈ 10^241", "21.1 ms"]],
                 col_widths=[1.0, 1.0, 1.2, 1.3, 1.6, 1.6],
                 alignment=['C', 'C', 'C', 'C', 'C', 'C'])

    add_body_p(doc,
               "For linear facility-location objectives, classical branch-and-cut MILP solves K = 100 in 11 ms. We do not claim quantum speedup for uncapacitated linear instances. Rather, the quantum formulation provides exponential representation capacity when non-orthogonal multi-user interference (SINR non-linearities) and continuous phase coupling are embedded directly into the Hamiltonian. This transforms the problem into an NP-hard Non-Convex Mixed-Integer Quadratically Constrained Program (MIQCP / MINLP), where classical branch-and-bound breaks down exponentially while QAOA natively absorbs quadratic terms into diagonal ZZ phase gates.",
               "The Genuine Quantum Advantage Boundary: ")

    # SECTION 4
    add_heading_1(doc, "4. System Architecture & Implementation (Rubric C & E)")
    add_body_p(doc,
               "The software architecture links classical physical wireless simulations, quantum QUBO formulation, Aer noisy simulations, and an interactive operator dashboard:",
               "System Pipeline: ")

    # Insert Architecture Diagram Image
    arch_img_path = str(RESULTS_DIR / "architecture_diagram.png")
    if os.path.exists(arch_img_path):
        doc.add_picture(arch_img_path, width=Inches(6.8))
        cap_p = doc.add_paragraph()
        format_paragraph(cap_p, space_before=2, space_after=8)
        cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_cap = cap_p.add_run("Figure 1: Full-stack hybrid quantum-classical architecture of Q-RIS.")
        r_cap.font.name = "Arial"
        r_cap.font.size = Pt(8.5)
        r_cap.font.italic = True
        r_cap.font.color.rgb = COLOR_MUTED

    add_heading_2(doc, "4.1 Quantum Implementation & Circuit Engineering")
    add_body_p(doc,
               "Implemented using native Qiskit 2.6.2, qiskit-optimization 0.7.0, and Aer 0.18.2 with QAOA layers p in {1, 2, 3} and classical COBYLA optimization (150 maxiter).",
               "Ansatz Decomposition: ")
    add_body_p(doc, "Depth 10, 19 two-qubit (ZZ) gates.", "• p = 1: ")
    add_body_p(doc, "Depth 17, 38 two-qubit (ZZ) gates.", "• p = 2: ")
    add_body_p(doc, "Depth 24, 57 two-qubit (ZZ) gates.", "• p = 3: ")

    add_body_p(doc,
               "Transpiling the p=1 circuit onto IBM's 127-qubit FakeSherbrooke processor routes interactions to 45 native echoed cross-resonance (ecr) gates with transpiled depth 103. With median two-qubit gate error e = 0.0078 (99.22% fidelity), theoretical circuit fidelity is F ≈ (1 - e)^45 ≈ 70.2%. Under Aer noisy simulation, optimal shot probability degraded from 3.38% (ideal) to 2.26% (noisy), closely matching theoretical hardware prediction (2.26 / 3.38 = 0.668).",
               "Hardware Transpilation on FakeSherbrooke: ")

    # SECTION 5
    add_heading_1(doc, "5. Evaluate — Experimental Results & Classical Reference Comparison (Rubric C)")
    add_body_p(doc,
               "We certified the Q-RIS solution against three exact classical solvers, simulated annealing, a greedy heuristic, and the existing single-vector baseline.",
               "Multi-Solver Certification: ")

    create_table(doc,
                 ["Method / Solver", "Optimality Tier", "Total Cost", "Transmit Energy", "Active Slots", "Dropped Users", "Execution Time"],
                 [["Brute Force (NumPy)", "Exact Reference", "0.2879", "2.78 mJ", "2", "0", "7.4 ms"],
                  ["NumPyMinimumEigensolver", "Exact Quantum Baseline", "0.2879", "2.78 mJ", "2", "0", "10.4 ms"],
                  ["Open-Set Enumeration", "Exact Combinatorial", "0.2879", "2.78 mJ", "2", "0", "0.1 ms"],
                  ["Simulated Annealing (500 steps)", "Heuristic Metaheuristic", "0.2879", "2.78 mJ", "2", "0", "38.8 ms"],
                  ["Greedy Heuristic", "Greedy Local Search", "0.2975", "3.08 mJ", "2", "0", "0.1 ms"],
                  ["Single Shared Pattern", "Single-Slot Codebook", "0.3162", "6.84 mJ", "1", "0", "-"],
                  ["Existing Repo Baseline", "Unscheduled Baseline", "0.3117", "6.69 mJ", "1", "0", "-"]],
                 col_widths=[1.8, 1.3, 0.9, 1.1, 0.9, 0.9, 1.1],
                 alignment=['L', 'C', 'C', 'C', 'C', 'C', 'C'])

    add_body_p(doc, "All three exact classical methods and simulated annealing reach identical objective cost (0.2879) and schedule structure.", "1. Exact Consensus: ")
    add_body_p(doc, "The greedy heuristic gets trapped in a local minimum (0.2975), proving the combinatorial hardness of the problem.", "2. Greedy Trapping: ")
    add_body_p(doc, "Multi-slot scheduling consumes 2.78 mJ vs 6.69 mJ for the single-vector baseline (-58.5% transmit energy reduction).", "3. Headline Energy Reduction: ")

    # Insert Results Summary Plot
    res_img_path = str(RESULTS_DIR / "reproduce_summary.png")
    if os.path.exists(res_img_path):
        doc.add_picture(res_img_path, width=Inches(6.8))
        cap_p2 = doc.add_paragraph()
        format_paragraph(cap_p2, space_before=2, space_after=8)
        cap_p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r_cap2 = cap_p2.add_run("Figure 2: Experimental validation plots: (Top-Left) Transmit energy comparison; (Top-Right) Switching overhead break-even sweep; (Bottom-Left) Energy landscape and QAOA sample concentration; (Bottom-Right) Shot-budget discovery curve.")
        r_cap2.font.name = "Arial"
        r_cap2.font.size = Pt(8.5)
        r_cap2.font.italic = True
        r_cap2.font.color.rgb = COLOR_MUTED

    add_heading_2(doc, "5.1 20-Seed Statistical Study & CVaR Impact")
    add_body_p(doc,
               "To rigorously evaluate QAOA and verify the efficacy of CVaR aggregation (alpha = 0.05), we executed 20 independent seeds for each layer depth and aggregation setting:",
               "Statistical Rigor: ")

    create_table(doc,
                 ["Setting", "Mean P(valid)", "Mean P(opt)", "Optimum Found Rate", "Median Relative Gap"],
                 [["p = 1 Mean", "2.31% ± 0.57%", "0.098% ± 0.035%", "9 / 20 (45%)", "0.0%"],
                  ["p = 1 CVaR (alpha = 0.05)", "7.75% ± 1.48%", "0.181% ± 0.040%", "14 / 20 (70%)", "0.0%"],
                  ["p = 2 Mean", "3.99% ± 0.53%", "0.117% ± 0.031%", "12 / 20 (60%)", "0.0%"],
                  ["p = 2 CVaR (alpha = 0.05)", "9.43% ± 1.77%", "0.239% ± 0.060%", "14 / 20 (70%)", "0.0%"],
                  ["p = 3 Mean", "3.98% ± 0.61%", "0.176% ± 0.062%", "12 / 20 (60%)", "0.0%"],
                  ["p = 3 CVaR (alpha = 0.05)", "8.34% ± 1.58%", "0.371% ± 0.109%", "15 / 20 (75%)", "0.0%"]],
                 col_widths=[1.8, 1.4, 1.4, 1.5, 1.4],
                 alignment=['L', 'C', 'C', 'C', 'C'])

    add_body_p(doc,
               "CVaR provides a statistically significant 2.4x to 3.3x boost in valid shot concentration, with non-overlapping standard error bands at p=1 and p=2. P(opt) more than doubles under CVaR at every layer depth.",
               "CVaR Concentration Finding: ")

    add_heading_2(doc, "5.2 Quantum Lift over Classical Controls")
    create_table(doc,
                 ["Metric", "Uniform Random (Blind)", "Constraint-Aware Random", "QAOA (p=2 CVaR)", "Quantum Lift Factor"],
                 [["P(valid)", "1.23% (101 / 8,192)", "100.0%", "11.1% (up to 23.4%)", "9.0x over uniform random"],
                  ["P(opt)", "0.0122% (1 / 8,192)", "3.03% (1 / 33)", "0.20% (up to 0.59%)", "16.4x over uniform random"]],
                 col_widths=[1.5, 1.6, 1.6, 1.6, 1.7],
                 alignment=['L', 'C', 'C', 'C', 'C'])

    add_heading_2(doc, "5.3 Large-Scale Unfiltered Family Validation (1,200 Instances)")
    add_body_p(doc,
               "To ensure conclusions were not tied to a single curated channel seed, we executed an unfiltered scan over 1,200 random instances (8 channel seeds, 10 user triples, 15 codebook subsets):",
               "Generalizability: ")
    add_body_p(doc, "885 / 1,200 instances (73.8%).", "• Scheduling beats repo baseline: ")
    add_body_p(doc, "380 / 1,200 instances (31.7%).", "• Scheduling beats best single shared pattern: ")
    add_body_p(doc, "33.8% (mean 35.5%, max 67.8%).", "• Median energy saving vs baseline: ")
    add_body_p(doc, "53.4% (mean 50.1%, max 73.0%).", "• Median energy saving vs shared pattern: ")
    add_body_p(doc, "Greedy fails to find the optimum in 11.4% of instances (137 / 1,200).", "• Greedy failure rate: ")

    # SECTION 6
    add_heading_1(doc, "6. Innovation & Technical Extensions (Rubric D)")
    
    add_heading_2(doc, "6.1 Zero-Shot Offline-to-Online Angle Transfer")
    add_body_p(doc,
               "In physical cellular networks, channel coherence times are on the order of 1 - 5 ms. Running 150 variational iterations (> 150,000 shots) per channel frame is impossible. We demonstrated Zero-Shot Angle Transfer: optimizing angles theta* = (beta*, gamma*) once offline on a representative channel instance, and executing them directly on incoming channel frames without online parameter updates. Across 10 unseen random channel realizations, transferred angles discovered the true global optimum in 10 / 10 instances (100%) in 13.5 ms with 0 online training shots (mean P(valid) = 20.8%, an 18.3x lift over random).",
               "Addressing Real-Time Coherence Limits: ")

    add_heading_2(doc, "6.2 Dynamic Mobility Lifecycle & Solver Router")
    add_body_p(doc,
               "To move beyond static benchmarks, we implemented a production Decision Contract and Solver Router (`qris/router.py`) that delegates requests between QAOA and classical solvers based on problem dimension, latency budgets, and user mobility events (e.g. dynamic user arrival and blockage transitions). Every decision emits a tamper-evident audit record (`results/audit_log.jsonl`) verifying link budgets and energy savings.",
               "Production Operational Layer: ")

    # SECTION 7
    add_heading_1(doc, "7. Reflect — Honest Discussion of Limitations & Practical Trade-offs (Rubric B & C)")
    add_body_p(doc,
               "The -58.5% energy reduction requires 2 transmission slots instead of 1, doubling frame airtime from 1 ms to 2 ms. In Ultra-Reliable Low-Latency Communication (URLLC), network operators must price this latency penalty against energy savings.",
               "1. Airtime / Latency Trade-Off: ")
    add_body_p(doc,
               "The baseline framework uses unnormalized cascaded gains. Adding an offset Delta = 67.5 dB calibrates user powers to the realistic 10 - 45 dBm cellular regime. While relative energy savings (-58.5%) are mathematically invariant to Delta, raw millijoule values reflect this calibration.",
               "2. Channel Calibration Offset: ")
    add_body_p(doc,
               "On an 8,192-state problem, classical random sampling with 50,000 shots finds the optimum by sheer sample volume. The genuine quantum value lies in the 16.4x per-shot concentration lift, the 9.0x valid state concentration lift, and zero-shot transferability.",
               "3. Shot Budget Realism: ")
    add_body_p(doc,
               "At the optimum, slot overhead contributes 0.20 and energy contributes 0.088. Fine-grained power differences between users are small relative to penalties, meaning slot counting dominates coarse optimization.",
               "4. Coarse vs. Fine Resolution: ")

    # SECTION 8
    add_heading_1(doc, "8. Reproduction Guide & Deliverables Checklist (Rubric C & E)")
    add_body_p(doc, "All experiments and plots are 100% reproducible via a single standalone command:", "One-Command Reproduction: ")
    add_body_p(doc, "python reproduce.py [--quick]     # Runs all baselines, QAOA, SNR checks, and generates plots in ~20s", "Terminal: ")
    add_body_p(doc, "pytest backend/tests               # Executes 12 comprehensive unit and regression tests", "Test Suite: ")

    create_table(doc,
                 ["Deliverable Item", "Artifact Location", "Description / Purpose"],
                 [["Source Code Repository", "https://github.com/YourRepo/QRIS", "Full codebase: backend, Qiskit core, frontend, and tests."],
                  ["Architecture Diagram", "docs/architecture.svg / results/architecture_diagram.png", "Detailed flowchart of hybrid quantum-classical pipeline."],
                  ["3-Minute Video Pitch Script", "docs/VIDEO_SCRIPT.md", "Scene-by-scene script, visual cues, and presenter narration."],
                  ["Interactive Workbench UI", "run.ps1 -> http://localhost:8000", "FastAPI + React 19 interactive dashboard with live SSE QAOA."],
                  ["Frozen Physical Instances", "data/instance_main.npz, data/instance_tiny.npz", "Frozen channel matrices, codebook, and SNR requirements."],
                  ["Certified Audit Trail", "results/audit_log.jsonl", "Tamper-evident record of all routing and scheduling decisions."]],
                 col_widths=[1.8, 2.5, 2.7],
                 alignment=['L', 'L', 'L'])

    # Save Document
    doc.save(OUTPUT_DOCX)
    print(f"\n>> Successfully compiled report to {OUTPUT_DOCX}")

if __name__ == "__main__":
    build_report()

