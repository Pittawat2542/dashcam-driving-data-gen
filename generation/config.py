from pathlib import Path

LOAD_MAP_SCRIPT_PATH = "./carla_scripts/load_map.py"
GENERATE_TRAFFIC_SCRIPT_PATH = "./carla_scripts/generate_traffic.py"
AUTOMATIC_AGENT_SCRIPT_PATH = "./automatic_control.py"

URBAN_MAP = "Town10HD"
HIGHWAY_MAP = "Town06"
RURAL_MAP = "Town07"

NUM_ANOMALY_INSTANCES = 3
NUM_WALKERS = {
    URBAN_MAP: 45,
    HIGHWAY_MAP: 21,
    RURAL_MAP: 19,
}
NUM_VEHICLES = {
    URBAN_MAP: 35,
    HIGHWAY_MAP: 59,
    RURAL_MAP: 3,
}

MAX_SPEED_LIMIT = {
    URBAN_MAP: 80,
    HIGHWAY_MAP: 120,
    RURAL_MAP: 90,
}

AGENT_BEHAVIORS = ["safe_urban", "safe_highway", "safe_rural", "unsafe"]
MAPS = [URBAN_MAP, HIGHWAY_MAP, RURAL_MAP]
WEATHERS = ["CloudyNoon", "CloudyNight", "HardRainNoon", "HardRainNight"]
ANOMALIES = [
        "collision__pedestrian",
        "collision__vehicle",
        "collision__other",
        "centerline_crossing",
        "road_edge_excursion",
        "stop_signs_missed",
        "speed_exceedance",
        "distance__traffic_lights",
        "distance__stop_signs",
        "distance__vehicles",
    ]

STATISTICS_FILE_PATH = Path("./_out/aux/stat.json")

