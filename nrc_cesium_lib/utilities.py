import requests
from nrc_cesium_lib.config import API_BASE_URL

class CesiumUtilities:
    """Utility functions to interact with Cesium API."""

    @staticmethod
    def clear_all_kmls():
        """
        Deletes all stored KML files and clears the Cesium map.
        """
        response = requests.delete(f"{API_BASE_URL}/clear-kmls")

        if response.status_code == 200:
            print("✅ All KMLs and map layers cleared successfully.")
        else:
            print(f"❌ Error clearing KMLs: {response.text}")

    @staticmethod
    def list_all_kmls():
        """
        Lists all available KML files stored in memory.
        """
        response = requests.get(f"{API_BASE_URL}/list-kmls")

        if response.status_code == 200:
            kml_list = response.json()
            print(f"📂 Available KMLs: {kml_list}")
            return kml_list
        else:
            print(f"❌ Error listing KMLs: {response.text}")
            return None

    @staticmethod
    def refresh_map():
        """
        Refreshes the Cesium map by listing all active KMLs.
        """
        kmls = CesiumUtilities.list_all_kmls()
        if kmls:
            print("🔄 Map refreshed with the following KML files:")
            for kml in kmls:
                print(f" - {kml['id']}")
        else:
            print("⚠️ No KMLs found to refresh.")

    @staticmethod
    def list_all_kmls_content():
        """Lists all stored KMLs and dumps their full content."""
        response = requests.get(f"{API_BASE_URL}/list-kmls-with-content")
        if response.status_code == 200:
            kml_data = response.json()
            print("\n📜 **Full KML Dump:**")
            for entry in kml_data:
                print(f"\n🔹 **KML ID:** {entry['id']}")
                print("📄 **Content:**")
                print(entry["content"])
                print("-" * 60)  # Separator
        else:
            print(f"❌ Error retrieving KML contents: {response.text}")