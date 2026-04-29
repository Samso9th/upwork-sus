from time import sleep

from dex_scanner import AlertedTokensMonitor

from config import EthereumConfig

if __name__ == "__main__":
    monitor = AlertedTokensMonitor(EthereumConfig)
    sleep(30 * 60)
    monitor.run()
