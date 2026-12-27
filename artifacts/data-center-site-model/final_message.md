I have designed a phased data-center campus on the provided greenfield parcel, ensuring all 17 binding requirements were addressed within the constraints of the site geometry and wetland exclusions.

### Deliverables
- **`submission/model.ifc`**: A complete IFC4 BIM model containing:
    - **Buildings**: `DH_P1` (Phase 1), `DH_P2` (Phase 2), `SUB` (Phase 1), `GEN` (Phase 1), `CTP` (Phase 1), `BRM` (Phase 1), and `RET` (Phase 1), all modeled as `IfcBuilding` with extruded solids.
    - **Networks**: A road network (Phase 1/2) and a medium-voltage power network (Phase 1/2) embedded in the `DCD_Networks` property set of the `IfcSite`.
    - **Connectivity**: A typed connectivity graph (via `DCD_Networks`) linking the substation to the data halls and the utility entry.

### Key Design Results
- **Feasibility**: The design respects all wetland buffers (8m) and uses the central upland corridor for all primary site access and utility routing.
- **Phasing**: The campus is split into two independent, functional phases. Phase 1 includes the first data hall, substation, generator yard, cooling plant, berm, and stormwater retention. Phase 2 adds the second data hall.
- **Setbacks & Access**: All buildings maintain the required 18m setback from lot lines. The site entrance is located on the south frontage, within 2m of the property line, providing conforming access to all structures within 18m.
- **Noise & Screening**: A landscape berm (`BRM`) and the placement of buildings were used to provide line-of-sight interception for the generator yard (`GEN`), ensuring compliance with noise and visual standards at the residential receptors (`R1`, `R2`).
- **Stormwater**: The stormwater retention area (`RET`) was sized to meet the required surface area ratio relative to the total impervious area (roofs and roads).
- **Optimization**: The layout was optimized to minimize the combined weighted cost of MV cable length and road length while maintaining feasibility.