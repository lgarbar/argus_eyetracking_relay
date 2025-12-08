import tkinter as tk
import subprocess
import os

def run_script():
    script_path = r"C:\Users\AP-CNL\Desktop\AP-CNL\client.py"
    try:
        subprocess.run(["python", script_path], check=True)
    except subprocess.CalledProcessError as e:
        print(f"An error occurred: {e}")

# Create the main window
root = tk.Tk()
root.title("Calibration Tool")

# Create a button that runs the script
calibrate_button = tk.Button(root, text="Calibrate", command=run_script)
calibrate_button.pack(pady=20)

# Run the GUI event loop
root.mainloop()
