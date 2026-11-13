from robomation import *

beagle = Beagle(0) # comment out when running

# 
def not_repeat_dist(current_distance, distance):
    if distance != current_distance:
        distance = current_distance
        return current_distance
    else:
        return

# if front detect something, then go around an obstacle
# if the sensor detects something that is less than half a meter infront of the robot, then scans left front and right front, then picks the lower value, 
# then goes in that direction to go around the obstacle

def in_place_turn(beagle):
    # take the minimum of the left or the right front of the robot, then choose the closer one because it would be easier to get to
    lf = beagle.lidar_directions('left_front')
    rf = beagle.lidar_directions('right_front')
    front = beagle.lidar_value(0)

    if lf <= rf:
        # turn until the front is reading greater than 1 meter
        while front <= 1000:
            beagle.turn_degree('left', 10)
            front = beagle.lidar_value(0)
            print("distance in the front: ", front)
    else:
        while front <= 1000:
            beagle.turn_degree('right', 10)
            front = beagle.lidar_value(0)
            print("distance in the front: ", front)
    print("distance is greater than 1 meter: ", front)



def smooth_avoidance():
    arr = beagle.read(beagle.LIDAR_ARRAY)
    heading = beagle.magnetometer('x')
    for i in range(1,61):
        if arr[i] and arr[i] != 65535 and arr[360-i] and arr[360-i] != 65535:
            if arr[i] >= 500 :
                beagle.turn_degree('right', i)
                beagle.move_distance(arr[i-1] + 50, 'mm')
                # can be replaced by a for loop of add the wheel speed to the left wheel until it reaches the desired heading 
                # or until the lidar detects the 0 heading with distance > some value 
                beagle.turn_degree('left', abs(heading - beagle.magnetometer('x')))
                break
            if arr[360-i]
        else:
            print("distance is not valid")

#returns the angle error
def adjust():
    angle = beagle.gyroscope('x') # reads the angle of the current heading
    # if it is not going straight, adjust itself (later compare to the center of the tracked person, always puts the person
    # in the middle of the ka-mu-ra view)
    angle    