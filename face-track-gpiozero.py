print("===================================")
#print("%s %s using python2 and OpenCV2" % (progname, ver))
print("Loading Libraries  Please Wait ....")

import os
mypath=os.path.abspath(__file__)       # Find the full path of this python script
baseDir=mypath[0:mypath.rfind("/")+1]  # get the path location only (excluding script name)
baseFileName=mypath[mypath.rfind("/")+1:mypath.rfind(".")]
progName = os.path.basename(__file__)

# Read Configuration variables from config.py file
configFilePath = baseDir + "config.py"
from config import *

# import the necessary python libraries
import io
import time
import cv2
from threading import Thread
from gpiozero import Device, Servo, LED, Button
from tastatura_test import scankey 
import pantilthat
from gpiozero.pins.pigpio import PiGPIOFactory
from picamera2 import Picamera2
import requests
import numpy as np
import random
import math
import pickle
import face_recognition
import serial
import adafruit_fingerprint

Device.pin_factory = PiGPIOFactory()

door_unlock = LED(GPIOZERO_DOOR_PIN)

print("Closing the door ...")
door_unlock.off()
# If using with Linux/Raspberry Pi and hardware UART:
uart = serial.Serial("/dev/ttyS0", baudrate=57600, timeout=1)
# If using with Linux/Raspberry Pi 3 with pi3-disable-bt
#uart = serial.Serial("/dev/ttyAMA0", baudrate=57600, timeout=1)
finger = adafruit_fingerprint.Adafruit_Fingerprint(uart)

#Determine faces from encodings.pickle file model created from train_model.py
encodingsP = "encodings.pickle"
#use this xml file
cascade = "haarcascade_frontalface_default.xml"
# load the known faces and embeddings along with OpenCV's Haar
# cascade for face detection
print("[INFO] loading encodings + face detector...")
data = pickle.loads(open(encodingsP, "rb").read())
detector = cv2.CascadeClassifier(cascade)


pan_pin = GPIOZERO_PAN_PIN    # gpio pin for x AngularServo control below
tilt_pin = GPIOZERO_TILT_PIN  # gpio pin for y AngularServo control below

# Initialize gpiozero AngularServo settings.  Adjust min_angle and max_angle
# settings below for your particular servo setup per
# https://github.com/RPi-Distro/python-gpiozero

mid_x = (pan_max_right - pan_max_left)/2
mid_y = (pan_max_bottom - pan_max_top)/2

min_x = pan_max_left - mid_x
max_x = pan_max_right - mid_x
min_y = pan_max_top - mid_y
max_y = pan_max_bottom - mid_y

if debug:
    print("Angular Servo Settings for gpiozero")
    print("-----------------------------------")
    print("Horiz pan_pin=%i  min_angle=%i max_angle=%i" % ( pan_pin, min_x, max_x ))
    print("Vert tilt_pin=%i  min_angle=%i max_angle=%i" % ( tilt_pin, min_y, max_y ))

pan = Servo(pan_pin, min_pulse_width=0.5/1000, max_pulse_width=2.5/1000)
tilt = Servo(tilt_pin, min_pulse_width=0.5/1000, max_pulse_width=2.5/1000)

# Create Calculated Variables
cam_cx = CAMERA_WIDTH / 2
cam_cy = CAMERA_HEIGHT / 2
big_w = int(CAMERA_WIDTH * WINDOW_BIGGER)
big_h = int(CAMERA_HEIGHT * WINDOW_BIGGER)

# Setup haar_cascade variables
face_cascade = cv2.CascadeClassifier(fface1_haar_path)
frontalface = cv2.CascadeClassifier(fface2_haar_path)
profileface = cv2.CascadeClassifier(pface1_haar_path)

# Color data for OpenCV Markings
blue = (255,0,0)
green = (0,255,0)
red = (0,0,255)
#start password character
password_start_character = "*"
#end password character
password_end_character = "#"
#does the password started with start character
is_password_start = False
#does the password ended with end character
is_password_end = False
## the keys entered by the user
guess = []
#our secret pin, shhh do not tell anyone
secret_pin = ['1','2','3','4','5','6']

