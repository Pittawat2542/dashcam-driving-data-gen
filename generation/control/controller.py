#!/usr/bin/env python

import subprocess
import time
import os
import shutil
import psutil
import random
import uuid
import json
from datetime import datetime, timedelta

URBAN_MAP = "Town10HD"
HIGHWAY_MAP = "Town06"
RURAL_MAP = "Town07"


def main():
    is_done = run_generate()
    while not is_done:
        is_done = run_generate()
    print("Simulation is completed.")


def run_generate():
    start_time = datetime.now()
    carla_server_pid = get_carla_server_pid()

    if carla_server_pid is not None:
        terminate_process(carla_server_pid)

    carla_server_process = subprocess.Popen(
        ["../../../CarlaUE4.sh", "--opengl", "-fps=15"]
    )
    time.sleep(10)

    NUM_INSTANCES = 3

    behaviors = ["safe_urban", "safe_highway", "safe_rural", "unsafe"]
    maps = [URBAN_MAP, HIGHWAY_MAP, RURAL_MAP]
    weathers = ["CloudyNoon", "CloudyNight", "HardRainNoon", "HardRainNight"]
    anomalies = [
        "collision__pedestrian",
        "collision__vehicle",
        "collision__other",
        "centerline_crossing",
        "road_edge_excrusion",
        "stop_signs_missed",
        "speed_exceedance",
        "distance__traffic_lights",
        "distance__stop_signs",
        "disntace__vehicles",
    ]

    stat_path = "./_out/aux/stat.json"
    stat_obj = None

    maps_weights = [1] * len(maps)
    weathers_weights = [1] * len(weathers)

    if os.path.exists(stat_path):
        with open(stat_path, "r") as file:
            stat_obj = json.loads(file.read())
        maps_weights = []
        for c_map in stat_obj["maps"]:
            maps_weights.append(0 if c_map["is_completed"] else 1)

    carla_map = weighted_random(maps, maps_weights)

    if stat_obj is not None:
        map_obj = select_object_by_key(stat_obj["maps"], "map", carla_map)
        weather_weights = []
        for weather in map_obj["weathers"]:
            weather_weights.append(0 if weather["is_completed"] else 1)

    weather = weighted_random(weathers, weathers_weights)

    is_safe_driving = False
    behavior = behaviors[3]

    ignore_traffic_lights = True
    ignore_stop_signs = True
    ignore_vehicles = True
    has_wobbly_enabled = True

    if stat_obj is not None:
        map_obj = select_object_by_key(stat_obj["maps"], "map", carla_map)
        weather_obj = select_object_by_key(map_obj["weathers"], "weather", weather)
        if (
            weather_obj["anomalies"][anomalies[0]] >= NUM_INSTANCES
            and weather_obj["anomalies"][anomalies[1]] >= NUM_INSTANCES
            and weather_obj["anomalies"][anomalies[2]] >= NUM_INSTANCES
        ):
            ignore_vehicles = False

        if (
            weather_obj["anomalies"][anomalies[3]] >= NUM_INSTANCES
            and weather_obj["anomalies"][anomalies[4]] >= NUM_INSTANCES
        ):
            has_wobbly_enabled = False

        if weather_obj["anomalies"][anomalies[5]] >= NUM_INSTANCES:
            ignore_stop_signs = False

        if (
            weather_obj["anomalies"][anomalies[6]] >= NUM_INSTANCES
            and weather_obj["anomalies"][anomalies[7]] >= NUM_INSTANCES
            and weather_obj["anomalies"][anomalies[8]] >= NUM_INSTANCES
            and weather_obj["anomalies"][anomalies[9]] >= NUM_INSTANCES
        ):
            ignore_traffic_lights = False
            is_safe_driving = True

    if is_safe_driving:
        ignore_traffic_lights = ignore_stop_signs = ignore_vehicles = False
        if carla_map == URBAN_MAP:
            behavior = behaviors[0]
        elif carla_map == HIGHWAY_MAP:
            behavior = behaviors[1]
        elif carla_map == RURAL_MAP:
            behavior = behaviors[2]

    number_of_vehicles = 20
    number_of_walkers = 10

    if carla_map == URBAN_MAP:
        number_of_vehicles = 35
        number_of_walkers = 45
    elif carla_map == HIGHWAY_MAP:
        number_of_vehicles = 59
        number_of_walkers = 21
    elif carla_map == RURAL_MAP:
        number_of_vehicles = 3
        number_of_walkers = 19

    config_process = subprocess.Popen(
        ["./config.py", f"--map={carla_map}", f"--weather={weather}"]
    )
    time.sleep(5)
    traffic_process = subprocess.Popen(
        ["./generate_traffic.py", f"-n {number_of_vehicles}", f"-w {number_of_walkers}"]
    )
    time.sleep(3)

    call_automatic_script = [
        "../automatic_control.py",
        "--filter=vehicle.tesla.model3",
        "--sync",
        "-a=Behavior",
        f"-b={behavior}",
        f"--weather={weather}",
        f"--map={carla_map}",
    ]

    if ignore_stop_signs:
        call_automatic_script.append("--ignore-stop-signs")
    if ignore_traffic_lights:
        call_automatic_script.append("--ignore-traffic-lights")
    if ignore_vehicles:
        call_automatic_script.append("--ignore-vehicles")
    if has_wobbly_enabled:
        call_automatic_script.append("--wobbly")

    agent_process = subprocess.Popen(call_automatic_script)

    while agent_process.poll() is None:
        pass
    traffic_process.kill()
    config_process.kill()

    label_folder_path = f"./_out/labels/{carla_map}/{weather}"
    label_file_path = get_latest_file_path(label_folder_path)
    data_folder_path = label_file_path.replace(".json", "").replace("labels", "data")
    log_file_path = label_file_path.replace("labels", "aux/logs")

    file_count = 0
    for path in os.listdir(data_folder_path):
        if os.path.isfile(os.path.join(data_folder_path, path)):
            file_count += 1

    if file_count < 10 * 15:
        shutil.rmtree(data_folder_path)
        os.remove(label_file_path)

    with open(label_file_path, "r+") as file:
        label_obj = json.loads(file.read())

        if len(label_obj["events"]) == 0:
            shutil.rmtree(data_folder_path)
            os.remove(label_file_path)

        label_obj["events"] = remove_identical_objects(label_obj["events"])
        file.seek(0)
        file.write(json.dumps(label_obj, indent=2))
        file.truncate()

    end_time = datetime.now()

    create_round_log_file(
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
    )

    if not os.path.isfile(stat_path):
        create_stat_file_if_not_existed(maps, weathers, anomalies, stat_path)

    is_completed = check_generation_completion(
        NUM_INSTANCES,
        stat_path,
        carla_map,
        weather,
        label_file_path,
        data_folder_path,
        log_file_path,
    )

    return is_completed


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
    NUM_INSTANCES,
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
                if weather_obj["anomalies"][event_obj["event"]] >= NUM_INSTANCES:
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
                        weather_obj["anomalies"][anomaly_key] >= NUM_INSTANCES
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


