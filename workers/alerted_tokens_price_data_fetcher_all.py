from dex_scanner import AlertedTokensPriceDataFetcher

from config import (
    Config,
    BaseConfig,
    BscConfig,
    EthereumConfig,
    PolygonConfig,
    SolanaConfig,
)

if __name__ == "__main__":
    fetcher = AlertedTokensPriceDataFetcher(
        Config,
        {
            BaseConfig.REFERENCE_NAME: BaseConfig,
            BscConfig.REFERENCE_NAME: BscConfig,
            EthereumConfig.REFERENCE_NAME: EthereumConfig,
            PolygonConfig.REFERENCE_NAME: PolygonConfig,
            SolanaConfig.REFERENCE_NAME: SolanaConfig,
        },
    )
    fetcher.run()
