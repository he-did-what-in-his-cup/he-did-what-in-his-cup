from robomation import *
from person_tracker import run_tracker, get_latest_cords
from threading import Thread
import time



beagle = Beagle(0)

frame_size = [640, 360]

beagle.lidar_power(True)
Utils.wait(2)
Thread(target=run_tracker, daemon=True).start()


follow_speed = 15
target_height = 150
height_tol = 12
obstacle_stop = 400

# pseudo code

# make sure that you are in a safe space where the robot is not bumping into anything 

def stop():
    beagle.set_wheel_speed('both', 0)

# is a person detected? if so, then try to keep the person in the center of the feed

def center(coords, speed):
    x1, x2, y1, y2 = coords
    left_space = x1
    right_space = frame_size[0] - x2
    diff = right_space - left_space
    threshold = (left_space + right_space) / 12

    par_speed = max(1, abs(speed) // 10) if speed != 0 else 0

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

def follow(coords, speed, target_height, tolerance=12):
    # first in the code, set a baseline for how big the rectangle should be
    # then, if the rectangle gets a bit too small, over some threshold, then we start moving forward
    if coords is None:
        print("Person not detected, stopping...")
        beagle.set_wheel_speed('both', 0)
        return
    x1, x2, y1, y2 = coords
    person_height = y2 - y1

    if person_height <= 0:
        beagle.set_wheel_speed("both", 0)
        return
    
    if person_height < target_height - tolerance:
        # person looks too small, move forward and center
        center(coords, speed)
    else:
        # at the target distance, or possibly too close: stop
        beagle.set_wheel_speed("both", 0)

def front_distance(scan):
    if scan is None or len(scan) < 360:
        return None

    front_angles = list(range(0,16)) + list(range(345,360))
    return min(scan[angle] for angle in front_angles)

def sector_min(scan, start, end):
    return min(scan[a % 360] for a in range(start, end))

def get_lidar_distance(scan):
    if scan is None or len(scan) < 360:
        return None

    front = min(sector_min(scan, 345, 360), sector_min(scan, 0, 16))
    left_path  = sector_min(scan, 20, 80)
    right_path = sector_min(scan, 280, 340)
    left_side  = sector_min(scan, 80, 101)
    right_side = sector_min(scan, 260, 281)
    return front, left_path, right_path, left_side, right_side

def smooth_turn(direction, base_speed, steer=4):
    base_speed = int(base_speed)
    inner = max(1, base_speed - steer)
    outer = min(100, base_speed + steer)

    if direction == "left":
        beagle.set_wheel_speed("left", inner)
        beagle.set_wheel_speed("right", outer)
    else:  # right
        beagle.set_wheel_speed("left", outer)
        beagle.set_wheel_speed("right", inner)

mode = "FOLLOW"
avoid_side = None
avoid_stage = "TURN"
avoid_started = 0
pass_started = 0
side_obstacle_seen = False
search_started = 0

turn_clear = 800
side_near = 700
side_passed = 1000
hard_side_stop = 250
obstacle_avoid = 900
safety_stop = 250

try:
    while True:
        now = time.monotonic()
        coords = get_latest_cords()
        scan = beagle.read(beagle.LIDAR_ARRAY)
        readings = get_lidar_distance(scan)

        if readings is None:
            print("LiDAR data unavailable, stopping...")
            stop()
            mode = "BLOCKED"

        else:
            front, left_path, right_path, left_side, right_side = readings
            if front <= safety_stop:
                print("Emergency distance reached, stopping...")
                stop()
                mode = "BLOCKED"
            elif mode == "FOLLOW":
                if coords is None:
                    stop()

                else:
                    _, _, y1, y2 = coords
                    person_height = y2 - y1

                    if person_height >= target_height - height_tol:
                        # person is at the target size or closer
                        stop()

                    elif front <= obstacle_avoid:
                        # pick the side with more measured clearance
                        if max(left_path, right_path) < turn_clear:
                            print("No clear route, stopping...")
                            mode = "BLOCKED"
                            stop()
                        else:
                            avoid_side = (
                                "left" if left_path >= right_path else "right"
                            )
                            avoid_stage = "TURN"
                            avoid_started = now
                            side_obstacle_seen = False
                            mode = "AVOID"

                    else:
                        follow(coords, follow_speed, target_height, height_tol)

            elif mode == "AVOID":
                if now - avoid_started > 8:
                    print("Avoidance timed out, stopping...")
                    mode = "BLOCKED"
                    stop()

                elif avoid_stage == "TURN":
                    clear_in_turn_direction = (
                        left_path if avoid_side == "left" else right_path
                    )

                    if clear_in_turn_direction < turn_clear:
                        mode = "BLOCKED"
                        stop()

                    elif front > turn_clear:
                        # the robot has turned to a clearer path
                        avoid_stage = "PASS"
                        pass_started = now

                    else:
                        smooth_turn(avoid_side, 10, steer=4)

                elif avoid_stage == "PASS":
                    # if turning left, the obstacle should be on the right side
                    obstacle_side = (
                        right_side if avoid_side == "left" else left_side
                    )

                    if obstacle_side <= hard_side_stop:
                        print("Too close to obstacle, stopping...")
                        mode = "BLOCKED"
                        stop()

                    elif front <= obstacle_stop:
                        # another obstruction is ahead, turn toward the same side
                        avoid_stage = "TURN"

                    else:
                        if obstacle_side <= side_near:
                            side_obstacle_seen = True

                        if (
                            side_obstacle_seen
                            and obstacle_side >= side_passed
                            and now - pass_started > 0.4
                        ):
                            print("Obstacle passed, searching for person")
                            mode = "REACQUIRE"
                            search_started = now
                        elif now - pass_started > 3:
                            print("Could not confirm obstacle was passed, stopping...")
                            mode = "BLOCKED"
                            stop()
                        else:
                            # move forward slowly, checking LiDAR again next loop
                            smooth_turn(avoid_side, follow_speed // 2, steer=3)

            elif mode == "REACQUIRE":
                if coords is not None:
                    print("Person reacquired")
                    mode = "FOLLOW"

                elif now - search_started > 12:
                    print("Person not found, stopping...")
                    mode = "BLOCKED"
                    stop()

                elif min(scan) > turn_clear:
                    # search back toward the person's previous direction
                    search_direction = (
                        "right" if avoid_side == "left" else "left"
                    )
                    smooth_turn(search_direction, 8, steer=3)

                else:
                    stop()

            else:  # BLOCKED
                stop()

        time.sleep(0.1)
except KeyboardInterrupt:
    pass
finally:
    stop()
    beagle.lidar_power(False)
    