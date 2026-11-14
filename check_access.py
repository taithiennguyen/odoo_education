import os

p = r"D:\ERP_EDUCATION\custom_addons"

with open(r"D:\ERP_EDUCATION\system_access_check.txt", "w") as f:
    f.write("EXISTS: " + str(os.path.exists(p)) + "\n")
    f.write("IS_DIRECTORY: " + str(os.path.isdir(p)) + "\n")
    f.write("READABLE: " + str(os.access(p, os.R_OK)) + "\n")
    f.write("CONTENTS: " + str(os.listdir(p)) + "\n")