strpercentmatch = 0.0

currentname = ""

#-------------------------------------------------------------------------------------------
#function for setting up emails
def send_message(name, email, secret_pin):
    return requests.post(
        "https://api.eu.mailgun.net/v3/mg.kompjuter.de/messages",
        auth=("api", "e9b6f2af32bbabb234006f8b7e58a380-0f1db83d-7cc095de"),
        files = [("attachment", ("image.jpg", open("image.jpg", "rb").read()))],
        data={"from": "Excited User <mailgun@mg.kompjuter.de>",
            "to": ["donatellorm@gmail.com", email],
            "subject": "You have a visitor",
            "html": "<html>" + name + " is at your door. <br/> Your OTP code is " + ''.join(secret_pin) + "  </html>"})

##############################To check Pin #################
def checkPin(key_press):
    global is_password_start
    if key_press == password_end_character:
        print(guess)
        print(secret_pin)
        if guess == secret_pin:
        
            print("You got the secret pin correct")
            #led.value(1)
            time.sleep(3)
            #led.value(0)
        
            for x in range(0, len(guess) - 1):
                guess.pop()
            return True
        
        elif guess != secret_pin:
            print("Better luck next time")
            
        
             
    elif key_press == password_start_character:
        is_password_start = True
        
    
    elif is_password_start and key_press != password_start_character:
        guess.append(key_press)
        
    return False
#-------------------------------------------------------------------------------------------
def scankeys():
    is_password_entered = "#"
    while True:
        key_pressed = None
        while True:
            key_pressed = scankey()
            if key_pressed != None:
                print("before break while")
                break
        print("after break while")
        correct = checkPin(key_pressed)
        if correct == True:
            return True
        if key_pressed == password_end_character:
            break
        
    return False
#-------------------------------------------------------------------------------------------
def generateOTP() :
    # Declare a string variable  
    # which stores all string 
    string = '0123456789ABCD'
    OTP = ""
    length = len(string)
    rangepassword = random.randint(8, 12)
    for i in range(rangepassword) :
        OTP += string[math.floor(random.random() * length)]
    OTP = list(OTP)
    print("OTP= ", OTP)
    return OTP
#-------------------------------------------------------------------------------------------
class PiVideoStream:
    def __init__(self, resolution=(CAMERA_WIDTH, CAMERA_HEIGHT), framerate=CAMERA_FRAMERATE,
                 stream='main', rotation=0, hflip=CAMERA_HFLIP, vflip=CAMERA_VFLIP):
        # initialize the camera and stream
        self.camera = Picamera2()
        self.camera.video_configuration.transform.hflip = hflip
        self.camera.video_configuration.transform.vflip = vflip
        self.camera.video_configuration.main.size = resolution
        self.camera.video_configuration.main.format = 'RGB888'
        self.camera.configure("video")
        self.stream = stream
        self.array = None
        self.stopped = False
        self.camera.start()

    def start(self):
        # start the thread to read frames from the video stream
        t = Thread(target=self.update, args=())
        t.daemon = True
        t.start()
        return self

    def update(self):
        while self.stopped == False:
            self.array = self.camera.capture_array(self.stream)

    def read(self):
        # return the frame most recently read
        return self.array

    def stop(self):
        # indicate that the thread should be stopped
        self.stopped = True
#-------------------------------------------------------------------------------------------
class WebcamVideoStream:
    def __init__(self, CAM_SRC=WEBCAM_SRC, CAM_WIDTH=WEBCAM_WIDTH,
                 CAM_HEIGHT=WEBCAM_HEIGHT):
        """
        initialize the video camera stream and read the first frame
        from the stream
        """
        self.stream = CAM_SRC
        self.stream = cv2.VideoCapture(CAM_SRC)
        self.stream.set(3, CAM_WIDTH)
        self.stream.set(4, CAM_HEIGHT)
        (self.grabbed, self.frame) = self.stream.read()
        # initialize the variable used to indicate if the thread should
        # be stopped
        self.stopped = False

    def start(self):
        """ start the thread to read frames from the video stream """
        t = Thread(target=self.update, args=())
        t.daemon = True
        t.start()
        return self

    def update(self):
        """ keep looping infinitely until the thread is stopped """
        while True:
            # if the thread indicator variable is set, stop the thread
            if self.stopped:
                return
            # otherwise, read the next frame from the stream
            (self.grabbed, self.frame) = self.stream.read()

    def read(self):
        """ return the frame most recently read """
        return self.frame

    def stop(self):
        """ indicate that the thread should be stopped """
        self.stopped = True

