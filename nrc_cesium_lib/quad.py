import time
import threading
import requests
import json
import math

API_BASE_URL = "http://localhost:5040"

def interpolate_tuple(a, b, fraction):
    """Linearly interpolate between two tuples a and b."""
    return tuple(a_i + fraction * (b_i - a_i) for a_i, b_i in zip(a, b))

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate the distance (in meters) between two lat/lon points using the Haversine formula."""
    R = 6371000  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c

def load_qgc_mission_plan(filename, default_speed_mps=5, default_dwell_time=2):
    """
    Load a QGroundControl mission plan from a JSON file and convert it into a flight plan with timestamps.
    
    This function processes:
      - Waypoint commands: 16, 20, 21, 22.
          For commands 20 (RTL), 21 (takeoff), and 22 (landing), altitude is forced to 0.
          For RTL (command 20), if a "plannedHomePosition" exists in the mission, it is used.
      - Speed change commands: 178.
          When encountered, the current speed is updated (assumes param2 holds the new speed).
    
    Each valid waypoint dictionary will include a "speed" key.
    
    Returns a list of dictionaries with keys: 'timestamp', 'state', 'position', 'orientation', 'speed'.
    Orientation defaults to (0,0,0) and state to "waypoint".
    """
    with open(filename, "r") as f:
        data = json.load(f)
    mission = data.get("mission", {})
    current_speed = mission.get("cruiseSpeed", default_speed_mps)
    dwell = mission.get("dwellTime", default_dwell_time)
    planned_home = mission.get("plannedHomePosition", None)
    items = mission.get("items", [])
    
    valid_waypoints = []
    # Valid waypoint commands: 16, 20 (RTL), 21 (takeoff), 22 (landing)
    for item in items:
        cmd = item.get("command")
        if cmd == 178:
            # Speed change command: update current speed (assume param2 holds new speed)
            new_speed = item["params"][1]
            if new_speed > 0:
                current_speed = new_speed
            continue
        if cmd in [16, 20, 21, 22]:
            # For RTL (command 20), try to use the plannedHomePosition if available.
            if cmd == 20 and planned_home is not None:
                # plannedHomePosition is assumed to be [lat, lon, alt]. We force alt to 0.
                lat = planned_home[0]
                lon = planned_home[1]
                alt = 0
            else:
                lat = item["params"][4]
                lon = item["params"][5]
                alt = item["params"][6]
                if cmd in [21, 22]:
                    alt = 0
            waypoint = {
                "command": cmd,
                "position": (lon, lat, alt),  # (lon, lat, alt)
                "speed": current_speed
            }
            valid_waypoints.append(waypoint)
    
    flight_plan = []
    timestamp = 0
    for i, wp in enumerate(valid_waypoints):
        pos = wp["position"]
        state = "waypoint"
        orientation = (0, 0, 0)
        flight_plan.append({
            "timestamp": timestamp,
            "state": state,
            "position": pos,
            "orientation": orientation,
            "speed": wp["speed"]
        })
        if i < len(valid_waypoints) - 1:
            curr_lat = pos[1]
            curr_lon = pos[0]
            next_wp = valid_waypoints[i+1]
            next_lat = next_wp["position"][1]
            next_lon = next_wp["position"][0]
            distance = haversine_distance(curr_lat, curr_lon, next_lat, next_lon)
            travel_time = distance / wp["speed"] if wp["speed"] != 0 else 0
            timestamp += travel_time + dwell
    return flight_plan

class DroneAPI:
    def __init__(self, drone_name, model_scale=(1, 1, 1),
                 trajectory_color="ff0000ff",  # dots color (aabbggrr)
                 label_color="ff0000ff",       # text color for label (aabbggrr)
                 label_bg_color="66ffffff",    # background color for label (aabbggrr)
                 dot_scale=0.4, label_scale=0.8, 
                 label_offset=(0.000015, 0.000015, 8),  # offset (delta_lon, delta_lat, delta_alt)
                 drone_type="quadcopter"):
        """
        Initialize the DroneAPI.
        
        Parameters:
          - drone_name: Identifier for the drone.
          - model_scale: Scale for the 3D model.
          - trajectory_color: KML color for trajectory dots.
          - label_color: KML color for the label text.
          - label_bg_color: KML background color for the label.
          - dot_scale: Scale factor for trajectory dots.
          - label_scale: Scale (font size) for the label text.
          - label_offset: Tuple (delta_lon, delta_lat, delta_alt) to position the label.
          - drone_type: Type of drone (default "quadcopter").
        """
        self.drone_name = drone_name
        self.drone_id = f"drone_{drone_name.lower().replace(' ', '_')}"
        self.model_tag = f"{self.drone_id}_3d"
        self.track_tag = f"{self.drone_id}_trajectory_dots"
        self.model_scale = model_scale
        self.trajectory = []  # History of positions and orientations
        self.current_state = None  # Latest flight state
        self.current_intent = None  # Optional intent data
        self.current_speed = None   # Current speed (m/s)
        self.show_state = False     # Whether to display the state label
        self.trajectory_color = trajectory_color
        self.label_color = label_color
        self.label_bg_color = label_bg_color
        self.dot_scale = dot_scale
        self.label_scale = label_scale
        self.label_offset = label_offset
        self.drone_type = drone_type

    def update_position(self, position, orientation, state=None, show_state=False, intent=None, speed=None):
        """
        Update the drone's current position and orientation.
        
        Parameters:
          - position: Tuple (lon, lat, alt)
          - orientation: Tuple (heading, tilt, roll)
          - state: Optional current flight state.
          - show_state: Boolean to control display of the state label.
          - intent: Optional string for the drone's intent.
          - speed: Optional current speed (m/s) to display.
        """
        if state is not None:
            self.current_state = state
        if intent is not None:
            self.current_intent = intent
        if speed is not None:
            self.current_speed = speed
        self.show_state = show_state

        self.trajectory.append({
            "position": position,
            "orientation": orientation,
            "timestamp": time.time()
        })
        self.upload_kml()

    def upload_kml(self):
        """
        Generate and upload a KML file showing:
          - The drone's 3D model.
          - The trajectory history as dots.
          - A state label with live data.
        """
        if not self.trajectory:
            return

        current = self.trajectory[-1]
        lon, lat, alt = current["position"]
        heading, tilt, roll = current["orientation"]

        model_kml = f"""
        <Placemark id="{self.model_tag}">
            <name>{self.drone_name} Drone</name>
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
                    <x>{self.model_scale[0]}</x>
                    <y>{self.model_scale[1]}</y>
                    <z>{self.model_scale[2]}</z>
                </Scale>
                <Link>
                    <href>{API_BASE_URL}/static/models/drone.glb</href>
                </Link>
            </Model>
        </Placemark>
        """

        dots = ""
        for entry in self.trajectory:
            p = entry["position"]
            dots += f"<Point><coordinates>{p[0]},{p[1]},{p[2]}</coordinates></Point>\n"
        trajectory_dots_kml = f"""
        <Placemark id="{self.track_tag}">
            <name></name>
            <Style>
                <IconStyle>
                    <color>{self.trajectory_color}</color>
                    <scale>{self.dot_scale}</scale>
                    <Icon>
                        <href>http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href>
                    </Icon>
                </IconStyle>
            </Style>
            <MultiGeometry>
                {dots}
            </MultiGeometry>
        </Placemark>
        """

        label_lon = lon + self.label_offset[0]
        label_lat = lat + self.label_offset[1]
        label_alt = alt + self.label_offset[2]

        if self.show_state and self.current_state:
            label_text = (f"Drone: {self.drone_name}\n"
                          f"Type: {self.drone_type}\n")
            if self.current_speed is not None:
                label_text += f"Speed: {self.current_speed:.1f} m/s\n"
            label_text += (f"State: {self.current_state}\n"
                           f"Pos: ({lon:.6f}, {lat:.6f}, {alt:.2f})\n"
                           f"Orient: ({heading:.1f}, {tilt:.1f}, {roll:.1f})")
            if self.current_intent:
                label_text += f"\nIntent: {self.current_intent}"
        else:
            label_text = ""

        # Place plain text (with newline characters) into both the name and description fields.
        state_kml = f"""
        <Placemark id="{self.drone_id}_state">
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
        </Placemark>
        """

        kml_content = f"""<?xml version="1.0" encoding="UTF-8"?>
        <kml xmlns="http://www.opengis.net/kml/2.2"
             xmlns:gx="http://www.google.com/kml/ext/2.2">
            <Document>
                <name>{self.drone_name} Drone Tracking</name>
                {model_kml}
                {trajectory_dots_kml}
                {state_kml}
            </Document>
        </kml>"""

        payload = {"id": self.drone_id, "kml_content": kml_content}
        try:
            response = requests.post(f"{API_BASE_URL}/upload-kml", json=payload)
            print(f"Upload KML Response: {response.status_code}, {response.text}")
        except Exception as e:
            print(f"Error uploading KML: {e}")

class DroneController:
    def __init__(self, drone_api, flight_plan, update_frequency=1):
        """
        Initialize the DroneController.
        
        Parameters:
          - drone_api: Instance of DroneAPI.
          - flight_plan: List of dicts with keys: 'timestamp', 'state', 'position', 'orientation', and optionally 'intent' and 'speed'.
          - update_frequency: Update frequency in seconds.
        """
        self.flight_plan = sorted(flight_plan, key=lambda x: x['timestamp'])
        self.drone_api = drone_api
        self.update_frequency = update_frequency

    def run(self):
        """Interpolates the drone's position and orientation between flight plan events to produce smooth motion."""
        start_time = time.time()
        total_duration = self.flight_plan[-1]['timestamp']
        current_time = 0

        while current_time <= total_duration:
            lower_event = self.flight_plan[0]
            upper_event = self.flight_plan[-1]
            for i in range(len(self.flight_plan) - 1):
                if self.flight_plan[i]['timestamp'] <= current_time <= self.flight_plan[i+1]['timestamp']:
                    lower_event = self.flight_plan[i]
                    upper_event = self.flight_plan[i+1]
                    break

            fraction = 0 if upper_event['timestamp'] == lower_event['timestamp'] else \
                       (current_time - lower_event['timestamp']) / (upper_event['timestamp'] - lower_event['timestamp'])

            pos = interpolate_tuple(lower_event['position'], upper_event['position'], fraction)
            orient = interpolate_tuple(lower_event['orientation'], upper_event['orientation'], fraction)
            intent = lower_event.get("intent")
            speed = lower_event.get("speed")
            self.drone_api.update_position(pos, orient, state=lower_event.get("state"),
                                           show_state=True, intent=intent, speed=speed)

            time.sleep(self.update_frequency)
            current_time = time.time() - start_time

        print("Flight plan complete.")

