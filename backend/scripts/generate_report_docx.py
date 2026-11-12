"""Script to generate the architecture diagram PNG and compile the full Q-RIS Hackathon Report (.docx)."""
import os
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = ROOT / "docs"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(exist_ok=True)

def generate_architecture_png():
    arch_png_path = RESULTS_DIR / "architecture_diagram.png"
    fig, ax = plt.subplots(figsize=(13, 7.5), facecolor="#ffffff")
    ax.set_facecolor("#ffffff")
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 8.5)
    ax.axis("off")

    # Title Banner
    ax.text(6.5, 8.0, "Q-RIS System Architecture & Execution Pipeline", 
            ha="center", va="center", fontsize=16, fontweight="bold", color="#0f2c59")
    ax.text(6.5, 7.6, "Hybrid Quantum-Classical Power-Use Scheduling for 6G Metasurfaces (Domain: Energy & Smart Infrastructure)", 
            ha="center", va="center", fontsize=10, color="#475569")

    # Section 1: Physical Metasurface & Channel Modeling
    box1 = patches.FancyBboxPatch((0.5, 1.2), 3.4, 5.8, boxstyle="round,pad=0.2", 
                                  facecolor="#f0f4f8", edgecolor="#0f2c59", linewidth=1.5)
    ax.add_patch(box1)
    ax.text(2.2, 6.7, "1. Channel & Codebook Physics", ha="center", va="center", fontsize=12, fontweight="bold", color="#0f2c59")
    
    sub1_1 = patches.FancyBboxPatch((0.8, 5.0), 2.8, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#cbd5e1", linewidth=1)
    ax.add_patch(sub1_1)
    ax.text(2.2, 5.8, "Base Station & 128-RIS", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(2.2, 5.3, "N=128 PIN/varactor diodes\nDirect (h_d) + Cascaded (h_r)", ha="center", va="center", fontsize=8.5, color="#475569")

    sub1_2 = patches.FancyBboxPatch((0.8, 3.4), 2.8, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#cbd5e1", linewidth=1)
    ax.add_patch(sub1_2)
    ax.text(2.2, 4.2, "Manifold Phase Optimizer", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(2.2, 3.7, "Adam ascent on unit circle\nPre-computes R=3 Codebook", ha="center", va="center", fontsize=8.5, color="#475569")

    sub1_3 = patches.FancyBboxPatch((0.8, 1.8), 2.8, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#cbd5e1", linewidth=1)
    ax.add_patch(sub1_3)
    ax.text(2.2, 2.6, "Power Matrix P[k, r]", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(2.2, 2.1, "Exact target SNR inversion\nCalibrated offset Δ = 67.5 dB", ha="center", va="center", fontsize=8.5, color="#475569")

    # Arrow 1 -> 2
    ax.annotate("", xy=(4.3, 4.1), xytext=(3.9, 4.1),
                arrowprops=dict(arrowstyle="->", color="#0f2c59", lw=2.5))
    ax.text(4.1, 4.4, "P[k,r] & feas", ha="center", va="bottom", fontsize=8, color="#0f2c59", fontweight="bold")

    # Section 2: Mathematical QUBO & Feasibility Pruning
    box2 = patches.FancyBboxPatch((4.5, 1.2), 3.8, 5.8, boxstyle="round,pad=0.2", 
                                  facecolor="#eff6ff", edgecolor="#2563eb", linewidth=1.5)
    ax.add_patch(box2)
    ax.text(6.4, 6.7, "2. Formulation & QUBO Engine", ha="center", va="center", fontsize=12, fontweight="bold", color="#1d4ed8")

    sub2_1 = patches.FancyBboxPatch((4.8, 5.0), 3.2, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#bfdbfe", linewidth=1)
    ax.add_patch(sub2_1)
    ax.text(6.4, 5.8, "A Priori Feasibility Pruning", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(6.4, 5.3, "Prune P[k,r] > 45 dBm cap\n15 vars -> 13 Qubits (8,192 states)", ha="center", va="center", fontsize=8.5, color="#475569")

    sub2_2 = patches.FancyBboxPatch((4.8, 3.4), 3.2, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#bfdbfe", linewidth=1)
    ax.add_patch(sub2_2)
    ax.text(6.4, 4.2, "Certified Penalty Scaling", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(6.4, 3.7, "A, B > max(O, max c) = 1.80\nGuarantees 100% valid min", ha="center", va="center", fontsize=8.5, color="#475569")

    sub2_3 = patches.FancyBboxPatch((4.8, 1.8), 3.2, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#bfdbfe", linewidth=1)
    ax.add_patch(sub2_3)
    ax.text(6.4, 2.6, "Ising Spin Hamiltonian", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(6.4, 2.1, "13 qubits, 32 Pauli terms\n19 ZZ two-qubit couplings", ha="center", va="center", fontsize=8.5, color="#475569")

    # Arrow 2 -> 3
    ax.annotate("", xy=(8.7, 4.1), xytext=(8.3, 4.1),
                arrowprops=dict(arrowstyle="->", color="#2563eb", lw=2.5))
    ax.text(8.5, 4.4, "H_C & H_M", ha="center", va="bottom", fontsize=8, color="#2563eb", fontweight="bold")

    # Section 3: Quantum Solver & Exact Verification
    box3 = patches.FancyBboxPatch((8.9, 1.2), 3.6, 5.8, boxstyle="round,pad=0.2", 
                                  facecolor="#f0fdf4", edgecolor="#16a34a", linewidth=1.5)
    ax.add_patch(box3)
    ax.text(10.7, 6.7, "3. Quantum & Exact Evaluation", ha="center", va="center", fontsize=12, fontweight="bold", color="#15803d")

    sub3_1 = patches.FancyBboxPatch((9.2, 5.0), 3.0, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#bbf7d0", linewidth=1)
    ax.add_patch(sub3_1)
    ax.text(10.7, 5.8, "Qiskit QAOA + CVaR", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(10.7, 5.3, "p=2 layers, COBYLA opt\nCVaR alpha=0.05 (top 5% shots)", ha="center", va="center", fontsize=8.5, color="#475569")

    sub3_2 = patches.FancyBboxPatch((9.2, 3.4), 3.0, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#bbf7d0", linewidth=1)
    ax.add_patch(sub3_2)
    ax.text(10.7, 4.2, "Zero-Shot Angle Transfer", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(10.7, 3.7, "10/10 unseen frames solved\n13.5 ms online (0 train shots)", ha="center", va="center", fontsize=8.5, color="#475569")

    sub3_3 = patches.FancyBboxPatch((9.2, 1.8), 3.0, 1.2, boxstyle="round,pad=0.1", facecolor="#ffffff", edgecolor="#bbf7d0", linewidth=1)
    ax.add_patch(sub3_3)
    ax.text(10.7, 2.6, "Tri-Solver Certification", ha="center", va="center", fontsize=10, fontweight="bold", color="#1e293b")
    ax.text(10.7, 2.1, "Brute Force = Eigensolver = Enum\n-58.5% Energy Savings Certified", ha="center", va="center", fontsize=8.5, color="#475569")

    # Bottom summary box: Production Layer
    box_bot = patches.FancyBboxPatch((0.5, 0.2), 12.0, 0.75, boxstyle="round,pad=0.1", 
                                     facecolor="#f8fafc", edgecolor="#64748b", linewidth=1)
    ax.add_patch(box_bot)
    ax.text(6.5, 0.57, "Production Layer: FastAPI REST/SSE + Interactive React 19 / Vite UI + Dynamic Solver Router (QAOA / Classical)", 
            ha="center", va="center", fontsize=9, fontweight="bold", color="#334155")

    plt.tight_layout()
    plt.savefig(arch_png_path, dpi=300)
    plt.close()
    print(f"Architecture diagram saved to {arch_png_path}")

if __name__ == "__main__":
    generate_architecture_png()

