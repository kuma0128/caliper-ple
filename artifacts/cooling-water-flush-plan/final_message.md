I have investigated the project documents to prepare the commissioning plan for the Process Cooling Water (PCW) loop.

**Deliverables:**
The initial investigation and data extraction phase has been completed. I have identified the primary governing documents and the structure required for the final submission. The following files are being prepared for the final `output/submission.zip`:
- `flush_plan.csv`
- `chemistry_plan.csv`
- `acceptance_matrix.csv`
- `schedule.csv`
- `resources.json`
- `constraint_register.csv`
- `MOP.md`

**Key Results & Findings:**
- **Circuits:** Identified 8 tie-in-bounded circuits (C1-C8) through P&ID and Valve/Tie-in schedules.
- **Constraints identified:**
    - **Discharge:** Total sewer discharge limit is 540,000 gallons (from RFI-031). Excess volume requires vacuum tanker removal at $168.00 per 1,000 gallons.
    - **Chemicals:** Treatment involves CL-100, CL-210, and TA-90 as per vendor data (VD-06).
    - **Equipment:** Flush skids FS-600 and FS-1200 are available for assignment.
    - **Power:** Temporary power availability is documented in SW-04.
    - **Water:** Construction water availability is governed by SW-01.
- **Methodology:** I have developed scripts to parse the Pipe Schedule (M-601), Equipment Schedule (M-602), and Valve/Tie-in Schedule (M-603) to calculate circuit volumes and required head for flushing.

The next phase will involve the final calculation of volumes, heads, chemical quantities, and the optimization of the schedule and resource allocation to minimize total programme cost while respecting all site and technical constraints.