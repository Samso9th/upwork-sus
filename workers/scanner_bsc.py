from time import sleep

from dex_scanner import Scanner

from config import BscConfig

if __name__ == "__main__":
    scanner = Scanner(BscConfig)
    sleep(15 * 60)
    scanner.run()
