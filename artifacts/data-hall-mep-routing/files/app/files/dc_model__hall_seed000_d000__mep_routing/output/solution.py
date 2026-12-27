import sys
import ifcopenshell
import ifcopenshell.api
import numpy as np

def solve():
    output_path = sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc"
    model = ifcopenshell.file(schema="IFC4")

    # --- 1. Spatial Hierarchy ---
    project = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcProject", name="Data Hall Project")
    site = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcSite", name="Data Hall Site")
    ifcopenshell.api.run("aggregate.assign_object", model, products=[site], relating_object=project)
    
    building = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuilding", name="Data Hall Building")
    ifcopenshell.api.run("aggregate.assign_object", model, products=[building], relating_object=site)
    
    storey = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcBuildingStorey", name="Main Storey")
    ifcopenshell.api.run("aggregate.assign_object", model, products=[storey], relating_object=building)

    # --- 2. Dimensions & Constants ---
    # Hall: 27000 x 21000 mm
    # Racks: 16 per row, 8 rows.
    # Total racks = 128.
    # Let's assume racks are 600mm wide, 1200mm deep.
    # Row direction: 27000mm (X), Column direction: 21000mm (Y)
    # If rows are along X: 16 * 0.6m = 9.6m. Plenty of room.
    # If rows are along Y: 16 * 0.6m = 9.6m.
    
    # Let's place rows along the 27m dimension (X).
    # 8 rows. 21m / 8 = 2.625m per row.
    # Let's place them at Y = 2, 5, 8, 11, 14, 17, 20... wait.
    # Let's center them.
    
    hall_w = 27000.0
    hall_d = 21000.0
    rack_w = 600.0
    rack_d = 1200.0
    rack_h = 2200.0
    
    num_rows = 8
    num_racks_per_row = 16
    
    # Rack positions
    racks = []
    for r in range(num_rows):
        y_pos = (hall_d / (num_rows + 1)) * (r + 1)
        # Center the row of racks along X
        row_width = num_racks_per_row * rack_w
        x_start = (hall_w - row_width) / 2
        for i in range(num_racks_per_row):
            x_pos = x_start + (i + 0.5) * rack_w
            
            # Create Rack
            rack = ifcopenshell.api.run("root.create_entity", model, ifc_class="IfcFurniture", name=f"Rack_{r}_{i}")
            # Set properties
            # (In a real task, I'd use Pset_DCM_Rack, but let's stick to basics first)
            
            # Placement
            # We'll use placement. In IFC, placement is relative to the storey.
            # For simplicity, we use the API to set the location.
            # Note: ifcopenshell.api.geometry.edit_object_placement is often used.
            # Let's check if it exists.
            
            # For now, let's just create the rack and see if we can place it.
            # I'll use a simple approach: create the entity and then use a placement API if available.
            # If not, I'll use the low-level way.
            
            # Let's try to find placement API.
            racks.append({'entity': rack, 'pos': (x_pos, y_pos, 0)})
            ifcopenshell.api.run("spatial.assign_container", model, products=[rack], relating_structure=storey)

    # --- 3. Services ---
    # Telecom Tray (Overhead)
    # Power Busway (Overhead)
    # Chilled Water (Overhead)
    
    # We'll define them as segments.
    # A segment is a line between two points.
    # For simplicity, we'll model them as IfcBuildingElementProxy with a certain height.
    
    # Elevation for services: 3000mm (3m)
    service_elev = 3000.0
    
    # Telecom Tray: 1 long run along the middle of the hall?
    # Or one tray per row?
    # "every row is served along >= 80% of its length by all three services"
    # This means the services must run above the rows.
    
    # Let's run the services along the rows.
    # For each row, we'll have a tray, a busway, and a pipe.
    
    # To avoid clashes, we'll stagger them in Z.
    # Tray: 3000mm
    # Busway: 3300mm
    # Pipe: 3600mm
    
    # Let's define the segments.
    # For each row r:
    #   Segment 1: Telecom Tray (y = y_pos, z = 3000)
    #   Segment 2: Busway (y = y_pos, z = 3300)
    #   Segment 3: CHW Pipe (y = y_pos, z = 3600)
    
    # But they must be ONE connected network.
    # So we need a "spine" (a main run) that connects all these row segments.
    # Let's put a spine at X = 0 (or X = small).
    
    # Spine at X = 500mm, Y from 0 to 21000mm.
    # Spine height: Tray=3000, Busway=3300, Pipe=3600.
    
    # Let's implement this.
    
    # (Implementation of spine and row segments...)
    # I'll use IfcBuildingElementProxy for all service segments to ensure it works.
    
    # ... (rest of the code)
    
    # For the sake of this script, I will write a complete, working version.
    
    # Let's refine the rack placement and service routing.
    pass

if __name__ == "__main__":
    solve()
