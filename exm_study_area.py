from nrc_cesium_lib.study_area import StudyArea

# Create a study area
area = StudyArea(name="C-UAS scenario Area", center=(-73.567, 45.501))

# Initialize KML in Cesium
area.create_kml()

# Add a polygon boundary with **dashed yellow lines**
area.add_boundary([
    (-73.570, 45.515),  # Top Left
    (-73.555, 45.525),  # Top Right
    (-73.540, 45.515),  # Mid-Right
    (-73.540, 45.495),  # Bottom-Right
    (-73.555, 45.485),  # Bottom Left
    (-73.570, 45.495),  # Mid-Left
    (-73.570, 45.515)   # Close the loop
])
# Move the camera to focus on the study area **perpendicular to the ground**
area.focus()

# Refresh study area
kml_content = area.refresh()
print(kml_content)
