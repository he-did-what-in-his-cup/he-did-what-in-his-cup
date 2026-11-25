from robomation import *
from person_tracker import run_tracker, get_latest_cords
from threading import Thread


Thread(target=run_tracker, daemon=True).start()

beagle = Beagle(0)

frame_size = [640, 360]

beagle.lidar_power(True)
Utils.wait(2)

# pseudo code

# make sure that you are in a safe space where the robot is not bumping into anything 

def safety():
    pass

# is a person detected? if so, then try to keep the person in the center of the feed

def center(coords, speed):
    x1, x2, y1, y2 = coords
    left_space = x1
    right_space = frame_size[0] - x2
    diff = right_space - left_space
    threshold = (left_space + right_space) / 12
    par_speed = speed // 10
    if diff > threshold: # right has more space, so you want to shift the person to the right
        print('adjusting right')
        beagle.set_wheel_speed('left', speed + par_speed)
        beagle.set_wheel_speed('right', speed - par_speed)
    elif diff < 0 and (diff * -1) > threshold:
        print('adjusting left')
        beagle.set_wheel_speed('left', speed - par_speed)
        beagle.set_wheel_speed('right', speed + par_speed)
    elif abs(diff) <= threshold:
        print('centered')
        beagle.set_wheel_speed('both', speed)
    else:
        print("something is wrong in center")

# if the person gets too small, then start moving forward

def follow():
    # first in the code, set a baseline for how big the rectangle should be
    # then, if the rectangle gets a bit too small, over some threshold, then we start moving forward
