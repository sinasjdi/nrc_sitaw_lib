import requests
import math

API_BASE_URL = "http://localhost:5040"

class PTZCameraAPI:
    def __init__(self, camera_name):
        self.camera_name = camera_name
        self.camera_id = f"ptz_camera_{camera_name.lower().replace(' ', '_')}"
        self.model_tag = f"{self.camera_id}_3d"
        self.fov_tag = f"{self.camera_id}_fov"

    def create_kml_with_fov(self, position, orientation, scale, fov_heading, fov_pitch, fov_range, fov_angle=30, aspect_ratio=1.0, color_tint='7f00ffff', infill_color='4f00ff00', offset=(0,0,0)):
        lon, lat, alt = position
        heading, tilt, roll = orientation
        scale_x, scale_y, scale_z = scale
        offset_x, offset_y, offset_z = offset

        # Apply offsets to the pyramid position
        pyramid_lon = lon + offset_x
        pyramid_lat = lat + offset_y
        pyramid_alt = alt + offset_z

        range_deg = fov_range * 0.00001
        fov_heading_rad = math.radians(fov_heading)
        fov_pitch_rad = math.radians(fov_pitch)
        vertical_half_angle_rad = math.radians(fov_angle / 2)
        horizontal_half_angle_rad = math.atan(math.tan(vertical_half_angle_rad) * aspect_ratio)

        def compute_corner(delta_heading, delta_pitch):
            heading_rad = fov_heading_rad + delta_heading
            pitch_rad = fov_pitch_rad + delta_pitch
            corner_lon = pyramid_lon + range_deg * math.cos(heading_rad) * math.cos(pitch_rad)
            corner_lat = pyramid_lat + range_deg * math.sin(heading_rad) * math.cos(pitch_rad)
            corner_alt = pyramid_alt + fov_range * math.sin(pitch_rad)
            return corner_lon, corner_lat, corner_alt

        corners = [
            compute_corner(horizontal_half_angle_rad, vertical_half_angle_rad),
            compute_corner(-horizontal_half_angle_rad, vertical_half_angle_rad),
            compute_corner(-horizontal_half_angle_rad, -vertical_half_angle_rad),
            compute_corner(horizontal_half_angle_rad, -vertical_half_angle_rad),
        ]

        pyramid_sides = ""
        for i in range(len(corners)):
            next_i = (i + 1) % len(corners)
            side_coords = f"{pyramid_lon},{pyramid_lat},{pyramid_alt}\n{corners[i][0]},{corners[i][1]},{corners[i][2]}\n{corners[next_i][0]},{corners[next_i][1]},{corners[next_i][2]}\n{pyramid_lon},{pyramid_lat},{pyramid_alt}"

            pyramid_sides += f"""
            <Placemark>
                <name>Side {i+1}</name>
                <Style>
                    <LineStyle>
                        <color>{color_tint}</color>
                        <width>1.5</width>
                    </LineStyle>
                    <PolyStyle>
                        <color>{infill_color}</color>
                        <outline>1</outline>
                    </PolyStyle>
                </Style>
                <Polygon>
                    <altitudeMode>relativeToGround</altitudeMode>
                    <outerBoundaryIs>
                        <LinearRing>
                            <coordinates>
                                {side_coords}
                            </coordinates>
                        </LinearRing>
                    </outerBoundaryIs>
                </Polygon>
            </Placemark>"""

        kml_content = f"""<?xml version=\"1.0\" encoding=\"UTF-8\"?>
        <kml xmlns=\"http://www.opengis.net/kml/2.2\">
            <Document>
                <name>{self.camera_name}</name>

                <Placemark id=\"{self.model_tag}\">
                    <name>{self.camera_name} PTZ Camera</name>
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
                            <href>{API_BASE_URL}/static/models/ptz.glb</href>
                        </Link>
                    </Model>
                </Placemark>

                {pyramid_sides}

            </Document>
        </kml>"""

        payload = {
            "id": self.camera_id,
            "kml_content": kml_content
        }

        response = requests.post(f"{API_BASE_URL}/upload-kml", json=payload)
        print(f"Upload KML Response: {response.status_code}, {response.text}")

# Object initialization and test
if __name__ == "__main__":
    camera = PTZCameraAPI("Test Camera")
    camera.create_kml_with_fov(
        position=(-73.765, 45.505, 70),
        orientation=(60, -40, 0),
        scale=(0.001, 0.001, 0.001),
        fov_heading=40,
        fov_pitch=30,
        fov_range=600,
        fov_angle=10,
        aspect_ratio=1.2,
        color_tint='7f00ffff',
        infill_color='4f00ff00',
        offset=(0.0000, 0.0000, 0.9)
    )