#-----------------------------------------------------------------------------------------------
def get_fingerprint():
    """Get a finger print image, template it, and see if it matches!"""
    print("Waiting for image...")
    while finger.get_image() != adafruit_fingerprint.OK:
        pass
    print("Templating...")
    if finger.image_2_tz(1) != adafruit_fingerprint.OK:
        return False
    print("Searching...")
    if finger.finger_search() != adafruit_fingerprint.OK:
        return False
    return True
#-----------------------------------------------------------------------------------------------
def show_FPS(start_time, fps_count):
    if debug:
        if fps_count >= FRAME_COUNTER:
            duration = float(time.time() - start_time)
            FPS = float(fps_count / duration)
            print("show_FPS - Processing at %.2f fps last %i frames" %( FPS, fps_count))
            fps_count = 0
            start_time = time.time()
        else:
            fps_count += 1
    return start_time, fps_count

#-----------------------------------------------------------------------------------------------
def check_timer(start_time, duration):
    if time.time() - start_time > duration:
       stop_timer = False
    else:
       stop_timer = True
    return stop_timer

#-----------------------------------------------------------------------------------------------
def pan_goto(x, y):    # Move the pan/tilt to a specific location.
    # convert x and y 0 to 180 deg to -45 to + 45 coordinates
    # required for the gpiozero python servo setup

    # check maximum server limits and change if exceeded
    # These can be less than the maximum permitted
    if x <  pan_max_left:
        x = pan_max_left
    elif x > pan_max_right:
        x = pan_max_right

    if y < pan_max_top:
        y = pan_max_top
    elif y > pan_max_bottom:
        y = pan_max_bottom

    # convert and move pan servo
    servo_x = x - mid_x
    if servo_x > max_x:
        servo_x = max_x
    elif servo_x < min_x:
        servo_x = min_x
    pan.value = calculate_angle_servo(min_x, max_x, servo_x, -1, 1)
    time.sleep(pan_servo_delay)   # give the servo's some time to move

    # convert and move tilt servo
    servo_y = y - mid_y
    if servo_y > max_y:
        servo_y = max_y
    elif servo_y < min_y:
        servo_y = min_y
    tilt.value = calculate_angle_servo(min_y, max_y, servo_y, -1, -0.5)
    time.sleep(pan_servo_delay)   # give the servo's some time to move

    if verbose:
        print("pan_goto - Moved Camera to pan_cx=%i pan_cy=%i" % ( x, y ))
    return x, y

#-----------------------------------------------------------------------------------------------
def calculate_angle_servo(a, b, x, c, d):
    mapped_value = c + (((x - a)*(d-c))/(b - a))
    return mapped_value
#-----------------------------------------------------------------------------------------------
def pan_search(pan_cx, pan_cy):
    pan_cx = pan_cx + pan_move_x
    if pan_cx > pan_max_right:
        pan_cx = pan_max_left
        pan_cy = pan_cy + pan_move_y
        if pan_cy > pan_max_bottom:
            pan_cy = pan_max_top
    if debug:
        print("pan_search - at pan_cx=%i pan_cy=%i "
                            % (pan_cx, pan_cy))
    return pan_cx, pan_cy

