import json
import subprocess
import shutil
import os
from pathlib import Path
from utils.general import select_object_by_key, is_uuid_v1, uuid_to_time, summarize_array_of_dicts
from utils.os import get_carla_server_pid, terminate_process

CARLA_SERVER_PATH_LINUX = "../../CarlaUE4.sh"
CARLA_SERVER_PATH_WINDOWS = "../../CarlaUE4.exe"

def create_stat_file_if_not_existed(maps, weathers, anomalies, stat_path):
    stat_obj = {"is_completed": False, "maps": []}

    for m in maps:
        map_obj = {"map": m, "is_completed": False, "weathers": []}

        for w in weathers:
            weather_obj = {"weather": w, "is_completed": False, "anomalies": {}}

            for a in anomalies:
                weather_obj["anomalies"][a] = 0
            map_obj["weathers"].append(weather_obj)

        stat_obj["maps"].append(map_obj)
    with open(stat_path, "w+") as file:
        file.write(json.dumps(stat_obj, indent=2))


def check_generation_completion(
    num_anomaly_instances,
    stat_path,
    carla_map,
    weather,
    label_file_path,
    data_folder_path,
    log_file_path,
):
    is_completed = False
    with open(stat_path, "r+") as file:
        with open(log_file_path, "r") as file2:
            log_obj = json.loads(file2.read())
            stat_obj = json.loads(file.read())

            map_obj = select_object_by_key(stat_obj["maps"], "map", carla_map)
            weather_obj = select_object_by_key(map_obj["weathers"], "weather", weather)

            only_completed_anomalies = []

            for event_obj in log_obj["data"]:
                if weather_obj["anomalies"][event_obj["event"]] >= num_anomaly_instances:
                    only_completed_anomalies.append(True)
                else:
                    only_completed_anomalies.append(False)
                weather_obj["anomalies"][event_obj["event"]] += event_obj["count"]

            # Remove round with only completed anomalies
            if all(only_completed_anomalies):
                for event_obj in log_obj["data"]:
                    weather_obj["anomalies"][event_obj["event"]] -= event_obj["count"]

                shutil.rmtree(data_folder_path)
                os.remove(label_file_path)
                os.remove(log_file_path)
                return is_completed

            # Update completion status of the weather
            if not weather_obj["is_completed"]:
                anomalies_completed = []
                for anomaly_key in weather_obj["anomalies"]:
                    anomalies_completed.append(
                        weather_obj["anomalies"][anomaly_key] >= num_anomaly_instances
                    )

                if all(anomalies_completed):
                    weather_obj["is_completed"] = True

            # Update completion status of the map
            if not map_obj["is_completed"]:
                weathers_completed = []
                for weather in map_obj["weathers"]:
                    weathers_completed.append(weather["is_completed"])

                if all(weathers_completed):
                    map_obj["is_completed"] = True

            # Update completion status of the generation
            if not stat_obj["is_completed"]:
                generation_completed = []
                for c_map in stat_obj["maps"]:
                    generation_completed.append(c_map["is_completed"])

                if all(generation_completed):
                    stat_obj["is_completed"] = True
                    is_completed = True

            file.seek(0)
            file.write(json.dumps(stat_obj, indent=2))
            file.truncate()

    return is_completed


def get_latest_file_path(file_path):
    files = os.listdir(file_path)

    uuid_files = [
        file for file in files if file.endswith(".json") and is_uuid_v1(file[:-5])
    ]

    if not uuid_files:
        return None

    sorted_files = sorted(
        uuid_files, key=lambda file: uuid_to_time(file[:-5]), reverse=True
    )
    latest_file = sorted_files[0]

    return Path(os.path.join(file_path, latest_file))

def restart_carla_server(is_linux, is_windows):
    carla_server_pid = get_carla_server_pid()

    if carla_server_pid is not None:
        terminate_process(carla_server_pid)

    if is_linux:
        carla_server_process = subprocess.Popen(
            [CARLA_SERVER_PATH_LINUX, "--opengl", "-fps=15"]
        )
    elif is_windows:
        carla_server_process = subprocess.Popen([CARLA_SERVER_PATH_WINDOWS, '-fps=15'])


def create_round_log_file(
    start_time,
    carla_map,
    weather,
    behavior,
    ignore_traffic_lights,
    ignore_stop_signs,
    ignore_vehicles,
    has_wobbly_enabled,
    label_file_path,
    log_file_path,
    end_time,
):
    os.makedirs(os.path.dirname(log_file_path), exist_ok=True)
    with open(log_file_path, "w") as file:
        with open(label_file_path, "r+") as file2:
            label_obj = json.loads(file2.read())
            log_obj = {
                "map": carla_map,
                "weather": weather,
                "round": log_file_path.split("/")[-1].replace(".json", ""),
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "agent": {
                    "vehicle_model": "vehicle.tesla.model3",
                    "agent_type": "Behavior",
                    "behavior": behavior,
                    "ignore_stop_signs": ignore_stop_signs,
                    "ignore_traffic_lights": ignore_traffic_lights,
                    "ignore_vehicles": ignore_vehicles,
                    "wobbly": has_wobbly_enabled,
                },
                "data": summarize_array_of_dicts(label_obj["events"]),
            }
            file.seek(0)
            file.write(json.dumps(log_obj, indent=2))
            file.truncate()