import requests
import math

API_BASE_URL = "http://localhost:5040"

class PTZCameraAPI:
    def __init__(self, camera_name,
                 label_color="ff0000ff",       # text color for label (aabbggrr)
                 label_bg_color="66ffffff",    # background color for label (aabbggrr)
                 label_scale=1.0,              # scale factor for label font size
                 label_offset=(0.000010, 0.000010, 5)):  # offset for label (delta_lon, delta_lat, delta_alt)
        self.camera_name = camera_name
        self.camera_id = f"ptz_camera_{camera_name.lower().replace(' ', '_')}"
        self.model_tag = f"{self.camera_id}_3d"
        self.fov_tag = f"{self.camera_id}_fov"
        # New label parameters:
        self.label_color = label_color
        self.label_bg_color = label_bg_color
        self.label_scale = label_scale
        self.label_offset = label_offset

    def create_kml_with_fov(self, position, orientation, scale, fov_heading, fov_pitch, fov_range,
                              fov_angle=30, aspect_ratio=1.0, color_tint='7f00ffff', infill_color='4f00ff00',
                              offset=(0,0,0)):
        lon, lat, alt = position
        heading, tilt, roll = orientation
        scale_x, scale_y, scale_z = scale
        offset_x, offset_y, offset_z = offset

        # Apply offsets to the pyramid position
        pyramid_lon = lon + offset_x
        pyramid_lat = lat + offset_y
        pyramid_alt = alt + offset_z

        steps = 30
        fov_heading_rad = math.radians(fov_heading)
        fov_pitch_rad = math.radians(fov_pitch)
        vertical_half_angle_rad = math.radians(fov_angle / 2)
        horizontal_half_angle_rad = math.atan(math.tan(vertical_half_angle_rad) * aspect_ratio)

        def compute_corner(delta_heading, delta_pitch):
            heading_rad = fov_heading_rad + delta_heading
            pitch_rad = fov_pitch_rad + delta_pitch
            corner_lon = pyramid_lon + (fov_range * 0.00001) * math.cos(heading_rad) * math.cos(pitch_rad)
            corner_lat = pyramid_lat + (fov_range * 0.00001) * math.sin(heading_rad) * math.cos(pitch_rad)
            corner_alt = pyramid_alt + fov_range * math.sin(pitch_rad)
            return corner_lon, corner_lat, corner_alt

        corners = [
            compute_corner(horizontal_half_angle_rad, vertical_half_angle_rad),
            compute_corner(-horizontal_half_angle_rad, vertical_half_angle_rad),
            compute_corner(-horizontal_half_angle_rad, -vertical_half_angle_rad),
            compute_corner(horizontal_half_angle_rad, -vertical_half_angle_rad),
        ]

        # Build pyramid sides (line placemarks)
        pyramid_sides = ""
        for i in range(len(corners)):
            next_i = (i + 1) % len(corners)
            side_coords = (
                f"{pyramid_lon},{pyramid_lat},{pyramid_alt}\n"
                f"{corners[i][0]},{corners[i][1]},{corners[i][2]}\n"
                f"{corners[next_i][0]},{corners[next_i][1]},{corners[next_i][2]}\n"
                f"{pyramid_lon},{pyramid_lat},{pyramid_alt}"
            )
            pyramid_sides += f"""
            <Placemark>
                <name>Side {i+1}</name>
                <Style>
                    <LineStyle>
                        <color>{color_tint}</color>
                        <width>1.5</width>
                    </LineStyle>
                </Style>
                <LineString>
                    <altitudeMode>relativeToGround</altitudeMode>
                    <coordinates>
                        {side_coords}
                    </coordinates>
                </LineString>
            </Placemark>"""

        # Build the main PTZ camera model placemark
        model_kml = f"""
        <Placemark id="{self.model_tag}">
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
        </Placemark>"""

        # Create the label placemark for the FOV info.
        # Build the label text including camera name, FOV heading, pitch, range, angle, and position.
        label_text = (f"Camera: {self.camera_name}\n"
                      f"FOV Heading: {fov_heading}\n"
                      f"FOV Pitch: {fov_pitch}\n"
                      f"FOV Range: {fov_range}\n"
                      f"FOV Angle: {fov_angle}\n"
                      f"Pos: ({lon:.6f}, {lat:.6f}, {alt:.2f})")
        # Calculate label position using adjustable offset.
        label_lon = pyramid_lon + self.label_offset[0]
        label_lat = pyramid_lat + self.label_offset[1]
        label_alt = pyramid_alt + self.label_offset[2]

        label_placemark = f"""
        <Placemark id="{self.fov_tag}_label">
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
                <name>{self.camera_name}</name>
                {model_kml}
                {pyramid_sides}
                {label_placemark}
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
    camera = PTZCameraAPI("Test Camera", 
                          label_color="ff00ffff", 
                          label_bg_color="66ffffff", 
                          label_scale=1.2, 
                          label_offset=(0.000010, 0.000010, 100))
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
        offset=(0, 0, 0.9)
    )