#-----------------------------------------------------------------------------------------------
def motion_detect(gray_img_1, gray_img_2):
    motion_found = False
    biggest_area = MIN_AREA
    # Process images to see if there is motion
    differenceimage = cv2.absdiff(gray_img_1, gray_img_2)
    differenceimage = cv2.blur(differenceimage, (BLUR_SIZE,BLUR_SIZE))
    # Get threshold of difference image based on THRESHOLD_SENSITIVITY variable
    retval, thresholdimage = cv2.threshold(differenceimage, THRESHOLD_SENSITIVITY, 255, cv2.THRESH_BINARY)
    # Get all the contours found in the thresholdimage
    try:
        thresholdimage, contours, hierarchy = cv2.findContours( thresholdimage, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE )
    except:
        contours, hierarchy = cv2.findContours( thresholdimage, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE )
    if contours != ():    # Check if Motion Found
        for c in contours:
            found_area = cv2.contourArea(c) # Get area of current contour
            if found_area > biggest_area:   # Check if it has the biggest area
                biggest_area = found_area   # If bigger then update biggest_area
                (mx, my, mw, mh) = cv2.boundingRect(c)    # get motion contour data
                motion_found = True
        if motion_found:
            motion_center = (int(mx + mw/2), int(my + mh/2))
            if verbose:
                print("motion-detect - Found Motion at px cx,cy (%i, %i) Area w%i x h%i = %i sq px" % (int(mx + mw/2), int(my + mh/2), mw, mh, biggest_area))
        else:
            motion_center = ()
    else:
        motion_center = ()
    return motion_center

#-----------------------------------------------------------------------------------------------
def face_detect(image):
    # Look for Frontal Face
    ffaces = face_cascade.detectMultiScale(image, 1.2, 1)
    if ffaces != ():
        for f in ffaces:
            face = f
        if verbose:
            print("face_detect - Found Frontal Face using face_cascade")
    else:
        # Look for Profile Face if Frontal Face Not Found
        pfaces = profileface.detectMultiScale(image, 1.2, 1)  # This seems to work better than below
        # pfaces = profileface.detectMultiScale(image,1.3,4,(cv2.cv.CV_HAAR_DO_CANNY_PRUNING
        #                                                   + cv2.cv.CV_HAAR_FIND_BIGGEST_OBJECT
        #                                                   + cv2.cv.CV_HAAR_DO_ROUGH_SEARCH),(80,80))
        if pfaces != ():			# Check if Profile Face Found
            for f in pfaces:		# f in pface is an array with a rectangle representing a face
                face = f
            if verbose:
                print("face_detect - Found Profile Face using profileface")

        else:
            ffaces = frontalface.detectMultiScale(image, 1.2, 1)  # This seems to work better than below
            #ffaces = frontalface.detectMultiScale(image,1.3,4,(cv2.cv.CV_HAAR_DO_CANNY_PRUNING
            #                                                  + cv2.cv.CV_HAAR_FIND_BIGGEST_OBJECT
            #                                                  + cv2.cv.CV_HAAR_DO_ROUGH_SEARCH),(60,60))
            if ffaces != ():			# Check if Frontal Face Found
                for f in ffaces:		# f in fface is an array with a rectangle representing a face
                    face = f
                if verbose:
                    print("face_detect - Found Frontal Face using frontalface")
            else:
                face = ()
    return face

