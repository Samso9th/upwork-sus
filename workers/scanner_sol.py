from dex_scanner import SolanaScanner

from config import SolanaConfig

if __name__ == "__main__":
    scanner = SolanaScanner(SolanaConfig)
    scanner.run()
