from time import sleep

from dex_scanner import Scanner

from config import PolygonConfig


if __name__ == "__main__":
    scanner = Scanner(PolygonConfig)
    sleep(22.5 * 60)
    scanner.run()
