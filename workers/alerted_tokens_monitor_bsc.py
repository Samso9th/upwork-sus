from time import sleep

from dex_scanner import AlertedTokensMonitor

from config import BscConfig

if __name__ == "__main__":
    monitor = AlertedTokensMonitor(BscConfig)
    sleep(45 * 60)
    monitor.run()
