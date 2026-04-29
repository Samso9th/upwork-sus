from time import sleep

from dex_scanner import AlertedTokensMonitor

from config import PolygonConfig

if __name__ == "__main__":
    monitor = AlertedTokensMonitor(PolygonConfig)
    sleep(52.5 * 60)
    monitor.run()