def weighted_random(values, weights):
    total_weight = sum(weights)
    normalized_weights = [w / total_weight for w in weights]

    r = random.random()

    cumulative_weight = 0.0
    for i in range(len(values)):
        cumulative_weight += normalized_weights[i]
        if r < cumulative_weight:
            return values[i]


def select_object_by_key(object_list, key, target_id):
    for obj in object_list:
        if obj[key] == target_id:
            return obj
    return None


def summarize_array_of_dicts(array):
    summary_dict = {}
    for item in array:
        if item.get("subtype", None) is not None:
            key = f'{item["event"]}__{item["subtype"]}'
        else:
            key = item["event"]
        if key in summary_dict:
            summary_dict[key] += 1
        else:
            summary_dict[key] = 1
    summary_array = [{"event": k, "count": v} for k, v in summary_dict.items()]
    return summary_array


def remove_identical_objects(array):
    unique_objects = []
    for obj in array:
        if obj not in unique_objects:
            unique_objects.append(obj)
    return unique_objects


def is_uuid_v1(uuid_str):
    try:
        uuid_obj = uuid.UUID(uuid_str, version=1)
        return str(uuid_obj) == uuid_str
    except ValueError:
        return False


def uuid_to_time(uuid_str):
    uuid_obj = uuid.UUID(uuid_str)
    timestamp = (uuid_obj.time - 0x01B21DD213814000) / 1e7

    time_delta = timedelta(seconds=timestamp)
    epoch = datetime(1970, 1, 1)
    time = epoch + time_delta

    return time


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

    return os.path.join(file_path, latest_file)


def get_carla_server_pid():
    pid = None
    for proc in psutil.process_iter(["pid", "name"]):
        if proc.info["name"] == "CarlaUE4-Linux-Shipping":
            pid = proc.info["pid"]
            break

    return pid


def is_process_running(pid):
    if psutil.pid_exists(pid):
        return True

    return False


def terminate_process(pid):
    os.kill(pid, 15)


if __name__ == "__main__":
    main()
