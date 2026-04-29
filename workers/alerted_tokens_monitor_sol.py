from time import sleep

from dex_scanner import SolanaAlertedTokensMonitor

from config import SolanaConfig

if __name__ == "__main__":
    monitor = SolanaAlertedTokensMonitor(SolanaConfig)
    sleep(3 * 60 * 60)
    monitor.run()
