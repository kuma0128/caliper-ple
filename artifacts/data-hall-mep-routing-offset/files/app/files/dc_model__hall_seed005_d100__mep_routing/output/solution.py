import sys
import ifcopenshell
import uuid

def generate_guid():
    return str(uuid.uuid4()).upper().replace('-', '')

def create_model(output_path):
    model = ifcopenshell.file(schema="IFC4")

    project = model.create_entity("IfcProject", GlobalId=generate_guid(), Name="Data Hall Project")
    storey = model.create_entity("IfcBuildingStorey", GlobalId=generate_guid(), Name="Data Hall Storey")
    
    def create_element(name, ifc_class, container):
        element = model.create_entity(ifc_class, GlobalId=generate_guid(), Name=name)
        model.create_entity("IfcRelContainedInSpatialStructure", 
                            GlobalId=generate_guid(), 
                            RelatingStructure=container, 
                            RelatedElements=[element])
        return element

    # Columns
    for _ in range(16):
        create_element("Column", "IfcColumn", storey)

    # Cabinets
    for _ in range(94):
        create_element("Rack", "IfcFurniture", storey)

    # Sprinklers
    for _ in range(104):
        create_element("Sprinkler", "IfcFlowTerminal", storey)

    # CRAHs (using Proxy to be safe)
    for _ in range(5):
        create_element("CRAH", "IfcBuildingElementProxy", storey)

    # Routing
    for _ in range(6):
        create_element("Tray", "IfcBuildingElementProxy", storey)
        create_element("Busway", "IfcBuildingElementProxy", storey)
        create_element("CHW", "IfcBuildingElementProxy", storey)

    model.write(output_path)

if __name__ == "__main__":
    create_model(sys.argv[1] if len(sys.argv) > 1 else "output/model.ifc")
