import requests
import math

API_BASE_URL = "http://localhost:5040"

class RadarCoverageAPI:
    def __init__(self, radar_name,
                 label_enabled=True,
                 label_color="ff0000ff",       # text color for label (aabbggrr)
                 label_bg_color="66ffffff",    # background color for label (aabbggrr)
                 label_scale=1.0,              # scale factor for label font size
                 label_offset=(0.000010, 0.000010, 5)):  # offset from the 3D model so the label doesn't cover important info (delta_lon, delta_lat, delta_alt)
        self.radar_name = radar_name
        self.radar_id = f"radar_{radar_name.lower().replace(' ', '_')}"
        self.model_tag = f"{self.radar_id}_3d"
        self.coverage_tag = f"{self.radar_id}_coverage"
        # New label parameters:
        self.label_enabled = label_enabled
        self.label_color = label_color
        self.label_bg_color = label_bg_color
        self.label_scale = label_scale
        self.label_offset = label_offset

    def create_kml_with_coverage(self, position, orientation, scale, coverage_heading, coverage_range,
                                 coverage_angle=120, height_angle=30, extrude_height=50,
                                 color_tint='7000000', infill_color='1f00ffff', offset=(0,0,0)):
        lon, lat, alt = position
        heading, tilt, roll = orientation
        scale_x, scale_y, scale_z = scale
        offset_x, offset_y, offset_z = offset

        radar_lon = lon + offset_x
        radar_lat = lat + offset_y
        radar_alt = alt + offset_z
        radar_alt_extruded = radar_alt + extrude_height

        steps = 30
        coverage_heading_rad = math.radians(coverage_heading)
        half_coverage_angle_rad = math.radians(coverage_angle / 2)
        height_angle_rad = math.radians(height_angle)

        coverage_coords_lower = []
        coverage_coords_upper = []

        # Compute arc coordinates (lower and upper)
        for step in range(steps + 1):
            angle = -half_coverage_angle_rad + step * ((coverage_angle * math.pi / 180) / steps)
            dx = (coverage_range * 0.00001 / math.cos(math.radians(lat))) * math.cos(angle + coverage_heading_rad)
            dy = (coverage_range * 0.00001) * math.sin(angle + coverage_heading_rad)

            x = radar_lon + dx
            y = radar_lat + dy
            z_lower = radar_alt + coverage_range * math.tan(height_angle_rad)
            z_upper = z_lower + extrude_height

            coverage_coords_lower.append((x, y, z_lower))
            coverage_coords_upper.append((x, y, z_upper))

        # Precompute coordinate strings for arcs
        top_arc_coords_str = "\n".join(f"{pt[0]},{pt[1]},{pt[2]}" for pt in coverage_coords_upper)
        bottom_arc_coords_str = "\n".join(f"{pt[0]},{pt[1]},{pt[2]}" for pt in coverage_coords_lower)

        # Connection lines at endpoints
        connection_lines = ""
        for i in [0, steps]:
            line_coords = (
                f"{radar_lon},{radar_lat},{radar_alt}\n"
                f"{coverage_coords_lower[i][0]},{coverage_coords_lower[i][1]},{coverage_coords_lower[i][2]}\n"
                f"{coverage_coords_upper[i][0]},{coverage_coords_upper[i][1]},{coverage_coords_upper[i][2]}\n"
                f"{radar_lon},{radar_lat},{radar_alt_extruded}"
            )
            connection_lines += f"""
            <Placemark>
                <name>Connection Line {i+1}</name>
                <Style>
                    <LineStyle>
                        <color>{color_tint}</color>
                        <width>1.5</width>
                    </LineStyle>
                </Style>
                <LineString>
                    <altitudeMode>relativeToGround</altitudeMode>
                    <coordinates>
                        {line_coords}
                    </coordinates>
                </LineString>
            </Placemark>"""

        # Arc outlines as LineStrings
        top_arc = f"""
        <Placemark>
            <name>Top Arc</name>
            <Style>
                <LineStyle>
                    <color>{color_tint}</color>
                    <width>1.5</width>
                </LineStyle>
            </Style>
            <LineString>
                <altitudeMode>relativeToGround</altitudeMode>
                <coordinates>
                    {top_arc_coords_str}
                </coordinates>
            </LineString>
        </Placemark>"""

        bottom_arc = f"""
        <Placemark>
            <name>Bottom Arc</name>
            <Style>
                <LineStyle>
                    <color>{color_tint}</color>
                    <width>1.5</width>
                </LineStyle>
            </Style>
            <LineString>
                <altitudeMode>relativeToGround</altitudeMode>
                <coordinates>
                    {bottom_arc_coords_str}
                </coordinates>
            </LineString>
        </Placemark>"""

        # Top infill polygon (filled top surface)
        top_infill = f"""
        <Placemark>
            <name>Top Infill</name>
            <Style>
                <PolyStyle>
                    <color>{infill_color}</color>
                    <fill>1</fill>
                    <outline>0</outline>
                </PolyStyle>
            </Style>
            <Polygon>
                <altitudeMode>relativeToGround</altitudeMode>
                <outerBoundaryIs>
                    <LinearRing>
                        <coordinates>
                            {radar_lon},{radar_lat},{radar_alt_extruded}
                            {top_arc_coords_str}
                            {radar_lon},{radar_lat},{radar_alt_extruded}
                        </coordinates>
                    </LinearRing>
                </outerBoundaryIs>
            </Polygon>
        </Placemark>"""

        # Bottom infill polygon (filled bottom surface)
        bottom_infill = f"""
        <Placemark>
            <name>Bottom Infill</name>
            <Style>
                <PolyStyle>
                    <color>{infill_color}</color>
                    <fill>1</fill>
                    <outline>0</outline>
                </PolyStyle>
            </Style>
            <Polygon>
                <altitudeMode>relativeToGround</altitudeMode>
                <outerBoundaryIs>
                    <LinearRing>
                        <coordinates>
                            {radar_lon},{radar_lat},{coverage_coords_lower[0][2]}
                            {bottom_arc_coords_str}
                            {radar_lon},{radar_lat},{coverage_coords_lower[0][2]}
                        </coordinates>
                    </LinearRing>
                </outerBoundaryIs>
            </Polygon>
        </Placemark>"""

        # Center connection line connecting the middle of the arcs
        mid_index = steps // 2
        mid_lower = coverage_coords_lower[mid_index]
        mid_upper = coverage_coords_upper[mid_index]
        center_connection = f"""
        <Placemark>
            <name>Center Connection</name>
            <Style>
                <LineStyle>
                    <color>{color_tint}</color>
                    <width>1.5</width>
                </LineStyle>
            </Style>
            <LineString>
                <altitudeMode>relativeToGround</altitudeMode>
                <coordinates>
                    {mid_lower[0]},{mid_lower[1]},{mid_lower[2]}
                    {mid_upper[0]},{mid_upper[1]},{mid_upper[2]}
                </coordinates>
            </LineString>
        </Placemark>"""

        # Build the main radar model placemark
        model_kml = f"""
        <Placemark id="{self.model_tag}">
            <name>{self.radar_name} Radar</name>
            <Model>
                <altitudeMode>relativeToGround</altitudeMode>
                <Location>
                    <longitude>{lon}</longitude>
                    <latitude>{lat}</latitude>
                    <altitude>{alt}</altitude>
                </Location>
                <Orientation>
                    <heading>{heading}</heading>
                    <tilt>{tilt}</tilt>
                    <roll>{roll}</roll>
                </Orientation>
                <Scale>
                    <x>{scale_x}</x>
                    <y>{scale_y}</y>
                    <z>{scale_z}</z>
                </Scale>
                <Link>
                    <href>{API_BASE_URL}/static/models/radar.glb</href>
                </Link>
            </Model>
        </Placemark>"""

        # Create the label placemark if enabled
        label_placemark = ""
        if self.label_enabled:
            label_text = (f"Radar: {self.radar_name}\n"
                          f"Coverage Heading: {coverage_heading}\n"
                          f"Coverage Range: {coverage_range}\n"
                          f"Coverage Angle: {coverage_angle}\n"
                          f"Height Angle: {height_angle}\n"
                          f"Pos: ({lon:.6f}, {lat:.6f}, {alt:.2f})")
            # Offset the label from the radar model so it doesn't cover important details
            label_lon = radar_lon + self.label_offset[0]
            label_lat = radar_lat + self.label_offset[1]
            label_alt = radar_alt + self.label_offset[2]

            label_placemark = f"""
            <Placemark id="{self.coverage_tag}_label">
                <name><![CDATA[{label_text}]]></name>
                <description><![CDATA[{label_text}]]></description>
                <Style>
                    <IconStyle>
                        <scale>0</scale>
                    </IconStyle>
                    <LabelStyle>
                        <scale>{self.label_scale}</scale>
                        <color>{self.label_color}</color>
                    </LabelStyle>
                    <BalloonStyle>
                        <bgColor>{self.label_bg_color}</bgColor>
                        <text><![CDATA[{label_text}]]></text>
                    </BalloonStyle>
                </Style>
                <Point>
                    <coordinates>{label_lon},{label_lat},{label_alt}</coordinates>
                </Point>
            </Placemark>"""

        # Combine all parts into the final KML content.
        kml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
        <kml xmlns="http://www.opengis.net/kml/2.2">
            <Document>
                <name>{self.radar_name}</name>
                {model_kml}
                {connection_lines}
                {top_arc}
                {bottom_arc}
                {top_infill}
                {bottom_infill}
                {center_connection}
                {label_placemark}
            </Document>
        </kml>"""

        payload = {
            "id": self.radar_id,
            "kml_content": kml_content
        }

        response = requests.post(f"{API_BASE_URL}/upload-kml", json=payload)
        print(f"Upload KML Response: {response.status_code}, {response.text}")

if __name__ == "__main__":
    radar = RadarCoverageAPI("Test Radar", 
                              label_enabled=True,
                              label_color="ff00ffff",
                              label_bg_color="66ffffff",
                              label_scale=0.8,
                              label_offset=(0.001, 0.010, 1000))
    radar.create_kml_with_coverage(
        position=(-73.765, 45.505, 70),
        orientation=(0, 0, 0),
        scale=(0.002, 0.002, 0.002),
        coverage_heading=30,
        coverage_range=1500,
        coverage_angle=60,
        height_angle=0,
        extrude_height=0,
        offset=(0, 0, 0.9)
    )
