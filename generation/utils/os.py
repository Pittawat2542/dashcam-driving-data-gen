from psutil import process_iter, pid_exists
from os import kill
from sys import platform

def get_carla_server_pid():
    is_linux = platform == 'linux' or platform == 'linux2'
    linux_process_name = "CarlaUE4-Linux-Shipping"
    windows_process_name = "CarlaUE4-Win64-Shipping.exe"
    is_windows = platform == 'win32'

    pid = None
    for proc in process_iter(["pid", "name"]):
        if (is_linux and proc.info["name"] == linux_process_name) or (is_windows and proc.info['name'] == windows_process_name):
            pid = proc.info["pid"]
            break

    return pid


def is_process_running(pid):
    if pid_exists(pid):
        return True

    return False


def terminate_process(pid):
    kill(pid, 15)