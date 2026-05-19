# just a trial script to test the os module
import subprocess

# use sqlmap in the terminal

# def os_execution(console, cmd):
#     # execute the command
#     p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=None, shell=True)
#     output_str = ""
#     while True:
#         output = p.stdout.readline()
#         if output:
#             console.print(output.decode("utf-8"), end="") if console else print(console)
#             output_str += output.decode("utf-8")
#         if output == b"" and p.poll() is not None:
#             console.print("------end of output------") if console else print(console)
#             break

#     return output_str
def os_execution(console, cmd):
    # execute the command
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=None, shell=True)
    output_str = ""
    while True:
        output = p.stdout.readline()
        if output:
            if console:
                console.print(output.decode("utf-8",errors = "replace"), end="")
            else:
                print(output.decode("utf-8"), end="")
            output_str += output.decode("utf-8", errors='replace')
        if output == b"" and p.poll() is not None:
            if console:
                console.print("------end of output------")
            else:
                print("------end of output------")
            break

    return output_str


if __name__ == "__main__":
    os_execution(None,'sqlmap -u \"http://127.0.0.1/sqli-labs-master/Less-1/?id=1\" --batch')