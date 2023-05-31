from random import random
from uuid import UUID
from datetime import datetime, timedelta

def weighted_random(values, weights):
    total_weight = sum(weights)
    normalized_weights = [w / total_weight for w in weights]

    r = random()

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
        uuid_obj = UUID(uuid_str, version=1)
        return str(uuid_obj) == uuid_str
    except ValueError:
        return False


def uuid_to_time(uuid_str):
    uuid_obj = UUID(uuid_str)
    timestamp = (uuid_obj.time - 0x01B21DD213814000) / 1e7

    time_delta = timedelta(seconds=timestamp)
    epoch = datetime(1970, 1, 1)
    time = epoch + time_delta

    return time