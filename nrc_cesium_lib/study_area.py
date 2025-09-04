import requests
from nrc_cesium_lib.config import API_BASE_URL
from nrc_cesium_lib.kml_text import KMLText

class StudyArea:
    """Represents a study area in Cesium by defining a region via KML."""

    def __init__(self, name, center, radius=5000):
        """
        Initializes the study area.

        :param name: Name of the study area
        :param center: Tuple (longitude, latitude) representing the center of the area
        :param radius: Default radius in meters for visualization (optional)
        """
        self.name = name
        self.center = center  # (longitude, latitude)
        self.radius = radius
        self.kml_id = name.lower().replace(" ", "_")  # Use a unique ID based on the name
        self.polygon_points = []
        self.kml_text_manager = KMLText(self.kml_id)  # Ensure KML exists

    def create_kml(self):
        """Creates an empty KML file for the study area in Cesium."""
        kml_template = f"""<?xml version="1.0" encoding="UTF-8"?>
        <kml xmlns="http://www.opengis.net/kml/2.2">
            <Document>
                <name>{self.name}</name>
            </Document>
        </kml>"""

        response = requests.post(f"{API_BASE_URL}/upload-kml", json={
            "id": self.kml_id,
            "kml_content": kml_template
        })

        if response.status_code == 200:
            print(f"✅ Study area '{self.name}' created in Cesium.")
        else:
            print(f"❌ Error creating study area: {response.text}")

    def add_boundary(self, polygon_points):
        """
        Adds a polygon boundary to the study area and places a text label beside the first coordinate.
        Ensures the polygon loop is properly closed.

        :param polygon_points: List of tuples [(lon, lat), (lon, lat), ...] defining the boundary
        """
        self.polygon_points = polygon_points

        # Ensure the polygon loop is closed
        if polygon_points[0] != polygon_points[-1]:
            polygon_points.append(polygon_points[0])

        # Set polygon altitude to 100m above ground
        coord_text = " ".join([f"{lon},{lat},100" for lon, lat in polygon_points])  
        first_lon, first_lat = polygon_points[0]

        kml_polygon = f"""<Placemark>
            <name>{self.name} Boundary</name>
            <Style>
                <LineStyle>
                    <color>ff00ffff</color>  <!-- Yellow -->
                    <width>3</width>
                </LineStyle>
                <PolyStyle>
                    <color>00ffffff</color>  <!-- Transparent fill -->
                </PolyStyle>
            </Style>
            <Polygon>
                <altitudeMode>relativeToGround</altitudeMode>
                <outerBoundaryIs>
                    <LinearRing>
                        <coordinates>{coord_text}</coordinates>
                    </LinearRing>
                </outerBoundaryIs>
            </Polygon>
        </Placemark>"""

        response = requests.patch(f"{API_BASE_URL}/edit-kml/{self.kml_id}",
                                  headers={"Content-Type": "application/vnd.google-earth.kml+xml"},
                                  data=kml_polygon)

        if response.status_code == 200:
            print(f"✅ Boundary added to '{self.name}' at 100m altitude.")

            # ✅ Add a Placemark and HTML Label at the first coordinate
            html_content = f"""
                <h2 style="color:yellow;">{self.name} Info</h2>
                <p>This is an interactive popup for the study area.</p>
                <ul>
                    <li><b>Longitude:</b> {first_lon}</li>
                    <li><b>Latitude:</b> {first_lat}</li>
                    <li><b>Altitude:</b> 100m</li>
                </ul>
            """

            self.kml_text_manager.add_html_label(
                name=f"{self.name}",
                coordinates=(first_lon, first_lat, 100),
                html_content=html_content
            )

        else:
            print(f"❌ Error adding boundary: {response.text}")

    def focus(self):
        """Moves the Cesium camera to focus on the study area **perpendicular to the ground**."""
        lon, lat = self.center
        response = requests.post(f"{API_BASE_URL}/set-camera", json={
            "latitude": lat,
            "longitude": lon,
            "height": self.radius * 2,  # Keep height proportional to area size
            "heading": 0,  # No rotation
            "pitch": -90,  # Looking straight down
            "roll": 0  # No tilt
        })

        if response.status_code == 200:
            print(f"🎯 Camera moved to focus on '{self.name}' (Perpendicular View).")
        else:
            print(f"❌ Error focusing camera: {response.text}")

    def refresh(self):
        """Refreshes the study area by retrieving its latest KML content."""
        response = requests.get(f"{API_BASE_URL}/get-kml/{self.kml_id}")

        if response.status_code == 200:
            print(f"🔄 Study area '{self.name}' refreshed.")
            return response.text
        else:
            print(f"❌ Error refreshing study area: {response.text}")
            return None
