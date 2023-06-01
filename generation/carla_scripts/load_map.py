#!/usr/bin/env python

import glob
import os
import sys

try:
    sys.path.append(glob.glob('../carla/dist/carla-*%d.%d-%s.egg' % (
        sys.version_info.major,
        sys.version_info.minor,
        'win-amd64' if os.name == 'nt' else 'linux-x86_64'))[0])
except IndexError:
    pass

import carla

import argparse

def main():
    argparser = argparse.ArgumentParser(
        description=__doc__)
    argparser.add_argument(
        '--host',
        metavar='H',
        default='127.0.0.1',
        help='IP of the host server (default: 127.0.0.1)')
    argparser.add_argument(
        '-p', '--port',
        metavar='P',
        default=2000,
        type=int,
        help='TCP port to listen to (default: 2000)')
    
    argparser.add_argument(
        '-m', '--map',
        metavar='MAP',
        choices=['Town06', 'Town10HD', 'Town07'],
        default='Town10HD'
    )
    argparser.add_argument(
        '-w', '--weather',
        metavar='WEATHER',
        choices=['CloudyNoon', 'HardRainNoon', 'CloudyNight', 'HardRainNight'],
        default='CloudyNoon'
    )

    args = argparser.parse_args()

    client = carla.Client(args.host, args.port)
    client.set_timeout(10.0)

    world = client.load_world(args.map)
    world.set_weather(getattr(carla.WeatherParameters, args.weather))

if __name__ == '__main__':

    try:
        main()
    except KeyboardInterrupt:
        pass
    finally:
        print('Loaded')
