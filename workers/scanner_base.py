from time import sleep

from dex_scanner import Scanner

from config import BaseConfig

if __name__ == "__main__":
    scanner = Scanner(BaseConfig)
    sleep(7.5 * 60)
    scanner.run()
