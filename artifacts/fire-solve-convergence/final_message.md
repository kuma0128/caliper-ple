I have delivered the signed disposition for the Ocotillo desert-fire case (CFDME-2025-041).

**Deliverable:**
- `/filesystem/CFDME-2025-041_transient_solve_disposition_revA.docx` (Word technical note on firm letterhead with reviewer/stamp block and required SI units).

**Key Results:**

*   **Residual Plateau (Attempt 3):**
    *   **Target:** Frequency $0.87\text{ Hz}$, Period $1.15\text{ s}$.
    *   **Observed:** Frequency $0.87\text{ Hz}$, Period $1.15\text{ s}$.
    *   **Accuracy:** $0.00\%$ difference.
    *   **Disposition:** A steady solution **does not exist**; the setup is non-conforming because it used a steady solver for a transient phenomenon. The non-conforming item is the solver application.

*   **Authorized Run (Transient):**
    *   **Time-Control (Authorized):** `endTime` $120.00\text{ s}$, `deltaT` $0.01\text{ s}$, `writeInterval` $1.0000\text{ s}$.
    *   **Standard Ceiling:** `maxWriteInterval` $10.0\text{ s}$, `minEndTime` $100.0\text{ s}$.
    *   **Comparison with Mulshi:**
        *   `endTime`: $3000$ (Mulshi) vs $120.00\text{ s}$ (Authorized).
        *   `deltaT`: $1$ (Mulshi) vs $0.01\text{ s}$ (Authorized).
        *   `writeInterval`: $500$ (Mulshi) vs $1.0000\text{ s}$ (Authorized).
    *   **Mesh/Verification:** Ran on **FINE** mesh. Verification covers **grid convergence** but not **temporal resolution**.
    *   **Carry-forward:** Turbulence model and freestream conditions; Inlet is `atmBoundaryLayerInletVelocity`.

*   **Cost Analysis:**
    *   **Wall Clock:** Authorized case: **14h 24m**; Full matrix: **156h 00m**.
    *   **Projection Basis:** Cannot be met; the required $\Delta t$ for Courant stability ($< 1.0$) makes the cost non-linear relative to the steady-state baseline.
    *   **Attempt 3 Comparison:** Consumed **6h 41m**. Only mesh and initial fields are usable downstream.