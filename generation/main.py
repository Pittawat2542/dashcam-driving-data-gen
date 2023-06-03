#!/usr/bin/env python

import subprocess
import time
import os
import shutil
import json
from datetime import datetime
from pathlib import Path
from sys import platform, executable
from utils.general import weighted_random, select_object_by_key, remove_identical_objects
from utils.generation import create_stat_file_if_not_existed, check_generation_completion, restart_carla_server, get_latest_file_path, create_round_log_file
from config import URBAN_MAP, HIGHWAY_MAP, RURAL_MAP, NUM_ANOMALY_INSTANCES, AGENT_BEHAVIORS, ANOMALIES, MAPS, WEATHERS, STATISTICS_FILE_PATH, NUM_VEHICLES, NUM_WALKERS, LOAD_MAP_SCRIPT_PATH, GENERATE_TRAFFIC_SCRIPT_PATH, AUTOMATIC_AGENT_SCRIPT_PATH, MAX_SPEED_LIMIT, SAFE_VEHICLE_DISTANCES


def main():
    is_done = run_generate()
    while not is_done:
        is_done = run_generate()
    print("Simulation is completed.")


def run_generate():
    is_linux = platform == 'linux' or platform == 'linux2'
    is_windows = platform == 'win32'

    start_time = datetime.now()

    restart_carla_server(is_linux, is_windows)
    time.sleep(15)

    stat_obj = None

    # Calculate map random weights

    maps_weights = [1] * len(MAPS)

    if os.path.exists(STATISTICS_FILE_PATH):
        with open(STATISTICS_FILE_PATH, "r") as file:
            stat_obj = json.loads(file.read())
        maps_weights = []
        for c_map in stat_obj["maps"]:
            maps_weights.append(0 if c_map["is_completed"] else 1)

    carla_map = weighted_random(MAPS, maps_weights)

    # Calculate weather random weights

    weathers_weights = [1] * len(WEATHERS)

    if stat_obj is not None:
        map_obj = select_object_by_key(stat_obj["maps"], "map", carla_map)
        weather_weights = []
        for weather in map_obj["weathers"]:
            weather_weights.append(0 if weather["is_completed"] else 1)

    weather = weighted_random(WEATHERS, weathers_weights)

    # Config agent parameters based on data generated so far

    is_safe_driving = False
    behavior = AGENT_BEHAVIORS[3]

    ignore_traffic_lights = True
    ignore_stop_signs = True
    ignore_vehicles = True
    has_wobbly_enabled = True

    if stat_obj is not None:
        map_obj = select_object_by_key(stat_obj["maps"], "map", carla_map)
        weather_obj = select_object_by_key(
            map_obj["weathers"], "weather", weather)
        if (
            weather_obj["anomalies"][ANOMALIES[0]] >= NUM_ANOMALY_INSTANCES
            and weather_obj["anomalies"][ANOMALIES[1]] >= NUM_ANOMALY_INSTANCES
            and weather_obj["anomalies"][ANOMALIES[2]] >= NUM_ANOMALY_INSTANCES
        ):
            ignore_vehicles = False

        if (
            weather_obj["anomalies"][ANOMALIES[3]] >= NUM_ANOMALY_INSTANCES
            and weather_obj["anomalies"][ANOMALIES[4]] >= NUM_ANOMALY_INSTANCES
        ):
            has_wobbly_enabled = False

        if weather_obj["anomalies"][ANOMALIES[5]] >= NUM_ANOMALY_INSTANCES:
            ignore_stop_signs = False

        if (
            weather_obj["anomalies"][ANOMALIES[6]] >= NUM_ANOMALY_INSTANCES
            and weather_obj["anomalies"][ANOMALIES[7]] >= NUM_ANOMALY_INSTANCES
            and weather_obj["anomalies"][ANOMALIES[8]] >= NUM_ANOMALY_INSTANCES
            and weather_obj["anomalies"][ANOMALIES[9]] >= NUM_ANOMALY_INSTANCES
        ):
            ignore_traffic_lights = False
            is_safe_driving = True

    if is_safe_driving:
        ignore_traffic_lights = ignore_stop_signs = ignore_vehicles = False
        if carla_map == URBAN_MAP:
            behavior = AGENT_BEHAVIORS[0]
        elif carla_map == HIGHWAY_MAP:
            behavior = AGENT_BEHAVIORS[1]
        elif carla_map == RURAL_MAP:
            behavior = AGENT_BEHAVIORS[2]

    # Config number of NPCs based on area type
    number_of_vehicles = NUM_VEHICLES[carla_map]
    number_of_walkers = NUM_WALKERS[carla_map]

    max_speed = MAX_SPEED_LIMIT[carla_map]
    safe_vehicle_distance = SAFE_VEHICLE_DISTANCES[carla_map]

    print(f'Map: {carla_map}')
    print(f'Weather: {weather}')
    print(f'Behavior: {behavior}')
    print(f'Max speed: {max_speed}')
    print(f'Safe vehicle distance: {safe_vehicle_distance}')
    print(f'Number of vehicles: {number_of_vehicles}')
    print(f'Number of walkers: {number_of_walkers}')
    print(f'Ignore traffic lights: {ignore_traffic_lights}')
    print(f'Ignore stop signs: {ignore_stop_signs}')
    print(f'Ignore vehicles: {ignore_vehicles}')
    print(f'Has wobbly enabled: {has_wobbly_enabled}')

    # Load selected map
    call_map_config_script = [LOAD_MAP_SCRIPT_PATH,
                              f"--map={carla_map}", f"--weather={weather}"]

    if is_windows:
        call_map_config_script.insert(0, executable)

    config_process = subprocess.Popen(
        call_map_config_script
    )
    time.sleep(5)

    # Generate NPCs
    call_traffic_script = [GENERATE_TRAFFIC_SCRIPT_PATH,
                           f"-n {number_of_vehicles}", f"-w {number_of_walkers}"]

    if is_windows:
        call_traffic_script.insert(0, executable)

    traffic_process = subprocess.Popen(
        call_traffic_script
    )
    time.sleep(3)

    # Start data generation
    call_automatic_script = [
        AUTOMATIC_AGENT_SCRIPT_PATH,
        "--filter=vehicle.tesla.model3",
        "--sync",
        "-a=Behavior",
        f"-b={behavior}",
        f"--weather={weather}",
        f"--map={carla_map}",
        f"--max-speed={max_speed}",
        f"--safe-vehicle-distance={safe_vehicle_distance}"
    ]

    if is_windows:
        call_automatic_script.insert(0, executable)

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

    # Post data generation
    label_folder_path = f"./_out/labels/{carla_map}/{weather}"
    label_file_path = get_latest_file_path(label_folder_path)
    data_folder_path = Path(str(label_file_path).replace(
        ".json", "").replace("labels", "data"))
    log_file_path = Path(str(label_file_path).replace("labels", "aux/logs"))

    file_count = 0
    for path in os.listdir(data_folder_path):
        if os.path.isfile(os.path.join(data_folder_path, path)):
            file_count += 1

    if file_count < 10 * 15:
        shutil.rmtree(data_folder_path)
        os.remove(label_file_path)
        return False

    with open(label_file_path, "r+") as file:
        label_obj = json.loads(file.read())

        if len(label_obj["events"]) == 0:
            shutil.rmtree(data_folder_path)
            os.remove(label_file_path)
            return False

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

    if not os.path.isfile(STATISTICS_FILE_PATH):
        create_stat_file_if_not_existed(
            MAPS, WEATHERS, ANOMALIES, STATISTICS_FILE_PATH)

    is_completed = check_generation_completion(
        NUM_ANOMALY_INSTANCES,
        STATISTICS_FILE_PATH,
        carla_map,
        weather,
        label_file_path,
        data_folder_path,
        log_file_path,
    )

    return is_completed


if __name__ == "__main__":
    main()
