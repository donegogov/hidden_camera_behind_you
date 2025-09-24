from gpiozero import Button,LEDBoard
import time

keys = ["1","2","3","A","4","5","6","B","7","8","9","C","*","0","#","D"]
out = "test"
# Initialize the columns
col1 = Button( 4,pull_up=True)
col2 = Button(17,pull_up=True)
col3 = Button(27,pull_up=True)
col4 = Button(22,pull_up=True)
columns = [col1,col2,col3,col4]

# initialise the rows
rows = LEDBoard(18,23,24,25)
for row in rows:
    row.on()

def scan_keys():
    global out,columns,keys,rows
    out = ""
    for row in range(0,4):
        rows[row].off()
        for col in range(0,4):
            if columns[col].is_pressed:
                out = keys[(row*4) + col]
        rows[row].on()
        
while True:
    scan_keys()
    if out != "":
        print (out)
        time.sleep(0.5)