from psutil import process_iter, pid_exists
from os import kill
from sys import platform

def get_carla_server_pids():
    is_windows = platform == 'win32'
    is_linux = platform == 'linux' or platform == 'linux2'
    linux_process_name = "CarlaUE4-Linux-Shipping"
    windows_process_name = "CarlaUE4-Win64-Shipping.exe"
    windows_process_name_2 = "CarlaUE4.exe"

    pids = []
    for proc in process_iter(["pid", "name"]):
        if (is_linux and proc.info["name"] == linux_process_name) or (is_windows and proc.info['name'] == windows_process_name) or (is_windows and proc.info['name'] == windows_process_name_2):
            pids.append(proc.info["pid"])
            break

    return pids


def is_process_running(pid):
    if pid_exists(pid):
        return True

    return False


def terminate_process(pid):
    kill(pid, 15)