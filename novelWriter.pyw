import os
import sys

os.curdir = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.curdir, "lib"))

if __name__ == "__main__":
    import novelwriter
    novelwriter.main(sys.argv[1:])
