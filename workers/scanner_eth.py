from dex_scanner import Scanner

from config import EthereumConfig

if __name__ == "__main__":
    scanner = Scanner(EthereumConfig)
    scanner.run()
