from robomation import *
from person_tracker import run_tracker, get_latest_cords
from threading import Thread


Thread(target=run_tracker, daemon=True).start()

beagle = Beagle(0)

beagle.lidar_power(True)
Utils.wait(2)
default_speed = 20
    
front_distances = []
front_distances.append(beagle.lidar_directions('front'))
feed_width = 640
feed_length = 360 
left_space = 640 / 2
right_space = 640 / 2
diff = 0
while True:
	coords = get_latest_cords()
	if coords is None:
		print("no coords available")
	elif coords is not None:
		shirt_x1, shirt_x2, shirt_y1, shirt_y2 = coords
		print("shirt xs: ", shirt_x1, shirt_x2, "shirt ys", shirt_y1, shirt_y2)
	
	# record the last 20 distances

	front = beagle.lidar_directions('front')
	if front_distances[-1] != front:
		front_distances.append(front)
		if len(front_distances) >= 20:
			front_distances.pop(0)

	# close range safety
	left_corner       = beagle.lidar_value(45)
	right_corner      = beagle.lidar_value(360-45)
	left              = beagle.lidar_value(90)
	right             = beagle.lidar_value(360-90)
	corner_threshold  = 120
	side_threshold    = 80
	if left_corner <= corner_threshold or right_corner <= corner_threshold or left <= side_threshold or right <= side_threshold:
		print("In the tight threshold statement")
		if left_corner <= corner_threshold or left <= side_threshold:
			beagle.set_wheel_speed('left', 10)
			beagle.set_wheel_speed('right', -5)
		elif right_corner <= corner_threshold or right <= side_threshold:
			beagle.set_wheel_speed('left', -5)
			beagle.set_wheel_speed('right', 10)
		else:
			print("in the else case of the threshold")
	else: 
		beagle.set_wheel_speed('both', default_speed)
	# camera feed with person detected
	
	if coords:
		left_space = shirt_x1
		right_space = feed_width - shirt_x2
		diff = abs(left_space - right_space)
	

	print(front)
	if front <= 750 : #originally 750
		print(" in the front less than 750 mm statement")
		arr = beagle.read(beagle.LIDAR_ARRAY)
		for i in range(1, 45):
			left  = i
			right = 360 - i
			threshold = 1000
			if arr[left] >= threshold or arr[right] >= threshold:
				print('angle: ', i, 'left dist: ', arr[left], 'right dist: ', arr[right])
				if arr[left] >= threshold:
					beagle.set_wheel_speed('left', default_speed - 10)
					beagle.set_wheel_speed('right', default_speed + 10)
					print(beagle.wheel_speed('left'), ', ', beagle.wheel_speed('right'))
					break
				elif arr[right] > threshold:
					beagle.set_wheel_speed('left', default_speed + 10)
					beagle.set_wheel_speed('right', default_speed - 10)
					print(beagle.wheel_speed('left'), ', ', beagle.wheel_speed('right'))
					break
				else:
					print("this is doing something else")
	# camera part 
	
	elif coords and diff >= 10: # if the difference between the right empty space and the left empty, should be ratioed according to the person in the view
		print("diff: ", diff)
		if left_space > right_space:
			beagle.set_wheel_speed('right', 2)
			beagle.set_wheel_speed('left', -2)
		elif left_space < right_space:
			beagle.set_wheel_speed('left', 2)
			beagle.set_wheel_speed('right', -2)
		else:
			print("no diff")
	
	else:
		beagle.set_wheel_speed('both', default_speed)
	

