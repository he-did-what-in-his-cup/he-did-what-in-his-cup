import cv2
from ultralytics import YOLO
from threading import Lock

#frame of the camera feed is 640 by 360 (width by length)

_latest_cords = None
_cords_lock = Lock()

def get_latest_cords():
    with _cords_lock:
        return _latest_cords


def run_tracker():
    global _latest_cords
    stream_url = "http://192.168.66.1:9527/videostream.cgi?loginuse=admin&loginpas=admin" #video address found through Chrome
    model = YOLO("yolo11n.pt") #contains the pretrained models learning weights
    cam = cv2.VideoCapture(stream_url) #video stream

    if not cam.isOpened(): #if cannot connect to camera then show this message
        raise RuntimeError("Camera stream could not be opened :(")
    reference_histogram = None #initially no reference shirt is saved 
    try:
        while True:
            coords = None
            success, frame = cam.read() #returns if the frames are read or not
            current_histogram = None #prevents the program from comparing an old shirt image when no person is detected
            if not success:
                with _cords_lock:
                    _latest_cords = None
                print("Could not read camera frame :(")#If the stream stops supplying images, exit the loop
                break
            results = model.track( 
                source = frame, #frame to analyze
                persist = True, #Retain tracking state between consecutive frames
                tracker = "bytetrack.yaml", #Use ByteTrack and its configuration
                classes = [0], #Keep only the pretrained model’s person class
                imgsz=416, #Use a smaller inference image size
                conf=0.5, #Filter detections using a confidence threshold of 0.5
                verbose = False #Suppress routine prediction output
            )
            boxed_frame = results[0].plot() #contains the result for this frame and creates an annotated image
            boxes = results[0].boxes #gets the boxes for the person detected (numerical detection information)
            if boxes is not None and len(boxes) >0: #Only calculate a shirt region when a person box exists
                largest_box = max(boxes, key = lambda box: float(box.xywh[0][2] * box.xywh[0][3])) #This is a temporary selection rule. It may switch to another person if their box becomes larger.
                x1, y1, x2, y2 = map(int, largest_box.xyxy[0].tolist()) #calculate the shirt rectangle
                coords = (x1,x2,y1,y2)
                box_width = x2 - x1
                box_height = y2 - y1
                shirt_x1 = x1 + int(0.15 * box_width)
                shirt_x2 = x1 + int(0.85 * box_width)
                shirt_y1 = y1 + int(0.25 * box_height)
                shirt_y2 = y1 + int(0.65 * box_height)
                frame_height, frame_width = frame.shape[:2]
                shirt_x1 = max(0, shirt_x1)
                shirt_y1 = max(0, shirt_y1)
                shirt_x2 = min(frame_width, shirt_x2)
                shirt_y2 = min(frame_height, shirt_y2)
                if shirt_x2 > shirt_x1 and shirt_y2 > shirt_y1: 
                    shirt_crop = frame[shirt_y1:shirt_y2, shirt_x1:shirt_x2] #crop the original frame, so drawn yellow lines do not contaminate the color measurements
                    hsv_shirt = cv2.cvtColor(shirt_crop, cv2.COLOR_BGR2HSV) #converts OpenCVs BGR colors into HSV
                    current_histogram = cv2.calcHist( #This builds a 30 × 32 table counting combinations of hue and saturation
                        [hsv_shirt],
                        [0, 1],
                        None,
                        [30, 32],
                        [0, 180, 0, 256]
                    )
                    cv2.normalize( #Normalization makes the bin values sum to approximately 1, allowing different-sized crops to be compared
                        current_histogram,
                        current_histogram,
                        alpha=1,
                        beta=0,
                        norm_type=cv2.NORM_L1
                    )


                    cv2.rectangle(
                        boxed_frame,
                        (shirt_x1, shirt_y1),
                        (shirt_x2, shirt_y2),
                        (0, 255, 255),  # Yellow in OpenCV's BGR format.
                        2
                    )
            
            if current_histogram is None:
                status = "No shirt region available"

            elif reference_histogram is None:
                status = "Press s to save target shirt"

            else:
                distance = cv2.compareHist(
                    reference_histogram,
                    current_histogram,
                    cv2.HISTCMP_BHATTACHARYYA
                )
                '''OpenCV’s Bhattacharyya comparison returns a distance: smaller means more similar distributions.
                We subtract it from 1 to make the displayed score increase with similarity.'''
                similarity = 1.0 - distance
                status = f"Shirt similarity: {similarity:.2f}"
            cv2.putText(
            boxed_frame,
            status,
            (10, 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 255),
            2   
        )
            matching_boxes = []
            if reference_histogram is not None and boxes is not None:
                h,w = frame.shape[:2]
                for box in boxes:
                    x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                    bw = x2-x1
                    bh = y2 - y1
                    left = max(0, x1 + int(0.15*bw))
                    right = min(w, x1 + int(0.85 * bw))
                    top = max(0,y1,+int(0.25*bh))
                    bottom = min(h,y1 + int(0.65 * bh))
                    if right <=left or bottom <=top:
                        continue
                    shirt = frame[top:bottom, left:right]
                    hsv = cv2.cvtColor(shirt, cv2.COLOR_BGR2HSV)
                    hist = cv2.calcHist(
                        [hsv], [0,1], None, [30,32], [0,180,0,256]
                    )
                    cv2.normalize(hist,hist,1,0,cv2.NORM_L1)
                    distance = cv2.compareHist(
                        reference_histogram, hist, cv2.HISTCMP_BHATTACHARYYA
                    )
                    score = 1.0 - distance
                    label = "MATCH" if score >=0.60 else "NO MATCH"
                    if label == "MATCH":
                        matching_boxes.append((x1,x2,y1,y2))
                    cv2.putText(
                        boxed_frame, f"{label}: {score:.3f}",
                        (left, max(18, top-5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2
                    )
            selected_coords = matching_boxes[0] if len(matching_boxes) == 1 else None 
            with _cords_lock:
                _latest_cords = selected_coords
            if selected_coords is not None:
                x1, x2, y1, y2 = selected_coords
                cv2.rectangle(boxed_frame, (x1, y1), (x2, y2), (0,255,0), 3)
                frame_width = frame.shape[1]
                target_center = (x1+x2)/2
                error = (target_center - frame_width/2) / (frame_width/2 )
                if error < -0.15:
                    direction = "LEFT"
                elif error > 0.15:
                    direction = "RIGHT"
                else:
                    direction = "CENTER"
                cv2.putText(boxed_frame, f"Target: {direction} error: {error:+.2f}", (10, frame.shape[0] - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0),2)
                
            cv2.imshow("Person tracking", boxed_frame)
            key = cv2.waitKey(1) & 0xFF

            if key == ord("s"):
                if current_histogram is not None:
                    reference_histogram = current_histogram.copy()
                    print("Target shirt colors saved.", flush=True)
                else:
                    print("Cannot save: no shirt region available.", flush=True)

            elif key == ord("r"):
                reference_histogram = None
                print("Reference cleared.", flush=True)

            elif key == ord("q"):
                break   
            # ''' s: saves current_histogram.copy() as an independent reference.
            #     r: clears the reference.
            #     q: exits the loop.
            #     flush=True makes printed messages appear promptly in Terminal.
            # '''
    finally:
        cam.release()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    run_tracker()