if __name__ == "__main__":
    # === Option 2: Load flight plan from a QGroundControl mission file ===
    flight_plan = load_qgc_mission_plan("dnc_mp5.plan", default_speed_mps=15, default_dwell_time=2)
    
    # Print the intermediary flight plan dictionary for debugging.
    print("Intermediary Flight Plan from QGroundControl Mission File:")
    for item in flight_plan:
        print(item)
    
    # === Option 1: Alternatively, define flight plan inline (comment out Option 2 if not needed) ===
    # flight_plan = [
    #     {"timestamp": 0,  "state": "pre_takeoff",  "position": (-73.765000, 45.505000, 0), "orientation": (0, 0, 0), "speed": 15},
    #     {"timestamp": 10, "state": "takeoff",      "position": (-73.765000, 45.505000, 20), "orientation": (0, 0, 0), "speed": 15},
    #     {"timestamp": 20, "state": "ascend",       "position": (-73.764990, 45.505005, 40), "orientation": (5, 0, 0), "speed": 15},
    #     {"timestamp": 30, "state": "spiral",       "position": (-73.764980, 45.505010, 60), "orientation": (10, 2, 2), "intent": "circle around", "speed": 15},
    #     {"timestamp": 40, "state": "hover",        "position": (-73.764980, 45.505010, 60), "orientation": (10, 2, 2), "speed": 15},
    #     {"timestamp": 50, "state": "descend",      "position": (-73.764990, 45.505005, 30), "orientation": (5, 0, 0), "speed": 15},
    #     {"timestamp": 60, "state": "landing",      "position": (-73.765000, 45.505000, 0), "orientation": (0, 0, 0), "speed": 15}
    # ]
    
    # Initialize DroneAPI with custom label settings.
    drone_api = DroneAPI("Test Drone", model_scale=(0.005, 0.005, 0.005),
                          label_color="ff0000ff", label_bg_color="66ffffff",
                          label_offset=(0.000015, 0.000015, 500))
    
    controller = DroneController(drone_api, flight_plan, update_frequency=1)
    controller_thread = threading.Thread(target=controller.run)
    controller_thread.start()
    
    # === Optional: Explicit Update (this block is commented out) ===
    #
    # time.sleep(15)
    # print("[Explicit Update] Manual update to drone position and orientation.")
    # drone_api.update_position(
    #     position=(-73.764975, 45.505020, 45),
    #     orientation=(7, 1, 1),
    #     state="manual override",
    #     show_state=True,
    #     intent="adjust course",
    #     speed=15
    # )
    
    controller_thread.join()
