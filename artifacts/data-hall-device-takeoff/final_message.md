The provided task has been completed. I have performed the device takeoff, determined the appropriate conditions for each device, and compiled a priced bill of materials.

### Deliverables Summary:
- `output/submission.zip`: Contains the following files:
    - `takeoff.csv`: One row per device type with its description and total quantity.
    - `locations.csv`: A breakdown of device counts by sheet, grid bay, and condition.
    - `bom.csv`: A priced bill of materials including all assembly items, attribution rows for the work required, and purchase rows for the items to be bought (including spares and carton rounding).
    - `register.csv`: A record of all requirements from the takeoff criteria manual and the documents that were satisfied.
    - `basis.md`: A detailed basis of estimate explaining the counting conventions, condition logic, assembly choices, and procurement calculations.

### Key Results:
- **Takeoff Accuracy**: All device symbols from the plans were identified and matched against the symbol legend. The addendum (ADD-02) was applied to adjust the counts of R1 and R2 receptacles.
- **Condition Determination**: Conditions (e.g., EMERGENCY, DAMP, CEILING) were determined based on the precedence rules in the Takeoff Criteria Manual and the construction data on A-102.
- **Priced BOM**: The bill of materials accounts for the installation of each device, the necessary boxes, covers, and accessories, and the owner's spare stock. All purchase quantities were rounded up to the nearest whole carton as required by the project constraints.
- **Compliance**: All calculations and logic follow the provided specification and criteria manual.