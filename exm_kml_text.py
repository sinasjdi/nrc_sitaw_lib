from nrc_cesium_lib.kml_text import KMLText

# Define the KML ID to modify
kml_text_manager = KMLText(kml_id="example_kml")  # KML is automatically created

# Example HTML content to display in Cesium
html_content = """
    <h2 style="color:yellow;">Study Area Info</h2>
    <p>This is an interactive popup with HTML formatting.</p>
    <ul>
        <li><b>Longitude:</b> -73.567</li>
        <li><b>Latitude:</b> 45.501</li>
        <li><b>Altitude:</b> 100m</li>
    </ul>
"""

# Add the HTML label at a specific location
kml_text_manager.add_html_label(
    name="Study Area Marker",
    coordinates=(-73.567, 45.521, 100),
    html_content=html_content
)