#-----------------------------------------------------------------------------------------------
#-------------------------------------------------------------------------------------------
def scan_fam_face(img_frame):
    global vs
    print("scan_fam_face") 
    strpercentmatch = ""
    currentname = None
    current = None
    currentknown = None
    # grab the frame from the threaded video stream and resize it
    # to 500px (to speedup processing)
    #frame = imutils.resize(img_frame, width=500)
    face_found = False
    # convert the input frame from (1) BGR to grayscale (for face
    # detection) and (2) from BGR to RGB (for face recognition)
    gray = cv2.cvtColor(img_frame, cv2.COLOR_BGR2GRAY)
    rgb = cv2.cvtColor(img_frame, cv2.COLOR_BGR2RGB)
    # detect faces in the grayscale frame
    rects = detector.detectMultiScale(gray, scaleFactor=1.1, 
        minNeighbors=5, minSize=(30, 30),
        flags=cv2.CASCADE_SCALE_IMAGE)
    # OpenCV returns bounding box coordinates in (x, y, w, h) order
    # but we need them in (top, right, bottom, left) order, so we
    # need to do a bit of reordering
    boxes = [(y, x + w, y + h, x) for (x, y, w, h) in rects]
    # compute the facial embeddings for each face bounding box
    encodings = face_recognition.face_encodings(rgb, boxes)
    names = []
    if len(encodings) == 0:
        print("GPIO 1")
        #GPIO.output(26, GPIO.LOW) #switch off
        #time.sleep(2.0)
        # loop over the facial embeddings
    for encoding in encodings:
        print("GPIO 2")  
        # attempt to match each face in the input image to our known
        # encodings
        matches = face_recognition.compare_faces(data["encodings"], encoding)
        name = "unknown"
        # check to see if we have found a match
        if True in matches:
            # find the indexes of all matched faces then initialize a
            # dictionary to count the total number of times each face
            # was matched
            matchedIdxs = [i for (i, b) in enumerate(matches) if b]
            counts = {}
            # loop over the matched indexes and maintain a count for
            # each recognized face face
            for i in matchedIdxs:
                name = data["names"][i]
                counts[name] = counts.get(name, 0) + 1
                # determine the recognized face with the largest number
                # of votes (note: in the event of an unlikely tie Python
                # will select first entry in the dictionary)
            name = max(counts, key=counts.get)
            y = np.array(data["names"])
            l = list(y)
            countnamedata = l.count(name)
            countnamecounts = counts.get(name, 0)
            print("countnamedata= ", countnamedata)
            print("countnamecounts= ", countnamecounts)
            percentmatch = round(((countnamecounts / countnamedata) * 100), 2)
                #print(name + " " + str(l.count(name)))
            print(name + " match " + str(percentmatch))
            strpercentmatch = " match " + str(percentmatch)
            name = max(counts, key=counts.get)   
            if name !="unknown" and percentmatch <= 50:
                name = "unknown"
            print("name= ", name)
            #If someone in your dataset is identified, print their name on the screen
            if currentname != name:
                currentname = name
                print("currentname= ", currentname)
        names.append(name)
        face_found = True
        print("name append")
        
    print("in draw")
        # OpenCV returns bounding box coordinates in (x, y, w, h) order
        # but we need them in (top, right, bottom, left) order, so we
        # need to do a bit of reordering
    boxes = [(y, x + w, y + h, x) for (x, y, w, h) in rects]
    # loop over the recognized faces
    #if rects != [] and names != []:
        #draw_rec_fam_face(rects, names, image)  
    #cv2.imshow('Smart lock door q quits', image)
        
    print("before face found return")
    print(rects)
    print(names)
    if face_found == True:
        print("face found")
        return rects, names
    print("empthy return")
    return [], []
#-------------------------------------------------------------------------------------------
def draw_rec_fam_face(rects, names, img_frame):
    print("in draw")
        # OpenCV returns bounding box coordinates in (x, y, w, h) order
        # but we need them in (top, right, bottom, left) order, so we
        # need to do a bit of reordering
    boxes = [(y, x + w, y + h, x) for (x, y, w, h) in rects]
    # loop over the recognized faces
    for ((top, right, bottom, left), name) in zip(boxes, names):
            # draw the predicted face name on the image - color is in BGR
        cv2.rectangle(img_frame, (left, top), (right, bottom),
            (0, 255, 225), 2)
        y = top - 15 if top - 15 > 15 else top + 15
        cv2.putText(img_frame, name, (left, y), cv2.FONT_HERSHEY_SIMPLEX,
            .8, (0, 255, 255), 2)
