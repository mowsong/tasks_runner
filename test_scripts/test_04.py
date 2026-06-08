import sys
import time
import argparse

from pathlib import Path

# get the script name and path for logging
script_name = Path(__file__).stem
script_path = Path(__file__).parent.resolve()

# log to the console and file (append)
import logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s', handlers=[
    logging.FileHandler(f"{script_path}/{script_name}.log", mode='a'),
    logging.StreamHandler()
])

def main(args):
    logging.info(f"Running {__file__}...")
    
    parser = argparse.ArgumentParser(description='Test script with command line arguments')
    parser.add_argument('--iterations', type=int, default=5, help='Number of test iterations')
    parser.add_argument('--delay', type=float, default=0.25, help='Delay in seconds between iterations')
    
    parsed_args = parser.parse_args(args)
    
    # Your test code goes here
    for i in range(parsed_args.iterations):
        logging.info(f"Test iteration {i+1}")
        time.sleep(parsed_args.delay)

if __name__ == "__main__":
    # pass the command line arguments to the main function
    main(sys.argv[1:])