#import RPi.GPIO as GPIO
import time
from gpiozero import Device, Servo, LED, Button

#GPIO.setmode(GPIO.BCM)
# Create a map between keypad buttons and characters
matrix_keys = [['1', '2', '3', 'A'],
               ['4', '5', '6', 'B'],
               ['7', '8', '9', 'C'],
               ['*', '0', '#', 'D']]

## the keys entered by the user
guess = []
#our secret pin, shhh do not tell anyone
secret_pin = ['1','2','3','4','5','6']

# PINs according to schematic - Change the pins to match with your connections
keypad_rows = [18,23,24,25]
keypad_columns = [4,17,27,22]

# Create two empty lists to set up pins ( Rows output and columns input )
col_pins = []
row_pins = []

# Loop to assign GPIO pins and setup input and outputs
#GPIO.setup(keypad_rows,GPIO.OUT)
keypad_rows[0] = LED(18)
keypad_rows[1] = LED(23)
keypad_rows[2] = LED(24)
keypad_rows[3] = LED(25)
#GPIO.setup(keypad_columns,GPIO.IN, pull_up_down=GPIO.PUD_DOWN)
keypad_columns[0] = Button(4, active_state=True)
keypad_columns[1] = Button(17, active_state=True)
keypad_columns[2] = Button(27, active_state=True)
keypad_columns[3] = Button(22, active_state=True)
##############################Scan keys ####################
    
print("Please enter a key from the keypad")
    
def scankey():
    for row in range(4):
        #GPIO.output(keypad_rows[row], GPIO.HIGH) #switch on
        keypad_rows[row].on()
        for col in range(4):
            #if GPIO.input(keypad_columns[col]) == GPIO.HIGH:
            if keypad_columns[col].is_pressed:
                print("You have pressed:", matrix_keys[row][col], keypad_columns[col])
                key_press = matrix_keys[row][col]
                #guess.append(key_press)
                time.sleep(0.2)
                return key_press
            #if len(guess) == 6:
                #checkPin(guess)
                
                
                #for x in range(0,6):
                    #guess.pop()
                    
        #GPIO.output(keypad_rows[row], GPIO.LOW) #switch off
        keypad_rows[row].off()

while True:
    scankey()