#-------------------------------------------------------------------------------------------
def face_track():
    global door_unlock
    global secret_pin
    global guess_password
    print("Closing the door ...")
    door_unlock.off()
    print("Initializing Pi Camera ....")
    if window_on:
        print("press q to quit opencv window display")
    else:
        print("press ctrl-c to quit SSH or terminal session")

    # Setup video stream on a processor Thread for faster speed
    if WEBCAM:
        vs = WebcamVideoStream().start()
        vs.CAM_SRC = WEBCAM_SRC
        vs.CAM_WIDTH = WEBCAM_WIDTH
        vs.CAM_HEIGHT = WEBCAM_HEIGHT
        print("Reading Stream from Web Camera  Wait ....")
        time.sleep(5.0)  # Let Webcam warm up  Increase if getting errors
    else:
        vs = PiVideoStream().start()   # Initialize video stream
        vs.camera.rotation = CAMERA_ROTATION
        vs.camera.hflip = CAMERA_HFLIP
        vs.camera.vflip = CAMERA_VFLIP
        print("Reading Stream from Pi Camera  Wait ....")
        time.sleep(2.0)    # Let camera warm up

    pan_cx = cam_cx
    pan_cy = cam_cy
    fps_counter = 0
    fps_start = time.time()

    # Initialize Timers for motion, face detect and pan/tilt search
    motion_start = time.time()
    face_start = time.time()
    pan_start = time.time()
    
    face_data = []
    names = []

    img_frame = vs.read()
    if WEBCAM:
        if (WEBCAM_HFLIP and WEBCAM_VFLIP):
            img_frame = cv2.flip(img_frame, -1)
        elif WEBCAM_HFLIP:
            img_frame = cv2.flip(img_frame, 1)
        elif WEBCAM_VFLIP:
            img_frame = cv2.flip(img_frame, 0)
    print("Position pan/tilt to (%i, %i)" % (pan_start_x, pan_start_y))
    pan_cx, pan_cy = pan_goto(pan_start_x, pan_start_y)   # Position Pan/Tilt to start position
    grayimage1 = cv2.cvtColor(img_frame, cv2.COLOR_BGR2GRAY)
    print("===================================")
    print("Start Tracking Motion, Look for Faces when motion stops ....")
    print("")
    still_scanning = True
    while still_scanning:
        motion_found = False
        face_found = False
        Nav_LR = 0
        Nav_UD = 0
        if show_fps:
            fps_start, fps_counter = show_FPS(fps_start, fps_counter)
        img_frame = vs.read()
        if WEBCAM:
            if (WEBCAM_HFLIP and WEBCAM_VFLIP):
                img_frame = cv2.flip(img_frame, -1)
            elif WEBCAM_HFLIP:
                img_frame = cv2.flip(img_frame, 1)
            elif WEBCAM_VFLIP:
                img_frame = cv2.flip(img_frame, 0)
        if check_timer(motion_start, timer_motion):  # Search for Motion and Track
            grayimage2 = cv2.cvtColor(img_frame, cv2.COLOR_BGR2GRAY)
            motion_center = motion_detect(grayimage1, grayimage2)
            grayimage1 = grayimage2  # Reset grayimage1 for next loop
            if motion_center != ():
                motion_found = True
                cx = motion_center[0]
                cy = motion_center[1]
                if debug:
                    print("face-track - Motion At cx=%3i cy=%3i " % (cx, cy))
                Nav_LR = int((cam_cx - cx) / 7)
                Nav_UD = int((cam_cy - cy) / 6)
                pan_cx = pan_cx - Nav_LR
                pan_cy = pan_cy - Nav_UD
                if debug:
                    print("face-track - Pan To pan_cx=%3i pan_cy=%3i Nav_LR=%3i Nav_UD=%3i " %
                          (pan_cx, pan_cy, Nav_LR, Nav_UD))
                # pan_goto(pan_cx, pan_cy)
                pan_cx, pan_cy = pan_goto(pan_cx, pan_cy)
                motion_start = time.time()
            else:
                face_start = time.time()
        elif check_timer(face_start, timer_face):
            # Search for Face if no motion detected for a specified time period
            face_data, names = scan_fam_face(img_frame)
            if len(face_data) != 0:
                face_found = True
                index_face = 0
                if "Vase" in names:
                    index_face = names.index("Vase")
                elif "Valentina" in names:
                    index_face = names.index("Valentina")
                elif "Done" in names:
                    index_face = names.index("Done")
                elif "unknown" in names:
                    index_face = names.index("unknown")
                (fx, fy, fw, fh) = face_data[index_face]
                cx = int(fx + fw/2)
                cy = int(fy + fh/2)
                Nav_LR = int((cam_cx - cx) /7 )
                Nav_UD = int((cam_cy - cy) /6 )
                pan_cx = pan_cx - Nav_LR
                pan_cy = pan_cy - Nav_UD
                if debug:
                    print("face-track - Found Face at pan_cx=%3i pan_cy=%3i Nav_LR=%3i Nav_UD=%3i " %
                          (pan_cx, pan_cy, Nav_LR, Nav_UD))
                pan_cx, pan_cy = pan_goto(pan_cx, pan_cy)
                face_start = time.time()
            else:
                pan_start = time.time()
        elif check_timer(pan_start, timer_pan):
            pan_cx, pan_cy = pan_search(pan_cx, pan_cy)
            pan_cx, pan_cy = pan_goto (pan_cx, pan_cy)
            img_frame = vs.read()
            if WEBCAM:
                if (WEBCAM_HFLIP and WEBCAM_VFLIP):
                    img_frame = cv2.flip(img_frame, -1)
                elif WEBCAM_HFLIP:
                    img_frame = cv2.flip(img_frame, 1)
                elif WEBCAM_VFLIP:
                    img_frame = cv2.flip(img_frame, 0)
            grayimage1 = cv2.cvtColor(img_frame, cv2.COLOR_BGR2GRAY)
            pan_start = time.time()
            motion_start = time.time()
        else:
            motion_start = time.time()

        if window_on:
            if face_found:
                #cv2.rectangle(img_frame,(fx,fy), (fx+fw,fy+fh), blue, LINE_THICKNESS)
                draw_rec_fam_face(face_data, names, img_frame)
                
            if motion_found:
                cv2.circle(img_frame, (cx,cy), CIRCLE_SIZE, green, LINE_THICKNESS)

            if WINDOW_BIGGER > 1:  # Note setting a bigger window will slow the FPS
                img_frame = cv2.resize( img_frame,( big_w, big_h ))

            cv2.imshow('Track q quits', img_frame)
                
        if face_found:
            if get_fingerprint():
                print("Detected #", finger.finger_id, "with confidence", finger.confidence)
                secret_pin = generateOTP()
                guess_password = []
                img_name = "image.jpg"
                name = "unknown"
                cv2.imwrite(img_name, img_frame)
                print('Taking a picture.')
                email = "done.gogov.1987.dg@gmail.com"
                if "Done" in names:
                    email = "done.gogov.1987.dg@gmail.com"
                    name = "Done"
                elif "Valentina" in names:
                    email = "valegogovadv@gmail.com"
                    name = "Valentina"
                elif "Vasil" in names:
                    email = "vasil.gogov119@gmail.com"
                    name = "Vasil"
                request = send_message(name, email, secret_pin)
                print ('Status Code: '+format(request.status_code)) #200 status code means email sent successfully
                        
                guess_password = scankeys()
                if guess_password == True:
                    print("GPIO")
                    print("tocno")
                    #GPIO.output(26, GPIO.HIGH) #switch off
                    door_unlock.on() #if on open the door
                    print("Sleeping 60 seconds before lock")
                    time.sleep(60.0)
                    door_unlock.off() #if off lock the door
                    #TO BE IMPLEMENTED LOCK AGAIN WITH RFID
                elif guess_password != True:
                    print("GPIO")
                    print("gresno")
                    #GPIO.output(26, GPIO.LOW) #switch off
                    door_unlock.off() #if off lock the door
                    time.sleep(60.0)
            else:
                print("Finger not found")
                face_data = []
                names = []
         # Close Window if q pressed while movement status window selected
        if cv2.waitKey(1) & 0xFF == ord('q'):
            vs.stop()
            cv2.destroyAllWindows()
            print("face_track - End Motion Tracking")
            still_scanning = False

#-----------------------------------------------------------------------------------------------
if __name__ == '__main__':
    try:
        face_track()
    except KeyboardInterrupt:
        print("")
        print("User Pressed Keyboard ctrl-c")
    finally:
        print("Closing gpiozero pan_pin=%i and tilt_pin=%i" % (pan_pin, tilt_pin))
        pan.close()
        tilt.close()
        print("")
        #print("%s %s Exiting Program" % (progName, progVer))



