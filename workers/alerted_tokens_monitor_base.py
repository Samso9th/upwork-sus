from time import sleep

from dex_scanner import AlertedTokensMonitor

from config import BaseConfig

if __name__ == "__main__":
    monitor = AlertedTokensMonitor(BaseConfig)
    sleep(37.5 * 60)
    monitor.run()
