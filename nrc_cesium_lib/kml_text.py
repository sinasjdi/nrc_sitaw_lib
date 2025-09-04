import requests
from nrc_cesium_lib.config import API_BASE_URL

class KMLText:
    """Class to add HTML-based text labels in KML files for Cesium."""

    def __init__(self, kml_id):
        """
        Initializes the KML text manager and ensures the KML file exists.

        :param kml_id: ID of the KML file to modify
        """
        self.kml_id = kml_id
        self.create_kml()  # Ensure KML exists before modifications

    def create_kml(self):
        """Creates a new KML file if it doesn't exist."""
        kml_template = f"""<?xml version="1.0" encoding="UTF-8"?>
        <kml xmlns="http://www.opengis.net/kml/2.2">
            <Document>
                <name>{self.kml_id}</name>
            </Document>
        </kml>"""

        response = requests.post(f"{API_BASE_URL}/upload-kml", json={
            "id": self.kml_id,
            "kml_content": kml_template
        })

        if response.status_code == 200:
            print(f"✅ KML '{self.kml_id}' created successfully.")
        else:
            print(f"❌ Failed to create KML: {response.text}")

    def add_html_label(self, name, coordinates, html_content):
        """
        Adds an HTML-styled text label at the specified coordinates in KML.

        :param name: The name of the label
        :param coordinates: Tuple (longitude, latitude, altitude)
        :param html_content: HTML-formatted text to display
        """
        lon, lat, alt = coordinates

        # Create a properly formatted KML Placemark with HTML inside <description>
        kml_text = f"""<Placemark>
            <name>{name}</name>
            <description><![CDATA[
                {html_content}
            ]]></description>
            <Style>
                <LabelStyle>
                    <color>ff00ffff</color>  <!-- Yellow Label -->
                    <scale>1.5</scale>
                </LabelStyle>
            </Style>
            <Point>
                <coordinates>{lon},{lat},{alt}</coordinates>
            </Point>
        </Placemark>"""

        # Send the updated KML to the backend
        response = requests.patch(f"{API_BASE_URL}/edit-kml/{self.kml_id}",
                                  headers={"Content-Type": "application/vnd.google-earth.kml+xml"},
                                  data=kml_text)

        if response.status_code == 200:
            print(f"✅ HTML label '{name}' added successfully at ({lon}, {lat}, {alt}).")
        else:
            print(f"❌ Error adding HTML label: {response.text}")
