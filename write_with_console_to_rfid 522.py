import RPi.GPIO as GPIO
from mfrc522 import SimpleMFRC522

reader = SimpleMFRC522()

id = reader.read_id()
print(id)
#print(text)
GPIO.cleanup() 